#!/usr/bin/env python3
"""
Flattrade OAuth Automation - Debug version
Check what's happening after login
"""

import asyncio
import hashlib
import sys
from playwright.async_api import async_playwright

# Config
API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"
API_SECRET = "2026.bdee1cd79f924959a5c67b4151a16169298d518fc2767dc2"
USER_ID = "FT055702"
PASSWORD = "Taknev80*$$$"

def generate_hash(api_key, request_token, api_secret):
    return hashlib.sha256(f"{api_key}{request_token}{api_secret}".encode()).hexdigest()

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
    print("Flattrade OAuth - Debug Mode")
    print("=" * 60)
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=['--no-sandbox', '--disable-dev-shm-usage']
        )
        
        context = await browser.new_context()
        page = await context.new_page()
        
        # Enable console logging
        page.on("console", lambda msg: print(f"   [CONSOLE] {msg.type}: {msg.text}"))
        page.on("pageerror", lambda err: print(f"   [ERROR] {err}"))
        
        # Step 1: Go to auth URL
        print("\n1. Loading auth page...")
        await page.goto(f"https://auth.flattrade.in/?app_key={API_KEY}")
        await asyncio.sleep(3)
        
        print(f"   URL: {page.url}")
        
        # Get all form fields
        print("\n2. Checking form fields...")
        inputs = await page.query_selector_all("input")
        for i, inp in enumerate(inputs):
            name = await inp.get_attribute("name")
            id_ = await inp.get_attribute("id")
            type_ = await inp.get_attribute("type")
            placeholder = await inp.get_attribute("placeholder")
            print(f"   Input {i}: name={name}, id={id_}, type={type_}, placeholder={placeholder}")
        
        buttons = await page.query_selector_all("button")
        print(f"\n   Found {len(buttons)} buttons")
        for i, btn in enumerate(buttons):
            text = await btn.inner_text()
            btn_type = await btn.get_attribute("type")
            print(f"   Button {i}: text='{text}', type={btn_type}")
        
        # Step 2: Fill credentials
        print("\n3. Filling credentials...")
        
        # Try to find the actual form
        try:
            # Find username field by various methods
            username_field = await page.query_selector('input[type="text"]')
            if username_field:
                await username_field.fill(USER_ID)
                print("   ✅ Filled username")
        except Exception as e:
            print(f"   ⚠️ Username error: {e}")
        
        try:
            password_field = await page.query_selector('input[type="password"]')
            if password_field:
                await password_field.fill(PASSWORD)
                print("   ✅ Filled password")
        except Exception as e:
            print(f"   ⚠️ Password error: {e}")
        
        # Wait a bit
        await asyncio.sleep(1)
        
        # Step 3: Submit - try pressing Enter in password field
        print("\n4. Submitting...")
        try:
            password_field = await page.query_selector('input[type="password"]')
            if password_field:
                await password_field.press("Enter")
                print("   ✅ Pressed Enter in password field")
        except Exception as e:
            print(f"   ⚠️ Enter press error: {e}")
        
        # Wait for response
        await asyncio.sleep(5)
        
        print(f"\n   URL after submit: {page.url}")
        
        # Check for code
        if "code=" in page.url:
            code = page.url.split("code=")[1].split("&")[0]
            print(f"   ✅ Got code: {code}")
            await browser.close()
            return await exchange_code_for_token(code)
        
        # Check if TOTP page
        print("\n5. Checking for TOTP...")
        otp_inputs = await page.query_selector_all('input[name*="otp"], input[id*="otp"], input[name*="totp"]')
        print(f"   Found {len(otp_inputs)} OTP fields")
        
        # Get visible text
        content = await page.content()
        if "otp" in content.lower() or "two-factor" in content.lower():
            print("   ⚠️ TOTP/2FA page detected")
            # Print relevant part
            import re
            relevant = re.findall(r'<input[^>]*>', content)[:10]
            for r in relevant:
                print(f"      {r}")
        
        # Wait more
        await asyncio.sleep(5)
        print(f"\n   Final URL: {page.url}")
        
        if "code=" in page.url:
            code = page.url.split("code=")[1].split("&")[0]
            await browser.close()
            return await exchange_code_for_token(code)
        
        # Try clicking button after all
        print("\n6. Try clicking button...")
        try:
            submit_btn = await page.query_selector('button[type="submit"]')
            if submit_btn:
                await submit_btn.click()
                await asyncio.sleep(5)
                print(f"   After button click: {page.url}")
        except Exception as e:
            print(f"   Button click error: {e}")
        
        await browser.close()
    
    return None

if __name__ == "__main__":
    result = asyncio.run(run())
    if result:
        print("\n" + "=" * 60)
        print("SUCCESS!")
        print(f"Token: {result.get('token')}")
    else:
        print("\n❌ Failed")
        sys.exit(1)