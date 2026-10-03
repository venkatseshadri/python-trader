#!/usr/bin/env python3
"""
Flattrade - Try to configure callback URL in API key
"""
import sys
sys.path.insert(0, '/home/trading_ceo/projects/python-trader/FlattradeApi-py')

from api_helper import NorenApiPy
import requests

# Test the API directly with the token server
# First, let's see what happens when we call with a fake code

API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"
API_SECRET = "2026.bdee1cd79f924959a5c67b4151a16169298d518fc2767dc2"

# Create a fake code to test the endpoint
import hashlib

fake_code = "fake_auth_code_test"
hashed_secret = hashlib.sha256(f"{API_KEY}{fake_code}{API_SECRET}".encode()).hexdigest()
print(f"Testing with fake code: {fake_code}")
print(f"Hash: {hashed_secret}")

payload = {
    "api_key": API_KEY,
    "request_code": fake_code,
    "api_secret": hashed_secret
}

resp = requests.post("https://authapi.flattrade.in/trade/apitoken", json=payload)
print(f"Response: {resp.text}")

# The issue is we need a valid auth code from OAuth flow
# Let me check if we can manually create a session using login
print("\n--- Checking Flattrade login ---")
api = NorenApiPy()
print(f"Host: {api._NorenApi__host}")

# Try different endpoint
test_urls = [
    "https://piconnect.flattrade.in/PiConnectTP/QuickAuth",
    "https://piconnect.flattrade.in/PiConnectAPI/QuickAuth",
    "https://piconnect.flattrade.in/PiConnectWTP/QuickAuth"
]

for url in test_urls:
    try:
        resp = requests.post(url, data="jData={}", timeout=5)
        print(f"{url}: {resp.status_code}")
    except Exception as e:
        print(f"{url}: {e}")