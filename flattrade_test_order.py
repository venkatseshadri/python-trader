#!/usr/bin/env python3
"""Test AMO order on Flattrade"""

import sys
sys.path.insert(0, '/home/trading_ceo/projects/python-trader/FlattradeApi-py')

from api_helper import NorenApiPy
import json

# Load token
with open('/home/trading_ceo/projects/python-trader/FlattradeApi-py/tokens.json') as f:
    tok = json.load(f)

token = tok.get('token')
print(f"Using token: {token[:20]}...")

# Initialize API
api = NorenApiPy()

# Set session with just userid and token (no password)
ret = api.set_session(userid='FT055702', accesstoken=token)
print(f"set_session result: {ret}")

# Place order (like example_orders.py)
order_res = api.place_order(
    buy_or_sell='B',
    product_type='C',
    exchange='NSE',
    tradingsymbol='NIFTYBEES-EQ',
    quantity=1,
    discloseqty=0,
    price_type='LMT',
    price=270.00,
    trigger_price=None,
    retention='DAY',
    remarks='test_order'
)

print(f"Order Result: {order_res}")