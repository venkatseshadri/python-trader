#!/usr/bin/env python3
"""Shoonya OAuth Login with TOTP"""
import time
import pyotp
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

# Config
USER_ID = "FA333160"
PASSWORD = "Taknev80*$$$"
TOTP_SECRET = "74GC2ZH5Q54SY2RFF2GLLSKTFZ754Z6D"
LOGIN_URL = "https://trade.shoonya.com/OAuthlogin/authorize/oauth?client_id=FA333160_U"

# Chrome options
chrome_options = Options()
chrome_options.binary_location = "/opt/google/chrome/google-chrome"
chrome_options.add_argument("--headless=new")
chrome_options.add_argument("--no-sandbox")
chrome_options.add_argument("--disable-dev-shm-usage")
chrome_options.add_argument("--disable-gpu")
chrome_options.add_argument("--disable-software-rasterizer")

# Use downloaded chromedriver
service = Service(executable_path="/home/trading_ceo/chromedriver")

driver = webdriver.Chrome(service=service, options=chrome_options)

try:
    print(f"Opening: {LOGIN_URL}")
    driver.get(LOGIN_URL)
    time.sleep(5)
    
    print(f"Page title: {driver.title}")
    print(f"Current URL: {driver.current_url}")
    
    # Wait for form to render
    time.sleep(2)
    
    # Find user ID field
    user_field = driver.find_element(By.ID, "lgnusrid")
    user_field.clear()
    user_field.send_keys(USER_ID)
    print(f"✓ Entered user ID: {USER_ID}")
    
    # Find password field
    pass_field = driver.find_element(By.ID, "lgnpwd")
    pass_field.clear()
    pass_field.send_keys(PASSWORD)
    print(f"✓ Entered password")
    
    # Generate TOTP
    totp_code = pyotp.TOTP(TOTP_SECRET).now()
    print(f"TOTP: {totp_code}")
    
    # Find TOTP field
    totp_field = driver.find_element(By.ID, "lgnotp")
    totp_field.clear()
    totp_field.send_keys(totp_code)
    print(f"✓ Entered TOTP")
    
    # Click submit button - try multiple selectors
    print("Looking for submit button...")
    try:
        # Try by button text
        submit_btn = driver.find_element(By.XPATH, "//button[contains(text(), 'Submit')]")
        submit_btn.click()
        print("✓ Clicked submit (by text)")
    except:
        try:
            # Try by type
            submit_btn = driver.find_element(By.XPATH, "//button[@type='submit']")
            submit_btn.click()
            print("✓ Clicked submit (by type)")
        except:
            try:
                # Try by class
                submit_btn = driver.find_element(By.CSS_SELECTOR, "button.submit, button.primary")
                submit_btn.click()
                print("✓ Clicked submit (by class)")
            except Exception as e:
                print(f"Submit button not found: {e}")
                # Try enter key on password field
                from selenium.webdriver.common.keys import Keys
                pass_field.send_keys(Keys.ENTER)
                print("✓ Pressed Enter")
    
    # Wait for redirect
    time.sleep(5)
    print(f"Final URL: {driver.current_url}")
    print(f"Final title: {driver.title}")
    
    # Check for errors
    try:
        error = driver.find_element(By.CSS_SELECTOR, ".error, .error-message, [class*='error']")
        print(f"Error: {error.text}")
    except:
        pass
        
    # Save screenshot
    driver.save_screenshot("/tmp/oauth_after_submit.png")
    print("Screenshot saved to /tmp/oauth_after_submit.png")
    
finally:
    driver.quit()
    print("Done")