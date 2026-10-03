#!/usr/bin/env python3
"""
Flattrade OAuth All-in-One (IPv4 forced + callback listener + Selenium)
====================================================================
Solves: INVALID_IP error by forcing IPv4 and capturing callback in same flow
"""

import time
import socket
import pyotp
import hashlib
import requests
import requests.packages.urllib3.util.connection as urllib3_cn
from flask import Flask, request
from threading import Thread
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager
from NorenRestApiPy.NorenApi import NorenApi

# --- 1. FORCE IPV4 (Fixes the INVALID_IP error) ---
def force_ipv4():
    urllib3_cn.allowed_gai_family = lambda: socket.AF_INET

force_ipv4()

# --- CONFIGURATION ---
USER_ID = 'FT055702'
PASSWORD = 'Taknev80$$$$'
TOTP_SECRET = 'HQ5233H3XG5YEWZ3F47CJ43XON6755AR'
API_KEY = '37d30474def84eb1a0666f1dc2bc0e4f'
API_SECRET = '2026.bdee1cd79f924959a5c67b4151a16169298d518fc2767dc2'

# --- 2. TEMPORARY CALLBACK LISTENER ---
app = Flask(__name__)
captured_code = None

@app.route('/callback')
def callback():
    global captured_code
    captured_code = request.args.get('code')
    print(f"✅ Captured code: {captured_code}")
    return "Token captured! You can close this tab."

def start_server():
    app.run(host='0.0.0.0', port=8000, debug=False, use_reloader=False)

# --- 3. AUTOMATION LOGIC ---
def run_login():
    global captured_code
    
    # Start the port 8000 listener in a thread
    server_thread = Thread(target=start_server, daemon=True)
    server_thread.start()
    print("✅ Flask callback server started on port 8000")
    time.sleep(2)
    
    # Setup Selenium
    options = webdriver.ChromeOptions()
    options.add_argument('--headless')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    
    try:
        # Step A: Browser Login
        print("Step A: Opening auth page...")
        driver.get(f"https://auth.flattrade.in/?app_key={API_KEY}")
        time.sleep(3)
        
        # Fill username - use placeholder selector
        user_input = driver.find_element(By.CSS_SELECTOR, 'input[placeholder="User ID"]')
        user_input.send_keys(USER_ID)
        print("✅ Username filled")
        
        # Fill password
        pass_input = driver.find_element(By.CSS_SELECTOR, 'input[placeholder="Password"]')
        pass_input.send_keys(PASSWORD)
        print("✅ Password filled")
        
        # Click login - there's only one main submit button
        buttons = driver.find_elements('tag name', 'button')
        submit_btn = buttons[3]  # Based on our inspection
        submit_btn.click()
        print("✅ Login button clicked")
        time.sleep(2)
        
        # Step B: TOTP
        totp = pyotp.TOTP(TOTP_SECRET).now()
        print(f"TOTP: {totp}")
        otp_input = driver.find_element(By.CSS_SELECTOR, 'input[placeholder="OTP / TOTP"]')
        otp_input.send_keys(totp)
        print("✅ TOTP filled")
        
        # Click submit again
        time.sleep(1)
        buttons = driver.find_elements('tag name', 'button')
        buttons[3].click()
        print("✅ TOTP button clicked")
        
        # Wait for the redirect to hit our Flask server
        print("Waiting for callback...")
        timeout = 30
        start_time = time.time()
        while not captured_code and (time.time() - start_time) < timeout:
            time.sleep(1)
            if captured_code:
                break
            
        if not captured_code:
            raise Exception("Timeout: Failed to capture request code on port 8000")
            
        print(f"✅ Code Captured: {captured_code}")
        
        # Step C: V2.0 Token Exchange
        # API Secret for exchange = SHA256(API_KEY + CODE + API_SECRET)
        hash_input = f"{API_KEY}{captured_code}{API_SECRET}"
        api_checksum = hashlib.sha256(hash_input.encode()).hexdigest()
        
        token_url = "https://authapi.flattrade.in/trade/apitoken"
        payload = {
            "api_key": API_KEY,
            "request_code": captured_code,
            "api_secret": api_checksum
        }
        
        print(f"Step C: Exchanging code for token...")
        print(f"Payload: api_key={API_KEY[:8]}..., request_code={captured_code[:16]}...")
        
        res = requests.post(token_url, json=payload, timeout=30)
        token_data = res.json()
        print(f"Response: {token_data}")
        
        if token_data.get('stat') == 'Ok':
            print("🚀 SUCCESS: Session Active!")
            print(f"Token: {token_data.get('token')}")
            return token_data['token']
        else:
            print(f"❌ Exchange Failed: {token_data.get('emsg')}")
            return None
            
    finally:
        driver.quit()

# Run the flow
if __name__ == '__main__':
    print("="*60)
    print("Flattrade OAuth All-in-One")
    print("="*60)
    session_token = run_login()
    if session_token:
        print("="*60)
        print(f"SUCCESS! Token: {session_token}")
        print("="*60)
    else:
        print("="*60)
        print("FAILED - Check errors above")
        print("="*60)