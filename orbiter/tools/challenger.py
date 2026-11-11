#!/usr/bin/env python3
"""
CHALLENGER - Opening Range Breakout (ORB) Scanner
For Nifty 50 F&O Stocks

- ORB Window: 9:15 AM - 9:45 AM (30 min)
- Execution: 10:00 AM IST (after ORB check)
- Breakout Check: 9:55 AM price vs ORB high/low
- Data Source: yfinance
- Output: JSON + Telegram
"""

import json
import os
import sys
import logging
from datetime import datetime, date, time, timedelta
from pathlib import Path
from typing import Optional

# Setup logging first
PROJECT_ROOT = Path(__file__).parent.parent.parent
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("/tmp/challenger.log", mode="a")
    ]
)
logger = logging.getLogger(__name__)

# Config paths
CONFIG_DIR = PROJECT_ROOT / "orbiter" / "config"
DATA_DIR = PROJECT_ROOT / "orbiter" / "data"
INSTRUMENTS_FILE = PROJECT_ROOT / "orbiter" / "strategies" / "nifty_fno_topn_trend" / "instruments.json"
HOLIDAYS_FILE = DATA_DIR / "nfo" / "holidays.json"
REPORTS_DIR = PROJECT_ROOT / "orbiter" / "reports"
TELEGRAM_BOT_TOKEN = "8608054593:AAGDM9-x7TmjMO8Trpn-bPUBqqwQDFv-pcc"
TELEGRAM_CHAT_ID = "8317944043"


def load_json(path: Path) -> dict:
    """Load JSON file."""
    with open(path, "r") as f:
        return json.load(f)


def load_instruments() -> list:
    """Load Nifty 50 F&O instruments."""
    instruments = load_json(INSTRUMENTS_FILE)
    # Filter out indices (keep only stocks)
    return [inst for inst in instruments if inst.get("instrument_type") == "stock"]


def load_holidays() -> list:
    """Load NFO holidays."""
    holidays_data = load_json(HOLIDAYS_FILE)
    year = datetime.now().year
    return holidays_data.get(str(year), [])


def is_trading_day(holidays: list) -> bool:
    """Check if today is a trading day ( skip weekends + NFO holidays )."""
    today = date.today()
    
    # Skip weekends and exchange holidays
    try:
        from market_calendar import is_trading_day
        if not is_trading_day(today, "NSE"):
            logger.info(f"\u26a0\ufe0f Market closed - No trading: {today.strftime('%A')}")
            return False
    except Exception:
        if today.weekday() >= 5:  # Saturday=5, Sunday=6
            logger.info(f"\u26a0\ufe0f Weekend - No trading: {today.strftime('%A')}")
            return False
    
    # Skip NFO holidays
    today_str = today.isoformat()
    if today_str in holidays:
        logger.info(f"⚠️ NFO Holiday - No trading: {today_str}")
        return False
    
    return True


def try_fetch_with_yfinance(symbol: str, max_retries: int = 3) -> Optional[dict]:
    """Fetch OHLC data using yfinance with fallback."""
    try:
        import yfinance as yf
        
        # yfinance uses .NS suffix for NSE stocks
        ticker = yf.Ticker(f"{symbol}.NS")
        
        # Get today's data (intraday)
        data = ticker.history(period="1d", interval="5m")
        
        if data.empty:
            return None
        
        # Convert to dict
        ohlc = {
            "open": data["Open"].iloc[0],
            "high": data["High"].max(),
            "low": data["Low"].min(),
            "close": data["Close"].iloc[-1],
            "volume": data["Volume"].sum(),
            "data": data
        }
        return ohlc
        
    except Exception as e:
        logger.warning(f"yfinance error for {symbol}: {e}")
        return None


def calculate_orb(symbol: str) -> dict:
    """
    Calculate Opening Range Breakout for a symbol.
    
    ORB Window: 9:15 AM - 9:45 AM IST
    Breakout Check: 9:55 AM price
    
    Returns:
    {
        "symbol": "TCS",
        "direction": "BULLISH" | "BEARISH" | "NONE",
        "distance_percent": 2.3,
        "orb_high": 4250,
        "orb_low": 4200,
        "price_at_check": 4260,
        "status": "SUCCESS" | "ERROR"
    }
    """
    try:
        data = try_fetch_with_yfinance(symbol)
        
        if data is None or data.get("data") is None:
            return {
                "symbol": symbol,
                "direction": "NONE",
                "distance_percent": 0,
                "status": "ERROR",
                "error": "No data"
            }
        
        df = data["data"]
        
        # yfinance returns timezone-aware datetime index (e.g., 2026-04-02 09:15:00+05:30)
        # Convert to timezone-naive for consistent comparison
        # Use .tz_localize(None) to remove timezone, or .tz_convert to change
        
        try:
            # Try to make timezone-naive for easier comparison
            df.index = df.index.tz_localize(None)
        except:
            pass  # Already naive or can't convert
        
        # Reset index to get datetime as column
        df = df.reset_index()
        
        # Rename the datetime column (could be 'Datetime' or 'Date' or 'index')
        dt_col = df.columns[0]
        
        # Extract time as string for filtering
        df_times = df[dt_col].dt.strftime("%H:%M:%S")
        
        # Filter ORB period (9:15 - 9:45 AM IST)
        orb_mask = (df_times >= "09:15:00") & (df_times <= "09:45:00")
        orb_data = df[orb_mask]
        
        if orb_data.empty:
            return {
                "symbol": symbol,
                "direction": "NONE",
                "distance_percent": 0,
                "status": "ERROR",
                "error": "No ORB data (pre-market)"
            }
        
        # Calculate ORB high/low
        orb_high = orb_data["High"].max()
        orb_low = orb_data["Low"].min()
        
        # Get price at 9:55 AM IST
        check_mask = df_times <= "09:55:00"
        check_data = df[check_mask]
        
        if check_data.empty:
            return {
                "symbol": symbol,
                "direction": "NONE",
                "distance_percent": 0,
                "status": "ERROR",
                "error": "No check time data"
            }
        
        price_at_check = check_data["Close"].iloc[-1]
        
        # Skip if price is 0 or invalid
        if price_at_check <= 0 or orb_high <= 0 or orb_low <= 0:
            return {
                "symbol": symbol,
                "direction": "NONE",
                "distance_percent": 0,
                "status": "ERROR",
                "error": "Invalid price"
            }
        
        # Calculate breakout distance as percentage
        # For BULLISH: price vs ORB high (e.g., 110 vs 100 = 10% move)
        # For BEARISH: price vs ORB low (e.g., 80 vs 90 = 11.1% move)
        distance_from_high = price_at_check - orb_high
        distance_from_low = orb_low - price_at_check
        
        if distance_from_high > 0:
            direction = "BULLISH"
            # Bullish breakout - calculate % above ORB high
            distance_percent = (distance_from_high / orb_high) * 100
        elif distance_from_low > 0:
            direction = "BEARISH"
            # Bearish breakout - calculate % below ORB low
            distance_percent = (distance_from_low / orb_low) * 100
        else:
            direction = "NONE"
            distance_percent = 0
        
        return {
            "symbol": symbol,
            "direction": direction,
            "distance_percent": round(distance_percent, 2),
            "orb_high": round(orb_high, 2),
            "orb_low": round(orb_low, 2),
            "price_at_check": round(price_at_check, 2),
            "status": "SUCCESS"
        }
        
    except Exception as e:
        logger.warning(f"Error calculating ORB for {symbol}: {e}")
        return {
            "symbol": symbol,
            "direction": "NONE",
            "distance_percent": 0,
            "status": "ERROR",
            "error": str(e)
        }


def format_telegram_message(results: list, date_str: str) -> str:
    """Format results for Telegram."""
    # Filter successful breakouts
    bullish = [r for r in results if r.get("direction") == "BULLISH"]
    bearish = [r for r in results if r.get("direction") == "BEARISH"]
    
    # Sort by distance
    bullish_sorted = sorted(bullish, key=lambda x: x.get("distance_percent", 0), reverse=True)
    bearish_sorted = sorted(bearish, key=lambda x: x.get("distance_percent", 0), reverse=True)
    
    # Combine and take top 3
    all_sorted = sorted(bullish_sorted + bearish_sorted, key=lambda x: x.get("distance_percent", 0), reverse=True)[:3]
    
    if not all_sorted:
        msg = f"🔔 CHALLENGER - {date_str}\n\n⚠️ No breakouts detected."
        return msg
    
    # Determine overall direction
    bull_count = sum(1 for r in all_sorted if r.get("direction") == "BULLISH")
    bear_count = sum(1 for r in all_sorted if r.get("direction") == "BEARISH")
    overall = "BULLISH" if bull_count > bear_count else "BEARISH" if bear_count > bull_count else "NEUTRAL"
    
    # Build message
    lines = [
        f"🔔 CHALLENGER - {date_str}",
        f"",
        f"📊 TOP 3 BREAKOUTS:",
        f""
    ]
    
    for i, r in enumerate(all_sorted, 1):
        emoji = "📈" if r.get("direction") == "BULLISH" else "📉"
        direction_text = "Bullish" if r.get("direction") == "BULLISH" else "Bearish"
        lines.append(f"{i}. {r['symbol']:<12} {r['distance_percent']:+.1f}% ({direction_text})")
        lines.append(f"   ORB: {r['orb_low']:.2f} - {r['orb_high']:.2f} | 9:55AM: {r['price_at_check']}")
    
    lines.extend([
        f"",
        f"Direction: {overall}",
        f"Entry: SELL {'PUT' if overall == 'BULLISH' else 'CALL' if overall == 'BEARISH' else 'NONE'}"
    ])
    
    return "\n".join(lines)


def send_telegram_message(message: str) -> bool:
    """Send message to Telegram."""
    import urllib.request
    import urllib.parse
    
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    data = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "Markdown"
    }
    
    try:
        req = urllib.request.Request(
            url,
            data=urllib.parse.urlencode(data).encode("utf-8")
        )
        response = urllib.request.urlopen(req, timeout=10)
        return response.status == 200
    except Exception as e:
        logger.error(f"Telegram send error: {e}")
        return False


def run_scanner():
    """Run the CHALLENGER scanner."""
    logger.info("=" * 50)
    logger.info("🚀 CHALLENGER - ORB Scanner v1.0")
    logger.info("=" * 50)
    
    # Load config
    instruments = load_instruments()
    holidays = load_holidays()
    
    logger.info(f"📋 Loaded {len(instruments)} instruments")
    logger.info(f"📅 Loaded {len(holidays)} holidays for {datetime.now().year}")
    
    # Check trading day
    if not is_trading_day(holidays):
        logger.info("⚠️ Not a trading day - exiting")
        return
    
    # Calculate ORB for each stock
    results = []
    symbols = [inst["symbol"] for inst in instruments]
    
    logger.info(f"🔍 Scanning {len(symbols)} stocks...")
    
    for symbol in symbols:
        result = calculate_orb(symbol)
        if result.get("status") == "SUCCESS":
            results.append(result)
            logger.debug(f"  {symbol}: {result.get('direction')} {result.get('distance_percent'):+.1f}%")
    
    # Sort by distance
    results = sorted(results, key=lambda x: x.get("distance_percent", 0), reverse=True)
    
    # Get top 3
    top3 = results[:3]
    
    # Date string
    date_str = datetime.now().strftime("%b %d, %Y")
    
    # Save report
    report = {
        "date": date_str,
        "timestamp": datetime.now().isoformat(),
        "total_scanned": len(symbols),
        "total_results": len(results),
        "top3": top3,
        "all_results": results
    }
    
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report_file = REPORTS_DIR / f"challenger_{datetime.now().strftime('%Y%m%d')}.json"
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2)
    
    logger.info(f"📄 Report saved: {report_file}")
    
    # Format and send Telegram
    telegram_msg = format_telegram_message(results, date_str)
    logger.info(f"\n{telegram_msg}")
    
    sent = send_telegram_message(telegram_msg)
    logger.info(f"📨 Telegram: {'✅ Sent' if sent else '❌ Failed'}")
    
    logger.info("✅ CHALLENGER complete")


if __name__ == "__main__":
    run_scanner()