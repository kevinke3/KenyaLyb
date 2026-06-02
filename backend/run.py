from app import create_app, db
from app.models import User, Book, Member, Loan, Fine, AuditLog
from werkzeug.security import generate_password_hash
from datetime import datetime, timedelta
import random

app = create_app()

def seed_database():
    """Seed the database with sample data for Kenyan library"""
    with app.app_context():
        # Clear existing data
        db.drop_all()
        db.create_all()
        
        # Create admin user
        admin = User(
            username='admin',
            email='admin@library.co.ke',
            role='admin',
            full_name='John Otieno',
            phone_number='0712345678',
            password_hash=generate_password_hash('admin123')
        )
        db.session.add(admin)
        
        # Create librarian
        librarian = User(
            username='librarian',
            email='librarian@library.co.ke',
            role='librarian',
            full_name='Jane Wanjiku',
            phone_number='0723456789',
            password_hash=generate_password_hash('lib123')
        )
        db.session.add(librarian)
        
        # Create sample members with Kenyan names
        sample_members = [
            ('James Mwangi', 'james.mwangi@email.com', '0711122233', 'Nairobi, Kenya', 'regular'),
            ('Mary Atieno', 'mary.atieno@email.com', '0722233344', 'Kisumu, Kenya', 'student'),
            ('Peter Omondi', 'peter.omondi@email.com', '0733344455', 'Mombasa, Kenya', 'regular'),
            ('Grace Wambui', 'grace.wambui@email.com', '0744455566', 'Nakuru, Kenya', 'teacher'),
            ('Joseph Njoroge', 'joseph.njoroge@email.com', '0755566677', 'Eldoret, Kenya', 'senior')
        ]
        
        members = []
        for i, (name, email, phone, address, m_type) in enumerate(sample_members, 1):
            member_id = f"KPL/2024/{1000 + i}"
            member = Member(
                member_id=member_id,
                full_name=name,
                email=email,
                phone=phone,
                address=address,
                membership_type=m_type,
                is_active=True
            )
            db.session.add(member)
            members.append(member)
        
        # Create sample books (including Kenyan literature)
        sample_books = [
            ('978-9966561234', 'A Grain of Wheat', 'Ngugi wa Thiong\'o', 'East African Publishers', 1967, 'African Literature', 3, 'A-1'),
            ('978-9966467890', 'The River Between', 'Ngugi wa Thiong\'o', 'Heinemann', 1965, 'African Literature', 2, 'A-2'),
            ('978-0143106641', 'Petals of Blood', 'Ngugi wa Thiong\'o', 'Penguin', 1977, 'African Literature', 2, 'A-3'),
            ('978-0385721790', 'Unbowed', 'Wangari Maathai', 'Anchor Books', 2006, 'Biography', 3, 'B-1'),
            ('978-0143028202', 'Kenya: A History Since Independence', 'Charles Hornsby', 'I.B. Tauris', 2012, 'History', 2, 'C-1'),
            ('978-1491946008', 'Flask Web Development', 'Miguel Grinberg', 'O\'Reilly', 2018, 'Programming', 2, 'D-1'),
            ('978-0132350884', 'Clean Code', 'Robert C. Martin', 'Prentice Hall', 2008, 'Programming', 3, 'D-2'),
            ('978-1449355739', 'JavaScript: The Good Parts', 'Douglas Crockford', 'O\'Reilly', 2008, 'Programming', 2, 'D-3'),
            ('978-9966255264', 'Custodians of the Land', 'M. Kipury', 'Kenya Literature Bureau', 2010, 'Agriculture', 2, 'E-1'),
            ('978-9966256520', 'The Promised Land', 'Grace Ogot', 'East African Publishers', 1966, 'African Literature', 2, 'A-4'),
        ]
        
        books = []
        for isbn, title, author, publisher, year, category, copies, location in sample_books:
            book = Book(
                isbn=isbn,
                title=title,
                author=author,
                publisher=publisher,
                year=year,
                category=category,
                total_copies=copies,
                available_copies=copies,
                location=location
            )
            db.session.add(book)
            books.append(book)
        
        db.session.commit()
        
        # Create sample loans
        loans_data = [
            (books[0], members[0], datetime.now() - timedelta(days=5), datetime.now() + timedelta(days=9), None, 'active'),
            (books[1], members[1], datetime.now() - timedelta(days=10), datetime.now() + timedelta(days=4), None, 'active'),
            (books[2], members[2], datetime.now() - timedelta(days=20), datetime.now() - timedelta(days=6), None, 'overdue'),
            (books[3], members[3], datetime.now() - timedelta(days=30), datetime.now() - timedelta(days=16), datetime.now() - timedelta(days=25), 'returned'),
            (books[4], members[4], datetime.now() - timedelta(days=15), datetime.now() - timedelta(days=1), datetime.now() - timedelta(days=5), 'returned'),
            (books[5], members[0], datetime.now() - timedelta(days=2), datetime.now() + timedelta(days=12), None, 'active'),
            (books[6], members[1], datetime.now() - timedelta(days=8), datetime.now() + timedelta(days=6), None, 'active'),
        ]
        
        for book, member, loan_date, due_date, return_date, status in loans_data:
            loan = Loan(
                book_id=book.id,
                member_id=member.id,
                loan_date=loan_date,
                due_date=due_date,
                return_date=return_date,
                status=status,
                issued_by=admin.id
            )
            db.session.add(loan)
            
            if not return_date:
                book.available_copies -= 1
        
        db.session.commit()
        
        # Create fines for overdue loans (KES 50 per day)
        overdue_loan = Loan.query.filter_by(status='overdue').first()
        if overdue_loan:
            days_overdue = (datetime.now() - overdue_loan.due_date).days
            fine_amount = days_overdue * 50  # KES 50 per day
            fine = Fine(
                loan_id=overdue_loan.id,
                member_id=overdue_loan.member_id,
                amount=fine_amount,
                paid=False
            )
            db.session.add(fine)
            db.session.commit()
        
        print("=" * 50)
        print("Kenyan Library Management System Database Seeded!")
        print("=" * 50)
        print(f"Admin Login:     admin / admin123")
        print(f"Librarian Login: librarian / lib123")
        print(f"Currency:        Kenyan Shilling (KES)")
        print(f"Fine Rate:       KES 50 per day")
        print(f"Loan Period:     14 days")
        print("=" * 50)

if __name__ == '__main__':
    seed_database()
    app.run(debug=True, port=5000)