#!/usr/bin/env python3
"""
Flattrade OAuth Automation - With TOTP support
"""

import asyncio
import hashlib
import sys
import pyotp
from playwright.async_api import async_playwright

# Config
API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"
API_SECRET = "2026.bdee1cd79f924959a5c67b4151a16169298d518fc2767dc2"
USER_ID = "FT055702"
PASSWORD = "Taknev80*$$$"
TOTP_SECRET = "HQ5233H3XG5YEWZ3F47CJ43XON6755AR"

def generate_hash(api_key, request_token, api_secret):
    return hashlib.sha256(f"{api_key}{request_token}{api_secret}".encode()).hexdigest()

def get_totp():
    """Generate TOTP code"""
    totp = pyotp.TOTP(TOTP_SECRET)
    return totp.now()

async def exchange_code_for_token(code):
    import requests
    hashed_secret = generate_hash(API_KEY, code, API_SECRET)
    payload = {"api_key": API_KEY, "request_code": code, "api_secret": hashed_secret}
    
    response = requests.post(
        "https://authapi.flattrade.in/trade/apitoken",
        json=payload,
        headers={"Content-Type": "application/json"}
    )
    print(f"Token exchange: {response.status_code} - {response.text}")
    
    if response.status_code == 200:
        data = response.json()
        if data.get("stat") == "Ok":
            return {"client": data.get("client"), "token": data.get("token")}
    return None

async def run():
    print("=" * 60)
    print("Flattrade OAuth with TOTP")
    print("=" * 60)
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=['--no-sandbox', '--disable-dev-shm-usage']
        )
        
        context = await browser.new_context()
        page = await context.new_page()
        
        # Step 1: Go to auth URL
        print("\n1. Loading auth page...")
        await page.goto(f"https://auth.flattrade.in/?app_key={API_KEY}")
        await asyncio.sleep(2)
        
        # Step 2: Fill username
        print("2. Filling username...")
        try:
            await page.fill('input[type="text"]', USER_ID)
            print("   ✅ Username filled")
        except Exception as e:
            print(f"   ⚠️ Username: {e}")
        
        # Step 3: Fill password
        print("3. Filling password...")
        try:
            await page.fill('input[type="password"]', PASSWORD)
            print("   ✅ Password filled")
        except Exception as e:
            print(f"   ⚠️ Password: {e}")
        
        await asyncio.sleep(0.5)
        
        # Step 4: Fill TOTP
        print("4. Generating and filling TOTP...")
        try:
            totp_code = get_totp()
            print(f"   TOTP: {totp_code}")
            await page.fill('input[placeholder*="OTP"]', totp_code)
            print("   ✅ TOTP filled")
        except Exception as e:
            print(f"   ⚠️ TOTP: {e}")
        
        await asyncio.sleep(0.5)
        
        # Step 5: Submit
        print("5. Submitting...")
        try:
            await page.click('button[type="submit"]')
            print("   ✅ Clicked submit")
        except Exception as e:
            print(f"   ⚠️ Submit click: {e}")
            # Try Enter key
            try:
                await page.keyboard.press("Enter")
                print("   ✅ Pressed Enter")
            except:
                pass
        
        # Wait for redirect
        await asyncio.sleep(5)
        
        print(f"\n   URL after submit: {page.url}")
        
        # Check for code
        if "code=" in page.url:
            code = page.url.split("code=")[1].split("&")[0]
            print(f"   ✅ Got code: {code}")
            await browser.close()
            return await exchange_code_for_token(code)
        
        # Check for errors
        print("\n6. Checking response...")
        
        # Wait a bit more
        await asyncio.sleep(3)
        print(f"   Final URL: {page.url}")
        
        if "code=" in page.url:
            code = page.url.split("code=")[1].split("&")[0]
            await browser.close()
            return await exchange_code_for_token(code)
        
        # Get page content for error
        try:
            error_elem = await page.query_selector('.error, .alert, [class*="error"]')
            if error_elem:
                error_text = await error_elem.inner_text()
                print(f"   Error shown: {error_text}")
        except:
            pass
        
        await browser.close()
    
    return None

if __name__ == "__main__":
    result = asyncio.run(run())
    if result:
        print("\n" + "=" * 60)
        print("SUCCESS!")
        print(f"Client: {result.get('client')}")
        print(f"Token: {result.get('token')}")
        print("=" * 60)
    else:
        print("\n❌ Failed to get token")
        sys.exit(1)