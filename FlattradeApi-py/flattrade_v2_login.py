"""
Flattrade API v2 Login Script
============================
Version: 2 (requires static IP)
Login Flow: request_token → app_check hash → set_session

Usage:
    python3 flattrade_v2_login.py --userid FT055702

The script will:
1. Open auth URL for manual login (or use automated browser)
2. Extract request_token from redirect
3. Generate app_check hash
4. Set session and test connection
"""

import hashlib
import argparse
import sys
import os

# Add NorenApi to path
sys.path.insert(0, '/home/trading_ceo/projects/python-trader/FlattradeApi-py')

# Try importing NorenApi from local wheel
try:
    import sys
    sys.path.insert(0, '/home/trading_ceo/projects/python-trader/FlattradeApi-py/dist')
    from NorenRestApiPy.NorenApi import NorenApi
    print("✅ NorenRestApiPy loaded from local wheel")
except ImportError as e:
    print(f"⚠️ NorenRestApiPy not found: {e}")
    NorenApi = None


class FlattradeAPI_v2:
    """Flattrade API v2 using direct NorenApi class"""
    
    # V2 Updated Endpoints (Apr 2026)
    HOST = 'https://piconnect.flattrade.in/PiConnectAPI/'
    WEBSOCKET = 'wss://piconnect.flattrade.in/PiConnectWSAPI/'
    EODHOST = 'https://web.flattrade.in/chartApi/getdata/'
    
    def __init__(self):
        if NorenApi:
            NorenApi.__init__(self, host=self.HOST, websocket=self.WEBSOCKET)
        self.api = None
        self._session = None
        
    def login(self, user_id, api_key, api_secret, request_token):
        """
        Login using request_token flow
        
        Args:
            user_id: Flattrade user ID (e.g., FT055702)
            api_key: API Key from Flattrade portal
            api_secret: API Secret from Flattrade portal
            request_token: One-time token from browser login
            
        Returns:
            dict: Login response
        """
        # Generate app_check hash: SHA256(api_key + request_token + api_secret)
        app_check = hashlib.sha256(
            f"{api_key}{request_token}{api_secret}".encode()
        ).hexdigest()
        
        print(f"\n📋 Login Parameters:")
        print(f"   User ID: {user_id}")
        print(f"   Request Token: {request_token[:20]}...")
        print(f"   App Check Hash: {app_check[:30]}...")
        
        if NorenApi:
            # Use NorenApi directly
            self.set_session(userid=user_id, password=app_check, usertoken=request_token)
            # Test with a simple API call
            result = self.get_limits()
            return result
        else:
            # Fallback: Use direct HTTP request
            return self._login_http(user_id, app_check, request_token)
    
    def _login_http(self, user_id, app_check, request_token):
        """Fallback HTTP-based login"""
        import requests
        
        url = f"{self.HOST}quickauth"
        payload = {
            "userid": user_id,
            "password": app_check,
            "usertoken": request_token,
            "dvcpwd": ""
        }
        
        try:
            response = requests.post(url, json=payload, timeout=30)
            result = response.json()
            return result
        except Exception as e:
            return {"stat": "Not_Ok", "emsg": str(e)}


def main():
    parser = argparse.ArgumentParser(description='Flattrade API v2 Login')
    parser.add_argument('--userid', required=True, help='Flattrade User ID')
    parser.add_argument('--token', help='Request token (if already have one)')
    parser.add_argument('--api-key', default='37d30474def84eb1a0666f1dc2bc0e4f', help='API Key')
    parser.add_argument('--api-secret', default='2026.bdee1cd79f924959a5c67b4151a16169298d518fc2767dc2', help='API Secret')
    args = parser.parse_args()
    
    print("=" * 60)
    print("🌐 Flattrade API v2 Login")
    print("=" * 60)
    
    # Create API instance
    api = FlattradeAPI_v2()
    
    if args.token:
        # Use provided token
        request_token = args.token
    else:
        # Show auth URL for manual login
        auth_url = f"https://auth.flattrade.in/?app_key={args.api_key}"
        print(f"\n1️⃣  Visit this URL and login:")
        print(f"   {auth_url}")
        print(f"\n2️⃣  After login, you'll be redirected with 'code' parameter")
        print(f"   Example redirect: http://127.0.0.1:8888/?code=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx")
        print(f"\n3️⃣  Copy the code value and rerun with --token flag:")
        print(f"   python3 {sys.argv[0]} --userid {args.userid} --token <CODE_HERE>")
        return
    
    # Attempt login
    print(f"\n🔐 Attempting login...")
    result = api.login(
        user_id=args.userid,
        api_key=args.api_key,
        api_secret=args.api_secret,
        request_token=request_token
    )
    
    # Print result
    print(f"\n📊 Response:")
    print(f"   {result}")
    
    if result.get('stat') == 'Ok':
        print(f"\n✅ Login successful! Welcome {result.get('name', 'Trader')}")
    else:
        print(f"\n❌ Login failed: {result.get('emsg', 'Unknown error')}")


if __name__ == '__main__':
    main()