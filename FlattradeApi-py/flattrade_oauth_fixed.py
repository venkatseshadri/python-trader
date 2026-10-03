#!/usr/bin/env python3
"""
Flattrade OAuth - Fixed for current page structure
"""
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
PASSWORD = "Taknev80$$$$"
TOTP_SECRET = "HQ5233H3XG5YEWZ3F47CJ43XON6755AR"
TOKEN_FILE = "tokens.json"

# Enable Trace Logging
http.client.HTTPConnection.debuglevel = 1
logging.basicConfig(level=logging.INFO)

# ==========================================================
# 3. CORE LOGIC
# ==========================================================

def exchange_code_for_token(code):
    """Exchange authorization code for API token"""
    # Hash order: KEY + CODE + SECRET
    hash_str = f"{API_KEY}{code}{API_SECRET}"
    hashed_secret = hashlib.sha256(hash_str.encode()).hexdigest()
    
    payload = {
        "api_key": API_KEY,
        "request_code": code,
        "api_secret": hashed_secret
    }
    
    print("\n--- Exchanging code for token ---")
    try:
        response = requests.post(
            "https://authapi.flattrade.in/trade/apitoken",
            json=payload,
            timeout=15
        )
        print(f"HTTP Status: {response.status_code}")
        data = response.json()
        
        if data.get("stat") == "Ok":
            # Save token
            with open(TOKEN_FILE, 'w') as f:
                json.dump(data, f, indent=2)
            print(f"✅ Token saved: {data.get('token', 'NONE')[:30]}...")
            return data
        else:
            print(f"❌ Exchange Failed: {data.get('emsg', 'Unknown error')}")
            return None
    except Exception as e:
        print(f"Exception during exchange: {e}")
        return None

def run_automation():
    print("=" * 60)
    print("FLATTRADE OAUTH FLOW")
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
        wait = WebDriverWait(driver, 30)
        
        print(f"1. Navigating to Auth URL...")
        driver.get(f"https://auth.flattrade.in/?app_key={API_KEY}")
        
        # Wait for page to load
        time.sleep(3)
        
        # Check current URL
        print(f"   Current URL: {driver.current_url}")
        
        # Try different selectors for login form
        try:
            # Method 1: Try to find by ID first
            user_field = wait.until(EC.presence_of_element_located((By.ID, "userid")))
            print("   ✅ Found userid field by ID")
        except:
            try:
                # Method 2: Try generic input
                user_field = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='text']")))
                print("   ✅ Found userid field by type=text")
            except Exception as e:
                print(f"   ❌ Could not find user field: {e}")
                # Print page source for debugging
                print("   Page HTML:", driver.page_source[:500])
                return None
        
        # Enter credentials
        user_field.send_keys(USER_ID)
        print("   ✅ User ID entered")
        
        # Find password field
        try:
            pw_field = driver.find_element(By.ID, "password")
        except:
            pw_field = driver.find_element(By.CSS_SELECTOR, "input[type='password']")
        
        pw_field.send_keys(PASSWORD)
        print("   ✅ Password entered")
        
        # Find and click submit button - try multiple selectors
        button_clicked = False
        button_selectors = [
            (By.CSS_SELECTOR, "button[type='submit']"),
            (By.CSS_SELECTOR, "button.login-btn"),
            (By.CSS_SELECTOR, "input[type='submit']"),
            (By.XPATH, "//button[contains(text(), 'Login')]"),
            (By.XPATH, "//button[contains(text(), 'Submit')]"),
        ]
        
        for selector in button_selectors:
            try:
                btn = wait.until(EC.element_to_be_clickable(selector))
                btn.click()
                button_clicked = True
                print(f"   ✅ Clicked button: {selector}")
                break
            except:
                continue
        
        if not button_clicked:
            print("   ❌ Could not find submit button")
            return None
        
        # Wait for TOTP page
        time.sleep(3)
        
        # Enter TOTP
        try:
            otp_field = wait.until(EC.presence_of_element_located((By.ID, "otp")))
        except:
            otp_field = driver.find_element(By.CSS_SELECTOR, "input[placeholder*='OTP']")
        
        otp_code = pyotp.TOTP(TOTP_SECRET).now()
        otp_field.send_keys(otp_code)
        print(f"   ✅ TOTP entered: {otp_code}")
        
        # Click submit again
        time.sleep(1)
        for selector in button_selectors:
            try:
                btn = driver.find_element(selector)
                btn.click()
                print(f"   ✅ Clicked TOTP submit")
                break
            except:
                continue
        
        # Wait for redirect
        time.sleep(5)
        current_url = driver.current_url
        print(f"   Final URL: {current_url}")
        
        if "code=" in current_url:
            code = current_url.split("code=")[1].split("&")[0]
            print(f"   ✅ Captured Code: {code}")
            driver.quit()
            return exchange_code_for_token(code)
        else:
            # Maybe it's a redirect to localhost
            if "localhost" in current_url or "127.0.0.1" in current_url:
                # Try to get code from URL
                if "?" in current_url:
                    query = current_url.split("?")[1]
                    if "code=" in query:
                        code = query.split("code=")[1].split("&")[0]
                        print(f"   ✅ Captured Code from localhost: {code}")
                        driver.quit()
                        return exchange_code_for_token(code)
            
            print("   ❌ No code found in URL")
            print("   Page source:", driver.page_source[:1000])
            
    except Exception as e:
        print(f"Automation Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if driver: 
            try:
                driver.quit()
            except:
                pass
    return None

if __name__ == "__main__":
    result = run_automation()
    if result and result.get('stat') == 'Ok':
        print("\n" + "=" * 60)
        print("🚀 SUCCESS: SESSION ACTIVE")
        print("=" * 60)
        print(f"Client: {result.get('client')}")
        print(f"Token: {result.get('token')[:30]}...")
    else:
        print("\n❌ AUTHENTICATION FAILED")