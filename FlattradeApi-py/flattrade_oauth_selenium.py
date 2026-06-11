#!/usr/bin/env python3
"""
Flattrade OAuth Automation via Selenium
Runs browser automation on VPS - uses explicit waits for reliability
"""

import os
import time
import hashlib
import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import pyotp

# Config
API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"
API_SECRET = "2026.bdee1cd79f924959a5c67b4151a16169298d518fc2767dc2"
USER_ID = "FT055702"
PASSWORD = "Taknev80*$$$"
TOTP_SECRET = "HQ5233H3XG5YEWZ3F47CJ43XON6755AR"

def get_auth_url():
    return f"https://auth.flattrade.in/?app_key={API_KEY}"

def generate_hash(api_key, request_token, api_secret):
    return hashlib.sha256(f"{api_key}{request_token}{api_secret}".encode()).hexdigest()

def exchange_code_for_token(code):
    """Exchange authorization code for API token"""
    hashed_secret = generate_hash(API_KEY, code, API_SECRET)
    
    payload = {
        "api_key": API_KEY,
        "request_code": code,
        "api_secret": hashed_secret
    }
    
    try:
        response = requests.post(
            "https://authapi.flattrade.in/trade/apitoken",
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        print(f"Token exchange response: {response.status_code}")
        print(f"Response body: {response.text}")
        
        if response.status_code == 200:
            data = response.json()
            if data.get("stat") == "Ok":
                return {
                    "client": data.get("client"),
                    "token": data.get("token"),
                    "message": data.get("emsg", "")
                }
            else:
                print(f"Error: {data.get('emsg', 'Unknown error')}")
                return None
        else:
            print(f"HTTP Error: {response.status_code}")
            return None
    except Exception as e:
        print(f"Exception: {e}")
        return None

def run_automation():
    print("=" * 60)
    print("Flattrade OAuth Automation")
    print("=" * 60)
    
    # Setup Chrome
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument("--disable-software-rasterizer")
    chrome_options.add_argument("--disable-extensions")
    chrome_options.add_argument("--disable-background-networking")
    chrome_options.add_argument("--disable-default-apps")
    chrome_options.add_argument("--disable-sync")
    chrome_options.add_argument("--metrics-recording-only")
    chrome_options.add_argument("--mute-audio")
    chrome_options.add_argument("--no-first-run")
    chrome_options.add_argument("--safebrowsing-disable-auto-update")
    chrome_options.binary_location = "/usr/bin/google-chrome-stable"
    
    driver = None
    
    try:
        service = Service(executable_path="/root/chromedriver/chromedriver-linux64/chromedriver")
        driver = webdriver.Chrome(service=service, options=chrome_options)
        wait = WebDriverWait(driver, 30)
        
        # Navigate to auth URL
        auth_url = get_auth_url()
        print(f"\n1. Navigating to: {auth_url}")
        driver.get(auth_url)
        
        # Wait for page to load - wait for user ID field to be visible
        print("   Waiting for login form...")
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder='User ID']")))
        time.sleep(2)  # Extra wait for Vue to render
        
        # Check current URL
        current_url = driver.current_url
        print(f"   Current URL: {current_url}")
        
        # If redirected back with code (callback)
        if "code=" in current_url:
            code = current_url.split("code=")[1].split("&")[0]
            print(f"   ✅ Auth code received: {code}")
            driver.quit()
            return exchange_code_for_token(code)
        
        # Need to login - wait for and find fields
        print("\n2. Logging in...")
        
        # Find User ID field - use explicit wait and CSS selector by placeholder
        user_field = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "input[placeholder='User ID']")))
        user_field.clear()
        user_field.send_keys(USER_ID)
        print("   ✅ Entered User ID")
        
        # Find Password field
        pass_field = driver.find_element(By.CSS_SELECTOR, "input[placeholder='Password']")
        pass_field.clear()
        pass_field.send_keys(PASSWORD)
        print("   ✅ Entered Password")
        
        # Find and click submit button (the large shine-button)
        submit_btn = driver.find_element(By.CSS_SELECTOR, ".shine-button")
        submit_btn.click()
        print("   ✅ Clicked login button")
        
        # Wait for page to load after login - could be TOTP or redirect
        time.sleep(5)
        
        current_url = driver.current_url
        print(f"   URL after login: {current_url}")
        
        # Check if redirected to TOTP page - look for OTP field
        try:
            otp_field = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "input[placeholder='OTP / TOTP']")))
            print("\n3. TOTP required...")
            
            # Generate TOTP
            totp = pyotp.TOTP(TOTP_SECRET)
            otp_code = totp.now()
            otp_field.clear()
            otp_field.send_keys(otp_code)
            print(f"   ✅ Entered TOTP: {otp_code}")
            
            # Click submit again
            submit_btn = driver.find_element(By.CSS_SELECTOR, ".shine-button")
            submit_btn.click()
            print("   ✅ Clicked submit")
            
            time.sleep(5)
            
            current_url = driver.current_url
            print(f"   URL after TOTP: {current_url}")
            
        except Exception as e:
            print(f"   ⚠️ No TOTP field found: {e}")
        
        # Check for final redirect with code
        time.sleep(3)
        current_url = driver.current_url
        print(f"   Final URL: {current_url}")
        
        if "code=" in current_url:
            code = current_url.split("code=")[1].split("&")[0]
            print(f"   ✅ Auth code: {code}")
            driver.quit()
            return exchange_code_for_token(code)
        else:
            print(f"   ❌ No code in URL")
            print(f"   Page title: {driver.title}")
            
    except Exception as e:
        print(f"Error: {e}")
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
    if result:
        print("\n" + "=" * 60)
        print("SUCCESS!")
        print(f"Client ID: {result.get('client')}")
        print(f"Token: {result.get('token')}")
        print("=" * 60)
    else:
        print("\n❌ Failed to get token")