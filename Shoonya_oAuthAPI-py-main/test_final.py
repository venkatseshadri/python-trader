from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from urllib.parse import urlparse, parse_qs
import time
import pyotp
import json

CLIENT_ID   = "FA333160_U"
USER_ID     = "FA333160"
PASSWORD    = "Taknev80*$$$"
TOTP_SECRET = "74GC2ZH5Q54SY2RFF2GLLSKTFZ754Z6D"
LOGIN_URL   = f"https://trade.shoonya.com/OAuthlogin/investor-entry-level/login?api_key={CLIENT_ID}&route_to={USER_ID}"

print(f"Login URL: {LOGIN_URL}")

options = Options()
options.binary_location = "/usr/bin/chromium-browser"
options.add_argument("--headless=new")
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--window-size=1920,1080")
options.set_capability("goog:loggingPrefs", {"performance": "ALL"})

driver = webdriver.Chrome(options=options)

try:
    print("Loading Shoonya login page...")
    driver.get(LOGIN_URL)
    time.sleep(2)
    
    # Find visible input fields
    inputs = driver.find_elements(By.CSS_SELECTOR, "input:not([type='hidden'])")
    visible_inputs = [inp for inp in inputs if inp.is_displayed()]
    
    # Fill credentials
    visible_inputs[0].clear()
    visible_inputs[0].send_keys(USER_ID)
    visible_inputs[1].clear()
    visible_inputs[1].send_keys(PASSWORD)
    
    totp = pyotp.TOTP(TOTP_SECRET).now()
    visible_inputs[2].clear()
    visible_inputs[2].send_keys(totp)
    print(f"Submitted credentials with TOTP: {totp}")
    
    time.sleep(1)
    
    # Click LOGIN
    buttons = driver.find_elements(By.TAG_NAME, "button")
    login_btn = [btn for btn in buttons if btn.text.strip() == "LOGIN" and btn.is_displayed()][0]
    login_btn.click()
    
    # Wait for redirect
    time.sleep(5)
    
    print(f"\n=== AFTER SUBMISSION ===")
    final_url = driver.current_url
    print(f"Final URL: {final_url}")
    
    # Check if code is in URL
    if "code=" in final_url:
        parsed = urlparse(final_url)
        params = parse_qs(parsed.query)
        code = params.get("code", [None])[0]
        print(f"\n✅ AUTH CODE FOUND: {code[:50]}...")
    else:
        print("\n❌ No code in URL")
        print("Checking if authorization page is displayed...")
    
    # Take final screenshot
    driver.save_screenshot("/tmp/shoonya_final.png")
    print(f"Screenshot: /tmp/shoonya_final.png")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    driver.quit()
