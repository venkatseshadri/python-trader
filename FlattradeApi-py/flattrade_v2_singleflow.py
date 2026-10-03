#!/usr/bin/env python3
"""
Flattrade OAuth via API (V2.0 - Single Flow)
==========================================
All steps in one execution:
1. Get session
2. Get auth code via ftauth  
3. IMMEDIATELY exchange for token (same IP/context)

This ensures Token Generation IP == Order Placement IP (V2.0 requirement)
"""

import socket
from urllib.parse import urlparse, parse_qs
import hashlib
import pyotp
import logging
import json
import time
import requests
import requests.packages.urllib3.util.connection as urllib3_cn

# Force IPv4 - prevents INVALID_IP errors on IPv6-first VPS
def force_ipv4():
    urllib3_cn.allowed_gai_family = lambda: socket.AF_INET

force_ipv4()

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Config
USER = "FT055702"
PWD = "Taknev80$$$$"
TOTP_KEY = "HQ5233H3XG5YEWZ3F47CJ43XON6755AR"
API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"
API_SECRET = "2026.bdee1cd79f924959a5c67b4151a16169298d518fc2767dc2"

HOST = "https://auth.flattrade.in"
API_HOST = "https://authapi.flattrade.in"

routes = {
    "session": f"{API_HOST}/auth/session",
    "ftauth": f"{API_HOST}/ftauth",
    "apitoken": f"{API_HOST}/trade/apitoken",
}

headers = {
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.5",
    "Host": "authapi.flattrade.in",
    "Origin": HOST,
    "Referer": f"{HOST}/",
}

def encode_item(item):
    return hashlib.sha256(item.encode()).hexdigest()

def get_session():
    """Get session ID from Flattrade"""
    response = requests.post(routes["session"], headers=headers)
    if response.status_code == 200:
        return response.text
    else:
        logger.error(f"Session error: {response.text}")
        return None

def get_authcode():
    """Get auth code using Flattrade API"""
    sid = get_session()
    if not sid:
        return None
    
    logger.info(f"Got session: {sid}")
    
    # First attempt
    payload = {
        "UserName": USER,
        "Password": encode_item(PWD),
        "App": "",
        "ClientID": "",
        "Key": "",
        "APIKey": API_KEY,
        "PAN_DOB": pyotp.TOTP(TOTP_KEY).now(),
        "Sid": sid,
        "Override": ""
    }
    
    response = requests.post(routes["ftauth"], json=payload, headers=headers)
    logger.info(f"First ftauth response: {response.status_code}")
    
    if response.status_code == 200:
        response_data = response.json()
        if response_data.get("emsg") == "DUPLICATE":
            # Second attempt with Override=Y
            payload["Override"] = "Y"
            response = requests.post(routes["ftauth"], json=payload, headers=headers)
            logger.info(f"Second ftauth response: {response.status_code}")
        
        if response.status_code == 200:
            response_data = response.json()
            redirect_url = response_data.get("RedirectURL", "")
            
            if redirect_url:
                query_params = parse_qs(urlparse(redirect_url).query)
                if 'code' in query_params:
                    code = query_params['code'][0]
                    logger.info(f"Auth code obtained: {code}")
                    return code
            else:
                logger.error(f"No redirect URL: {response_data}")
    else:
        logger.error(f"ftauth error: {response.text}")
    
    return None

def get_apitoken(code):
    """Exchange auth code for API token - IMMEDIATELY after getting code"""
    # CRITICAL: Calculate SHA256(api_key + request_code + api_secret)
    raw_str = f"{API_KEY}{code}{API_SECRET}"
    api_checksum = hashlib.sha256(raw_str.encode()).hexdigest()
    
    payload = {
        "api_key": API_KEY,
        "request_code": code,
        "api_secret": api_checksum
    }
    
    logger.info(f"Exchanging code for token...")
    logger.info(f"Payload: api_key={API_KEY}, request_code={code[:20]}..., api_secret={api_checksum[:20]}...")
    
    response = requests.post(routes["apitoken"], json=payload, headers=headers)
    logger.info(f"Token response: {response.status_code}")
    logger.info(f"Token body: {response.text}")
    
    if response.status_code == 200:
        data = response.json()
        if data.get("stat") == "Ok":
            return {
                "stat": data.get("stat"),
                "client": data.get("client"),
                "token": data.get("token"),
                "norenToken": data.get("token"),  # API returns 'token', not 'norenToken'
                "actid": data.get("client"),
            }
        else:
            logger.error(f"Error: {data.get('emsg', 'Unknown')}")
            return data
    
    return {"stat": "Not_Ok", "emsg": f"HTTP {response.status_code}"}

def save_tokens(token_data):
    """Save tokens to file"""
    tokens_file = "/home/trading_ceo/projects/python-trader/FlattradeApi-py/tokens.json"
    with open(tokens_file, 'w') as f:
        json.dump(token_data, f, indent=2)
    logger.info(f"Tokens saved to {tokens_file}")
    return tokens_file

def main():
    print("=" * 60)
    print("Flattrade V2.0 OAuth - Single Flow")
    print("=" * 60)
    print(f"Session binding IP: {requests.get('https://api.ipify.org', timeout=10).text}")
    print("=" * 60)
    
    # Step 1: Get auth code
    logger.info("Step 1: Getting auth code...")
    code = get_authcode()
    
    if not code:
        logger.error("Failed to get auth code")
        return
    
    logger.info(f"✅ Auth code: {code}")
    
    # Step 2: IMMEDIATELY exchange for token (same execution context)
    logger.info("Step 2: Exchanging for token (same context)...")
    time.sleep(0.5)  # Small delay but same process
    
    token_data = get_apitoken(code)
    
    if token_data and token_data.get("stat") == "Ok":
        print("\n" + "=" * 60)
        print("✅ SUCCESS!")
        print(f"Client: {token_data.get('client')}")
        print(f"Token: {token_data.get('token')}")
        print(f"NorenToken: {token_data.get('norenToken')}")
        print("=" * 60)
        
        # Save tokens
        save_tokens(token_data)
    else:
        print("\n" + "=" * 60)
        print("❌ FAILED")
        print(f"Response: {token_data}")
        print("=" * 60)

if __name__ == "__main__":
    main()