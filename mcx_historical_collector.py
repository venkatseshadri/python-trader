#!/usr/bin/env python3
"""
MCX Historical Data Collector using numeric tokens
"""
import os, sys
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, base_dir)
from api_helper import ShoonyaApiPy
import json
import datetime
import pytz
import pyotp
import time

# MCX tokens from orbiter data
MCX_TOKENS = {
    "GOLD": "477176",
    "SILVER": "487667",
    "CRUDEOIL": "472790",
    "NATURALGAS": "475111",
    "COPPER": "477174",
    "ZINC": "477175",
    "ALUMINIUM": "487655",
    "NICKEL": "487659",
    "LEAD": "472790",  # Check actual token
}

api = ShoonyaApiPy()

# Login
import yaml
cred_path = os.path.join(base_dir, 'cred.yml')
with open(cred_path) as f:
    cred = yaml.load(f, Loader=yaml.FullLoader)

if cred.get('totp_key'):
    totp = pyotp.TOTP(cred['totp_key'].replace(" ", ""))
    factor2 = totp.now()
    print(f"🤖 TOTP: {factor2}")

ret = api.login(userid = cred['user'], password = cred['pwd'], twoFA=factor2, vendor_code=cred['vc'], api_secret=cred['apikey'], imei=cred['imei'])

if ret:
    print("✅ Logged in")
    
    ist = pytz.timezone('Asia/Kolkata')
    now_ist = datetime.datetime.now(tz=ist)
    
    # Get today's MCX session data (5 PM yesterday to 11:55 PM today)
    # Actually for today: 9 AM to 11:55 PM
    start_dt = now_ist.replace(hour=9, minute=0, second=0, microsecond=0)
    end_dt = now_ist.replace(hour=23, minute=55, second=0, microsecond=0)
    
    all_data = {}
    
    for name, token in MCX_TOKENS.items():
        print(f"\nFetching {name} (token: {token})...")
        try:
            ret = api.get_time_price_series(
                exchange='MCX',
                token=token,
                starttime=start_dt.timestamp(),
                endtime=end_dt.timestamp(),
                interval=5  # 5 min candles
            )
            if ret and len(ret) > 0:
                print(f"  ✅ Got {len(ret)} candles")
                all_data[name] = {
                    'token': token,
                    'candles': ret
                }
            else:
                print(f"  ❌ No data")
        except Exception as e:
            print(f"  ❌ Error: {e}")
    
    # Save to file
    output = {
        'collected_at': datetime.datetime.now().isoformat(),
        'session': 'MCX',
        'start': start_dt.isoformat(),
        'end': end_dt.isoformat(),
        'data': all_data
    }
    
    with open('/home/trading_ceo/mcx_historical_data.json', 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"\n✅ Saved to /home/trading_ceo/mcx_historical_data.json")
    print(f"Total instruments with data: {len(all_data)}")
    
else:
    print("❌ Login failed")
