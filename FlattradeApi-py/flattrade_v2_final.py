#!/usr/bin/env python3
import os
import time
import hashlib
import requests
import json
import socket
import pyotp
import logging
import http.client
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import requests.packages.urllib3.util.connection as urllib3_cn

# ==========================================================
# 1. VPS NETWORK PATCH (FORCE IPV4)
# ==========================================================
def force_ipv4():
    """Bypasses IPv6 to ensure we use the whitelisted 187.77.188.100"""
    urllib3_cn.allowed_gai_family = lambda: socket.AF_INET

force_ipv4()

# ==========================================================
# 2. CONFIGURATION
# ==========================================================
API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"
API_SECRET = "2026.bdee1cd79f924959a5c67b4151a16169298d518fc2767dc2"
USER_ID = "FT055702"
PASSWORD = "Taknev80*$$$"
TOTP_SECRET = "HQ5233H3XG5YEWZ3F47CJ43XON6755AR"
TOKEN_FILE = "tokens.json"

# Enable Trace Logging
http.client.HTTPConnection.debuglevel = 1
logging.basicConfig(level=logging.INFO)

# ==========================================================
# 3. CORE LOGIC
# ==========================================================

def exchange_code_for_token(code):
    """Exchange authorization code for API token with Trace Logging"""
    # V2.0 STICKY RULE: HASH ORDER MUST BE KEY + CODE + SECRET
    hash_str = f"{API_KEY}{code}{API_SECRET}"
    hashed_secret = hashlib.sha256(hash_str.encode()).hexdigest()
    
    payload = {
        "api_key": API_KEY,
        "request_code": code,
        "api_secret": hashed_secret
    }
    
    print("\n--- Starting Token Exchange ---")
    try:
        response = requests.post(
            "https://authapi.flattrade.in/trade/apitoken",
            json=payload,
            timeout=15
        )
        print(f"HTTP Status: {response.status_code}")
        data = response.json()
        
        if data.get("stat") == "Ok":
            # Save token for Orbiter V3 modules
            with open(TOKEN_FILE, 'w') as f:
                json.dump({"client": data.get("client"), "token": data.get("token")}, f)
            return data
        else:
            print(f"❌ Exchange Failed: {data.get('emsg', 'Empty Error - Check IP/Secret')}")
            return None
    except Exception as e:
        print(f"Exception during exchange: {e}")
        return None

def run_automation():
    print("=" * 60)
    print("ORBITER V3 - FLATTRADE OAUTH (CONSOLIDATED)")
    print("=" * 60)
    
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.binary_location = "/usr/bin/google-chrome-stable"
    
    driver = None
    try:
        service = Service(executable_path="/root/chromedriver/chromedriver-linux64/chromedriver")
        driver = webdriver.Chrome(service=service, options=chrome_options)
        wait = WebDriverWait(driver, 20)
        
        print(f"1. Navigating to Auth URL...")
        driver.get(f"https://auth.flattrade.in/?app_key={API_KEY}")
        
        # Login Phase
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder='User ID']")))
        driver.find_element(By.CSS_SELECTOR, "input[placeholder='User ID']").send_keys(USER_ID)
        driver.find_element(By.CSS_SELECTOR, "input[placeholder='Password']").send_keys(PASSWORD)
        driver.find_element(By.CSS_SELECTOR, ".shine-button").click()
        print("   ✅ Credentials Entered")
        
        # TOTP Phase
        time.sleep(3)
        otp_field = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "input[placeholder='OTP / TOTP']")))
        otp_code = pyotp.TOTP(TOTP_SECRET).now()
        otp_field.send_keys(otp_code)
        driver.find_element(By.CSS_SELECTOR, ".shine-button").click()
        print(f"   ✅ TOTP Entered: {otp_code}")
        
        # Redirect Phase
        time.sleep(5)
        current_url = driver.current_url
        if "code=" in current_url:
            code = current_url.split("code=")[1].split("&")[0]
            print(f"   ✅ Captured Code: {code}")
            driver.quit()
            return exchange_code_for_token(code)
        else:
            print("   ❌ Redirect failed - No code found in URL")
            
    except Exception as e:
        print(f"Automation Error: {e}")
    finally:
        if driver: driver.quit()
    return None

if __name__ == "__main__":
    result = run_automation()
    if result and result.get('stat') == 'Ok':
        print("\n" + "🚀 SUCCESS: SESSION ACTIVE" + "\n" + "=" * 60)
    else:
        print("\n❌ AUTHENTICATION FAILED")
