import requests
import base64
import json
from datetime import datetime
from flask import current_app
import logging

logger = logging.getLogger(__name__)

class MpesaService:
    """M-PESA Integration Service for Kenyan Libraries"""
    
    def __init__(self, app=None):
        self.app = app
        if app:
            self.init_app(app)
    
    def init_app(self, app):
        """Initialize with app context"""
        self.consumer_key = app.config.get('MPESA_CONSUMER_KEY', '')
        self.consumer_secret = app.config.get('MPESA_CONSUMER_SECRET', '')
        self.passkey = app.config.get('MPESA_PASSKEY', '')
        self.shortcode = app.config.get('MPESA_SHORTCODE', '174379')
        self.environment = app.config.get('MPESA_ENVIRONMENT', 'sandbox')
        self.callback_url = app.config.get('MPESA_CALLBACK_URL', '')
        
        # API URLs
        if self.environment == 'production':
            self.base_url = 'https://api.safaricom.co.ke'
        else:
            self.base_url = 'https://sandbox.safaricom.co.ke'
        
        self.auth_url = f'{self.base_url}/oauth/v1/generate?grant_type=client_credentials'
        self.stk_push_url = f'{self.base_url}/mpesa/stkpush/v1/processrequest'
        self.query_url = f'{self.base_url}/mpesa/stkpushquery/v1/query'
        
        logger.info(f"M-PESA Service initialized in {self.environment} mode")
    
    def get_access_token(self):
        """Get OAuth access token from Safaricom"""
        if not self.consumer_key or not self.consumer_secret:
            logger.error("M-PESA credentials not configured")
            return None
            
        try:
            auth = base64.b64encode(f"{self.consumer_key}:{self.consumer_secret}".encode()).decode()
            headers = {"Authorization": f"Basic {auth}"}
            
            response = requests.get(self.auth_url, headers=headers, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            access_token = result.get('access_token')
            
            if access_token:
                logger.info("M-PESA access token obtained successfully")
                return access_token
            else:
                logger.error(f"Failed to get M-PESA token: {result}")
                return None
                
        except Exception as e:
            logger.error(f"M-PESA auth error: {str(e)}")
            return None
    
    def stk_push(self, phone_number, amount, account_reference, transaction_desc, fine_id=None):
        """
        Initiate M-PESA STK Push payment
        """
        access_token = self.get_access_token()
        if not access_token:
            return {'error': 'Failed to authenticate with M-PESA'}, False
        
        # Format phone number to 254XXXXXXXXX
        phone_number = self.format_phone_number(phone_number)
        
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        password_str = f"{self.shortcode}{self.passkey}{timestamp}"
        password = base64.b64encode(password_str.encode()).decode()
        
        payload = {
            "BusinessShortCode": self.shortcode,
            "Password": password,
            "Timestamp": timestamp,
            "TransactionType": "CustomerPayBillOnline",
            "Amount": int(amount),
            "PartyA": phone_number,
            "PartyB": self.shortcode,
            "PhoneNumber": phone_number,
            "CallBackURL": self.callback_url,
            "AccountReference": account_reference[:12],
            "TransactionDesc": transaction_desc[:13]
        }
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        
        try:
            response = requests.post(self.stk_push_url, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            result = response.json()
            
            if result.get('ResponseCode') == '0':
                logger.info(f"M-PESA STK Push initiated: {result.get('CheckoutRequestID')}")
                return {
                    'success': True,
                    'checkout_request_id': result.get('CheckoutRequestID'),
                    'message': 'STK Push sent. Check your phone for prompt.',
                    'merchant_request_id': result.get('MerchantRequestID')
                }, True
            else:
                logger.error(f"M-PESA STK Push failed: {result}")
                return {'error': result.get('ResponseDescription', 'Payment initiation failed')}, False
                
        except Exception as e:
            logger.error(f"M-PESA STK Push error: {str(e)}")
            return {'error': 'Network error. Please try again.'}, False
    
    def query_status(self, checkout_request_id):
        """Query M-PESA transaction status"""
        access_token = self.get_access_token()
        if not access_token:
            return {'error': 'Failed to authenticate'}, False
        
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        password_str = f"{self.shortcode}{self.passkey}{timestamp}"
        password = base64.b64encode(password_str.encode()).decode()
        
        payload = {
            "BusinessShortCode": self.shortcode,
            "Password": password,
            "Timestamp": timestamp,
            "CheckoutRequestID": checkout_request_id
        }
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        
        try:
            response = requests.post(self.query_url, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            result = response.json()
            
            if result.get('ResultCode') == '0':
                return {
                    'success': True,
                    'status': 'completed',
                    'amount': result.get('Amount'),
                    'receipt_number': result.get('ReceiptNumber'),
                    'transaction_date': result.get('TransactionDate')
                }, True
            else:
                return {
                    'success': False,
                    'status': 'failed',
                    'message': result.get('ResultDesc', 'Transaction failed')
                }, True
                
        except Exception as e:
            logger.error(f"M-PESA query error: {str(e)}")
            return {'error': 'Query failed'}, False
    
    @staticmethod
    def format_phone_number(phone):
        """Format phone number to international format"""
        if not phone:
            return ''
        
        # Remove any non-digit characters
        phone = ''.join(filter(str.isdigit, phone))
        
        # Check if it's a Kenyan number
        if phone.startswith('0'):
            phone = '254' + phone[1:]
        elif phone.startswith('254') and len(phone) == 12:
            pass
        elif phone.startswith('+254'):
            phone = phone[1:]
        else:
            phone = '254' + phone
        
        return phone
    
    def simulate_callback(self, checkout_request_id, result_code='0'):
        """For testing in sandbox mode - simulate M-PESA callback"""
        if self.environment != 'sandbox':
            return {'error': 'Only available in sandbox mode'}
        
        return {
            'ResultCode': result_code,
            'ResultDesc': 'The service request is processed successfully.' if result_code == '0' else 'Transaction failed',
            'CheckoutRequestID': checkout_request_id,
            'Amount': '100',
            'ReceiptNumber': f'LBR{datetime.now().strftime("%Y%m%d%H%M%S")}',
            'TransactionDate': datetime.now().strftime('%Y%m%d%H%M%S')
        }


# Don't create instance at module level - will be created in app context
mpesa_service = None

def get_mpesa_service():
    """Get M-PESA service instance (must be called within app context)"""
    global mpesa_service
    if mpesa_service is None:
        mpesa_service = MpesaService(current_app._get_current_object())
    return mpesa_service