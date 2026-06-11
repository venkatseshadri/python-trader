from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
import time

CLIENT_ID   = "FA333160_U"
USER_ID     = "FA333160"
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
    time.sleep(3)
    
    print(f"Current URL: {driver.current_url}")
    print(f"Page title: {driver.title}")
    
    # Get visible input fields
    inputs = driver.find_elements(By.CSS_SELECTOR, "input:not([type='hidden'])")
    print(f"\n=== Input Fields ===")
    for i, inp in enumerate(inputs):
        print(f"  [{i}] type={inp.get_attribute('type')}, placeholder={inp.get_attribute('placeholder')}, visible={inp.is_displayed()}")
    
    # Get buttons
    buttons = driver.find_elements(By.TAG_NAME, "button")
    print(f"\n=== Buttons ===")
    for i, btn in enumerate(buttons):
        print(f"  [{i}] text='{btn.text.strip()}', visible={btn.is_displayed()}")
    
    # Screenshot
    driver.save_screenshot("/tmp/shoonya_login.png")
    print(f"\nScreenshot: /tmp/shoonya_login.png")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    driver.quit()
    print("Done")
