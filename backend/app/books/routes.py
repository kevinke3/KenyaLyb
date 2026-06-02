from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Book, AuditLog

books_bp = Blueprint('books', __name__)

def admin_or_librarian_required():
    return current_user.role in ['admin', 'librarian']

@books_bp.route('/', methods=['GET'])
@login_required
def get_books():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    search = request.args.get('search', '')
    category = request.args.get('category', '')
    
    query = Book.query
    if search:
        query = query.filter(
            Book.title.contains(search) | 
            Book.author.contains(search) | 
            Book.isbn.contains(search)
        )
    if category:
        query = query.filter_by(category=category)
    
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    return jsonify({
        'books': [{
            'id': b.id,
            'isbn': b.isbn,
            'title': b.title,
            'author': b.author,
            'publisher': b.publisher,
            'year': b.year,
            'category': b.category,
            'total_copies': b.total_copies,
            'available_copies': b.available_copies,
            'location': b.location
        } for b in pagination.items],
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'pages': pagination.pages
    })

@books_bp.route('/<int:book_id>', methods=['GET'])
@login_required
def get_book(book_id):
    book = Book.query.get_or_404(book_id)
    return jsonify({
        'id': book.id,
        'isbn': book.isbn,
        'title': book.title,
        'author': book.author,
        'publisher': book.publisher,
        'year': book.year,
        'category': book.category,
        'total_copies': book.total_copies,
        'available_copies': book.available_copies,
        'location': book.location
    })

@books_bp.route('/', methods=['POST'])
@login_required
def create_book():
    if not admin_or_librarian_required():
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    
    if Book.query.filter_by(isbn=data['isbn']).first():
        return jsonify({'error': 'ISBN already exists'}), 400
    
    book = Book(
        isbn=data['isbn'],
        title=data['title'],
        author=data['author'],
        publisher=data.get('publisher'),
        year=data.get('year'),
        category=data.get('category'),
        total_copies=data.get('total_copies', 1),
        available_copies=data.get('total_copies', 1),
        location=data.get('location')
    )
    
    db.session.add(book)
    db.session.commit()
    
    audit = AuditLog(
        user_id=current_user.id,
        action='CREATE',
        entity_type='BOOK',
        entity_id=book.id,
        changes={'title': book.title, 'isbn': book.isbn},
        ip_address=request.remote_addr
    )
    db.session.add(audit)
    db.session.commit()
    
    return jsonify({'success': True, 'book': {'id': book.id, 'title': book.title}}), 201

@books_bp.route('/<int:book_id>', methods=['PUT'])
@login_required
def update_book(book_id):
    if not admin_or_librarian_required():
        return jsonify({'error': 'Permission denied'}), 403
    
    book = Book.query.get_or_404(book_id)
    data = request.get_json()
    
    changes = {}
    if 'title' in data and data['title'] != book.title:
        changes['title'] = {'old': book.title, 'new': data['title']}
        book.title = data['title']
    if 'author' in data and data['author'] != book.author:
        changes['author'] = {'old': book.author, 'new': data['author']}
        book.author = data['author']
    if 'publisher' in data:
        book.publisher = data['publisher']
    if 'year' in data:
        book.year = data['year']
    if 'category' in data:
        book.category = data['category']
    if 'total_copies' in data:
        diff = data['total_copies'] - book.total_copies
        changes['total_copies'] = {'old': book.total_copies, 'new': data['total_copies']}
        book.total_copies = data['total_copies']
        book.available_copies += diff
    if 'location' in data:
        book.location = data['location']
    
    db.session.commit()
    
    if changes:
        audit = AuditLog(
            user_id=current_user.id,
            action='UPDATE',
            entity_type='BOOK',
            entity_id=book.id,
            changes=changes,
            ip_address=request.remote_addr
        )
        db.session.add(audit)
        db.session.commit()
    
    return jsonify({'success': True})

@books_bp.route('/<int:book_id>', methods=['DELETE'])
@login_required
def delete_book(book_id):
    if current_user.role != 'admin':
        return jsonify({'error': 'Permission denied'}), 403
    
    book = Book.query.get_or_404(book_id)
    
    if book.loans.filter_by(return_date=None).count() > 0:
        return jsonify({'error': 'Cannot delete book with active loans'}), 400
    
    audit = AuditLog(
        user_id=current_user.id,
        action='DELETE',
        entity_type='BOOK',
        entity_id=book.id,
        changes={'title': book.title, 'isbn': book.isbn},
        ip_address=request.remote_addr
    )
    db.session.add(audit)
    db.session.commit()
    
    db.session.delete(book)
    db.session.commit()
    return jsonify({'success': True})

@books_bp.route('/categories', methods=['GET'])
@login_required
def get_categories():
    categories = db.session.query(Book.category).distinct().all()
    return jsonify([c[0] for c in categories if c[0]])