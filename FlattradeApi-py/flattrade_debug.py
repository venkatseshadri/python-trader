#!/usr/bin/env python3
"""
Flattrade OAuth - Wait for button visibility
"""
import asyncio
import pyotp
from playwright.async_api import async_playwright

USER_ID = "FT055702"
PASSWORD = "Taknev80*$$$"
API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"
TOTP_SECRET = "HQ5233H3XG5YEWZ3F47CJ43XON6755AR"

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        # Capture all requests
        requests_log = []
        page.on("request", lambda r: requests_log.append(r.url))
        
        auth_url = f"https://auth.flattrade.in/?app_key={API_KEY}"
        await page.goto(auth_url)
        await page.wait_for_load_state("networkidle")
        
        # Fill form
        await page.locator("input[type='text']").first.fill(USER_ID)
        await page.locator("input[placeholder='Password']").fill(PASSWORD)
        
        totp = pyotp.TOTP(TOTP_SECRET)
        code = totp.now()
        await page.locator("input[placeholder='OTP / TOTP']").fill(code)
        
        # Get all buttons and their properties
        buttons = await page.query_selector_all("button")
        print(f"Found {len(buttons)} buttons")
        
        for i, btn in enumerate(buttons):
            text = await btn.inner_text()[:50] if await btn.inner_text() else ""
            vis = await btn.is_visible()
            print(f"  Button {i}: '{text}' visible={vis}")
        
        # Try clicking first visible button
        for i, btn in enumerate(buttons):
            if await btn.is_visible():
                print(f"Clicking button {i}...")
                try:
                    await btn.click(timeout=5000)
                    print(f"Clicked button {i}")
                    break
                except Exception as e:
                    print(f"Button {i} click failed: {e}")
        
        # Wait for navigation
        await asyncio.sleep(10)
        
        print(f"\nFinal URL: {page.url}")
        print(f"Requests made after submit: {len([r for r in requests_log if 'authapi' in r])}")
        
        if "code=" in page.url:
            code = [p.split("code=")[1].split("&")[0] for p in [page.url] if "code=" in p][0]
            print(f"✅ CODE: {code}")
        else:
            # Try finding the button with text "Login" or "Sign In"
            login_btns = await page.query_selector_all("button")
            for btn in login_btns:
                text = await btn.inner_text() if await btn.inner_text() else ""
                if "login" in text.lower() or "sign" in text.lower():
                    print(f"Found login button: {text}")
                    try:
                        await btn.click()
                        await asyncio.sleep(10)
                        print(f"After click: {page.url}")
                    except:
                        pass
                        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())