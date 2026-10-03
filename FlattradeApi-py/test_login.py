#!/usr/bin/env python3
"""
Flattrade - Test login with password + TOTP
"""
import sys
sys.path.insert(0, '/home/trading_ceo/projects/python-trader/FlattradeApi-py')

import pyotp
from api_helper import NorenApiPy

USER_ID = "FT055702"
PASSWORD = "Taknev80$$$$"
API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"
TOTP_SECRET = "HQ5233H3XG5YEWZ3F47CJ43XON6755AR"

def main():
    api = NorenApiPy()
    
    # Generate TOTP
    totp = pyotp.TOTP(TOTP_SECRET)
    code = totp.now()
    print(f"TOTP: {code}")
    
    # Try login
    try:
        result = api.login(
            userid=USER_ID,
            password=PASSWORD,
            twoFA=code,
            vendor_code="",
            api_secret=API_KEY,
            imei=""
        )
        print(f"Login result: {result}")
    except Exception as e:
        print(f"Login error: {e}")
        
    # Try set_session with access token (if login gave us one)
    try:
        limits = api.get_limits()
        print(f"Limits: {limits}")
    except Exception as e:
        print(f"Limits error: {e}")

if __name__ == "__main__":
    main()