from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
import time
import pyotp

CLIENT_ID   = "FA333160_U"
USER_ID     = "FA333160"
PASSWORD    = "Taknev80$$$$"
TOTP_SECRET = "74GC2ZH5Q54SY2RFF2GLLSKTFZ754Z6D"
LOGIN_URL   = f"https://trade.shoonya.com/OAuthlogin/investor-entry-level/login?api_key={CLIENT_ID}&route_to={USER_ID}"

print(f"Login URL: {LOGIN_URL}")

options = Options()
options.binary_location = "/usr/bin/chromium-browser"
options.add_argument("--headless=new")
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--window-size=1920,1080")

driver = webdriver.Chrome(options=options)
wait   = WebDriverWait(driver, 30)

try:
    print("Loading Shoonya login page...")
    driver.get(LOGIN_URL)
    time.sleep(2)
    
    print(f"Initial URL: {driver.current_url}")
    print(f"Initial title: {driver.title}")
    
    # Find visible input fields (User ID, Password, TOTP)
    inputs = driver.find_elements(By.CSS_SELECTOR, "input:not([type='hidden'])")
    visible_inputs = [inp for inp in inputs if inp.is_displayed()]
    
    print(f"\nVisible inputs: {len(visible_inputs)}")
    for i, inp in enumerate(visible_inputs):
        print(f"  [{i}] type={inp.get_attribute('type')}")
    
    # Fill in the credentials
    print("\nFilling credentials...")
    visible_inputs[0].clear()
    visible_inputs[0].send_keys(USER_ID)
    print(f"  Filled user ID: {USER_ID}")
    
    visible_inputs[1].clear()
    visible_inputs[1].send_keys(PASSWORD)
    print(f"  Filled password")
    
    # Generate TOTP
    totp = pyotp.TOTP(TOTP_SECRET).now()
    visible_inputs[2].clear()
    visible_inputs[2].send_keys(totp)
    print(f"  Filled TOTP: {totp}")
    
    time.sleep(1)
    
    # Find and click LOGIN button
    buttons = driver.find_elements(By.TAG_NAME, "button")
    login_btn = [btn for btn in buttons if btn.text.strip() == "LOGIN" and btn.is_displayed()][0]
    print(f"\nClicking LOGIN button...")
    login_btn.click()
    
    # Wait for response
    time.sleep(5)
    
    print(f"\n=== AFTER SUBMISSION ===")
    print(f"Current URL: {driver.current_url}")
    print(f"Page title: {driver.title}")
    print(f"Page source length: {len(driver.page_source)} chars")
    
    # Check page content
    if len(driver.page_source) < 1000:
        print("\n=== PAGE SOURCE ===")
        print(driver.page_source)
    
    # Take screenshot
    driver.save_screenshot("/tmp/shoonya_after_login.png")
    print(f"\nScreenshot: /tmp/shoonya_after_login.png")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    driver.quit()
    print("Done")
