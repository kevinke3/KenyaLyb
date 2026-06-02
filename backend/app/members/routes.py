from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Member, User, AuditLog
import random

members_bp = Blueprint('members', __name__)

@members_bp.route('/', methods=['GET'])
@login_required
def get_members():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    search = request.args.get('search', '')
    
    query = Member.query
    if search:
        query = query.filter(
            Member.full_name.contains(search) | 
            Member.member_id.contains(search) | 
            Member.email.contains(search)
        )
    
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    return jsonify({
        'members': [{
            'id': m.id,
            'member_id': m.member_id,
            'full_name': m.full_name,
            'email': m.email,
            'phone': m.phone,
            'address': m.address,
            'membership_date': m.membership_date.isoformat() if m.membership_date else None,
            'membership_type': m.membership_type,
            'is_active': m.is_active
        } for m in pagination.items],
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'pages': pagination.pages
    })

@members_bp.route('/<int:member_id>', methods=['GET'])
@login_required
def get_member(member_id):
    member = Member.query.get_or_404(member_id)
    return jsonify({
        'id': member.id,
        'member_id': member.member_id,
        'full_name': member.full_name,
        'email': member.email,
        'phone': member.phone,
        'address': member.address,
        'membership_date': member.membership_date.isoformat() if member.membership_date else None,
        'membership_type': member.membership_type,
        'is_active': member.is_active
    })

@members_bp.route('/', methods=['POST'])
@login_required
def create_member():
    if current_user.role not in ['admin', 'librarian']:
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    
    if Member.query.filter_by(email=data['email']).first():
        return jsonify({'error': 'Email already exists'}), 400
    
    # Generate unique member ID (Kenyan format: KPL/YYYY/XXXXX)
    import random
    from datetime import datetime
    year = datetime.now().year
    random_num = random.randint(1000, 9999)
    member_id = f"KPL/{year}/{random_num}"
    while Member.query.filter_by(member_id=member_id).first():
        random_num = random.randint(1000, 9999)
        member_id = f"KPL/{year}/{random_num}"
    
    member = Member(
        member_id=member_id,
        full_name=data['full_name'],
        email=data['email'],
        phone=data.get('phone'),
        address=data.get('address'),
        membership_type=data.get('membership_type', 'regular'),
        is_active=True
    )
    
    db.session.add(member)
    db.session.commit()
    
    audit = AuditLog(
        user_id=current_user.id,
        action='CREATE',
        entity_type='MEMBER',
        entity_id=member.id,
        changes={'full_name': member.full_name, 'member_id': member.member_id},
        ip_address=request.remote_addr
    )
    db.session.add(audit)
    db.session.commit()
    
    return jsonify({'success': True, 'member': {'id': member.id, 'member_id': member.member_id}}), 201

@members_bp.route('/<int:member_id>', methods=['PUT'])
@login_required
def update_member(member_id):
    if current_user.role not in ['admin', 'librarian']:
        return jsonify({'error': 'Permission denied'}), 403
    
    member = Member.query.get_or_404(member_id)
    data = request.get_json()
    
    changes = {}
    if 'full_name' in data and data['full_name'] != member.full_name:
        changes['full_name'] = {'old': member.full_name, 'new': data['full_name']}
        member.full_name = data['full_name']
    if 'phone' in data:
        member.phone = data['phone']
    if 'address' in data:
        member.address = data['address']
    if 'membership_type' in data:
        changes['membership_type'] = {'old': member.membership_type, 'new': data['membership_type']}
        member.membership_type = data['membership_type']
    if 'is_active' in data:
        changes['is_active'] = {'old': member.is_active, 'new': data['is_active']}
        member.is_active = data['is_active']
    
    db.session.commit()
    
    if changes:
        audit = AuditLog(
            user_id=current_user.id,
            action='UPDATE',
            entity_type='MEMBER',
            entity_id=member.id,
            changes=changes,
            ip_address=request.remote_addr
        )
        db.session.add(audit)
        db.session.commit()
    
    return jsonify({'success': True})

@members_bp.route('/<int:member_id>', methods=['DELETE'])
@login_required
def delete_member(member_id):
    if current_user.role != 'admin':
        return jsonify({'error': 'Permission denied'}), 403
    
    member = Member.query.get_or_404(member_id)
    
    if member.loans.filter_by(return_date=None).count() > 0:
        return jsonify({'error': 'Cannot delete member with active loans'}), 400
    
    if member.fines.filter_by(paid=False).count() > 0:
        return jsonify({'error': 'Cannot delete member with unpaid fines'}), 400
    
    audit = AuditLog(
        user_id=current_user.id,
        action='DELETE',
        entity_type='MEMBER',
        entity_id=member.id,
        changes={'full_name': member.full_name, 'member_id': member.member_id},
        ip_address=request.remote_addr
    )
    db.session.add(audit)
    db.session.commit()
    
    db.session.delete(member)
    db.session.commit()
    return jsonify({'success': True})