#!/usr/bin/env python3
"""
Flattrade OAuth - Simplified
"""
import asyncio
import pyotp
from playwright.async_api import async_playwright

USER_ID = "FT055702"
PASSWORD = "Taknev80$$$$"
API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"
TOTP_SECRET = "HQ5233H3XG5YEWZ3F47CJ43XON6755AR"

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        # Listen for redirect after form submit
        redirect_code = None
        async def handle_response(response):
            global redirect_code
            url = response.url
            if "code=" in url:
                from urllib.parse import parse_qs, urlparse
                redirect_code = parse_qs(urlparse(url).query).get("code", [""])[0]
                print(f"🎯 CODE IN RESPONSE: {redirect_code}")
        
        page.on("response", handle_response)
        
        auth_url = f"https://auth.flattrade.in/?app_key={API_KEY}"
        await page.goto(auth_url)
        await page.wait_for_load_state("networkidle")
        
        # Fill form fields
        await page.fill("input[type='text']", USER_ID)
        await page.fill("input[placeholder='Password']", PASSWORD)
        
        totp = pyotp.TOTP(TOTP_SECRET)
        code = totp.now()
        print(f"TOTP: {code}")
        await page.fill("input[placeholder='OTP / TOTP']", code)
        
        # Press Enter on OTP field
        await page.press("input[placeholder='OTP / TOTP']", "Enter")
        
        # Wait for any redirect
        await asyncio.sleep(15)
        
        # Check both current URL and redirect_code
        print(f"\nCurrent URL: {page.url}")
        print(f"Redirect code: {redirect_code}")
        
        if redirect_code:
            print(f"\n✅ AUTH CODE: {redirect_code}")
        elif "code=" in page.url:
            from urllib.parse import parse_qs, urlparse
            code = parse_qs(urlparse(page.url).query).get("code", [""])[0]
            print(f"✅ AUTH CODE (in URL): {code}")
        else:
            print("❌ No code received")
            
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())