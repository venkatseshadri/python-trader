#!/usr/bin/env python3
"""
Simple WebSocket Test - Verify Shoonya WebSocket works with real stock price updates.

Usage:
    python3 test_websocket_simple.py

What it does:
    1. Connects to Shoonya API
    2. Opens WebSocket connection
    3. Subscribes to BANKBARODA-EQ (or chosen stock)
    4. Receives live price updates every tick
    5. Logs: timestamp, price, volume, bid-ask
    6. Runs for 10 minutes or until user stops (Ctrl+C)

Expected output:
    [09:35:45.123] BANKBARODA-EQ | LTP: ₹315.75 | Vol: 125000 | Chg: +0.25%
    [09:35:46.456] BANKBARODA-EQ | LTP: ₹315.80 | Vol: 125500 | Chg: +0.30%
    ...
"""

import sys
import os
import time
import yaml
from datetime import datetime

# Add parent dir to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    # Add ShoonyaApi-py to path
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'ShoonyaApi-py'))
    from api_helper import ShoonyaApiPy
except ImportError as e:
    print(f"❌ Failed to import ShoonyaApi: {e}")
    print("   Ensure you're in /home/trading_ceo/projects/python-trader/")
    sys.exit(1)

# Global state
socket_opened = False
price_updates = []
order_updates = []

def event_handler_quote_update(message):
    """Called every time a price update arrives"""
    global price_updates

    try:
        # Message fields from WebSocket
        exchange = message.get('e', 'NSE')
        token = message.get('tk', '?')
        ltp = float(message.get('lp', 0))
        pct_change = message.get('pc', 0)
        volume = message.get('v', 0)
        bid = message.get('bid', 'N/A')
        ask = message.get('ask', 'N/A')

        # Timestamp
        ts = datetime.now().strftime('%H:%M:%S.%f')[:-3]

        # Log
        update_str = f"[{ts}] {exchange}|{token} | LTP: ₹{ltp:.2f} | Vol: {volume} | Chg: {pct_change}"
        print(update_str)

        # Store for analysis
        price_updates.append({
            'timestamp': ts,
            'exchange': exchange,
            'token': token,
            'ltp': ltp,
            'volume': volume,
            'pct_change': pct_change,
            'bid': bid,
            'ask': ask,
            'raw_message': message
        })

    except Exception as e:
        print(f"❌ Error in price callback: {e}")

def event_handler_order_update(message):
    """Called when order status changes"""
    global order_updates

    try:
        order_id = message.get('norenordno', '?')
        status = message.get('ordstatus', '?')

        ts = datetime.now().strftime('%H:%M:%S.%f')[:-3]
        print(f"[{ts}] ORDER UPDATE: {order_id} → {status}")

        order_updates.append({
            'timestamp': ts,
            'order_id': order_id,
            'status': status,
            'raw_message': message
        })

    except Exception as e:
        print(f"❌ Error in order callback: {e}")

def on_websocket_open():
    """Called when WebSocket connection opens"""
    global socket_opened
    socket_opened = True

    print("✅ WebSocket connected!")
    print("📡 Subscribing to BANKBARODA-EQ...")

    # Subscribe to a single stock
    # Format: 'EXCHANGE|TOKEN' or just symbol name
    api.subscribe('NSE|2885')  # BANKBARODA-EQ token

    print("✅ Subscribed! Waiting for price updates...")

def main():
    global socket_opened, api

    print("=" * 80)
    print("🚀 SHOONYA WEBSOCKET TEST")
    print("=" * 80)
    print()
    print("📌 What this test does:")
    print("   1. Connects to Shoonya API")
    print("   2. Opens WebSocket connection")
    print("   3. Subscribes to BANKBARODA-EQ")
    print("   4. Receives live price updates")
    print("   5. Logs each tick with timestamp and price")
    print()
    print("⏰ Runs for 10 minutes or until you press Ctrl+C")
    print()

    # Load credentials
    print("🔐 Loading credentials...")

    # Try OAuth credentials first
    cred_file = 'Shoonya_oAuthAPI-py/cred.yml'
    try:
        with open(cred_file) as f:
            cred = yaml.safe_load(f)
        print(f"   ✅ Loaded OAuth credentials from {cred_file}")
        use_oauth = True
    except FileNotFoundError:
        # Fall back to regular credentials
        cred_file = 'ShoonyaApi-py/cred.yml'
        try:
            with open(cred_file) as f:
                cred = yaml.safe_load(f)
            print(f"   ✅ Loaded regular credentials from {cred_file}")
            use_oauth = False
        except FileNotFoundError:
            print(f"   ❌ No credentials file found")
            sys.exit(1)

    # Initialize API
    print("\n🔌 Initializing Shoonya API...")
    api = ShoonyaApiPy()

    # Login
    print("🔐 Authenticating...")
    try:
        if use_oauth and 'Access_token' in cred:
            # OAuth method
            print("   Using OAuth authentication...")
            ret = api.set_session(
                userid=cred['UID'],
                accesstoken=cred['Access_token']
            )
            if ret:
                print(f"   ✅ Authenticated as {cred['UID']}")
            else:
                print(f"   ❌ OAuth session failed")
                sys.exit(1)
        else:
            # Regular login
            print("   Using regular authentication...")
            ret = api.login(
                userid=cred['user'],
                password=cred['pwd'],
                twoFA=cred.get('factor2'),
                vendor_code=cred.get('vc', 'shoonya'),
                api_secret=cred.get('apikey', 'shoonya'),
                imei=cred.get('imei', 'web')
            )

            if ret is None or ret.get('status') != 'Ok':
                print(f"   ❌ Login failed: {ret}")
                sys.exit(1)

            print(f"   ✅ Logged in")

    except Exception as e:
        print(f"   ❌ Authentication error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    # Start WebSocket
    print("\n🔌 Starting WebSocket...")
    try:
        # Check if WebSocket is available
        print(f"   API object: {api}")
        print(f"   API broker: {api.broker if hasattr(api, 'broker') else 'N/A'}")

        ret = api.start_websocket(
            order_update_callback=event_handler_order_update,
            subscribe_callback=event_handler_quote_update,
            socket_open_callback=on_websocket_open
        )
        print(f"   WebSocket start result: {ret}")

        if ret is None:
            print("   ⚠️  WebSocket returned None (might be connecting in background)")
    except Exception as e:
        print(f"   ❌ WebSocket error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    # Wait for WebSocket to open
    print("\n⏳ Waiting for WebSocket to open...")
    timeout = 10
    start_time = time.time()
    while not socket_opened and (time.time() - start_time) < timeout:
        time.sleep(0.1)

    if not socket_opened:
        print("   ❌ WebSocket did not open within 10 seconds")
        sys.exit(1)

    print("   ✅ WebSocket opened!")

    # Monitor for 10 minutes (or until Ctrl+C)
    print("\n" + "=" * 80)
    print("📊 PRICE UPDATES")
    print("=" * 80)
    print()

    run_duration = 600  # 10 minutes in seconds
    start_time = time.time()

    try:
        while (time.time() - start_time) < run_duration:
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\n\n⛔ Stopped by user (Ctrl+C)")

    # Summary
    print("\n" + "=" * 80)
    print("📈 TEST SUMMARY")
    print("=" * 80)
    print(f"\n✅ WebSocket Status: {'OPEN' if socket_opened else 'CLOSED'}")
    print(f"📊 Price Updates Received: {len(price_updates)}")
    print(f"📋 Order Updates Received: {len(order_updates)}")

    if price_updates:
        print(f"\n📌 First Update:")
        first = price_updates[0]
        print(f"   Time: {first['timestamp']}")
        print(f"   Symbol: {first['exchange']}|{first['token']}")
        print(f"   Price: ₹{first['ltp']:.2f}")
        print(f"   Volume: {first['volume']}")

        print(f"\n📌 Latest Update:")
        last = price_updates[-1]
        print(f"   Time: {last['timestamp']}")
        print(f"   Symbol: {last['exchange']}|{last['token']}")
        print(f"   Price: ₹{last['ltp']:.2f}")
        print(f"   Volume: {last['volume']}")

        print(f"\n📊 Price Range:")
        prices = [u['ltp'] for u in price_updates]
        print(f"   High: ₹{max(prices):.2f}")
        print(f"   Low: ₹{min(prices):.2f}")
        print(f"   Change: ₹{max(prices) - min(prices):.2f}")
    else:
        print("\n⚠️  No price updates received!")
        print("   Check: Market hours? Correct symbol? Credentials valid?")

    # Close WebSocket
    print("\n🔌 Closing WebSocket...")
    try:
        api.close_websocket()
        print("   ✅ WebSocket closed")
    except Exception as e:
        print(f"   ⚠️  Error closing: {e}")

    print("\n" + "=" * 80)
    print("✅ TEST COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    main()
