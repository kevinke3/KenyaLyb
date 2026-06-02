from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_cors import CORS
from config import Config


db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    CORS(app, origins=app.config['CORS_ORIGINS'], supports_credentials=True)
    
    # Import and initialize M-PESA service within app context
    from app.services.mpesa_service import MpesaService
    with app.app_context():
        from app.services import mpesa_service as mpesa_module
        mpesa_module.mpesa_service = MpesaService(app)
    
    # Register blueprints
    from app.auth.routes import auth_bp
    from app.books.routes import books_bp
    from app.members.routes import members_bp
    from app.loans.routes import loans_bp
    from app.dashboard.routes import dashboard_bp
    from app.payments.routes import payments_bp
    
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(books_bp, url_prefix='/api/books')
    app.register_blueprint(members_bp, url_prefix='/api/members')
    app.register_blueprint(loans_bp, url_prefix='/api/loans')
    app.register_blueprint(dashboard_bp, url_prefix='/api/dashboard')
    app.register_blueprint(payments_bp, url_prefix='/api/payments')
    
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({'error': 'Resource not found'}), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return jsonify({'error': 'Internal server error'}), 500
    
    return app