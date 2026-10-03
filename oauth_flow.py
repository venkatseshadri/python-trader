#!/usr/bin/env python3
"""Shoonya OAuth Flow Automation using Selenium"""

import time
import json
import pyotp
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

CLIENT_ID = "FA333160_U"  # For OAuth URL
CLIENT_USER = "FA333160"  # For login field
CLIENT_PASSWORD = "Taknev80$$$$"
TOTP_SECRET = "74GC2ZH5Q54SY2RFF2GLLSKTFZ754Z6D"
OUTPUT_FILE = "/tmp/oauth_auth_code.json"

def get_driver():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.binary_location = "/usr/bin/chromium-browser"
    # Enable logging
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    return webdriver.Chrome(options=options)

def main():
    print("🚀 Starting Shoonya OAuth Flow...")
    
    driver = get_driver()
    
    try:
        oauth_url = f"https://trade.shoonya.com/OAuthlogin/authorize/oauth?client_id={CLIENT_ID}"
        print(f"🌐 Opening: {oauth_url}")
        driver.get(oauth_url)
        time.sleep(3)
        
        current_url = driver.current_url
        print(f"📍 Current URL: {current_url}")
        
        if "login" in current_url.lower():
            print("🔐 Attempting login...")
            
            # Enter username - use CLIENT_USER (FA333160), not CLIENT_ID (FA333160_U)
            username_field = driver.find_element(By.ID, "lgnusrid")
            username_field.clear()
            username_field.send_keys(CLIENT_USER)
            print(f"✅ Entered username: {CLIENT_USER}")
            
            # Enter password
            password_field = driver.find_element(By.ID, "lgnpwd")
            password_field.clear()
            password_field.send_keys(CLIENT_PASSWORD)
            print("✅ Entered password")
            
            # Click login button - try multiple methods
            print("🔍 Trying to find login button...")
            
            # Method 1: By CSS class
            try:
                login_btn = driver.find_element(By.CSS_SELECTOR, ".lgnBtnClss")
                print(f"✅ Found button: {login_btn.tag_name}")
                login_btn.click()
                print("✅ Clicked login (method 1: click)")
            except Exception as e1:
                print(f"⚠️ Method 1 failed: {e1}")
                try:
                    # Method 2: By form submit
                    login_form = driver.find_element(By.TAG_NAME, "form")
                    driver.execute_script("arguments[0].submit();", login_form)
                    print("✅ Submitted form (method 2)")
                except Exception as e2:
                    print(f"⚠️ Method 2 failed: {e2}")
                    # Method 3: Enter key
                    password_field.send_keys("\n")
                    print("✅ Pressed Enter (method 3)")
            
            # Wait for any error messages or redirect
            time.sleep(3)
            
            # Check for any visible error messages
            try:
                # Take screenshot for debugging
                driver.save_screenshot("/tmp/oauth_login.png")
                print("📸 Saved screenshot to /tmp/oauth_login.png")
                
                # Look for common error selectors
                error_selectors = [".error-msg", ".alert-danger", ".text-danger", "[class*='error']", "#errMsg", ".err"]
                for selector in error_selectors:
                    try:
                        err = driver.find_element(By.CSS_SELECTOR, selector)
                        if err.is_displayed():
                            print(f"⚠️ Error message found: {err.text}")
                    except:
                        pass
            except:
                pass
            
            time.sleep(5)
            final_url = driver.current_url
            print(f"📍 URL after login: {final_url}")
            
            # Debug: Check page source for any error messages
            try:
                error_msg = driver.find_element(By.CSS_SELECTOR, ".error-msg, .alert, .toast")
                print(f"⚠️ Error message found: {error_msg.text}")
            except:
                pass
            
            # Check for OTP - generate and enter TOTP automatically
            try:
                otp_field = WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.ID, "lgdotp"))
                )
                print("⚠️ OTP required - generating TOTP...")
                totp = pyotp.TOTP(TOTP_SECRET)
                otp_code = totp.now()
                print(f"🔢 Generated TOTP: {otp_code}")
                otp_field.clear()
                otp_field.send_keys(otp_code)
                print("✅ Entered TOTP")
                
                # Click submit after OTP
                time.sleep(1)
                try:
                    login_btn = driver.find_element(By.CSS_SELECTOR, ".lgnBtnClss")
                    login_btn.click()
                    print("✅ Clicked submit after OTP")
                except:
                    # Try Enter key
                    otp_field.send_keys("\n")
                    print("✅ Pressed Enter after OTP")
                
                # Wait for redirect
                time.sleep(5)
            except Exception as e:
                print(f"ℹ️ No OTP field found or other issue: {e}")
            
            time.sleep(3)
            final_url = driver.current_url
        
        # Check for auth code
        if "code=" in final_url:
            from urllib.parse import urlparse, parse_qs
            parsed = urlparse(final_url)
            params = parse_qs(parsed.query)
            auth_code = params.get("code", [""])[0]
            
            if auth_code:
                print(f"✅ Got authorization code!")
                print(f"📝 Code: {auth_code}")
                with open(OUTPUT_FILE, "w") as f:
                    json.dump({"code": auth_code, "client_id": CLIENT_ID}, f)
                print(f"💾 Saved to {OUTPUT_FILE}")
                return
        
        print(f"⚠️ No auth code found. Final URL: {final_url}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        # Print browser console logs
        try:
            logs = driver.get_log("browser")
            for log in logs:
                print(f"  📜 {log['level']}: {log['message']}")
        except:
            pass
        # Save page source for debugging
        try:
            with open("/tmp/oauth_page.html", "w") as f:
                f.write(driver.page_source)
            print("💾 Saved page source to /tmp/oauth_page.html")
        except:
            pass
    finally:
        driver.quit()
        print("🔚 Done")

if __name__ == "__main__":
    main()
