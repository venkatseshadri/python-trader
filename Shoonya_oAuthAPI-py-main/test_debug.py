from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
import time
import pyotp
import re

CLIENT_ID   = "FA333160_U"
USER_ID     = "FA333160"
PASSWORD    = "Taknev80*$$$"
TOTP_SECRET = "74GC2ZH5Q54SY2RFF2GLLSKTFZ754Z6D"
LOGIN_URL   = f"https://trade.shoonya.com/OAuthlogin/investor-entry-level/login?api_key={CLIENT_ID}&route_to={USER_ID}"

options = Options()
options.binary_location = "/usr/bin/chromium-browser"
options.add_argument("--headless=new")
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--window-size=1920,1080")

driver = webdriver.Chrome(options=options)

try:
    print("Loading Shoonya login page...")
    driver.get(LOGIN_URL)
    time.sleep(2)
    
    # Fill credentials
    inputs = driver.find_elements(By.CSS_SELECTOR, "input:not([type='hidden'])")
    visible_inputs = [inp for inp in inputs if inp.is_displayed()]
    
    visible_inputs[0].clear()
    visible_inputs[0].send_keys(USER_ID)
    visible_inputs[1].clear()
    visible_inputs[1].send_keys(PASSWORD)
    
    totp = pyotp.TOTP(TOTP_SECRET).now()
    visible_inputs[2].clear()
    visible_inputs[2].send_keys(totp)
    print(f"TOTP: {totp}")
    
    time.sleep(1)
    
    # Click LOGIN
    buttons = driver.find_elements(By.TAG_NAME, "button")
    login_btn = [btn for btn in buttons if btn.text.strip() == "LOGIN" and btn.is_displayed()][0]
    login_btn.click()
    
    # Wait and capture URL at multiple points
    for i in range(6):
        time.sleep(2)
        print(f"\n[{i*2}s] URL: {driver.current_url}")
        
        # Check page for any error messages
        page_text = driver.page_source
        if "error" in page_text.lower() or "blocked" in page_text.lower() or "invalid" in page_text.lower():
            print("  ⚠️ Possible error detected in page")
            # Extract error messages
            errors = re.findall(r'(?i)(error|blocked|invalid|failed)[:\s]+([^\n<]+)', page_text)
            for e in errors[:3]:
                print(f"    {e}")
        
        # Check if we've been redirected to callback with code
        if "code=" in driver.current_url:
            print("  ✅ Got code!")
            break
    
    # Save page source for inspection
    with open("/tmp/shoonya_page.html", "w") as f:
        f.write(driver.page_source)
    print(f"\nPage source saved to /tmp/shoonya_page.html")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    driver.quit()
