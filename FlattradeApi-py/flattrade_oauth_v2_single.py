#!/usr/bin/env python3
"""
Flattrade OAuth All-in-One - Single Flow with IPv4 Force
==================================================
1. Force IPv4 (critical - fixes INVALID_IP)
2. Start callback listener on port 8000
3. Selenium login automation
4. Token exchange in same flow
"""

import time
import socket
import hashlib
import pyotp
import requests
import requests.packages.urllib3.util.connection as urllib3_cn
from flask import Flask, request
from threading import Thread
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from webdriver_manager.chrome import ChromeDriverManager
from urllib.parse import urlparse, parse_qs

# ============================================================
# 1. FORCE IPv4 (MOST IMPORTANT - fixes INVALID_IP error)
# ============================================================
def force_ipv4():
    """
    Forces the requests library to use IPv4 only.
    Without this, VPS tries IPv6 which is not whitelisted.
    """
    urllib3_cn.allowed_gai_family = lambda: socket.AF_INET

force_ipv4()
print("✅ IPv4 forced")

# ============================================================
# CONFIGURATION
# ============================================================
USER_ID = 'FT055702'
PASSWORD = 'Taknev80$$$$'
TOTP_SECRET = 'HQ5233H3XG5YEWZ3F47CJ43XON6755AR'
API_KEY = '37d30474def84eb1a0666f1dc2bc0e4f'
API_SECRET = '2026.bdee1cd79f924959a5c67b4151a16169298d518fc2767dc2'
CALLBACK_PORT = 8000

# ============================================================
# 2. CALLBACK LISTENER (runs in background thread)
# ============================================================
app = Flask(__name__)
captured_code = None

@app.route('/callback')
def callback():
    global captured_code
    # Try 'code' param first, fallback to 'sid'
    captured_code = request.args.get('code') or request.args.get('sid')
    print(f"✅ Callback received: {captured_code}")
    return "Token captured! Close this tab."

def start_server():
    app.run(host='0.0.0.0', port=CALLBACK_PORT, debug=False, use_reloader=False)

# Start server thread
server_thread = Thread(target=start_server, daemon=True)
server_thread.start()
print(f"✅ Callback server started on port {CALLBACK_PORT}")
time.sleep(2)

# ============================================================
# 3. SELENIUM AUTOMATION
# ============================================================
options = Options()
options.add_argument('--headless')
options.add_argument('--no-sandbox')
options.add_argument('--disable-dev-shm-usage')
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

try:
    # Step A: Go to auth page with callback redirect
    callback_url = f'http://187.77.188.100:{CALLBACK_PORT}/callback'
    auth_url = f'https://auth.flattrade.in/?app_key={API_KEY}&redirect_uri={callback_url}'
    print(f"Step A: Opening {auth_url}")
    driver.get(auth_url)
    time.sleep(3)
    
    # Step B: Login - fill username
    user_input = driver.find_element(By.CSS_SELECTOR, 'input[placeholder="User ID"]')
    user_input.send_keys(USER_ID)
    print("✅ Username filled")
    
    # Step C: Login - fill password and submit
    pass_input = driver.find_element(By.CSS_SELECTOR, 'input[placeholder="Password"]')
    pass_input.send_keys(PASSWORD)
    pass_input.send_keys(Keys.RETURN)
    print("✅ Password filled, Enter pressed")
    time.sleep(2)
    
    # Step D: OTP verification
    totp = pyotp.TOTP(TOTP_SECRET).now()
    print(f"Step D: TOTP = {totp}")
    otp_input = driver.find_element(By.CSS_SELECTOR, 'input[placeholder="OTP / TOTP"]')
    otp_input.send_keys(totp)
    otp_input.send_keys(Keys.RETURN)
    print("✅ TOTP filled, Enter pressed")
    time.sleep(3)
    
    # Step E: Parse the redirect URL for code/sid
    final_url = driver.current_url
    print(f"Step E: Final URL = {final_url}")
    parsed = urlparse(final_url)
    params = parse_qs(parsed.query)
    auth_code = params.get('code') or params.get('sid')
    
    if not auth_code:
        raise Exception("Failed to get auth code from URL!")
    
    auth_code = auth_code[0]
    print(f"✅ Auth code: {auth_code}")
    
finally:
    driver.quit()
    print("✅ Browser closed")

# ============================================================
# 4. TOKEN EXCHANGE (same flow, IPv4 already forced)
# ============================================================
# SHA256 order: API_KEY + CODE + API_SECRET
hash_input = f"{API_KEY}{auth_code}{API_SECRET}"
api_checksum = hashlib.sha256(hash_input.encode()).hexdigest()

payload = {
    "api_key": API_KEY,
    "request_code": auth_code,
    "api_secret": api_checksum
}

print(f"Step F: Exchanging token...")
print(f"  Hash input: {API_KEY[:8]}... + {auth_code[:16]}... + {API_SECRET[:8]}...")
print(f"  Hash: {api_checksum[:32]}...")

res = requests.post("https://authapi.flattrade.in/trade/apitoken", json=payload)
response = res.json()

print(f"Response: {response}")

if response.get('stat') == 'Ok' and response.get('token'):
    print("="*60)
    print("🚀 SUCCESS: Session Active!")
    print(f"Token: {response['token']}")
    print("="*60)
else:
    print("="*60)
    print(f"❌ FAILED: {response.get('emsg', 'Unknown error')}")
    print("="*60)