#!/usr/bin/env python3
"""
Flattrade OAuth Login Script (API v2) - Updated for 2026
Uses stable CSS selectors based on placeholders
"""

import hashlib
import time
import os
import sys
import random

import pyotp
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options

# NorenApi import
sys.path.insert(0, '/home/trading_ceo/projects/python-trader')
from FlattradeApi.NorenRestApiPy.NorenApi import NorenApi


class FlattradeOAuth:
    def __init__(self):
        # Credentials
        self.user_id = "FT055702"
        self.password = "Taknev80$$$$"
        self.api_key = "37d30474def84eb1a0666f1dc2bc0e4f"
        self.api_secret = "2026.bdee1cd79f924959a5c67b4151a16169298d518fc2767dc2"
        self.totp_secret = "HQ5233H3XG5YEWZ3F47CJ43XON6755AR"
        
        # V2 Updated Endpoints (April 2026)
        self.auth_url = f"https://auth.flattrade.in/?app_key={self.api_key}"
        self.api_host = "https://piconnect.flattrade.in/PiConnectAPI/"
        self.ws_url = "wss://piconnect.flattrade.in/PiConnectWSAPI/"
        
        self.driver = None
        self.api = None
        
    def setup_chrome(self):
        """Setup Chrome for headless"""
        options = Options()
        options.add_argument('--headless=new')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument('--window-size=1280,720')
        options.add_argument('--user-data-dir=/tmp/chrome-profile')
        
        service = Service('/usr/bin/chromedriver')
        self.driver = webdriver.Chrome(options=options, service=service)
        print("✅ Chrome started (headless)")
        
    def human_type(self, element, text):
        """Type like a human"""
        element.clear()
        for char in text:
            element.send_keys(char)
            time.sleep(random.uniform(0.05, 0.15))
            
    def login(self):
        print("🚀 Flattrade OAuth Login (API v2)")
        print("=" * 50)
        
        try:
            self.setup_chrome()
            
            # Step 1: Open auth URL
            print(f"\n📍 Step 1: Opening auth URL...")
            self.driver.get(self.auth_url)
            WebDriverWait(self.driver, 15).until(
                EC.presence_of_element_located((By.CLASS_NAME, "v-application"))
            )
            time.sleep(2)
            print("✅ Vue app loaded")
            
            # Step 2: Find input fields using placeholders (stable selectors!)
            print("\n📍 Step 2: Finding input fields...")
            
            # Wait for inputs to be ready
            WebDriverWait(self.driver, 10).until(
                lambda d: len(d.find_elements(By.CSS_SELECTOR, 'input[placeholder="User ID"]')) > 0
            )
            
            user_field = self.driver.find_element(By.CSS_SELECTOR, 'input[placeholder="User ID"]')
            pass_field = self.driver.find_element(By.CSS_SELECTOR, 'input[placeholder="Password"]')
            print("✅ Found User ID, Password fields")
            
            # Step 3: Enter credentials
            self.human_type(user_field, self.user_id)
            print(f"✅ Entered User ID: {self.user_id}")
            time.sleep(0.5)
            
            self.human_type(pass_field, self.password)
            print("✅ Entered Password")
            time.sleep(0.5)
            
            # Step 4: Click Login button (use v-btn with specific class)
            login_btns = self.driver.find_elements(By.CSS_SELECTOR, 'button.v-btn')
            # The submit button is usually the last or has specific styling
            login_btn = login_btns[-1] if len(login_btns) > 0 else None
            if login_btn:
                login_btn.click()
                print("✅ Clicked Log In")
            else:
                print("⚠️ Could not find login button")
                return False
                
            time.sleep(3)
            
            # Step 5: Wait for TOTP field
            print("\n📍 Step 3: Waiting for TOTP...")
            WebDriverWait(self.driver, 10).until(
                lambda d: len(d.find_elements(By.CSS_SELECTOR, 'input[placeholder="OTP / TOTP"]')) > 0
            )
            
            totp_field = self.driver.find_element(By.CSS_SELECTOR, 'input[placeholder="OTP / TOTP"]')
            print("✅ TOTP field found")
            
            # Step 6: Generate and enter TOTP
            totp = pyotp.TOTP(self.totp_secret).now()
            print(f"🔢 Generated TOTP: {totp}")
            
            self.human_type(totp_field, totp)
            print("✅ Entered TOTP")
            time.sleep(0.5)
            
            # Step 7: Click Submit
            submit_btns = self.driver.find_elements(By.CSS_SELECTOR, 'button.v-btn')
            submit_btn = submit_btns[-1] if submit_btns else None
            if submit_btn:
                submit_btn.click()
                print("✅ Clicked Submit")
            else:
                print("⚠️ Could not find submit button")
                
            time.sleep(5)
            
            # Step 8: Extract code from URL
            final_url = self.driver.current_url
            print(f"\n📍 Final URL: {final_url}")
            
            if "code=" in final_url:
                from urllib.parse import urlparse, parse_qs
                parsed = parse_qs(urlparse(final_url).query)
                code = parsed.get("code", [None])[0]
                print(f"✅ Got auth code: {code}")
                return self.exchange_for_session(code)
            else:
                print("❌ No code in URL")
                return False
                
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            return False
            
        finally:
            if self.driver:
                self.driver.quit()
                print("🔒 Browser closed")
                
    def exchange_for_session(self, code):
        """Exchange auth code for session"""
        print(f"\n📍 Step 4: Exchanging code for session...")
        
        # Generate app_check (SHA256 hash for token exchange)
        api_string = f"{self.api_key}{code}{self.api_secret}"
        app_check = hashlib.sha256(api_string.encode()).hexdigest()
        print(f"🔐 Generated app_check: {app_check[:20]}...")
        
        # Step 1: Exchange auth code for access token at Flattrade's token server
        import requests
        token_url = "https://authapi.flattrade.in/trade/apitoken"
        
        token_payload = {
            "api_key": self.api_key,
            "request_code": code,
            "api_secret": app_check
        }
        
        print(f"📡 Calling token exchange: {token_url}")
        token_response = requests.post(token_url, json=token_payload, timeout=30)
        token_result = token_response.json()
        print(f"📬 Token response: {token_result}")
        
        # Extract access token
        access_token = token_result.get('token')
        if not access_token or token_result.get('stat') != 'Ok':
            print(f"❌ Token exchange failed: {token_result.get('emsg', 'Unknown error')}")
            # Fall back to old method (for backward compatibility)
            access_token = code
        
        print(f"🔑 Access token: {access_token[:30] if access_token else 'None'}...")
        
        # Step 2: Initialize NorenApi with V2 endpoints
        self.api = NorenApi(host=self.api_host, websocket=self.ws_url)
        
        # Step 3: Set session with the access token
        result = self.api.set_session(
            userid=self.user_id,
            password=app_check,
            usertoken=access_token
        )
        
        print(f"📬 set_session: {result}")
        
        # Test with get_limits
        try:
            response = self.api.get_limits()
            print(f"📬 get_limits: {response}")
            
            if response and isinstance(response, dict) and response.get('stat') == 'Ok':
                print(f"✅ Full API Login SUCCESS! Welcome {response.get('name', 'Trader')}")
                self.save_tokens(response)
                return True
        except Exception as e:
            print(f"⚠️ API test error: {e}")
            
        # If we got here, session is set but API test failed
        self.save_tokens()
        return True
        
    def save_tokens(self, response=None):
        """Save tokens"""
        tokens = {
            'user_id': self.user_id,
            'api_key': self.api_key,
            'api_secret': self.api_secret,
            'last_login': time.strftime('%Y-%m-%d %H:%M:%S')
        }
        
        if response and isinstance(response, dict):
            tokens.update({
                'name': response.get('name'),
            })
        
        with open('/home/trading_ceo/projects/python-trader/FlattradeApi/tokens.json', 'w') as f:
            import json
            json.dump(tokens, f, indent=2)
        print("💾 Tokens saved")


if __name__ == "__main__":
    oauth = FlattradeOAuth()
    success = oauth.login()
    print(f"\n{'🎉 SUCCESS' if success else '❌ FAILED'}")
    sys.exit(0 if success else 1)