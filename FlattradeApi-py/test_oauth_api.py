#!/usr/bin/env python3
"""
Flattrade - Test OAuth flow via API methods
"""
import sys
sys.path.insert(0, '/home/trading_ceo/projects/python-trader/FlattradeApi-py')

import pyotp
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from api_helper import NorenApiPy

USER_ID = "FT055702"
PASSWORD = "Taknev80$$$$"
API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"
TOTP_SECRET = "HQ5233H3XG5YEWZ3F47CJ43XON6755AR"

def main():
    api = NorenApiPy()
    
    # Get OAuth URL from API
    print("Getting OAuth URL from API...")
    oauth_info = api.getOAuthURL(f"https://auth.flattrade.in/?app_key={API_KEY}", API_KEY)
    print(f"OAuth info: {oauth_info}")
    
    # Now use Selenium to get the auth code via this flow
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--user-agent=Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36")
    
    service = Service("/usr/bin/chromedriver")
    driver = webdriver.Chrome(service=service, options=chrome_options)
    
    try:
        # Open the auth URL
        auth_url = f"https://auth.flattrade.in/?app_key={API_KEY}"
        print(f"Opening: {auth_url}")
        driver.get(auth_url)
        time.sleep(4)
        
        # Enter credentials
        user_field = driver.find_element(By.CSS_SELECTOR, "input[placeholder*='User']")
        user_field.clear()
        user_field.send_keys(USER_ID)
        
        pass_field = driver.find_element(By.CSS_SELECTOR, "input[type='password']")
        pass_field.clear()
        pass_field.send_keys(PASSWORD)
        
        # TOTP
        totp = pyotp.TOTP(TOTP_SECRET)
        code = totp.now()
        
        # Find TOTP field
        try:
            totp_field = driver.find_element(By.CSS_SELECTOR, "input[type='text']")
            if totp_field.is_displayed():
                totp_field.clear()
                totp_field.send_keys(code)
        except:
            pass
        
        # Submit
        pass_field.submit()
        time.sleep(8)
        
        url = driver.current_url
        print(f"Final URL: {url}")
        
        if "code=" in url:
            from urllib.parse import parse_qs, urlparse
            parsed = urlparse(url)
            params = parse_qs(parsed.query)
            code = params.get("code", [""])[0]
            print(f"\n✅ AUTH CODE: {code}")
            
            # Now set credentials with this code
            # Need to hash the code with API secret
            import hashlib
            hashed = hashlib.sha256(f"{API_KEY}{code}2026.bdee1cd79f924959a5c67b4151a16169298d518fc2767dc2".encode()).hexdigest()
            print(f"Hash: {hashed}")
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.quit()

if __name__ == "__main__":
    main()