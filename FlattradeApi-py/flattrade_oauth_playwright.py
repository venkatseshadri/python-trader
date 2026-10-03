#!/usr/bin/env python3
"""
Flattrade OAuth Automation using Playwright
Alternative to Selenium - works better with snap chromium
"""

import asyncio
import hashlib
import json
import sys
from playwright.async_api import async_playwright

# Config
API_KEY = "37d30474def84eb1a0666f1dc2bc0e4f"
API_SECRET = "2026.bdee1cd79f924959a5c67b4151a16169298d518fc2767dc2"
USER_ID = "FT055702"
PASSWORD = "Taknev80$$$$"

def generate_hash(api_key, request_token, api_secret):
    return hashlib.sha256(f"{api_key}{request_token}{api_secret}".encode()).hexdigest()

async def exchange_code_for_token(code):
    """Exchange authorization code for API token"""
    hashed_secret = generate_hash(API_KEY, code, API_SECRET)
    
    payload = {
        "api_key": API_KEY,
        "request_code": code,
        "api_secret": hashed_secret
    }
    
    import requests
    try:
        response = requests.post(
            "https://authapi.flattrade.in/trade/apitoken",
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        print(f"Token exchange response: {response.status_code}")
        print(f"Response body: {response.text}")
        
        if response.status_code == 200:
            data = response.json()
            if data.get("stat") == "Ok":
                return {
                    "client": data.get("client"),
                    "token": data.get("token"),
                    "message": data.get("emsg", "")
                }
        return None
    except Exception as e:
        print(f"Exception: {e}")
        return None

async def run():
    print("=" * 60)
    print("Flattrade OAuth via Playwright")
    print("=" * 60)
    
    auth_url = f"https://auth.flattrade.in/?app_key={API_KEY}"
    print(f"\n1. Opening: {auth_url}")
    
    async with async_playwright() as p:
        # Launch browser (try chromium)
        try:
            browser = await p.chromium.launch(
                headless=True,
                args=[
                    '--no-sandbox',
                    '--disable-dev-shm-usage',
                    '--disable-gpu'
                ]
            )
        except Exception as e:
            print(f"Failed to launch chromium: {e}")
            # Try with different args
            browser = await p.chromium.launch(
                headless=True,
                executable_path='/usr/bin/chromium-browser'
            )
        
        context = await browser.new_context()
        page = await context.new_page()
        
        # Navigate to auth URL
        await page.goto(auth_url)
        await asyncio.sleep(3)
        
        current_url = page.url
        print(f"   Current URL: {current_url}")
        
        # Check if already redirected with code
        if "code=" in current_url:
            code = current_url.split("code=")[1].split("&")[0]
            print(f"   ✅ Auth code received: {code}")
            await browser.close()
            return await exchange_code_for_token(code)
        
        # Need to login
        print("\n2. Logging in...")
        
        # Try to find and fill username
        try:
            # Common username field selectors
            for selector in ['#username', 'input[name="user_id"]', 'input[id="user_id"]', 'input[type="text"]']:
                try:
                    await page.wait_for_selector(selector, timeout=3000)
                    await page.fill(selector, USER_ID)
                    print(f"   ✅ Filled username ({selector})")
                    break
                except:
                    continue
        except Exception as e:
            print(f"   ⚠️ Username: {e}")
        
        # Fill password
        try:
            for selector in ['#password', 'input[name="password"]', 'input[type="password"]']:
                try:
                    await page.wait_for_selector(selector, timeout=3000)
                    await page.fill(selector, PASSWORD)
                    print(f"   ✅ Filled password ({selector})")
                    break
                except:
                    continue
        except Exception as e:
            print(f"   ⚠️ Password: {e}")
        
        # Click submit
        try:
            for selector in ['#submitBtn', 'button[type="submit"]', 'input[type="submit"]', 'button']:
                try:
                    await page.wait_for_selector(selector, timeout=3000)
                    await page.click(selector)
                    print(f"   ✅ Clicked submit ({selector})")
                    break
                except:
                    continue
        except Exception as e:
            print(f"   ⚠️ Submit: {e}")
        
        # Wait for redirect
        await asyncio.sleep(5)
        
        current_url = page.url
        print(f"   URL after login: {current_url}")
        
        # Check for TOTP
        if "totp" in current_url.lower() or "otp" in current_url.lower():
            print("\n3. TOTP required - checking page content...")
            # Get page content to see what fields are available
            content = await page.content()
            print(f"   Page has: {len(content)} chars")
            
            # Try TOTP field
            try:
                for selector in ['#otp', 'input[name="otp"]', 'input[id="totp"]']:
                    try:
                        # Can't auto-generate TOTP - need manual
                        await page.wait_for_selector(selector, timeout=3000)
                        print(f"   ⚠️ Found TOTP field: {selector}")
                        print("   Please enter TOTP manually in another terminal")
                        # Keep browser open for manual
                        input("   Press Enter after entering TOTP...")
                    except:
                        continue
            except:
                pass
        
        # Check final URL
        await asyncio.sleep(3)
        current_url = page.url
        print(f"   Final URL: {current_url}")
        
        if "code=" in current_url:
            code = current_url.split("code=")[1].split("&")[0]
            print(f"   ✅ Auth code: {code}")
            await browser.close()
            return await exchange_code_for_token(code)
        else:
            print(f"   ❌ No code in URL")
            # Get title for debugging
            title = await page.title()
            print(f"   Page title: {title}")
            await browser.close()
    
    return None

if __name__ == "__main__":
    result = asyncio.run(run())
    if result:
        print("\n" + "=" * 60)
        print("SUCCESS!")
        print(f"Client ID: {result.get('client')}")
        print(f"Token: {result.get('token')}")
        print("=" * 60)
    else:
        print("\n❌ Failed to get token")
        sys.exit(1)