import base64
import requests
import time
import json
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


def _mpesa_base_urls():
    if settings.MPESA_ENV == 'production':
        return {
            'oauth': 'https://api.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials',
            'stk_push': 'https://api.safaricom.co.ke/mpesa/stkpush/v1/processrequest'
        }
    # sandbox
    return {
        'oauth': 'https://sandbox.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials',
        'stk_push': 'https://sandbox.safaricom.co.ke/mpesa/stkpush/v1/processrequest'
    }


def get_access_token():
    """Get MPesa OAuth token using consumer key/secret from settings."""
    urls = _mpesa_base_urls()
    key = settings.MPESA_CONSUMER_KEY
    secret = settings.MPESA_CONSUMER_SECRET
    
    # If using placeholder credentials, return a mock token for testing
    if key == 'your_consumer_key' or secret == 'your_consumer_secret':
        logger.warning('Using placeholder MPesa credentials. Set MPESA_CONSUMER_KEY and MPESA_CONSUMER_SECRET environment variables.')
        return 'mock_token_for_testing'
    
    auth = (key, secret)
    try:
        r = requests.get(urls['oauth'], auth=auth, timeout=10)
    except requests.RequestException as e:
        logger.exception('Failed to call MPesa OAuth endpoint')
        raise

    # Helpful logging for debugging 4xx/5xx responses
    if not r.ok:
        try:
            body = r.text
        except Exception:
            body = '<unable to read response body>'
        logger.error('MPesa OAuth failed: status=%s body=%s', r.status_code, body)
        raise Exception(f'MPesa OAuth failed: {r.status_code} {body}')

    data = r.json()
    token = data.get('access_token')
    if not token:
        logger.error('MPesa OAuth response missing access_token: %s', data)
        raise Exception('MPesa OAuth response missing access_token')
    return token


def lipa_na_mpesa_stk_push(phone_number, amount, account_ref, transaction_desc):
    """Initiate STK Push (Lipa Na MPesa) and return the API response.

    phone_number: in format 2547XXXXXXXX or 07XXXXXXXX
    amount: numeric
    account_ref: string
    transaction_desc: string
    """
    token = get_access_token()
    urls = _mpesa_base_urls()
    endpoint = urls['stk_push']

    # Ensure phone format starts with 254
    msisdn = phone_number
    if msisdn.startswith('0'):
        msisdn = '254' + msisdn[1:]

    timestamp = time.strftime('%Y%m%d%H%M%S')
    data_to_encode = settings.MPESA_SHORT_CODE + settings.MPESA_PASSKEY + timestamp
    password = base64.b64encode(data_to_encode.encode()).decode()

    payload = {
        'BusinessShortCode': settings.MPESA_SHORT_CODE,
        'Password': password,
        'Timestamp': timestamp,
        'TransactionType': 'CustomerPayBillOnline',
        'Amount': int(amount),
        'PartyA': msisdn,
        'PartyB': settings.MPESA_SHORT_CODE,
        'PhoneNumber': msisdn,
        'CallBackURL': settings.MPESA_CALLBACK_URL,
        'AccountReference': account_ref,
        'TransactionDesc': transaction_desc,
    }

    # If using placeholder/mock credentials, return a mock response for testing
    if token == 'mock_token_for_testing':
        logger.info('Using mock MPesa response for testing')
        return {
            'MerchantRequestID': f'mock_{int(time.time())}',
            'CheckoutRequestID': f'ws_{account_ref}_{int(time.time())}',
            'ResponseCode': '0',
            'ResponseDescription': 'Success. Request accepted for processing',
            'CustomerMessage': 'Success. Request accepted for processing'
        }

    headers = {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}
    r = requests.post(endpoint, json=payload, headers=headers, timeout=15)
    r.raise_for_status()
    return r.json()
