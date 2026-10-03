"""
tp_series.py - Fetch time price series data from broker

SRP: Only fetches OHLCV data for a given token/exchange/time range
Input:  creds.json (auth), params.json (token, exchange, time range)
Output: data/tp_series.json (OHLCV data)
"""

import json
import os
import sys
import argparse
from datetime import datetime
import pytz

# External JSON-based configuration only
CONFIG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config')
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')

# Enable DEBUG logging for broker API troubleshooting
import logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s | %(levelname)-8s | %(name)-12s | %(message)s'
)
logging.getLogger("NorenRestApiPy").setLevel(logging.DEBUG)
logging.getLogger("urllib3").setLevel(logging.DEBUG)
logging.getLogger("websocket").setLevel(logging.DEBUG)
logging.getLogger("websockets").setLevel(logging.DEBUG)


def load_json(path: str) -> dict:
    """Load JSON from file."""
    with open(path, 'r') as f:
        return json.load(f)


def save_json(data: dict, path: str) -> None:
    """Save JSON to file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        json.dump(data, f, indent=2, default=str)


def load_credentials(creds_path: str) -> dict:
    """Load broker credentials from JSON."""
    return load_json(creds_path)


def load_params(params_path: str) -> dict:
    """Load parameters from JSON."""
    return load_json(params_path)


def login(api, creds: dict) -> dict:
    """Login to broker using credentials from JSON."""
    import pyotp
    
    user = creds.get('user')
    pwd = creds.get('pwd')
    vc = creds.get('vc', '')
    apikey = creds.get('apikey', '')
    imei = creds.get('imei', 'router')
    totp_key = creds.get('totp_key', '')
    
    # Generate TOTP if key available
    if totp_key:
        totp = pyotp.TOTP(totp_key.replace(" ", ""))
        factor2 = totp.now()
    else:
        factor2 = creds.get('factor2', '')
    
    ret = api.login(
        userid=user,
        password=pwd,
        twoFA=factor2,
        vendor_code=vc,
        api_secret=apikey,
        imei=imei
    )
    
    return ret


def fetch_tp_series(api, params: dict) -> dict:
    """Fetch time price series from broker."""
    exchange = params.get('exchange', 'NSE')
    token = params.get('token')
    start_ts = params.get('starttime')
    end_ts = params.get('endtime')
    interval = params.get('interval', 240)  # Default 240 minutes
    
    # Convert datetime strings to timestamps if needed
    ist = pytz.timezone('Asia/Kolkata')
    
    if isinstance(start_ts, str):
        start_dt = datetime.fromisoformat(start_ts.replace('Z', '+05:30'))
        start_ts = start_dt.timestamp()
    
    if isinstance(end_ts, str):
        end_dt = datetime.fromisoformat(end_ts.replace('Z', '+05:30'))
        end_ts = end_dt.timestamp()
    
    ret = api.get_time_price_series(
        exchange=exchange,
        token=token,
        starttime=start_ts,
        endtime=end_ts,
        interval=interval
    )
    
    return ret


def main():
    parser = argparse.ArgumentParser(description='Fetch time price series data')
    parser.add_argument('--creds', default=f'{CONFIG_DIR}/creds.json', help='Credentials JSON file')
    parser.add_argument('--params', default=f'{CONFIG_DIR}/params.json', help='Parameters JSON file')
    parser.add_argument('--output', default=None, help='Output JSON file (default: data/{exchange}/tp_series.json)')
    args = parser.parse_args()
    
    # Load inputs from JSON files
    creds = load_credentials(args.creds)
    params = load_params(args.params)
    
    # Derive output path from exchange in params
    exchange = params.get('exchange', 'NSE').lower()
    if args.output is None:
        args.output = f'{DATA_DIR}/{exchange}/tp_series.json'
    
    # Import broker API only here
    sys.path.insert(0, '/home/trading_ceo/projects/python-trader/ShoonyaApi-py')
    from api_helper import ShoonyaApiPy
    
    api = ShoonyaApiPy()
    
    # Login
    login(api, creds)
    
    # Fetch data
    data = fetch_tp_series(api, params)
    
    # Save output
    save_json(data, args.output)
    
    print(f"✅ Fetched {len(data) if data else 0} records to {args.output}")


if __name__ == '__main__':
    main()