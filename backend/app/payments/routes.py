from flask import Blueprint, request, jsonify, current_app
from flask_login import login_required, current_user
from app import db
from app.models import Fine, Member, Loan, AuditLog
from app.services.mpesa_service import get_mpesa_service
from datetime import datetime
import json
import logging

payments_bp = Blueprint('payments', __name__)
logger = logging.getLogger(__name__)

@payments_bp.route('/fines/all', methods=['GET'])
@login_required
def get_all_unpaid_fines():
    """Get all unpaid fines in the system (admin/librarian only)"""
    if current_user.role not in ['admin', 'librarian']:
        return jsonify({'error': 'Permission denied'}), 403
    
    fines = Fine.query.filter_by(paid=False).all()
    
    return jsonify([{
        'id': f.id,
        'member_name': f.member.full_name,
        'member_id': f.member.member_id,
        'member_phone': f.member.phone,
        'amount': f.amount,
        'formatted_amount': f.formatted_amount,
        'book_title': f.loan.book.title if f.loan else 'Unknown',
        'created_at': f.created_at.isoformat()
    } for f in fines])

@payments_bp.route('/mpesa/initiate', methods=['POST'])
@login_required
def initiate_mpesa_payment():
    """Initiate M-PESA STK Push payment for fines"""
    data = request.get_json()
    fine_id = data.get('fine_id')
    phone_number = data.get('phone_number')
    
    fine = Fine.query.get_or_404(fine_id)
    
    # Check permission
    if current_user.role not in ['admin', 'librarian']:
        member = Member.query.get(fine.member_id)
        if not member or not member.user_id == current_user.id:
            return jsonify({'error': 'Permission denied'}), 403
    
    # Check if fine is already paid
    if fine.paid:
        return jsonify({'error': 'Fine already paid'}), 400
    
    # Get member phone if not provided
    if not phone_number and fine.member:
        phone_number = fine.member.phone
    
    if not phone_number:
        return jsonify({'error': 'Phone number required. Please update member contact.'}), 400
    
    # Generate account reference
    account_ref = f"LIB{str(fine.id).zfill(6)}"
    transaction_desc = f"Library Fine"
    
    # Get M-PESA service
    mpesa = get_mpesa_service()
    
    # Initiate STK Push
    result, success = mpesa.stk_push(
        phone_number=phone_number,
        amount=int(fine.amount),
        account_reference=account_ref,
        transaction_desc=transaction_desc,
        fine_id=fine.id
    )
    
    if success:
        # Store checkout request ID with fine for later verification
        fine.transaction_id = result.get('checkout_request_id')
        db.session.commit()
        
        # Log the initiation
        audit = AuditLog(
            user_id=current_user.id,
            action='MPESA_INITIATE',
            entity_type='FINE',
            entity_id=fine.id,
            changes={'amount': fine.amount, 'phone': phone_number},
            ip_address=request.remote_addr
        )
        db.session.add(audit)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'checkout_request_id': result.get('checkout_request_id'),
            'message': 'STK Push sent to your phone. Please enter your M-PESA PIN to complete payment.'
        })
    else:
        return jsonify({
            'success': False,
            'error': result.get('error', 'Payment initiation failed. Please try again.')
        }), 400

@payments_bp.route('/mpesa/status/<checkout_request_id>', methods=['GET'])
@login_required
def check_payment_status(checkout_request_id):
    """Check status of M-PESA payment"""
    mpesa = get_mpesa_service()
    result, success = mpesa.query_status(checkout_request_id)
    
    if success and result.get('success'):
        # Find fine with this transaction ID
        fine = Fine.query.filter_by(transaction_id=checkout_request_id).first()
        
        if fine and result.get('status') == 'completed':
            # Mark fine as paid
            fine.paid = True
            fine.paid_at = datetime.utcnow()
            fine.paid_via = 'mpesa'
            
            # Store receipt number
            if result.get('receipt_number'):
                fine.transaction_id = result.get('receipt_number')
            
            db.session.commit()
            
            return jsonify({
                'success': True,
                'status': 'completed',
                'fine_paid': True,
                'receipt_number': result.get('receipt_number'),
                'amount': result.get('amount')
            })
        
        return jsonify(result)
    else:
        return jsonify({'success': False, 'error': result.get('error', 'Status check failed')}), 400

@payments_bp.route('/mpesa/callback', methods=['POST'])
def mpesa_callback():
    """M-PESA callback endpoint (called by Safaricom)"""
    try:
        data = request.get_json()
        logger.info(f"M-PESA Callback received: {json.dumps(data)}")
        
        # Extract callback data
        body = data.get('Body', {})
        stk_callback = body.get('stkCallback', {})
        
        result_code = stk_callback.get('ResultCode')
        result_desc = stk_callback.get('ResultDesc')
        checkout_request_id = stk_callback.get('CheckoutRequestID')
        
        # Find the fine
        fine = Fine.query.filter_by(transaction_id=checkout_request_id).first()
        
        if fine:
            if result_code == '0':  # Payment successful
                # Extract payment details
                callback_metadata = stk_callback.get('CallbackMetadata', {})
                items = callback_metadata.get('Item', [])
                
                amount = None
                receipt_number = None
                transaction_date = None
                
                for item in items:
                    if item.get('Name') == 'Amount':
                        amount = item.get('Value')
                    elif item.get('Name') == 'MpesaReceiptNumber':
                        receipt_number = item.get('Value')
                    elif item.get('Name') == 'TransactionDate':
                        transaction_date = item.get('Value')
                
                # Mark fine as paid
                fine.paid = True
                fine.paid_at = datetime.utcnow()
                fine.paid_via = 'mpesa'
                if receipt_number:
                    fine.transaction_id = receipt_number
                
                db.session.commit()
                
                logger.info(f"Fine {fine.id} paid via M-PESA. Receipt: {receipt_number}")
                
                # Create audit log
                audit = AuditLog(
                    user_id=None,
                    action='MPESA_PAYMENT',
                    entity_type='FINE',
                    entity_id=fine.id,
                    changes={'receipt': receipt_number, 'amount': amount},
                    ip_address=request.remote_addr
                )
                db.session.add(audit)
                db.session.commit()
                
            else:
                # Payment failed
                logger.error(f"M-PESA payment failed for fine {fine.id}: {result_desc}")
                
                # Clear transaction ID so user can retry
                fine.transaction_id = None
                db.session.commit()
        
        # Always return success to Safaricom
        return jsonify({'ResultCode': 0, 'ResultDesc': 'Success'})
        
    except Exception as e:
        logger.error(f"M-PESA callback error: {str(e)}")
        return jsonify({'ResultCode': 1, 'ResultDesc': 'Internal error'}), 500

@payments_bp.route('/cash/<int:fine_id>', methods=['POST'])
@login_required
def pay_fine_cash(fine_id):
    """Record cash payment for fine"""
    if current_user.role not in ['admin', 'librarian']:
        return jsonify({'error': 'Permission denied'}), 403
    
    fine = Fine.query.get_or_404(fine_id)
    
    if fine.paid:
        return jsonify({'error': 'Fine already paid'}), 400
    
    fine.paid = True
    fine.paid_at = datetime.utcnow()
    fine.paid_via = 'cash'
    
    db.session.commit()
    
    audit = AuditLog(
        user_id=current_user.id,
        action='CASH_PAYMENT',
        entity_type='FINE',
        entity_id=fine.id,
        changes={'amount': fine.amount},
        ip_address=request.remote_addr
    )
    db.session.add(audit)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': f'Cash payment of {fine.formatted_amount} recorded successfully'
    })

# Simple test endpoint to verify M-PESA is configured
@payments_bp.route('/mpesa/test', methods=['GET'])
@login_required
def test_mpesa_config():
    """Test endpoint to verify M-PESA configuration"""
    if current_user.role not in ['admin', 'librarian']:
        return jsonify({'error': 'Permission denied'}), 403
    
    config_status = {
        'consumer_key_configured': bool(current_app.config.get('MPESA_CONSUMER_KEY')),
        'consumer_secret_configured': bool(current_app.config.get('MPESA_CONSUMER_SECRET')),
        'passkey_configured': bool(current_app.config.get('MPESA_PASSKEY')),
        'shortcode_configured': bool(current_app.config.get('MPESA_SHORTCODE')),
        'callback_url_configured': bool(current_app.config.get('MPESA_CALLBACK_URL')),
        'environment': current_app.config.get('MPESA_ENVIRONMENT', 'not set'),
        'message': ''
    }
    
    # Try to get access token
    if config_status['consumer_key_configured'] and config_status['consumer_secret_configured']:
        mpesa = get_mpesa_service()
        token = mpesa.get_access_token()
        config_status['token_test'] = 'success' if token else 'failed'
        config_status['message'] = 'M-PESA configuration test completed'
    else:
        config_status['message'] = 'Missing required credentials. Please check your .env file.'
    
    return jsonify(config_status)