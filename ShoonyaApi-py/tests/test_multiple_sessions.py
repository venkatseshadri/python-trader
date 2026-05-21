#!/usr/bin/env python3
"""
Test Multiple Sessions - Shoonya/Flattrade OAuth API
=================================================
Tests OAuth flow for Shoonya/Flattrade brokers.

OAuth Steps for Shoonya:
1. Get authorization URL with client_id
2. User authorizes → redirect with code
3. Exchange code for token

Usage:
    python3 test_multiple_sessions.py --oauth            # Start OAuth flow
    python3 test_multiple_sessions.py --code CODE     # Complete with code
"""

import os, sys, hashlib, json, argparse
import requests
import yaml

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api_helper import ShoonyaApiPy

print("=" * 60)
print("Testing Broker OAuth - Multiple Sessions")
print("=" * 60)

# Load credentials
cred_file = os.path.join(os.path.dirname(__file__), '..', 'cred.yml')
with open(cred_file) as f:
    cred = yaml.safe_load(f)

USER = cred['user']
API_KEY = cred.get('apikey', '')
CLIENT_ID = cred.get('client_id', API_KEY)  # Use client_id if available, else apikey
API_SECRET = cred.get('secret', '')

print(f"\nBroker: Shoonya")
print(f"User: {USER}")
print(f"Client ID: {CLIENT_ID}")

# Shoonya OAuth endpoints
SHOONYA_BASE_URL = "https://api.shoonya.com/NorenWClientAPI"
SHOONYA_AUTH_URL = "https://trade.shoonya.com/OAuthlogin/authorize/oauth"

def generate_shoonya_auth_url(client_id: str, redirect_url: str = "http://localhost:8000/callback") -> str:
    """Generate Shoonya authorization URL."""
    return f"{SHOONYA_AUTH_URL}?client_id={client_id}&redirect={redirect_url}"

def get_shoonya_token(client_id: str, code: str, api_secret: str) -> dict:
    """
    Exchange OAuth code for Shoonya access token.
    
    Args:
        client_id: Your Shoonya client_id
        code: One-time code from OAuth redirect
        api_secret: Your API secret
    
    Returns:
        dict with token and user details
    """
    # Generate checksum: SHA256(client_id + code + api_secret)
    checksum_input = client_id + code + api_secret
    checksum = hashlib.sha256(checksum_input.encode()).hexdigest()
    
    payload = {
        "client_id": client_id,
        "code": code,
        "checksum": checksum
    }
    
    response = requests.post(
        f"{SHOONYA_BASE_URL}/GenAcsTok",
        data={"jData": json.dumps(payload)}
    )
    
    result = response.json()
    
    if result.get("stat") == "Ok":
        return {
            "token": result.get("token"),
            "susertoken": result.get("susertoken"),
            "user": result.get("uname"),
        }
    else:
        raise Exception(f"Token error: {result.get('emsg', 'Unknown error')}")

def test_oauth_with_code(code: str):
    """Test API with OAuth code."""
    print(f"\n--- Exchanging code for token ---")
    print(f"Code: {code}")
    
    try:
        result = get_shoonya_token(CLIENT_ID, code, API_SECRET)
        print(f"✓ Token obtained!")
        print(f"  User: {result.get('user')}")
        print(f"  Token: {result.get('token')[:20]}...")
        
        # Now test API calls with the token
        api = ShoonyaApiPy(broker='shoonya')
        api.set_session(userid=USER, password='', usertoken=result.get('susertoken', ''))
        
        print("\n--- Testing API calls ---")
        limits = api.get_limits()
        print(f"Limits: {limits}")
        
        return True
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(description='Test OAuth flow')
    parser.add_argument('--oauth', action='store_true', help='Show OAuth URL')
    parser.add_argument('--code', type=str, help='Complete OAuth with code')
    args = parser.parse_args()
    
    if args.oauth:
        # Generate and show OAuth URL
        auth_url = generate_shoonya_auth_url(CLIENT_ID)
        print("\n" + "=" * 60)
        print("OAuth AUTHORIZATION REQUIRED")
        print("=" * 60)
        print(f"""
Step 1: Open this URL in browser:
{auth_url}

Step 2: Login with Shoonya credentials

Step 3: Authorize the app

Step 4: Copy the 'code' from redirect URL:
  http://localhost:8000/callback?code=XXXXX...

Step 5: Run with the code:
  python3 test_multiple_sessions.py --code XXXXX
        """)
    elif args.code:
        # Complete OAuth with code
        test_oauth_with_code(args.code)
    else:
        # Show usage
        print("""
Usage:
  python3 test_multiple_sessions.py --oauth     # Get OAuth URL
  python3 test_multiple_sessions.py --code CODE # Exchange code for token

Example:
  python3 test_multiple_sessions.py --oauth
  # (copy code from redirect URL)
  python3 test_multiple_sessions.py --code AbCdEf1234
        """)

if __name__ == "__main__":
    main()