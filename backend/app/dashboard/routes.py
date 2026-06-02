from flask import Blueprint, jsonify, current_app
from flask_login import login_required, current_user
from app import db
from app.models import Book, Member, Loan, Fine
from datetime import datetime, timedelta
from sqlalchemy import func

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/stats', methods=['GET'])
@login_required
def get_stats():
    # Total books
    total_books = Book.query.count()
    available_books = Book.query.filter(Book.available_copies > 0).count()
    
    # Total members
    total_members = Member.query.filter_by(is_active=True).count()
    
    # Active loans
    active_loans = Loan.query.filter_by(return_date=None).count()
    
    # Overdue loans
    overdue_loans = Loan.query.filter(
        Loan.return_date.is_(None),
        Loan.due_date < datetime.utcnow()
    ).count()
    
    # Total fines (unpaid) in KES
    total_fines_unpaid = db.session.query(func.sum(Fine.amount)).filter_by(paid=False).scalar() or 0
    
    # Monthly loan activity (last 6 months)
    monthly_loans = []
    for i in range(5, -1, -1):
        month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0) - timedelta(days=30*i)
        if i > 0:
            month_end = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0) - timedelta(days=30*(i-1))
        else:
            month_end = datetime.utcnow()
        
        count = Loan.query.filter(
            Loan.loan_date >= month_start,
            Loan.loan_date < month_end
        ).count()
        
        monthly_loans.append({
            'month': month_start.strftime('%b'),
            'count': count
        })
    
    # Recent loans
    recent_loans = Loan.query.order_by(Loan.loan_date.desc()).limit(10).all()
    
    # Calculate total collected fines (KES)
    total_fines_collected = db.session.query(func.sum(Fine.amount)).filter_by(paid=True).scalar() or 0
    
    return jsonify({
        'total_books': total_books,
        'available_books': available_books,
        'total_members': total_members,
        'active_loans': active_loans,
        'overdue_loans': overdue_loans,
        'total_fines_unpaid': float(total_fines_unpaid),
        'total_fines_collected': float(total_fines_collected),
        'formatted_fines_unpaid': f"KES {total_fines_unpaid:,.2f}",
        'formatted_fines_collected': f"KES {total_fines_collected:,.2f}",
        'monthly_loans': monthly_loans,
        'currency': {
            'symbol': 'KES',
            'code': 'KES',
            'name': 'Kenyan Shilling',
            'fine_per_day': current_app.config['FINE_PER_DAY']
        },
        'recent_loans': [{
            'id': l.id,
            'book_title': l.book.title,
            'member_name': l.member.full_name,
            'loan_date': l.loan_date.isoformat(),
            'due_date': l.due_date.isoformat(),
            'status': l.status
        } for l in recent_loans]
    })