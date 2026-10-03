#!/usr/bin/env python3
"""
Flattrade - Direct login test
"""
import sys
sys.path.insert(0, '/home/trading_ceo/projects/python-trader/FlattradeApi-py')

import pyotp
from api_helper import NorenApiPy

USER_ID = "FT055702"
PASSWORD = "Taknev80$$$$"
API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"
API_SECRET = "2026.bdee1cd79f924959a5c67b4151a16169298d518fc2767dc2"
TOTP_SECRET = "HQ5233H3XG5YEWZ3F47CJ43XON6755AR"

def main():
    api = NorenApiPy()
    
    # Generate TOTP
    totp = pyotp.TOTP(TOTP_SECRET)
    code = totp.now()
    print(f"TOTP: {code}")
    
    # Try login - using API_KEY as vendor_code and API_SECRET as api_secret
    print("\nTrying login...")
    result = api.login(
        userid=USER_ID,
        password=PASSWORD,
        twoFA=code,
        vendor_code=API_KEY,
        api_secret=API_SECRET,
        imei=""
    )
    print(f"Login result: {result}")
    
    if result:
        print(f"\n✅ SESSION TOKEN: {result}")
        # Now test API calls
        try:
            limits = api.get_limits()
            print(f"get_limits: {limits}")
        except Exception as e:
            print(f"Limits error: {e}")
    else:
        print("❌ Login failed")

if __name__ == "__main__":
    main()