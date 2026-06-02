from flask import Blueprint, request, jsonify, current_app
from flask_login import login_required, current_user
from app import db
from app.models import Loan, Book, Member, Fine, AuditLog
from datetime import datetime, timedelta

loans_bp = Blueprint('loans', __name__)

@loans_bp.route('/', methods=['GET'])
@login_required
def get_loans():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status', '')
    member_id = request.args.get('member_id', type=int)
    
    query = Loan.query
    if status:
        query = query.filter_by(status=status)
    if member_id:
        query = query.filter_by(member_id=member_id)
    
    pagination = query.order_by(Loan.loan_date.desc()).paginate(page=page, per_page=per_page, error_out=False)
    
    return jsonify({
        'loans': [{
            'id': l.id,
            'book_id': l.book_id,
            'book_title': l.book.title,
            'book_isbn': l.book.isbn,
            'member_id': l.member_id,
            'member_name': l.member.full_name,
            'member_member_id': l.member.member_id,
            'loan_date': l.loan_date.isoformat(),
            'due_date': l.due_date.isoformat(),
            'return_date': l.return_date.isoformat() if l.return_date else None,
            'status': l.status,
            'fine_amount': l.calculate_fine(),
            'formatted_fine': l.format_fine()
        } for l in pagination.items],
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'pages': pagination.pages,
        'currency': {'symbol': 'KES', 'code': 'KES'}
    })

@loans_bp.route('/issue', methods=['POST'])
@login_required
def issue_book():
    if current_user.role not in ['admin', 'librarian']:
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    book_id = data.get('book_id')
    member_id = data.get('member_id')
    
    book = Book.query.get_or_404(book_id)
    member = Member.query.get_or_404(member_id)
    
    if not member.is_active:
        return jsonify({'error': 'Member is inactive'}), 400
    
    if book.available_copies <= 0:
        return jsonify({'error': 'No copies available'}), 400
    
    # Check if member has overdue books with fines
    active_loans = Loan.query.filter_by(member_id=member_id, return_date=None).all()
    for loan in active_loans:
        if loan.calculate_fine() > 0:
            return jsonify({'error': f'Member has overdue books. Outstanding fine: {loan.format_fine()}. Please clear fines first.'}), 400
    
    # Maximum active loans check (5 for regular members)
    max_loans = 5
    if len(active_loans) >= max_loans:
        return jsonify({'error': f'Member already has {max_loans} active loans. Cannot issue more.'}), 400
    
    loan = Loan(
        book_id=book_id,
        member_id=member_id,
        due_date=datetime.utcnow() + timedelta(days=current_app.config['LOAN_DURATION_DAYS']),
        issued_by=current_user.id
    )
    
    db.session.add(loan)
    db.session.commit()
    
    audit = AuditLog(
        user_id=current_user.id,
        action='CREATE',
        entity_type='LOAN',
        entity_id=loan.id,
        changes={'book_id': book_id, 'member_id': member_id, 'due_date': loan.due_date.isoformat()},
        ip_address=request.remote_addr
    )
    db.session.add(audit)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'loan': {
            'id': loan.id,
            'due_date': loan.due_date.isoformat(),
            'formatted_due_date': loan.due_date.strftime('%d %B, %Y')
        }
    }), 201

@loans_bp.route('/return/<int:loan_id>', methods=['POST'])
@login_required
def return_book(loan_id):
    if current_user.role not in ['admin', 'librarian']:
        return jsonify({'error': 'Permission denied'}), 403
    
    loan = Loan.query.get_or_404(loan_id)
    
    if loan.return_date is not None:
        return jsonify({'error': 'Book already returned'}), 400
    
    loan.return_date = datetime.utcnow()
    fine_amount = loan.calculate_fine()
    
    fine_id = None
    if fine_amount > 0:
        fine = Fine(
            loan_id=loan.id,
            member_id=loan.member_id,
            amount=fine_amount
        )
        db.session.add(fine)
        db.session.commit()
        fine_id = fine.id
    
    audit = AuditLog(
        user_id=current_user.id,
        action='UPDATE',
        entity_type='LOAN',
        entity_id=loan.id,
        changes={'return_date': loan.return_date.isoformat(), 'fine_amount': fine_amount},
        ip_address=request.remote_addr
    )
    db.session.add(audit)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'fine_amount': fine_amount,
        'formatted_fine': f"KES {fine_amount:,.2f}" if fine_amount > 0 else None,
        'message': f'Book returned successfully. Fine: KES {fine_amount:,.2f}' if fine_amount > 0 else 'Book returned successfully. No fine incurred.'
    })

@loans_bp.route('/overdue', methods=['GET'])
@login_required
def get_overdue_loans():
    overdue_loans = Loan.query.filter(
        Loan.return_date.is_(None),
        Loan.due_date < datetime.utcnow()
    ).all()
    
    return jsonify([{
        'id': l.id,
        'book_title': l.book.title,
        'member_name': l.member.full_name,
        'member_email': l.member.email,
        'member_phone': l.member.phone,
        'due_date': l.due_date.isoformat(),
        'days_overdue': (datetime.utcnow() - l.due_date).days,
        'fine_amount': l.calculate_fine(),
        'formatted_fine': f"KES {l.calculate_fine():,.2f}"
    } for l in overdue_loans])