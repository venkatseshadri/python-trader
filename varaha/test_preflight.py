#!/usr/bin/env python3
"""
Pre-Flight Diagnostic Test — Varaha Data Capture
================================================
Verifies all data sources (yfinance + broker) return valid, non-corrupt data
before market open. Runs every component of the capture pipeline.

Usage:
    python3 varaha/test_preflight.py
    python3 varaha/test_preflight.py --index SENSEX
"""

import sys, os, json
from pathlib import Path
from datetime import datetime, timedelta

PROJECT_ROOT = Path('/home/trading_ceo/python-trader')
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / 'varaha'))

import numpy as np
import pandas as pd

RESULTS = {}
WARNINGS = []
SHOONYA_API = None

def ok(name, detail=""):
    RESULTS[name] = ("PASS", detail)
    print(f"  ✅ {name}" + (f" — {detail}" if detail else ""))

def warn(name, detail=""):
    RESULTS[name] = ("WARN", detail)
    WARNINGS.append(f"{name}: {detail}")
    print(f"  ⚠️  {name} — {detail}")

def fail(name, detail=""):
    RESULTS[name] = ("FAIL", detail)
    print(f"  ❌ {name} — {detail}")


# =========================================================================
# 1. YFINANCE — Spot, VIX, Open, PrevClose
# =========================================================================
def test_yfinance_nifty():
    print("\n--- YFINANCE: NIFTY (^NSEI) ---")
    import yfinance as yf

    tk = yf.Ticker('^NSEI')

    # 1a. Info (open, prev_close)
    info = tk.info
    prev_close = info.get('previousClose')
    market_open = info.get('regularMarketOpen')
    print(f"     prevClose={prev_close}, marketOpen={market_open}")
    if prev_close is None or prev_close <= 0:
        fail("NIFTY prev_close", f"got {prev_close}")
    else:
        ok("NIFTY prev_close", f"{prev_close:,.0f}")

    if market_open is None:
        warn("NIFTY open", "None (market closed — ok, will refresh at 9:17)")
    elif market_open <= 0:
        fail("NIFTY open", f"got {market_open}")
    else:
        ok("NIFTY open", f"{market_open:,.0f}")

    # 1b. History (spot price from last trading day)
    hist = tk.history(period="5d", interval="1d")
    if hist.empty:
        fail("NIFTY history", "empty (5d/1d)")
    else:
        last_close = hist['Close'].iloc[-1]
        if pd.isna(last_close) or last_close <= 0:
            fail("NIFTY spot (history)", f"got {last_close}")
        else:
            ok("NIFTY spot (5d hist)", f"{last_close:,.0f}")

    # 1c. 1m history (will be empty on Sunday — warn)
    hist_1m = tk.history(period="1d", interval="1m")
    if hist_1m.empty:
        warn("NIFTY 1m history", "empty on Sunday (expected, will work Mon)")
    else:
        val = float(hist_1m['Close'].iloc[-1])
        if val > 0:
            ok("NIFTY spot (1m hist)", f"{val:,.0f}")
        else:
            fail("NIFTY spot (1m hist)", f"got {val}")

    # 1d. Year high/low (sanity check on data quality)
    yr_high = info.get('fiftyTwoWeekHigh', 0)
    yr_low = info.get('fiftyTwoWeekLow', 0)
    if yr_high > yr_low > 0:
        ok("NIFTY range", f"52w: {yr_low:,.0f} – {yr_high:,.0f}")
    else:
        fail("NIFTY 52w range", f"high={yr_high}, low={yr_low}")


def test_yfinance_sensex():
    print("\n--- YFINANCE: SENSEX (^BSESN) ---")
    import yfinance as yf

    tk = yf.Ticker('^BSESN')

    info = tk.info
    prev_close = info.get('previousClose')
    if prev_close is None or prev_close <= 0:
        fail("SENSEX prev_close", f"got {prev_close}")
    else:
        ok("SENSEX prev_close", f"{prev_close:,.0f}")

    hist = tk.history(period="5d", interval="1d")
    if hist.empty:
        fail("SENSEX history", "empty")
    else:
        last_close = hist['Close'].iloc[-1]
        if pd.isna(last_close) or last_close <= 0:
            fail("SENSEX spot", f"got {last_close}")
        else:
            ok("SENSEX spot (5d)", f"{last_close:,.0f}")

    hist_1m = tk.history(period="1d", interval="1m")
    if hist_1m.empty:
        warn("SENSEX 1m history", "empty (Sunday — expected)")


def test_yfinance_vix():
    print("\n--- YFINANCE: INDIA VIX (^INDIAVIX) ---")
    import yfinance as yf

    tk = yf.Ticker('^INDIAVIX')
    hist = tk.history(period="5d", interval="1d")
    if hist.empty:
        fail("INDIA VIX", "empty")
    else:
        last_close = hist['Close'].iloc[-1]
        if pd.isna(last_close) or last_close <= 0:
            fail("INDIA VIX", f"got {last_close}")
        else:
            ok("INDIA VIX", f"{last_close:,.2f}")

    info = tk.info
    prev_close = info.get('previousClose')
    if prev_close and prev_close > 0:
        ok("VIX prev_close", f"{prev_close:,.2f}")
    elif prev_close is not None:
        warn("VIX prev_close", f"value={prev_close}")


# =========================================================================
# 2. BROKER (SHOONYA) — Token, Spot, Option Chain
# =========================================================================
def test_shoonya_token():
    global SHOONYA_API
    print("\n--- BROKER: Shoonya Token ---")
    import yaml
    sys.path.insert(0, str(PROJECT_ROOT / 'Shoonya_oAuthAPI-py'))
    from api_helper import NorenApiPy

    cred_path = PROJECT_ROOT / 'Shoonya_oAuthAPI-py' / 'cred.yml'
    if not cred_path.exists():
        fail("Shoonya cred.yml", "not found")
    else:
        with open(cred_path) as f:
            cred = yaml.safe_load(f)

        api = NorenApiPy()
        api.injectOAuthHeader(cred['Access_token'], cred['UID'], cred['Account_ID'])

        limits = api.get_limits()
        if limits.get('stat') != 'Ok':
            fail("Shoonya limits", limits.get('emsg', str(limits)))
        else:
            cash = float(limits.get('cash', 0))
            collateral = float(limits.get('collateral', 0))
            ok("Shoonya session", f"cash=₹{cash:,.0f}, collateral=₹{collateral:,.0f}")
            SHOONYA_API = api


def test_shoonya_search():
    global SHOONYA_API
    print("\n--- BROKER: Option Chain Search ---")
    if SHOONYA_API is None:
        fail("Shoonya option search", "no API")
        return

    # NIFTY options
    result = SHOONYA_API.searchscrip('NFO', 'NIFTY')
    if not result or result.get('stat') != 'Ok':
        fail("NFO NIFTY search", str(result))
        return

    values = result['values']
    n_ce = sum(1 for v in values if v.get('optt') == 'CE')
    n_pe = sum(1 for v in values if v.get('optt') == 'PE')
    n_weekly = sum(1 for v in values if v.get('weekly') == 'W1')
    ok("NFO NIFTY chain", f"{len(values)} contracts ({n_ce}CE/{n_pe}PE, {n_weekly} weekly)")

    # Spot price from broker
    spot_result = SHOONYA_API.searchscrip('NSE', 'NIFTY')
    if spot_result and spot_result.get('stat') == 'Ok':
        token = spot_result['values'][0]['token']
        q = SHOONYA_API.get_quotes('NSE', token)
        if q and q.get('lp'):
            ok("Shoonya NIFTY spot", f"{float(q['lp']):,.0f}")
        elif q:
            warn("Shoonya NIFTY spot", f"no LTP (market closed): {q.get('emsg', q)}")
        else:
            warn("Shoonya NIFTY spot", "no quote data")
    else:
        warn("Shoonya NIFTY spot", "searchscrip failed — market closed?")

    # SENSEX options
    result_bs = SHOONYA_API.searchscrip('BFO', 'SENSEX')
    if result_bs and result_bs.get('stat') == 'Ok':
        n_sx = len(result_bs['values'])
        ok("BFO SENSEX chain", f"{n_sx} contracts")
    else:
        warn("BFO SENSEX chain", "no results (may need different symbol)")


# =========================================================================
# 3. TALIB — Indicator Computation
# =========================================================================
def test_talib():
    print("\n--- TALIB: Indicator Computation ---")
    import talib

    talib.set_compatibility(1)

    rng = np.random.RandomState(42)
    closes = 22500 + np.cumsum(rng.randn(100) * 15)
    highs = closes + np.abs(rng.randn(100) * 20)
    lows = closes - np.abs(rng.randn(100) * 20)

    ema5 = talib.EMA(closes, 5)
    ema20 = talib.EMA(closes, 20)
    ema50 = talib.EMA(closes, 50)
    adx = talib.ADX(highs, lows, closes, 14)
    atr = talib.ATR(highs, lows, closes, 14)
    rsi = talib.RSI(closes, 14)

    checks = [
        ("EMA-5", not np.isnan(ema5[-1]), f"{ema5[-1]:.0f}"),
        ("EMA-20", not np.isnan(ema20[-1]), f"{ema20[-1]:.0f}"),
        ("EMA-50", not np.isnan(ema50[-1]), f"{ema50[-1]:.0f}"),
        ("ADX-14", not np.isnan(adx[-1]), f"{adx[-1]:.1f}"),
        ("ATR-14", not np.isnan(atr[-1]), f"{atr[-1]:.1f}"),
        ("RSI-14", not np.isnan(rsi[-1]), f"{rsi[-1]:.1f}"),
    ]

    all_ok = True
    for name, passed, val in checks:
        if passed:
            ok(f"talib {name}", val)
        else:
            fail(f"talib {name}", "NaN")
            all_ok = False

    # Range sanity
    if not np.isnan(rsi[-1]):
        if 0 <= rsi[-1] <= 100:
            ok("RSI range", f"valid ({rsi[-1]:.0f})")
        else:
            fail("RSI range", f"out of 0-100: {rsi[-1]:.1f}")

    if not np.isnan(atr[-1]):
        if atr[-1] > 0:
            ok("ATR positive", "yes")
        else:
            fail("ATR positive", f"got {atr[-1]:.2f}")

    talib.set_compatibility(0)


# =========================================================================
# 4. DATASOURCE INTEGRATION
# =========================================================================
def test_datasource_flow(index="NIFTY"):
    print(f"\n--- DataSource Integration ({index}) ---")
    from data_capture_v3_duckdb import DataSource, IndicatorBuffer, get_expiry_info, build_strike_grid

    ds = DataSource(use_broker=True, index=index)

    # get_spot
    spot_val, spot_src = ds.get_spot()
    if spot_val and spot_val > 0:
        ok(f"{index} spot", f"{spot_val:,.0f} (src={spot_src})")
    else:
        warn(f"{index} spot", f"None or zero (src={spot_src}) — market closed")

    # get_vix
    vix_val, vix_src = ds.get_vix()
    if vix_val and vix_val > 0:
        ok(f"{index} VIX", f"{vix_val:,.2f} (src={vix_src})")
    else:
        warn(f"{index} VIX", f"None or zero (src={vix_src}) — sleep?")

    # get_open_prev_close
    op, pc = ds.get_open_prev_close()
    if pc and pc > 0:
        ok(f"{index} prev_close", f"{pc:,.0f}")
    else:
        warn(f"{index} prev_close", "None")

    # Indicator buffer
    buf = IndicatorBuffer()
    for i in range(60):
        price = (spot_val or 22500) + np.random.randn() * 5
        buf.append(price, price + 10, price - 10, price)

    ind = buf.compute_indicators()
    indicator_ready = sum(1 for v in ind.values() if v is not None)
    ok(f"{index} indicators", f"{indicator_ready}/{len(ind)} computed (warmup={len(buf.buf)} bars)")

    # ATM and strike grid
    if spot_val and spot_val > 0:
        step = ds.cfg['strike_step']
        atm = int(round(spot_val / step) * step)
        grid = build_strike_grid(atm, step)
        ok(f"{index} ATM/strike", f"ATM={atm}, grid=[{grid[0]}…{grid[-1]}] ({len(grid)} strikes)")

    # Option quote test (single contract)
    if ds.connected and spot_val:
        expiries = get_expiry_info()
        atm_strike = int(round(spot_val / 50) * 50) if index == 'NIFTY' else int(round(spot_val / 100) * 100)
        quote, q_src = ds.get_option_quote(expiries['weekly'], atm_strike, 'CE')
        if quote and quote.get('ltp', 0) > 0:
            ok(f"{index} option (CE ATM)", f"ltp={quote['ltp']:.2f}, oi={quote['oi']}, vol={quote['volume']}")
        else:
            warn(f"{index} option (CE ATM)", f"no data (src={q_src} — market closed)")


# =========================================================================
# 5. DUCKDB FULL PIPELINE
# =========================================================================
def test_full_pipeline():
    print("\n--- Full Capture Pipeline (DuckDB) ---")
    import duckdb, tempfile
    from data_capture_v3_duckdb import init_schema, capture_once, DataSource, IndicatorBuffer

    path = tempfile.mktemp(suffix='.duckdb')
    errors = []

    try:
        db = duckdb.connect(path)
        init_schema(db)

        for index_name in ['NIFTY', 'SENSEX']:
            ds = DataSource(use_broker=True, index=index_name)
            buf = IndicatorBuffer()
            for _ in range(30):
                price = 22500 + np.random.randn() * 20 if index_name == 'NIFTY' \
                        else 74000 + np.random.randn() * 50
                buf.append(price, price + 20, price - 20, price)

            snap, _ = capture_once(db, ds, buf, False)

            row = db.execute(f"""
                SELECT index_name, nifty_spot, atm_strike, data_source, buffer_bars,
                       ema_5, adx, rsi, supertrend_direction
                FROM market_data WHERE index_name = '{index_name}'
            """).fetchone()

            if row:
                spot_str = f"{row[1]:,.0f}" if row[1] else "None"
                ok(f"{index_name} pipeline", f"spot={spot_str} src={row[3]} bars={row[4]}")
            else:
                fail(f"{index_name} pipeline", "no row written")

        # Verify cross-index coexistence
        counts = db.execute("SELECT index_name, COUNT(*) FROM market_data GROUP BY index_name").fetchall()
        count_dict = {r[0]: r[1] for r in counts}
        if count_dict.get('NIFTY') == 1 and count_dict.get('SENSEX') == 1:
            ok("Dual-index DB", f"NIFTY={count_dict['NIFTY']}, SENSEX={count_dict['SENSEX']}")
        else:
            fail("Dual-index DB", f"counts: {count_dict}")

        db.close()
    except Exception as e:
        fail("Full pipeline", str(e))
        import traceback
        traceback.print_exc()
    finally:
        try:
            os.unlink(path)
        except:
            pass


# =========================================================================
# MAIN
# =========================================================================
def main():
    print("=" * 60)
    print("VARAHA PRE-FLIGHT DIAGNOSTIC")
    print(f"Time: {datetime.now().isoformat()}")
    print(f"Day:  {datetime.now().strftime('%A')}")
    print("=" * 60)

    # Disable yfinance noise
    import logging
    logging.getLogger('yfinance').setLevel(logging.CRITICAL)
    logging.getLogger('peewee').setLevel(logging.CRITICAL)

    # 1. yfinance
    test_yfinance_nifty()
    test_yfinance_sensex()
    test_yfinance_vix()

    # 2. Broker
    test_shoonya_token()
    test_shoonya_search()

    # 3. talib
    test_talib()

    # 4. DataSource integration (both indices)
    test_datasource_flow("NIFTY")
    test_datasource_flow("SENSEX")

    # 5. Full DuckDB pipeline
    test_full_pipeline()

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    passes = sum(1 for r in RESULTS.values() if r[0] == "PASS")
    fails = sum(1 for r in RESULTS.values() if r[0] == "FAIL")
    warns = sum(1 for r in RESULTS.values() if r[0] == "WARN")

    for status in ["FAIL", "WARN", "PASS"]:
        for name, (s, detail) in RESULTS.items():
            if s == status:
                icon = {"PASS": "✅", "WARN": "⚠️", "FAIL": "❌"}[s]
                print(f"  {icon} {name}: {detail}")

    print(f"\n  Total: {passes} pass, {warns} warn, {fails} fail")

    if fails > 0:
        print("\n⚠️  FAILURES FOUND — fix before Monday!")
        return 1
    elif warns > 0:
        print("\n⚠️  Warnings exist (expected on Sunday). Should resolve on Monday.")
        return 0
    else:
        print("\n✅ All checks pass. Ready for Monday!")
        return 0


if __name__ == "__main__":
    sys.exit(main())
