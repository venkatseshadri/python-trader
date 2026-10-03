#!/usr/bin/env python3
"""
Flattrade - Direct API login (no OAuth redirect needed)
"""
import sys
sys.path.insert(0, '/home/trading_ceo/projects/python-trader/FlattradeApi-py')

from api_helper import NorenApiPy

# Credentials
USER_ID = "FT055702"
PASSWORD = "Taknev80$$$$"
API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"
TOTP_SECRET = "HQ5233H3XG5YEWZ3F47CJ43XON6755AR"

def main():
    api = NorenApiPy()
    
    print("Testing direct login with password...")
    
    # Try direct session set - may not work, but let's try
    # Flattrade might need token-based auth
    result = api.set_session(userid=USER_ID, password=PASSWORD, usertoken='')
    print(f"set_session result: {result}")
    
    # Try get_limits
    try:
        limits = api.get_limits()
        print(f"get_limits: {limits}")
    except Exception as e:
        print(f"get_limits error: {e}")

if __name__ == "__main__":
    main()