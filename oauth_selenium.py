#!/usr/bin/env python3
"""
Shoonya OAuth Authorization - Selenium Script
Purpose: Automate OAuth flow to capture authorization code
"""

import time
import sys
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Configuration
CLIENT_ID = "FA333160_U"  # Your user ID
CLIENT_PASSWORD = "Taknev80*$$$"  # Your Shoonya password
SECRET = "iXR933DiPNljaFPegn5l3p9OcinEg6Ho0OOnFolxnn1niZkGggGc1i5q7dFqLopo"
OAUTH_URL = f"https://trade.shoonya.com/OAuthlogin/authorize/oauth?client_id={CLIENT_ID}"

def setup_driver():
    """Setup Chrome driver with headless options"""
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.binary_location = "/usr/bin/chromium-browser"
    
    # Randomize user agent
    options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    
    # Specify chromedriver path
    service = Service(executable_path="/usr/bin/chromedriver")
    
    driver = webdriver.Chrome(options=options, service=service)
    driver.implicitly_wait(10)
    return driver

def get_auth_code():
    """Main function to capture authorization code"""
    driver = None
    
    try:
        print(f"🔐 Navigating to OAuth URL...")
        print(f"   {OAUTH_URL}")
        
        driver = setup_driver()
        driver.get(OAUTH_URL)
        
        print(f"\n📄 Current URL: {driver.current_url}")
        print(f"📄 Page Title: {driver.title}")
        
        # Check if we're on login page or already redirected
        if "code=" in driver.current_url:
            # Already got the code!
            url = driver.current_url
            code = url.split("code=")[1].split("&")[0]
            print(f"\n✅ SUCCESS! Authorization Code captured:")
            print(f"   {code}")
            return code
        
        # If on login page, we need to login first
        print(f"\n🔑 Login page detected. Attempting to login...")
        
        # Find username field - look for User ID field
        try:
            username_field = driver.find_element(By.XPATH, "//input[@placeholder='User ID / Email ID']")
            username_field.clear()
            username_field.send_keys(CLIENT_ID)
            print(f"   ✅ Entered username: {CLIENT_ID}")
        except:
            try:
                username_field = driver.find_element(By.XPATH, "//input[@id='user_id']")
                username_field.clear()
                username_field.send_keys(CLIENT_ID)
                print(f"   ✅ Entered username: {CLIENT_ID}")
            except Exception as e:
                print(f"   ❌ Could not find username field: {e}")
        
        # Find password field
        try:
            password_field = driver.find_element(By.XPATH, "//input[@placeholder='Password']")
            password_field.clear()
            password_field.send_keys(CLIENT_PASSWORD)
            print(f"   ✅ Entered password")
        except:
            try:
                password_field = driver.find_element(By.XPATH, "//input[@type='password']")
                password_field.clear()
                password_field.send_keys(CLIENT_PASSWORD)
                print(f"   ✅ Entered password")
            except Exception as e:
                print(f"   ❌ Could not find password field: {e}")
        
        # Click login button
        try:
            login_button = driver.find_element(By.XPATH, "//button[contains(text(),'Login')]")
            login_button.click()
            print(f"   ✅Clicked Login button")
        except:
            try:
                login_button = driver.find_element(By.XPATH, "//button[@type='submit']")
                login_button.click()
                print(f"   ✅Clicked Submit button")
            except Exception as e:
                print(f"   ❌ Could not find login button: {e}")
        
        # Wait for redirect or page load
        print(f"\n⏳ Waiting for redirect...")
        time.sleep(5)
        
        # Check again for code in URL
        if "code=" in driver.current_url:
            url = driver.current_url
            code = url.split("code=")[1].split("&")[0]
            print(f"\n✅ SUCCESS! Authorization Code captured:")
            print(f"   {code}")
            return code
        
        # Check if redirected to new login page (TPIN required)
        if "investor-entry-level" in driver.current_url:
            print(f"\n📄 Redirected to new login page: {driver.current_url}")
            
            # Look for TPIN field - it uses numeric input
            try:
                tpin_field = driver.find_element(By.XPATH, "//input[@placeholder='Enter 12 digit TPIN']")
                tpin_field.clear()
                tpin_field.send_keys(CLIENT_ID)  # Try using client ID as TPIN
                print(f"   ✅ Entered TPIN")
            except:
                # Try finding by input type number
                try:
                    tpin_field = driver.find_element(By.XPATH, "//input[@type='number']")
                    tpin_field.clear()
                    tpin_field.send_keys(CLIENT_ID)
                    print(f"   ✅ Entered TPIN (type=number)")
                except Exception as e:
                    print(f"   ❌ Could not find TPIN field: {e}")
            
            # Enter password
            try:
                password_field = driver.find_element(By.XPATH, "//input[@placeholder='Password']")
                password_field.clear()
                password_field.send_keys(CLIENT_PASSWORD)
                print(f"   ✅ Entered password")
            except:
                try:
                    password_field = driver.find_element(By.XPATH, "//input[@type='password']")
                    password_field.clear()
                    password_field.send_keys(CLIENT_PASSWORD)
                    print(f"   ✅ Entered password")
                except Exception as e:
                    print(f"   ❌ Could not find password field: {e}")
            
            # Click login button
            try:
                login_button = driver.find_element(By.XPATH, "//button[contains(text(),'Login')]")
                login_button.click()
                print(f"   ✅Clicked Login button")
            except:
                try:
                    login_button = driver.find_element(By.XPATH, "//button[@type='submit']")
                    login_button.click()
                    print(f"   ✅Clicked Submit button")
                except Exception as e:
                    print(f"   ❌ Could not find login button: {e}")
            
            time.sleep(5)
            
            # Check again for code
            if "code=" in driver.current_url:
                url = driver.current_url
                code = url.split("code=")[1].split("&")[0]
                print(f"\n✅ SUCCESS! Authorization Code captured:")
                print(f"   {code}")
                return code
        
        # Also check if we're now on authorization approval page
        print(f"\n📄 Current URL after login: {driver.current_url}")
        print(f"📄 Page Title: {driver.title}")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None
        
    finally:
        if driver:
            driver.quit()
            print(f"\n👋 Browser closed")

if __name__ == "__main__":
    print("=" * 60)
    print("🚀 Shoonya OAuth Selenium Automation")
    print("=" * 60)
    
    code = get_auth_code()
    
    if code:
        print(f"\n" + "=" * 60)
        print(f"✅ FINAL RESULT: {code}")
        print("=" * 60)
        sys.exit(0)
    else:
        print(f"\n❌ Failed to capture authorization code")
        print(f"   Check screenshot at /tmp/oauth_page.png")
        sys.exit(1)