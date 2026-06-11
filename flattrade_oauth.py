#!/usr/bin/env python3
"""
Flattrade OAuth Flow Automation
================================
This script automates the OAuth flow for Flattrade API.
"""
import time
import json
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Flattrade credentials - UPDATE THESE
API_KEY = "YOUR_API_KEY_HERE"  # Get from Flattrade developer portal
OUTPUT_FILE = "/tmp/flattrade_token.json"

def get_driver():
    """Create headless Chrome driver."""
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.binary_location = "/usr/bin/chromium-browser"
    return webdriver.Chrome(options=options)

def main():
    print("🚀 Starting Flattrade OAuth Flow...")
    
    driver = get_driver()
    
    try:
        # Step 1: Generate auth URL
        redirect_url = "http://localhost:8000/callback"
        auth_url = f"https://auth.flattrade.in/?app_key={API_KEY}&redirect={redirect_url}"
        
        print(f"🌐 Opening: {auth_url}")
        driver.get(auth_url)
        time.sleep(5)
        
        print(f"📍 Current URL: {driver.current_url}")
        print(f"📄 Page title: {driver.title}")
        
        # Check if login page
        if "login" in driver.current_url.lower() or "auth" in driver.current_url.lower():
            print("🔐 Login page detected")
            
            # Find username field (Flattrade typically uses userid or username)
            try:
                username = driver.find_element(By.ID, "userid")
                print("✅ Found username field (id=userid)")
            except:
                try:
                    username = driver.find_element(By.NAME, "userid")
                    print("✅ Found username field (name=userid)")
                except Exception as e:
                    print(f"⚠️ Could not find username: {e}")
            
            # Find password field
            try:
                password = driver.find_element(By.ID, "password")
                print("✅ Found password field (id=password)")
            except:
                try:
                    password = driver.find_element(By.NAME, "password")
                    print("✅ Found password field (name=password)")
                except Exception as e:
                    print(f"⚠️ Could not find password: {e}")
            
            # Take screenshot for debugging
            driver.save_screenshot("/tmp/flattrade_login.png")
            print("📸 Saved screenshot to /tmp/flattrade_login.png")
            
            # Note: User needs to manually enter credentials and complete 2FA
            input("⚠️ Please enter your Flattrade credentials in the browser, complete 2FA if required, then press Enter here...")
        
        # Step 2: After login, check for redirect with request_code
        final_url = driver.current_url
        print(f"📍 Final URL: {final_url}")
        
        if "request_code" in final_url or "code" in final_url:
            from urllib.parse import urlparse, parse_qs
            parsed = urlparse(final_url)
            params = parse_qs(parsed.query)
            
            request_code = params.get("request_code", params.get("code", [""]))[0]
            
            if request_code:
                print(f"✅ Got request code: {request_code[:30]}...")
                
                # Step 3: Exchange for token (requires API secret)
                print("\n⚠️ You need your Flattrade API Secret to get the token.")
                print("Run get_token.py with your request_code to complete the flow.")
                
                with open(OUTPUT_FILE, "w") as f:
                    json.dump({
                        "request_code": request_code,
                        "api_key": API_KEY
                    }, f)
                print(f"💾 Saved request_code to {OUTPUT_FILE}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.quit()
        print("🔚 Done")

if __name__ == "__main__":
    main()