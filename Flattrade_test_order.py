#!/usr/bin/env python3
"""
Flattrade AMO Order Test
Purpose: Verify token and place AMO order for NIFTYBEES
"""
import json
import sys
import os
sys.path.insert(0, '/home/trading_ceo/projects/python-trader/FlattradeApi-py')

from flattrade_v2_login import FlattradeAPI_v2

# Load token
with open('/home/trading_ceo/projects/python-trader/FlattradeApi-py/tokens.json', 'r') as f:
    t = json.load(f)

print(f"Loaded token for client: {t['client']}")
print(f"Token: {t['token'][:20]}...")

# Initialize API (uses default Flattrade endpoints)
api = FlattradeAPI_v2()

# Set session with token
api.set_session(userid=t['client'], usertoken=t['token'])

# First, verify holdings to confirm we're in the right account
print("\n1. Checking Holdings...")
try:
    holdings = api.get_holdings()
    print(f" Holdings Response: {holdings}")
except Exception as e:
    print(f" Error getting holdings: {e}")

# Now place the AMO order
print("\n2. Placing AMO Order for NIFTYBEES...")
order_res = api.place_order(
    buy_or_sell='B',
    product_type='C',         # CNC/Delivery
    exchange='NSE',
    tradingsymbol='NIFTYBEES-EQ',
    quantity=1,
    price_type='LMT',
    price=270.00,             # Conservative limit price
    retention='AMO'          # AMO for Sunday placement
)
print(f" Order Result: {order_res}")

# Check order book
print("\n3. Checking Order Book...")
try:
    orders = api.get_order_book()
    print(f" Order Book: {orders}")
except Exception as e:
    print(f" Error getting orders: {e}")