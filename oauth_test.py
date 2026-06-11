#!/usr/bin/env python3
"""
Simple OAuth URL Test - Check if Authorize page loads
"""

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

CLIENT_ID = "FA333160_U"
OAUTH_URL = f"https://trade.shoonya.com/OAuthlogin/authorize/oauth?client_id={CLIENT_ID}"

def main():
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.binary_location = "/usr/bin/chromium-browser"
    options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
    
    service = Service(executable_path="/usr/bin/chromedriver")
    driver = webdriver.Chrome(options=options, service=service)
    
    try:
        print(f"🔗 Loading: {OAUTH_URL}")
        driver.get(OAUTH_URL)
        
        print(f"\n📍 URL: {driver.current_url}")
        print(f"📄 Title: {driver.title}")
        
        # Save screenshot
        driver.save_screenshot("/tmp/oauth_authorize_check.png")
        print(f"📸 Screenshot saved: /tmp/oauth_authorize_check.png")
        
        # Check for Authorize button
        authorize_buttons = driver.find_elements(By.XPATH, "//button[contains(text(),'Authorize')]")
        if authorize_buttons:
            print(f"\n✅ FOUND: 'Authorize' button exists on page!")
            print(f"   Button text: {authorize_buttons[0].text}")
        else:
            print(f"\n❌ NO 'Authorize' button found")
        
        # Check for login form elements (to confirm it's a login page)
        user_fields = driver.find_elements(By.XPATH, "//input[@placeholder='User ID / Email ID']")
        if user_fields:
            print(f"\n🔐 Login page detected (User ID field found)")
        
        # Check page source length
        print(f"\n📊 Page source length: {len(driver.page_source)} chars")
        
    finally:
        driver.quit()

if __name__ == "__main__":
    main()
