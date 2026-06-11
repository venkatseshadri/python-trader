#!/usr/bin/env python3
"""
Comprehensive TP Series Test - Equities, Futures, and Commodities

Tests get_time_price_series() API across all asset classes:
1. NSE Equities (BANKBARODA-EQ)
2. NSE Futures (NIFTY 50 futures, Bank Nifty futures)
3. MCX Commodities (Crude Oil, Gold - for Kurma)

Usage:
    python3 test_tpseries_comprehensive.py
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'ShoonyaApi-py'))

from api_helper import ShoonyaApiPy
import yaml
import datetime
import pytz

def test_tpseries(api, exchange, token, symbol_name, interval=1):
    """Test TP Series for a given exchange/token"""

    ist = pytz.timezone('Asia/Kolkata')
    now_ist = datetime.datetime.now(tz=ist)

    # Get last business day
    lastBusDay = now_ist - datetime.timedelta(days=1)
    while lastBusDay.weekday() >= 5:
        lastBusDay = lastBusDay - datetime.timedelta(days=1)

    start_dt = lastBusDay.replace(hour=9, minute=15, second=0, microsecond=0)
    end_dt = lastBusDay.replace(hour=15, minute=30, second=0, microsecond=0)

    print(f"\n{'='*70}")
    print(f"📊 {exchange:6} | {symbol_name:20} | Token: {token}")
    print(f"{'='*70}")
    print(f"   Date: {start_dt.date()}")
    print(f"   Time: {start_dt.strftime('%H:%M')} - {end_dt.strftime('%H:%M')} IST")
    print(f"   Interval: {interval} minute(s)")

    try:
        ret = api.get_time_price_series(
            exchange=exchange,
            token=token,
            starttime=int(start_dt.timestamp()),
            endtime=int(end_dt.timestamp()),
            interval=interval
        )

        if ret and len(ret) > 0:
            print(f"\n   ✅ SUCCESS: Retrieved {len(ret)} candles")

            # Display first 5 candles
            print(f"\n   {'Time':<20} {'Open':>10} {'High':>10} {'Low':>10} {'Close':>10} {'Vol':>10}")
            print(f"   {'-'*70}")

            for candle in ret[:5]:
                time_str = candle['time']
                o = float(candle['into'])
                h = float(candle['inth'])
                l = float(candle['intl'])
                c = float(candle['intc'])
                v = candle.get('intv', 0)
                print(f"   {time_str:<20} {o:>10.2f} {h:>10.2f} {l:>10.2f} {c:>10.2f} {v:>10}")

            if len(ret) > 5:
                print(f"   ... and {len(ret) - 5} more candles")

            # Stats
            closes = [float(c['intc']) for c in ret]
            opens = [float(c['into']) for c in ret]
            high = max(closes)
            low = min(closes)
            change = ((closes[-1] / opens[0]) - 1) * 100

            print(f"\n   📈 Stats: High ₹{high:.2f} | Low ₹{low:.2f} | Change {change:+.2f}%")
            return True
        else:
            print(f"   ⚠️  No data returned (might be outside market hours or invalid token)")
            return False

    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def main():
    print("\n" + "="*70)
    print("🚀 COMPREHENSIVE TP SERIES TEST")
    print("   Testing Equities, Futures, and Commodities")
    print("="*70)

    # Load OAuth credentials
    print("\n🔐 Loading credentials...")
    with open('Shoonya_oAuthAPI-py/cred.yml') as f:
        cred = yaml.safe_load(f)

    api = ShoonyaApiPy()
    ret = api.set_session(userid=cred['UID'], accesstoken=cred['Access_token'])

    if not ret:
        print("❌ Authentication failed")
        sys.exit(1)

    print(f"✅ Authenticated: {cred['UID']}")

    # Test data structure:
    # (exchange, token, symbol_name, interval)
    tests = [
        # === NSE EQUITIES ===
        ('NSE', '2885', 'BANKBARODA-EQ', 1),
        ('NSE', '7329', 'IOC-EQ', 1),
        ('NSE', '11630', 'DLF-EQ', 1),

        # === NSE FUTURES (Stock Futures - for Varaha Strategy B) ===
        # Note: Futures tokens are different from equity tokens
        # Format: SYMBOL-FUT for current month
        ('NFO', '99926009', 'NIFTY 50 Futures', 5),
        ('NFO', '99926015', 'BANKNIFTY Futures', 5),

        # === MCX COMMODITIES (for Kurma) ===
        ('MCX', '488291', 'CRUDE OIL (CRUDEOILM)', 5),
        ('MCX', '487819', 'GOLD (GOLDM)', 5),
        ('MCX', '488506', 'NATURAL GAS (NATGASM)', 5),
    ]

    results = {}

    for exchange, token, symbol_name, interval in tests:
        success = test_tpseries(api, exchange, token, symbol_name, interval)
        results[symbol_name] = success

    # Summary
    print("\n\n" + "="*70)
    print("📋 SUMMARY")
    print("="*70)

    categories = {
        'NSE Equities': ['BANKBARODA-EQ', 'IOC-EQ', 'DLF-EQ'],
        'NSE Futures': ['NIFTY 50 Futures', 'BANKNIFTY Futures'],
        'MCX Commodities': ['CRUDE OIL (CRUDEOILM)', 'GOLD (GOLDM)', 'NATURAL GAS (NATGASM)']
    }

    for category, symbols in categories.items():
        print(f"\n{category}:")
        for symbol in symbols:
            status = "✅" if results.get(symbol, False) else "❌"
            print(f"  {status} {symbol}")

    # Overall result
    passed = sum(1 for v in results.values() if v)
    total = len(results)

    print(f"\n{'='*70}")
    if passed == total:
        print(f"✅ ALL TESTS PASSED ({passed}/{total})")
        print("\n   TP Series API works across all asset classes:")
        print("   ✓ NSE Equities (Varaha screening)")
        print("   ✓ NSE Futures (Varaha Strategy B)")
        print("   ✓ MCX Commodities (Kurma trading)")
    else:
        print(f"⚠️  PARTIAL SUCCESS ({passed}/{total} passed)")
        print("\n   Note: Some tokens may have invalid or no data")
        print("   This is normal outside market hours")

    print("="*70)

if __name__ == "__main__":
    main()
