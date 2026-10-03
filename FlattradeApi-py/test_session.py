#!/usr/bin/env python3
"""
Flattrade - Try set_session with access token
"""
import sys
sys.path.insert(0, '/home/trading_ceo/projects/python-trader/FlattradeApi-py')

from api_helper import NorenApiPy

USER_ID = "FT055702"
API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"

api = NorenApiPy()

# Try set_session with userid and access token
# The access token might be obtained from somewhere or the API key itself

# First, check what the set_session expects
print("Trying set_session...")
result = api.set_session(userid=USER_ID, accesstoken=API_KEY)
print(f"Result: {result}")

# Try get_limits
try:
    limits = api.get_limits()
    print(f"Limits: {limits}")
except Exception as e:
    print(f"Error: {e}")