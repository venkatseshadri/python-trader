#!/usr/bin/env python3
"""
PREDICTOR - ADR/GDR Overnight Sentiment Scanner
Fetches US/LSE overnight price movements to gauge global sentiment

- Execution: 8:30 AM IST (before market open)
- Data: Previous close vs current price (overnight session)
- Output: JSON + Telegram
"""

import json
import os
import sys
import logging
from datetime import datetime, date
from pathlib import Path
from typing import Optional

# Setup logging
PROJECT_ROOT = Path(__file__).parent.parent.parent
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("/tmp/predictor.log", mode="a")
    ]
)
logger = logging.getLogger(__name__)

# Config
REPORTS_DIR = PROJECT_ROOT / "orbiter" / "reports"
TELEGRAM_BOT_TOKEN = "8608054593:AAGDM9-x7TmjMO8Trpn-bPUBqqwQDFv-pcc"
TELEGRAM_CHAT_ID = "8317944043"

# ADR/GDR tickers mapping
ADR_GDR_LIST = [
    # ADRs (US)
    {"symbol": "INFY", "exchange": "NASDAQ", "name": "Infosys", "type": "ADR"},
    {"symbol": "HDB", "exchange": "NYSE", "name": "HDFC Bank", "type": "ADR"},
    {"symbol": "IBN", "exchange": "NYSE", "name": "ICICI Bank", "type": "ADR"},
    {"symbol": "WIT", "exchange": "NYSE", "name": "Wipro", "type": "ADR"},
    {"symbol": "RDY", "exchange": "NYSE", "name": "Dr. Reddy's Labs", "type": "ADR"},
    {"symbol": "MMYT", "exchange": "NASDAQ", "name": "MakeMyTrip", "type": "ADR"},
    # GDRs (LSE) - using OTC in yfinance
    {"symbol": "RIGD", "exchange": "LSE", "name": "Reliance Industries", "type": "GDR"},
    {"symbol": "SBID", "exchange": "LSE", "name": "State Bank of India", "type": "GDR"},
    {"symbol": "LTID", "exchange": "LSE", "name": "Larsen & Toubro", "type": "GDR"},
    {"symbol": "MHID", "exchange": "LSE", "name": "Mahindra & Mahindra", "type": "GDR"},
    {"symbol": "AXBC", "exchange": "LSE", "name": "Axis Bank", "type": "GDR"},
    {"symbol": "TTST", "exchange": "LSE", "name": "Tata Steel", "type": "GDR"},
]


def fetch_adr_data(ticker: str) -> Optional[dict]:
    """Fetch ADR/GDR price data using yfinance."""
    try:
        import yfinance as yf
        
        # yfinance ticker format
        if ticker == "RIGD":
            # Reliance GDR on LSE
            yf_ticker = "RIGD.L"
        elif ticker == "SBID":
            yf_ticker = "SBID.L"
        elif ticker == "LTID":
            yf_ticker = "LTID.L"
        elif ticker == "MHID":
            yf_ticker = "MHID.L"
        elif ticker == "AXBC":
            yf_ticker = "AXBC.L"
        elif ticker == "TTST":
            yf_ticker = "TTST.L"
        else:
            # US exchanges
            yf_ticker = ticker
        
        stock = yf.Ticker(yf_ticker)
        
        # Get recent data
        hist = stock.history(period="5d", interval="1d")
        
        if hist.empty or len(hist) < 2:
            return None
        
        # Previous close (yesterday)
        prev_close = hist["Close"].iloc[-2]
        # Current price (latest)
        current = hist["Close"].iloc[-1]
        
        # Calculate change
        change = current - prev_close
        change_pct = (change / prev_close) * 100 if prev_close > 0 else 0
        
        return {
            "prev_close": round(prev_close, 2),
            "current": round(current, 2),
            "change": round(change, 2),
            "change_pct": round(change_pct, 2)
        }
        
    except Exception as e:
        logger.warning(f"Error fetching {ticker}: {e}")
        return None


def calculate_sentiment(results: list) -> dict:
    """Calculate overall sentiment from ADR/GDR moves."""
    if not results:
        return {"sentiment": "NEUTRAL", "score": 0}
    
    # Calculate weighted average change
    total_pct = sum(r["change_pct"] for r in results)
    avg_pct = total_pct / len(results)
    
    # Count positive/negative
    positive = sum(1 for r in results if r["change_pct"] > 0)
    negative = sum(1 for r in results if r["change_pct"] < 0)
    
    # Sentiment
    if avg_pct >= 1:
        sentiment = "STRONG_BULLISH"
    elif avg_pct >= 0.3:
        sentiment = "BULLISH"
    elif avg_pct <= -1:
        sentiment = "STRONG_BEARISH"
    elif avg_pct <= -0.3:
        sentiment = "BEARISH"
    else:
        sentiment = "NEUTRAL"
    
    return {
        "sentiment": sentiment,
        "score": round(avg_pct, 2),
        "positive": positive,
        "negative": negative,
        "total": len(results)
    }


def format_telegram_message(results: list, sentiment: dict, date_str: str) -> str:
    """Format results for Telegram."""
    # Sort by absolute change
    sorted_results = sorted(results, key=lambda x: abs(x["change_pct"]), reverse=True)
    
    lines = [
        f"🌐 PREDICTOR - ADR/GDR Sentiment",
        f"📅 {date_str}",
        f"",
        f"📊 OVERNIGHT MOVEMENTS:",
        f""
    ]
    
    for r in sorted_results:
        emoji = "📈" if r["change_pct"] > 0 else "📉" if r["change_pct"] < 0 else "➡️"
        sign = "+" if r["change_pct"] > 0 else ""
        lines.append(f"{emoji} {r['name']:<20} {r['change_pct']:+.2f}%  ({r['type']})")
    
    lines.extend([
        f"",
        f"⚖️ SENTIMENT: {sentiment['sentiment']} ({sentiment['score']:+.2f}%)",
        f"  ↑ {sentiment['positive']}  ↓ {sentiment['negative']} / {sentiment['total']}"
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


def run_predictor():
    """Run the PREDICTOR scanner."""
    logger.info("=" * 50)
    logger.info("🌐 PREDICTOR - ADR/GDR Sentiment v1.0")
    logger.info("=" * 50)
    
    results = []
    
    logger.info(f"🔍 Fetching {len(ADR_GDR_LIST)} ADR/GDRs...")
    
    for item in ADR_GDR_LIST:
        data = fetch_adr_data(item["symbol"])
        
        if data:
            result = {
                "symbol": item["symbol"],
                "name": item["name"],
                "type": item["type"],
                "exchange": item["exchange"],
                **data
            }
            results.append(result)
            logger.info(f"  {item['name']}: {data['change_pct']:+.2f}%")
        else:
            logger.warning(f"  {item['name']}: No data")
    
    # Calculate sentiment
    sentiment = calculate_sentiment(results)
    
    # Date string
    date_str = datetime.now().strftime("%b %d, %Y")
    
    # Save report
    report = {
        "date": date_str,
        "timestamp": datetime.now().isoformat(),
        "sentiment": sentiment,
        "results": results
    }
    
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report_file = REPORTS_DIR / f"predictor_{datetime.now().strftime('%Y%m%d')}.json"
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2)
    
    logger.info(f"📄 Report saved: {report_file}")
    
    # Format and send Telegram
    telegram_msg = format_telegram_message(results, sentiment, date_str)
    logger.info(f"\n{telegram_msg}")
    
    sent = send_telegram_message(telegram_msg)
    logger.info(f"📨 Telegram: {'✅ Sent' if sent else '❌ Failed'}")
    
    logger.info("✅ PREDICTOR complete")


if __name__ == "__main__":
    run_predictor()