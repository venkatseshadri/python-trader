#!/usr/bin/env python3
"""
Flattrade OAuth - Try form submit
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
        
        auth_url = f"https://auth.flattrade.in/?app_key={API_KEY}"
        await page.goto(auth_url)
        await page.wait_for_load_state("networkidle")
        
        # Fill all fields
        await page.locator("input[type='text']").first.fill(USER_ID)
        await page.locator("input[placeholder='Password']").fill(PASSWORD)
        
        totp = pyotp.TOTP(TOTP_SECRET)
        code = totp.now()
        await page.locator("input[placeholder='OTP / TOTP']").fill(code)
        
        # Press Enter on the OTP field instead of clicking button
        await page.locator("input[placeholder='OTP / TOTP']").press("Enter")
        print("Pressed Enter on OTP field")
        
        # Wait for redirect
        await asyncio.sleep(12)
        
        print(f"Final URL: {page.url}")
        
        if "code=" in page.url:
            from urllib.parse import parse_qs, urlparse
            parsed = urlparse(page.url)
            code = parse_qs(parsed.query).get("code", [""])[0]
            print(f"\n✅ AUTH CODE: {code}")
        else:
            # Check if we got redirected to flattrade.in (meaning success but no code)
            if "flattrade.in" in page.url:
                print("⚠️ Redirected to flattrade.in but no code - need to check callback URL")
            print(f"Final: {page.url}")
            
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())