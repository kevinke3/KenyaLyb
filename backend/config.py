import os
from datetime import timedelta

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-key-change-in-production')
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'sqlite:///library.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    REMEMBER_COOKIE_DURATION = timedelta(days=7)
    CORS_ORIGINS = ['http://localhost:5000', 'http://127.0.0.1:5000', 'http://localhost:5500']
    
    # Kenyan Shillings fine calculation
    FINE_PER_DAY = 50.00
    LOAN_DURATION_DAYS = 14
    
    # Currency settings
    CURRENCY_SYMBOL = "KES"
    CURRENCY_CODE = "KES"
    CURRENCY_LOCALE = "en-KE"
    
    # M-PESA Configuration
    MPESA_CONSUMER_KEY = os.environ.get('MPESA_CONSUMER_KEY', 'yFRZpqgUQuU3wdY2UNoh1eL4Jil4HffygdQX4V0XAsjUTCgw')
    MPESA_CONSUMER_SECRET = os.environ.get('MPESA_CONSUMER_SECRET', 'QrUJ0KukmCQIMA7uI6WmSnlJW8JGkDSGYl033AmMt2CsAN2tLAfdazJYqFXs4NhE')
    MPESA_PASSKEY = os.environ.get('MPESA_PASSKEY', 'bfb279f9aa9bdbcf158e97dd71a467cd2e0c893059b10f78e6b72ada1ed2c919')
    MPESA_SHORTCODE = os.environ.get('MPESA_SHORTCODE', '174379')
    MPESA_ENVIRONMENT = os.environ.get('MPESA_ENVIRONMENT', 'sandbox')  # sandbox or production
    MPESA_CALLBACK_URL = os.environ.get('MPESA_CALLBACK_URL', 'https://your-domain.com/api/payments/mpesa-callback')
    
    # Kenyan National Holidays
    KENYAN_HOLIDAYS = [
        "01-01",  # New Year's Day
        "05-01",  # Labour Day
        "06-01",  # Madaraka Day
        "10-20",  # Mashujaa Day
        "12-12",  # Jamhuri Day
        "12-25",  # Christmas Day
        "12-26",  # Boxing Day
    ]