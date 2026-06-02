from flask_login import UserMixin
from app import db, login_manager
from datetime import datetime, timedelta
from sqlalchemy import event
import json

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='member')
    full_name = db.Column(db.String(100), nullable=False)
    phone_number = db.Column(db.String(20), nullable=True)  # For M-PESA
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        from werkzeug.security import generate_password_hash
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        from werkzeug.security import check_password_hash
        return check_password_hash(self.password_hash, password)
    
    def get_id(self):
        return str(self.id)

class Book(db.Model):
    __tablename__ = 'books'
    
    id = db.Column(db.Integer, primary_key=True)
    isbn = db.Column(db.String(13), unique=True, nullable=False)
    title = db.Column(db.String(200), nullable=False)
    author = db.Column(db.String(100), nullable=False)
    publisher = db.Column(db.String(100))
    year = db.Column(db.Integer)
    category = db.Column(db.String(50))
    total_copies = db.Column(db.Integer, default=1)
    available_copies = db.Column(db.Integer, default=1)
    location = db.Column(db.String(50))
    cover_image = db.Column(db.String(200), nullable=True)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    loans = db.relationship('Loan', backref='book', lazy='dynamic')
    reservations = db.relationship('Reservation', backref='book', lazy='dynamic')

class Member(db.Model):
    __tablename__ = 'members'
    
    id = db.Column(db.Integer, primary_key=True)
    member_id = db.Column(db.String(20), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    address = db.Column(db.String(200))
    membership_date = db.Column(db.DateTime, default=datetime.utcnow)
    membership_type = db.Column(db.String(20), default='regular')  # regular, student, teacher, senior
    is_active = db.Column(db.Boolean, default=True)
    
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    user = db.relationship('User', backref='member_profile')
    
    loans = db.relationship('Loan', backref='member', lazy='dynamic')
    fines = db.relationship('Fine', backref='member', lazy='dynamic')
    reservations = db.relationship('Reservation', backref='member', lazy='dynamic')
    
    @property
    def fine_rate_per_day(self):
        rates = {
            'regular': 50,
            'student': 25,
            'teacher': 40,
            'senior': 30
        }
        return rates.get(self.membership_type, 50)

class Loan(db.Model):
    __tablename__ = 'loans'
    
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('books.id'), nullable=False)
    member_id = db.Column(db.Integer, db.ForeignKey('members.id'), nullable=False)
    loan_date = db.Column(db.DateTime, default=datetime.utcnow)
    due_date = db.Column(db.DateTime, nullable=False)
    return_date = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(20), default='active')
    issued_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    def calculate_fine(self):
        """Calculate fine in Kenyan Shillings (KES)"""
        fine_per_day = self.member.fine_rate_per_day if self.member else 50
        
        if self.return_date:
            if self.return_date > self.due_date:
                days_overdue = (self.return_date - self.due_date).days
                return days_overdue * fine_per_day
            return 0
        elif datetime.utcnow() > self.due_date:
            days_overdue = (datetime.utcnow() - self.due_date).days
            return days_overdue * fine_per_day
        return 0
    
    def format_fine(self):
        return f"KES {self.calculate_fine():,.2f}"

class Fine(db.Model):
    __tablename__ = 'fines'
    
    id = db.Column(db.Integer, primary_key=True)
    loan_id = db.Column(db.Integer, db.ForeignKey('loans.id'), nullable=False)
    member_id = db.Column(db.Integer, db.ForeignKey('members.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    paid = db.Column(db.Boolean, default=False)
    paid_via = db.Column(db.String(20), nullable=True)  # cash, mpesa, card
    transaction_id = db.Column(db.String(100), nullable=True)  # M-PESA transaction ID
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    paid_at = db.Column(db.DateTime, nullable=True)
    
    loan = db.relationship('Loan', backref='fine_record')
    
    @property
    def formatted_amount(self):
        return f"KES {self.amount:,.2f}"

class Reservation(db.Model):
    __tablename__ = 'reservations'
    
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('books.id'), nullable=False)
    member_id = db.Column(db.Integer, db.ForeignKey('members.id'), nullable=False)
    reservation_date = db.Column(db.DateTime, default=datetime.utcnow)
    expiry_date = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(20), default='active')  # active, fulfilled, expired, cancelled
    
    @staticmethod
    def create_expiry_date():
        return datetime.utcnow() + timedelta(days=7)

class AuditLog(db.Model):
    __tablename__ = 'audit_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    action = db.Column(db.String(50))
    entity_type = db.Column(db.String(50))
    entity_id = db.Column(db.Integer)
    changes = db.Column(db.JSON)
    ip_address = db.Column(db.String(45))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

# Event listeners
@event.listens_for(Loan, 'after_insert')
def after_loan_insert(mapper, connection, target):
    db.session.execute(
        Book.__table__.update().where(Book.id == target.book_id).values(
            available_copies=Book.available_copies - 1
        )
    )

@event.listens_for(Loan, 'before_update')
def before_loan_update(mapper, connection, target):
    if target.return_date is not None and target.status != 'returned':
        old_status = db.session.query(Loan.status).filter(Loan.id == target.id).scalar()
        if old_status != 'returned':
            connection.execute(
                Book.__table__.update().where(Book.id == target.book_id).values(
                    available_copies=Book.available_copies + 1
                )
            )
            target.status = 'returned'