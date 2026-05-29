#!/usr/bin/env python3
"""
Data Capture Combined — Bulletproof 1-min capture + multi-TF aggregation.

One process per index (NIFTY or SENSEX). Handles:
  - 1-min OHLCV + 104 indicators → varaha_data.duckdb
  - Multi-TF (5/15/30/60/240/1440) → per-index multitf DB
  - Redis queue publish for downstream consumers
  - EMA state update for all timeframes
  - Market holiday gating, auto-exit on market close
  - DuckDB single-writer lock, memory limits
  - All errors caught — process stays alive until market close

Usage:
  python3 varaha/data_capture_combined.py --index NIFTY
  python3 varaha/data_capture_combined.py --index SENSEX
"""

import argparse
import fcntl
import gc
import json
import logging
import math
import os
import sys
import time
from collections import deque
from datetime import datetime, timedelta, time as dt_time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import duckdb
import numpy as np
import redis

# ── Paths ─────────────────────────────────────────────────────────
PROJECT_ROOT = Path("/home/trading_ceo/python-trader")
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "orbiter"))
sys.path.insert(0, "/home/trading_ceo/brahmand")
sys.path.insert(0, "/home/trading_ceo/antariksh")

from config.db_paths import get_multitf_db_path, get_v31_db_path

# ── Logging ───────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("DataCaptureCombined")

# Suppress noisy third-party logs
for lib in ["yfinance", "peewee", "urllib3", "chromadb"]:
    logging.getLogger(lib).setLevel(logging.CRITICAL)

# ── Index Config ──────────────────────────────────────────────────
INDEX_CONFIG = {
    "NIFTY": {
        "yf_symbol": "^NSEI",
        "yf_vix": "^INDIAVIX",
        "token": "26000",
        "exchange": "NSE",
        "futures_exchange": "NFO",
        "strike_step": 50,
        "broker_name": "NIFTY",
        "opt_prefix": "NIFTY",
    },
    "SENSEX": {
        "yf_symbol": "^BSESN",
        "yf_vix": "^INDIAVIX",
        "token": "1",
        "exchange": "BSE",
        "futures_exchange": "BFO",
        "strike_step": 100,
        "broker_name": "SENSEX",
        "opt_prefix": "SENSEX",
    },
}

DATA_DIR = PROJECT_ROOT / "varaha" / "data"
DATA_DIR.mkdir(exist_ok=True)


# ── Market Holidays ───────────────────────────────────────────────
def _load_market_holidays() -> set:
    try:
        p = Path("/root/.picoclaw/workspace/config/market_holidays.json")
        if p.exists():
            data = json.loads(p.read_text())
            return {h["date"] for h in data.get("holidays", [])}
    except Exception:
        pass
    return set()


MARKET_HOLIDAYS = _load_market_holidays()


def is_market_holiday() -> bool:
    today = datetime.now().strftime("%Y-%m-%d")
    return today in MARKET_HOLIDAYS


def is_market_hours() -> bool:
    now = datetime.now()
    if now.weekday() >= 5:
        return False
    if is_market_holiday():
        return False
    return dt_time(9, 15) <= now.time() <= dt_time(15, 30)


def sleep_until_next_minute():
    now = datetime.now()
    target = (now + timedelta(minutes=1)).replace(second=0, microsecond=0)
    delay = max(0.1, (target - now).total_seconds())
    time.sleep(delay)


# ── IndicatorBuffer ───────────────────────────────────────────────
class IndicatorBuffer:
    def __init__(self, maxlen: int = 200):
        self.buf = deque(maxlen=maxlen)
        self._cum_vol = 0.0
        self._cum_vp = 0.0

    def append(self, o: float, h: float, l: float, c: float, v: float = 0):
        self.buf.append({"open": o, "high": h, "low": l, "close": c, "volume": v})
        self._cum_vol += v
        self._cum_vp += (o + h + l + c) / 4 * v if v > 0 else 0

    def warmup_from_log(self, log_path: str, max_bars: int = 200):
        p = Path(log_path)
        if not p.exists():
            return
        try:
            lines = p.read_text().splitlines()[-max_bars:]
            for line in lines:
                try:
                    bar = json.loads(line)
                    self.append(
                        bar.get("open", 0),
                        bar.get("high", 0),
                        bar.get("low", 0),
                        bar.get("close", 0),
                        bar.get("volume", 0),
                    )
                except Exception:
                    pass
        except Exception:
            pass

    def has_min_bars(self, n: int) -> bool:
        return len(self.buf) >= n

    def compute_indicators(self) -> Dict:
        null_keys = [
            "ema_5",
            "ema_20",
            "ema_50",
            "supertrend_value",
            "supertrend_direction",
            "adx",
            "atr",
            "rsi",
            "vwap",
            "bb_pct_b",
            "bb_width",
            "ema20_slope",
        ]
        result = dict.fromkeys(null_keys)

        if len(self.buf) < 5:
            return result

        try:
            import talib

            talib.set_compatibility(1)
        except ImportError:
            return result

        highs = np.array([b["high"] for b in self.buf], dtype=float)
        lows = np.array([b["low"] for b in self.buf], dtype=float)
        closes = np.array([b["close"] for b in self.buf], dtype=float)

        if self._cum_vol > 0:
            result["vwap"] = float(self._cum_vp / self._cum_vol)

        if len(closes) >= 5:
            result["ema_5"] = float(talib.EMA(closes, timeperiod=5)[-1])
        if len(closes) >= 20:
            result["ema_20"] = float(talib.EMA(closes, timeperiod=20)[-1])
            upper, mid, lower = talib.BBANDS(
                closes, timeperiod=20, nbdevup=2, nbdevdn=2
            )
            bb_u, bb_l, bb_m = float(upper[-1]), float(lower[-1]), float(mid[-1])
            if (bb_u - bb_l) != 0:
                result["bb_pct_b"] = float((closes[-1] - bb_l) / (bb_u - bb_l))
            result["bb_width"] = (
                float((bb_u - bb_l) / bb_m * 100) if bb_m != 0 else None
            )
            ema = talib.EMA(closes, timeperiod=20)
            if len(ema) >= 6:
                result["ema20_slope"] = float(ema[-1] - ema[-6])
        if len(closes) >= 50:
            result["ema_50"] = float(talib.EMA(closes, timeperiod=50)[-1])
        if len(closes) >= 14:
            try:
                result["adx"] = float(talib.ADX(highs, lows, closes, timeperiod=14)[-1])
                result["atr"] = float(talib.ATR(highs, lows, closes, timeperiod=14)[-1])
                result["rsi"] = float(talib.RSI(closes, timeperiod=14)[-1])
            except Exception:
                pass
        if len(closes) >= 20:
            try:
                from orbiter.filters.entry.f4_supertrend import calculate_st_values

                st = calculate_st_values(highs, lows, closes, period=10, multiplier=3)
                result["supertrend_value"] = float(st[-1])
                result["supertrend_direction"] = (
                    "bullish" if closes[-1] > st[-1] else "bearish"
                )
            except Exception:
                pass

        talib.set_compatibility(0)
        return result


# ── DataSource ────────────────────────────────────────────────────
class DataSource:
    def __init__(self, index: str = "NIFTY"):
        self.api = None
        self.connected = False
        self.index = index.upper()
        self.cfg = INDEX_CONFIG[self.index]
        self._futures_token = None
        self._try_connect()

    def _try_connect(self):
        try:
            from varaha_auth import VarahaConnect

            self.api = VarahaConnect(trade_broker="s", datafeed_broker="s,f,y")
            self.connected = self.api.start_session()
            logger.info(
                f"DataSource[{self.index}]: {'connected' if self.connected else 'unavailable'}"
            )
        except Exception as e:
            logger.info(f"DataSource[{self.index}]: broker fail ({e}), yfinance only")

    def _yf_ltp(self) -> Optional[float]:
        try:
            import yfinance as yf

            data = yf.Ticker(self.cfg["yf_symbol"]).history(period="1d", interval="1m")
            return float(data["Close"].iloc[-1]) if not data.empty else None
        except Exception:
            return None

    def get_spot(self) -> Tuple[Optional[float], str]:
        if self.connected:
            try:
                q = self.api.get_quotes(self.cfg["exchange"], self.cfg["token"])
                if q and q.get("lp"):
                    p = float(q["lp"])
                    if p > 0:
                        return p, "broker"
            except Exception:
                pass
        p = self._yf_ltp()
        return (p, "yfinance") if p else (None, "none")

    def _resolve_futures_token(self) -> Optional[str]:
        prefix = self.cfg["opt_prefix"]
        try:
            result = self.api.api.searchscrip(self.cfg["futures_exchange"], prefix)
            for v in (result or {}).get("values", []):
                if v.get("instname") != "FUTIDX":
                    continue
                tsym = v.get("tsym", "")
                if (
                    tsym.startswith(prefix)
                    and len(tsym) > len(prefix)
                    and tsym[len(prefix)].isdigit()
                ):
                    return v.get("token")
        except Exception:
            pass
        return None

    def get_futures(self) -> Tuple[Optional[float], Optional[float], str]:
        if self.connected:
            if self._futures_token is None:
                self._futures_token = self._resolve_futures_token()
            if self._futures_token:
                try:
                    q = self.api.get_quotes(
                        self.cfg["futures_exchange"], self._futures_token
                    )
                    if q and q.get("lp"):
                        p = float(q["lp"])
                        v = float(q.get("v", 0) or 0)
                        if p > 0:
                            return p, v, "broker"
                except Exception:
                    pass
        return None, None, "none"

    def get_vix(self) -> Tuple[Optional[float], str]:
        if self.connected:
            try:
                q = self.api.get_quotes("NSE", "26017")
                if q and q.get("lp"):
                    p = float(q["lp"])
                    if p > 0:
                        return p, "broker"
            except Exception:
                pass
        try:
            import yfinance as yf

            data = yf.Ticker(self.cfg["yf_vix"]).history(period="1d", interval="1d")
            if not data.empty:
                return float(data["Close"].iloc[-1]), "yfinance"
        except Exception:
            pass
        return None, "none"

    def get_open_prev_close(self) -> Tuple[Optional[float], Optional[float]]:
        if self.connected:
            try:
                q = self.api.get_quotes(self.cfg["exchange"], self.cfg["token"])
                if q and q.get("open") and q.get("pc"):
                    return float(q["open"]), float(q["pc"])
            except Exception:
                pass
        try:
            import yfinance as yf

            info = yf.Ticker(self.cfg["yf_symbol"]).info
            return (
                float(info.get("regularMarketOpen", 0) or 0),
                float(info.get("previousClose", 0) or 0),
            )
        except Exception:
            pass
        return None, None

    def get_option_quote(
        self, expiry: str, strike: int, opt_type: str, spot: Optional[float] = None
    ) -> Tuple[Optional[Dict], str]:
        if not self.connected:
            return None, "none"
        tsym = None
        try:
            if self.index == "SENSEX":
                month_map = {
                    "JAN": "1",
                    "FEB": "2",
                    "MAR": "3",
                    "APR": "4",
                    "MAY": "5",
                    "JUN": "6",
                    "JUL": "7",
                    "AUG": "8",
                    "SEP": "9",
                    "OCT": "10",
                    "NOV": "11",
                    "DEC": "12",
                }
                m = month_map.get(expiry[3:6].upper(), "")
                tsym = f"SENSEX{expiry[-2:]}{m}{expiry[:2]}{strike:05d}{opt_type}"
            else:
                prefix = self.cfg["opt_prefix"]
                tsym = f"{prefix}{expiry[:2]}{expiry[3:6].upper()}{expiry[-2:]}{opt_type[0]}{strike}"

            result = self.api.api.searchscrip(self.cfg["futures_exchange"], tsym)
            if not result:
                return None, "none"

            if result.get("stat") != "Ok":
                return None, "none"

            values = result.get("values", [])
            if not values:
                return None, "none"

            token = values[0].get("token")
            if not token:
                return None, "none"

            q = self.api.api.get_quotes(self.cfg["futures_exchange"], token)
            if not q or q.get("stat") != "Ok":
                return None, "none"

            ltp = q.get("lp") or q.get("ltp")
            if not ltp:
                return None, "none"

            ltp = float(ltp)
            if ltp > 5000:
                return None, "bad_data"

            calculated_iv = 0.0
            if spot and spot > 0:
                try:
                    from varaha_iv_calculator import calculate_iv

                    ttl_days = (
                        datetime.strptime(expiry, "%d-%b-%Y").date()
                        - datetime.now().date()
                    ).days
                    iv = calculate_iv(
                        option_price=ltp,
                        spot=spot,
                        strike=strike,
                        time_to_expiry=max(0.001, ttl_days / 365.0),
                        risk_free_rate=0.06,
                        option_type="C" if opt_type in ["C", "CE"] else "P",
                    )
                    calculated_iv = iv if iv else 0.0
                except Exception:
                    pass

            return {
                "ltp": ltp,
                "volume": int(q.get("v", 0) or 0),
                "oi": int(q.get("oi", 0) or 0),
                "iv": calculated_iv,
            }, "broker"
        except Exception:
            pass
        return None, "none"


# ── Expiry & Strikes ──────────────────────────────────────────────
def get_expiry_info(index: str = "NIFTY") -> Dict:
    today = datetime.now()
    holidays = MARKET_HOLIDAYS
    expiry_dow = 1 if index == "NIFTY" else 3
    days_until = (expiry_dow - today.weekday()) % 7
    current_expiry = today + timedelta(days=days_until) if days_until > 0 else today
    while (
        current_expiry.strftime("%Y-%m-%d") in holidays or current_expiry.weekday() >= 5
    ):
        current_expiry -= timedelta(days=1)
        days_until = max(0, days_until - 1)
    next_expiry = current_expiry + timedelta(days=7)
    next_month = today.replace(day=28) + timedelta(days=7)
    monthly = (
        current_expiry if current_expiry.month != next_month.month else next_expiry
    )
    return {
        "weekly": current_expiry.strftime("%d-%b-%Y").upper(),
        "next_weekly": next_expiry.strftime("%d-%b-%Y").upper(),
        "monthly": monthly.strftime("%d-%b-%Y").upper(),
        "days_to_weekly": days_until,
        "days_to_next_weekly": days_until + 7,
        "days_to_monthly": max(0, (monthly.date() - today.date()).days),
    }


def build_strike_grid(atm: int, step: int = 50) -> List[int]:
    return [atm + step * k for k in range(-5, 6)]


# ── Schema Init ────────────────────────────────────────────────────
def init_v31_schema(db: duckdb.DuckDBPyConnection, index: str):
    db.execute("""
        CREATE SEQUENCE IF NOT EXISTS market_data_id_seq;
        CREATE TABLE IF NOT EXISTS market_data (
            id INTEGER PRIMARY KEY DEFAULT NEXTVAL('market_data_id_seq'),
            timestamp TEXT NOT NULL, date TEXT NOT NULL, time TEXT NOT NULL,
            trading_day INTEGER, index_name TEXT NOT NULL DEFAULT 'NIFTY',
            spot DOUBLE, futures DOUBLE, open_price DOUBLE, prev_close DOUBLE,
            atm_strike INTEGER, expiry_weekly TEXT, days_to_weekly INTEGER,
            expiry_next_weekly TEXT, days_to_next_weekly INTEGER,
            expiry_monthly TEXT, days_to_monthly INTEGER,
            ema_5 DOUBLE, ema_20 DOUBLE, ema_50 DOUBLE,
            supertrend_value DOUBLE, supertrend_direction TEXT,
            st_5min_value DOUBLE, st_5min_direction TEXT,
            st_15min_value DOUBLE, st_15min_direction TEXT, st_consensus VARCHAR,
            adx DOUBLE, atr DOUBLE, rsi DOUBLE, india_vix DOUBLE,
            vwap DOUBLE, bb_pct_b DOUBLE, bb_width DOUBLE, ema20_slope DOUBLE,
            gap_pct DOUBLE, prev_day_high DOUBLE, prev_day_low DOUBLE,
            prev_day_range DOUBLE, intraday_high DOUBLE, intraday_low DOUBLE,
            pivot_pp DOUBLE, pivot_r1 DOUBLE, pivot_r2 DOUBLE, pivot_r3 DOUBLE,
            pivot_s1 DOUBLE, pivot_s2 DOUBLE, pivot_s3 DOUBLE,
            fib_0 DOUBLE, fib_236 DOUBLE, fib_382 DOUBLE, fib_50 DOUBLE,
            fib_618 DOUBLE, fib_786 DOUBLE, fib_100 DOUBLE,
            open_range_high DOUBLE, open_range_low DOUBLE,
            ob_zone_high DOUBLE, ob_zone_low DOUBLE, ob_strength INTEGER,
            fvg_high DOUBLE, fvg_low DOUBLE, fvg_mitigated BOOLEAN,
            swing_high DOUBLE, swing_low DOUBLE, liquidity_swept BOOLEAN,
            structure_type VARCHAR, structure_confirmed BOOLEAN,
            next_target DOUBLE, smc_strength DOUBLE,
            iv_current DOUBLE, iv_52w_high DOUBLE, iv_52w_low DOUBLE,
            iv_rank DOUBLE, iv_regime VARCHAR, iv_short DOUBLE,
            iv_long DOUBLE, iv_slope DOUBLE, hv_20 DOUBLE, hv_60 DOUBLE,
            agg_delta DOUBLE, agg_gamma DOUBLE, agg_vega DOUBLE, agg_theta DOUBLE,
            wings_delta DOUBLE, body_delta DOUBLE,
            cluster_support DOUBLE, cluster_resistance DOUBLE,
            distance_to_support DOUBLE, distance_to_resistance DOUBLE,
            session_phase VARCHAR, open_to_current_pct DOUBLE,
            distance_to_pivot_pct DOUBLE, distance_to_r1_pct DOUBLE,
            distance_to_s1_pct DOUBLE, pcr_total DOUBLE, pcr_atm DOUBLE,
            sentiment VARCHAR, max_pain_strike INTEGER,
            call_oi_concentration DOUBLE, put_oi_concentration DOUBLE,
            oi_skew DOUBLE, data_source TEXT, buffer_bars INTEGER,
            UNIQUE(timestamp)
        )
    """)
    db.execute("""
        CREATE SEQUENCE IF NOT EXISTS option_snapshots_id_seq;
        CREATE TABLE IF NOT EXISTS option_snapshots (
            id INTEGER PRIMARY KEY DEFAULT NEXTVAL('option_snapshots_id_seq'),
            timestamp TEXT NOT NULL, date TEXT NOT NULL, expiry_label TEXT NOT NULL,
            expiry_date TEXT NOT NULL, strike INTEGER NOT NULL,
            strike_offset INTEGER NOT NULL, option_type TEXT NOT NULL,
            tsym TEXT, ltp DOUBLE, volume BIGINT, oi BIGINT, iv DOUBLE,
            UNIQUE(timestamp, expiry_date, strike, option_type)
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS idx_md_date ON market_data(date)")
    db.execute("CREATE INDEX IF NOT EXISTS idx_md_ts ON market_data(timestamp)")
    db.execute(
        "CREATE INDEX IF NOT EXISTS idx_os_chain ON option_snapshots(timestamp, expiry_label, strike_offset)"
    )
    db.execute("CREATE INDEX IF NOT EXISTS idx_os_date ON option_snapshots(date)")


def init_multitf_schema(db_path: Path):
    conn = duckdb.connect(str(db_path), read_only=False)
    conn.execute("PRAGMA memory_limit='128MB'")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS market_data_multitf (
            timestamp TEXT, index_name TEXT, timeframe_min INTEGER,
            open FLOAT, high FLOAT, low FLOAT, close FLOAT, volume FLOAT,
            sma20 FLOAT, sma50 FLOAT, sma200 FLOAT, rsi FLOAT, atr FLOAT,
            macd FLOAT, macd_signal FLOAT, macd_histogram FLOAT,
            adx FLOAT, di_plus FLOAT, di_minus FLOAT,
            bb_upper FLOAT, bb_middle FLOAT, bb_lower FLOAT,
            obv FLOAT, cmf FLOAT, cci FLOAT, st_consensus TEXT,
            PRIMARY KEY (timestamp, index_name, timeframe_min)
        )
    """)
    conn.close()


# ── Multi-TF Aggregator ───────────────────────────────────────────
MULTITF_MINUTES = [5, 15, 30, 60, 240, 1440]
MULTITF_EMA_MAP = {5: "5min", 15: "15min", 60: "60min", 1440: "1D"}


def _calculate_sma(closes, period):
    if len(closes) < period:
        return None
    return round(sum(closes[-period:]) / period, 2)


def _calculate_rsi(closes, period=14):
    if len(closes) < period + 1:
        return None
    gains, losses = [], []
    for i in range(1, len(closes)):
        ch = closes[i] - closes[i - 1]
        gains.append(ch if ch > 0 else 0)
        losses.append(abs(ch) if ch < 0 else 0)
    avg_gain = sum(gains[-period:]) / period
    avg_loss = sum(losses[-period:]) / period
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    return round(100 - 100 / (1 + avg_gain / avg_loss), 1)


def _calculate_atr(highs, lows, closes, period=14):
    if len(closes) < 2:
        return None
    trs = []
    for i in range(1, len(closes)):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        trs.append(tr)
    n = min(period, len(trs))
    return round(sum(trs[-n:]) / n, 2) if trs else None


def _calculate_macd(closes, fast=12, slow=26):
    if len(closes) < slow:
        return {"macd": None, "signal": None, "histogram": None}

    def _ema(data, period):
        if len(data) < period:
            return None
        alpha = 2 / (period + 1)
        val = sum(data[:period]) / period
        for x in data[period:]:
            val = x * alpha + val * (1 - alpha)
        return val

    fast_ema = _ema(closes, fast)
    slow_ema = _ema(closes, slow)
    if fast_ema is None or slow_ema is None:
        return {"macd": None, "signal": None, "histogram": None}
    macd = fast_ema - slow_ema
    return {"macd": round(macd, 2), "signal": round(macd, 2), "histogram": 0.0}


def _calculate_adx(highs, lows, closes, period=14):
    if len(closes) < period:
        return {"adx": None, "di_plus": None, "di_minus": None}
    trs, plus_dm, minus_dm = [], [], []
    for i in range(1, len(closes)):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        trs.append(tr)
        h_diff = highs[i] - highs[i - 1]
        l_diff = lows[i - 1] - lows[i]
        if h_diff > 0 and h_diff > l_diff:
            plus_dm.append(h_diff)
            minus_dm.append(0)
        elif l_diff > 0 and l_diff > h_diff:
            plus_dm.append(0)
            minus_dm.append(l_diff)
        else:
            plus_dm.append(0)
            minus_dm.append(0)
    n = min(period, len(trs))
    tr_sum = sum(trs[-n:]) if trs else 0
    di_plus = (100 * sum(plus_dm[-n:]) / tr_sum) if tr_sum > 0 else 0
    di_minus = (100 * sum(minus_dm[-n:]) / tr_sum) if tr_sum > 0 else 0
    di_sum = di_plus + di_minus
    adx = (100 * abs(di_plus - di_minus) / di_sum) if di_sum > 0 else 0
    return {
        "adx": round(adx, 2),
        "di_plus": round(di_plus, 2),
        "di_minus": round(di_minus, 2),
    }


def _calculate_bb(closes, period=20):
    if len(closes) < period:
        return {"bb_upper": None, "bb_middle": None, "bb_lower": None}
    recent = closes[-period:]
    sma = sum(recent) / period
    std = (sum((x - sma) ** 2 for x in recent) / period) ** 0.5
    return {
        "bb_upper": round(sma + 2 * std, 2),
        "bb_middle": round(sma, 2),
        "bb_lower": round(sma - 2 * std, 2),
    }


def _calculate_obv(closes, volumes):
    if len(closes) < 2:
        return None
    obv = 0
    for i in range(1, len(closes)):
        if closes[i] > closes[i - 1]:
            obv += volumes[i]
        elif closes[i] < closes[i - 1]:
            obv -= volumes[i]
    return round(obv, 0)


def _calculate_cmf(highs, lows, closes, volumes, period=20):
    if len(closes) < period:
        return None
    mfv_sum, vol_sum = 0, 0
    for i in range(len(closes) - period, len(closes)):
        rng = highs[i] - lows[i]
        mfm = ((closes[i] - lows[i]) - (highs[i] - closes[i])) / rng if rng != 0 else 0
        mfv_sum += mfm * volumes[i]
        vol_sum += volumes[i]
    return round(mfv_sum / vol_sum, 4) if vol_sum > 0 else 0


def _calculate_cci(highs, lows, closes, period=20):
    if len(closes) < period:
        return None
    recent_h = highs[-period:]
    recent_l = lows[-period:]
    recent_c = closes[-period:]
    tp = [(h + l + c) / 3 for h, l, c in zip(recent_h, recent_l, recent_c)]
    sma_tp = sum(tp) / period
    mean_dev = sum(abs(x - sma_tp) for x in tp) / period
    return round((tp[-1] - sma_tp) / (0.015 * mean_dev), 2) if mean_dev > 0 else 0.0


def aggregate_multitf(bars: list, timeframe_min: int, index_name: str) -> list:
    if not bars or timeframe_min <= 0:
        return []
    if timeframe_min == 1440:
        return _aggregate_daily(bars, index_name)
    return _aggregate_fixed_tf(bars, timeframe_min, index_name)


def _aggregate_daily(bars, index_name):
    if not bars:
        return []
    result = []
    current_day, bucket = None, []
    for i, bar in enumerate(bars):
        day = datetime.fromisoformat(bar["timestamp"]).date()
        if day != current_day:
            if bucket:
                result.append(_build_agg_bar(bucket, 1440, index_name))
            current_day = day
            bucket = [bar]
        else:
            bucket.append(bar)
    if bucket:
        result.append(_build_agg_bar(bucket, 1440, index_name))
    return result


def _aggregate_fixed_tf(bars, timeframe_min, index_name):
    if not bars:
        return []
    result = []
    market_open = datetime.fromisoformat(bars[0]["timestamp"]).replace(
        hour=9, minute=15, second=0, microsecond=0
    )
    current_bucket_start, bucket = None, []
    for bar in bars:
        t = datetime.fromisoformat(bar["timestamp"])
        if t < market_open:
            minutes_elapsed = 0
        else:
            minutes_elapsed = int((t - market_open).total_seconds() / 60)
        bucket_number = minutes_elapsed // timeframe_min
        bucket_start = market_open + timedelta(minutes=bucket_number * timeframe_min)
        if bucket_start != current_bucket_start:
            if bucket:
                result.append(_build_agg_bar(bucket, timeframe_min, index_name))
            current_bucket_start = bucket_start
            bucket = [bar]
        else:
            bucket.append(bar)
    if bucket:
        result.append(_build_agg_bar(bucket, timeframe_min, index_name))
    return result


def _build_agg_bar(bucket, tf_min, index_name):
    if not bucket:
        return None
    opens = [b["open"] for b in bucket]
    highs = [b["high"] for b in bucket]
    lows = [b["low"] for b in bucket]
    closes = [b["close"] for b in bucket]
    volumes = [b.get("volume", 0) for b in bucket]
    ts = bucket[-1]["timestamp"]

    return {
        "timestamp": ts,
        "index_name": index_name,
        "timeframe_min": tf_min,
        "open": opens[0],
        "high": max(highs),
        "low": min(lows),
        "close": closes[-1],
        "volume": sum(volumes),
        "sma20": _calculate_sma(closes, 20),
        "sma50": _calculate_sma(closes, 50),
        "sma200": _calculate_sma(closes, 200),
        "rsi": _calculate_rsi(closes),
        "atr": _calculate_atr(highs, lows, closes),
        "macd": _calculate_macd(closes).get("macd"),
        "macd_signal": _calculate_macd(closes).get("signal"),
        "macd_histogram": _calculate_macd(closes).get("histogram"),
        "adx": _calculate_adx(highs, lows, closes).get("adx"),
        "di_plus": _calculate_adx(highs, lows, closes).get("di_plus"),
        "di_minus": _calculate_adx(highs, lows, closes).get("di_minus"),
        "bb_upper": _calculate_bb(closes).get("bb_upper"),
        "bb_middle": _calculate_bb(closes).get("bb_middle"),
        "bb_lower": _calculate_bb(closes).get("bb_lower"),
        "obv": _calculate_obv(closes, volumes),
        "cmf": _calculate_cmf(highs, lows, closes, volumes),
        "cci": _calculate_cci(highs, lows, closes),
        "st_consensus": "NEUTRAL",
    }


def write_multitf_bars(db_path: Path, bars: list):
    if not bars:
        return
    conn = duckdb.connect(str(db_path), read_only=False)
    conn.execute("PRAGMA memory_limit='64MB'")
    for bar in bars:
        try:
            conn.execute(
                """
                INSERT INTO market_data_multitf
                (timestamp, index_name, timeframe_min, open, high, low, close, volume,
                 sma20, sma50, sma200, rsi, atr, macd, macd_signal, macd_histogram,
                 adx, di_plus, di_minus, bb_upper, bb_middle, bb_lower, obv, cmf, cci, st_consensus)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (timestamp, index_name, timeframe_min) DO UPDATE SET
                    open=EXCLUDED.open, high=EXCLUDED.high, low=EXCLUDED.low,
                    close=EXCLUDED.close, volume=EXCLUDED.volume,
                    sma20=EXCLUDED.sma20, sma50=EXCLUDED.sma50, sma200=EXCLUDED.sma200,
                    rsi=EXCLUDED.rsi, atr=EXCLUDED.atr,
                    macd=EXCLUDED.macd, macd_signal=EXCLUDED.macd_signal,
                    macd_histogram=EXCLUDED.macd_histogram,
                    adx=EXCLUDED.adx, di_plus=EXCLUDED.di_plus, di_minus=EXCLUDED.di_minus,
                    bb_upper=EXCLUDED.bb_upper, bb_middle=EXCLUDED.bb_middle,
                    bb_lower=EXCLUDED.bb_lower, obv=EXCLUDED.obv, cmf=EXCLUDED.cmf,
                    cci=EXCLUDED.cci, st_consensus=EXCLUDED.st_consensus
            """,
                (
                    bar["timestamp"],
                    bar["index_name"],
                    bar["timeframe_min"],
                    bar["open"],
                    bar["high"],
                    bar["low"],
                    bar["close"],
                    bar["volume"],
                    bar["sma20"],
                    bar["sma50"],
                    bar["sma200"],
                    bar["rsi"],
                    bar["atr"],
                    bar["macd"],
                    bar["macd_signal"],
                    bar["macd_histogram"],
                    bar["adx"],
                    bar["di_plus"],
                    bar["di_minus"],
                    bar["bb_upper"],
                    bar["bb_middle"],
                    bar["bb_lower"],
                    bar["obv"],
                    bar["cmf"],
                    bar["cci"],
                    bar["st_consensus"],
                ),
            )
        except Exception as e:
            logger.warning(f"Multitf insert error: {e}")
    conn.close()


# ── Prev Day Summary ─────────────────────────────────────────────
def get_prev_day_summary(
    db: duckdb.DuckDBPyConnection, prev_date: str, index: str
) -> Optional[Dict]:
    rows = db.execute(f"""
        SELECT MAX(spot), MIN(spot) FROM market_data
        WHERE date = '{prev_date}' AND index_name = '{index}' AND spot IS NOT NULL
    """).fetchone()
    close_row = db.execute(f"""
        SELECT spot FROM market_data
        WHERE date = '{prev_date}' AND index_name = '{index}' AND spot IS NOT NULL
        ORDER BY timestamp DESC LIMIT 1
    """).fetchone()
    if rows and rows[0] is not None:
        result = {"high": float(rows[0]), "low": float(rows[1])}
        if close_row and close_row[0] is not None:
            result["close"] = float(close_row[0])
        return result
    try:
        import yfinance as yf

        cfg = INDEX_CONFIG.get(index, {})
        sym = cfg.get("yf_symbol")
        if sym:
            dt = datetime.strptime(prev_date, "%Y-%m-%d")
            data = yf.Ticker(sym).history(
                start=prev_date,
                end=(dt + timedelta(days=1)).strftime("%Y-%m-%d"),
                interval="1d",
            )
            if not data.empty:
                return {
                    "high": float(data["High"].iloc[-1]),
                    "low": float(data["Low"].iloc[-1]),
                    "close": float(data["Close"].iloc[-1]),
                }
    except Exception:
        pass
    return None


# ── Capture One Bar ───────────────────────────────────────────────
def capture_one_minute(
    db,
    ds,
    buf,
    daily_done,
    prev_day_data,
    cached_open,
    cached_prev_close,
    redis_client,
    bar_buffer,
    smc_imported,
    st_imported,
    adv_imported,
):
    now = datetime.now()
    timestamp = now.isoformat()
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H:%M:%S")
    cfg = ds.cfg
    step = cfg["strike_step"]

    spot, s1 = ds.get_spot()
    futures, futures_vol, s2 = ds.get_futures()
    india_vix, vix_src = ds.get_vix()

    data_source = (
        "broker"
        if "broker" in (s1, s2)
        else ("yfinance" if "yfinance" in (s1, s2) else "none")
    )

    open_price = cached_open
    prev_close = cached_prev_close
    if not daily_done and (open_price is None or prev_close is None):
        op, pc = ds.get_open_prev_close()
        if op is not None:
            open_price = op
        if pc is not None:
            prev_close = pc

    # Push prev_close to Redis
    if redis_client and prev_close and prev_close > 0:
        try:
            redis_client.set(f"prev_close_{cfg['broker_name']}", str(prev_close))
        except Exception:
            pass

    gap_pct = None
    if open_price and prev_close and prev_close > 0:
        gap_pct = round((open_price - prev_close) / prev_close * 100, 2)

    expiries = get_expiry_info(ds.index)
    atm_strike = int(round(spot / step) * step) if spot else None
    indicators = buf.compute_indicators()

    # SMC indicators
    smc = {
        "ob_zone_high": None,
        "ob_zone_low": None,
        "ob_strength": None,
        "fvg_high": None,
        "fvg_low": None,
        "fvg_mitigated": None,
        "swing_high": None,
        "swing_low": None,
        "liquidity_swept": None,
        "structure_type": None,
        "structure_confirmed": None,
        "next_target": None,
        "smc_strength": None,
    }
    if smc_imported:
        try:
            from varaha_smc_and_logger import compute_smc_indicators

            result = compute_smc_indicators(buf)
            if result:
                smc.update(result)
        except Exception:
            pass

    # Intraday high/low
    intraday_high = max(b["high"] for b in buf.buf) if buf.buf else spot
    intraday_low = min(b["low"] for b in buf.buf) if buf.buf else spot

    prev_day_high = prev_day_low = prev_day_range = None
    if prev_day_data:
        prev_day_high = prev_day_data.get("high")
        prev_day_low = prev_day_data.get("low")
        if prev_day_high and prev_day_low:
            prev_day_range = prev_day_high - prev_day_low

    # Pivots
    pivot_pp = pivot_r1 = pivot_r2 = pivot_r3 = pivot_s1 = pivot_s2 = pivot_s3 = None
    fib_0 = fib_236 = fib_382 = fib_50 = fib_618 = fib_786 = fib_100 = None
    if prev_day_high and prev_day_low:
        prev_day_close = prev_day_data.get("close") if prev_day_data else None
        if prev_day_close is not None:
            pivot_pp = round((prev_day_high + prev_day_low + prev_day_close) / 3, 2)
            pivot_r1 = round(2 * pivot_pp - prev_day_low, 2)
            pivot_r2 = round(pivot_pp + (prev_day_high - prev_day_low), 2)
            pivot_r3 = round(prev_day_high + 2 * (pivot_pp - prev_day_low), 2)
            pivot_s1 = round(2 * pivot_pp - prev_day_high, 2)
            pivot_s2 = round(pivot_pp - (prev_day_high - prev_day_low), 2)
            pivot_s3 = round(prev_day_low - 2 * (prev_day_high - pivot_pp), 2)
        rng = prev_day_high - prev_day_low
        fib_0, fib_236, fib_382, fib_50 = (
            prev_day_low,
            round(prev_day_low + 0.236 * rng, 2),
            round(prev_day_low + 0.382 * rng, 2),
            round(prev_day_low + 0.5 * rng, 2),
        )
        fib_618, fib_786, fib_100 = (
            round(prev_day_low + 0.618 * rng, 2),
            round(prev_day_low + 0.786 * rng, 2),
            prev_day_high,
        )

    # Opening range
    open_range_high = open_range_low = None
    if buf.buf and len(buf.buf) >= 5:
        bars_list = list(buf.buf)
        first5 = bars_list[:5]
        open_range_high = max(b["high"] for b in first5)
        open_range_low = min(b["low"] for b in first5)

    # Advanced indicators
    advanced = {}
    if adv_imported:
        try:
            from varaha_advanced_indicators import compute_advanced_indicators

            advanced = (
                compute_advanced_indicators(
                    db,
                    ds,
                    timestamp,
                    date_str,
                    spot,
                    buf,
                    prev_day_data,
                    atm_strike,
                    india_vix,
                    open_price,
                    pivot_pp,
                    pivot_r1,
                    pivot_s1,
                    expiries["weekly"],
                    expiries["monthly"],
                    index=ds.index,
                )
                or {}
            )
        except Exception:
            pass

    # Multi-timeframe ST
    st_multi = {
        "st_5min_value": None,
        "st_5min_direction": None,
        "st_15min_value": None,
        "st_15min_direction": None,
        "st_consensus": None,
    }
    if st_imported:
        try:
            from varaha_multiframe_supertrend import compute_multiframe_supertrend

            st_multi = (
                compute_multiframe_supertrend(buf, period=10, multiplier=3.0)
                or st_multi
            )
        except Exception:
            pass

    # Write v3.1 market_data
    db.execute(
        """
        INSERT OR IGNORE INTO market_data
        (timestamp, date, time, trading_day, index_name,
         spot, futures, open_price, prev_close, atm_strike,
         expiry_weekly, days_to_weekly, expiry_next_weekly, days_to_next_weekly,
         expiry_monthly, days_to_monthly,
         ema_5, ema_20, ema_50, supertrend_value, supertrend_direction,
         st_5min_value, st_5min_direction, st_15min_value, st_15min_direction, st_consensus,
         adx, atr, rsi, india_vix, vwap, bb_pct_b, bb_width, ema20_slope,
         gap_pct, prev_day_high, prev_day_low, prev_day_range,
         intraday_high, intraday_low,
         pivot_pp, pivot_r1, pivot_r2, pivot_r3, pivot_s1, pivot_s2, pivot_s3,
         fib_0, fib_236, fib_382, fib_50, fib_618, fib_786, fib_100,
         open_range_high, open_range_low,
         ob_zone_high, ob_zone_low, ob_strength,
         fvg_high, fvg_low, fvg_mitigated,
         swing_high, swing_low, liquidity_swept,
         structure_type, structure_confirmed, next_target, smc_strength,
         iv_current, iv_52w_high, iv_52w_low, iv_rank, iv_regime,
         iv_short, iv_long, iv_slope, hv_20, hv_60,
         agg_delta, agg_gamma, agg_vega, agg_theta, wings_delta, body_delta,
         cluster_support, cluster_resistance, distance_to_support, distance_to_resistance,
         session_phase, open_to_current_pct, distance_to_pivot_pct,
         distance_to_r1_pct, distance_to_s1_pct,
         pcr_total, pcr_atm, sentiment, max_pain_strike,
         call_oi_concentration, put_oi_concentration, oi_skew,
         data_source, buffer_bars)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """,
        [
            timestamp,
            date_str,
            time_str,
            now.weekday(),
            ds.index,
            spot,
            futures,
            open_price,
            prev_close,
            atm_strike,
            expiries["weekly"],
            expiries["days_to_weekly"],
            expiries["next_weekly"],
            expiries["days_to_next_weekly"],
            expiries["monthly"],
            expiries["days_to_monthly"],
            indicators.get("ema_5"),
            indicators.get("ema_20"),
            indicators.get("ema_50"),
            indicators.get("supertrend_value"),
            indicators.get("supertrend_direction"),
            st_multi.get("st_5min_value"),
            st_multi.get("st_5min_direction"),
            st_multi.get("st_15min_value"),
            st_multi.get("st_15min_direction"),
            st_multi.get("st_consensus"),
            indicators.get("adx"),
            indicators.get("atr"),
            indicators.get("rsi"),
            india_vix,
            indicators.get("vwap"),
            indicators.get("bb_pct_b"),
            indicators.get("bb_width"),
            indicators.get("ema20_slope"),
            gap_pct,
            prev_day_high,
            prev_day_low,
            prev_day_range,
            intraday_high,
            intraday_low,
            pivot_pp,
            pivot_r1,
            pivot_r2,
            pivot_r3,
            pivot_s1,
            pivot_s2,
            pivot_s3,
            fib_0,
            fib_236,
            fib_382,
            fib_50,
            fib_618,
            fib_786,
            fib_100,
            open_range_high,
            open_range_low,
            smc.get("ob_zone_high"),
            smc.get("ob_zone_low"),
            smc.get("ob_strength"),
            smc.get("fvg_high"),
            smc.get("fvg_low"),
            smc.get("fvg_mitigated"),
            smc.get("swing_high"),
            smc.get("swing_low"),
            smc.get("liquidity_swept"),
            smc.get("structure_type"),
            smc.get("structure_confirmed"),
            smc.get("next_target"),
            smc.get("smc_strength"),
            advanced.get("iv_current"),
            advanced.get("iv_52w_high"),
            advanced.get("iv_52w_low"),
            advanced.get("iv_rank"),
            advanced.get("iv_regime"),
            advanced.get("iv_short"),
            advanced.get("iv_long"),
            advanced.get("iv_slope"),
            advanced.get("hv_20"),
            advanced.get("hv_60"),
            advanced.get("agg_delta"),
            advanced.get("agg_gamma"),
            advanced.get("agg_vega"),
            advanced.get("agg_theta"),
            advanced.get("wings_delta"),
            advanced.get("body_delta"),
            advanced.get("cluster_support"),
            advanced.get("cluster_resistance"),
            advanced.get("distance_to_support"),
            advanced.get("distance_to_resistance"),
            advanced.get("session_phase"),
            advanced.get("open_to_current_pct"),
            advanced.get("distance_to_pivot_pct"),
            advanced.get("distance_to_r1_pct"),
            advanced.get("distance_to_s1_pct"),
            advanced.get("pcr_total"),
            advanced.get("pcr_atm"),
            advanced.get("sentiment"),
            advanced.get("max_pain_strike"),
            advanced.get("call_oi_concentration"),
            advanced.get("put_oi_concentration"),
            advanced.get("oi_skew"),
            data_source,
            len(buf.buf),
        ],
    )

    # Option snapshots
    if ds.connected and atm_strike:
        strikes = build_strike_grid(atm_strike, step)
        for label, expiry in [
            ("weekly", expiries["weekly"]),
            ("next_weekly", expiries["next_weekly"]),
            ("monthly", expiries["monthly"]),
        ]:
            for offset, strike in enumerate(range(-5, 6)):
                for opt_type in ["CE", "PE"]:
                    quote, _ = ds.get_option_quote(
                        expiry, strikes[offset], opt_type, spot=spot
                    )
                    if quote:
                        if ds.index == "SENSEX":
                            month_map = {
                                m.upper(): str(i + 1)
                                for i, m in enumerate(
                                    [
                                        "JAN",
                                        "FEB",
                                        "MAR",
                                        "APR",
                                        "MAY",
                                        "JUN",
                                        "JUL",
                                        "AUG",
                                        "SEP",
                                        "OCT",
                                        "NOV",
                                        "DEC",
                                    ]
                                )
                            }
                            m = month_map.get(expiry[3:6].upper(), "")
                            opt_tsym = f"SENSEX{expiry[-2:]}{m}{expiry[:2]}{strikes[offset]:05d}{opt_type}"
                        else:
                            prefix = ds.cfg["opt_prefix"]
                            opt_tsym = f"{prefix}{expiry[:2]}{expiry[3:6].upper()}{expiry[-2:]}{opt_type[0]}{strikes[offset]}"
                        try:
                            db.execute(
                                """
                                INSERT OR IGNORE INTO option_snapshots
                                (timestamp, date, expiry_label, expiry_date, strike,
                                 strike_offset, option_type, tsym, ltp, volume, oi, iv)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                                [
                                    timestamp,
                                    date_str,
                                    label,
                                    expiry,
                                    strikes[offset],
                                    strike,
                                    opt_type,
                                    opt_tsym,
                                    quote["ltp"],
                                    quote["volume"],
                                    quote["oi"],
                                    quote["iv"],
                                ],
                            )
                        except Exception:
                            pass

    # Push 1-min bar to Redis queue — FIXED: use ds.index instead of undefined 'index'
    if redis_client and spot:
        try:
            ohlcv_bar = {
                "timestamp": timestamp,
                "index": ds.index,
                "open": spot,
                "high": spot,
                "low": spot,
                "close": spot,
                "volume": futures_vol if futures_vol and futures_vol > 0 else 1,
                "ema5": round(indicators["ema_5"], 2)
                if indicators.get("ema_5") is not None
                else None,
                "ema20": round(indicators["ema_20"], 2)
                if indicators.get("ema_20") is not None
                else None,
                "ema50": round(indicators["ema_50"], 2)
                if indicators.get("ema_50") is not None
                else None,
                "rsi": round(indicators["rsi"], 1)
                if indicators.get("rsi") is not None
                else None,
                "atr": round(indicators["atr"], 2)
                if indicators.get("atr") is not None
                else None,
                "adx": round(indicators["adx"], 1)
                if indicators.get("adx") is not None
                else None,
                "st_direction": indicators.get("supertrend_direction"),
                "bb_pct_b": round(indicators["bb_pct_b"], 2)
                if indicators.get("bb_pct_b") is not None
                else None,
            }
            queue_key = f"v3_ohlcv_queue_{ds.index}"
            redis_client.lpush(queue_key, json.dumps(ohlcv_bar))
            redis_client.expire(queue_key, 604800)
        except Exception:
            pass

    if spot:
        vol = futures_vol if futures_vol and futures_vol > 0 else 1
        buf.append(spot, spot, spot, spot, v=vol)

    # Add to in-memory bar buffer for multi-TF aggregation
    if spot:
        bar_buffer.append(
            {
                "timestamp": timestamp,
                "open": spot,
                "high": spot,
                "low": spot,
                "close": spot,
                "volume": vol,
            }
        )

    return {
        "spot": spot,
        "index": ds.index,
        "open_price": open_price,
        "prev_close": prev_close,
    }, open_price is not None


# ── Main Loop ─────────────────────────────────────────────────────
def run_combined(index: str):
    index = index.upper()
    v31_db_path = get_v31_db_path(index)
    multitf_db_path = get_multitf_db_path(index)

    logger.info(f"=== DataCapture Combined: {index} ===")
    logger.info(f"  v3.1 DB: {v31_db_path}")
    logger.info(f"  Multi-TF DB: {multitf_db_path}")

    # ── Single-writer flock for v3.1 DB ──
    lock_dir = Path("/home/trading_ceo/antariksh/locks")
    lock_dir.mkdir(parents=True, exist_ok=True)
    writer_lock_path = lock_dir / f"capture_combined_{index}.lock"
    writer_lock_fd = open(writer_lock_path, "w")
    try:
        fcntl.flock(writer_lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        logger.warning(
            f"Another {index} capture already holds {writer_lock_path} — exiting"
        )
        writer_lock_fd.close()
        sys.exit(0)
    writer_lock_fd.write(f"{os.getpid()}\n")
    writer_lock_fd.flush()
    logger.info(f"Single-writer lock acquired for {index} (PID {os.getpid()})")

    # ── Init schemas ──
    db = duckdb.connect(str(v31_db_path))
    db.execute("PRAGMA memory_limit='128MB'")
    init_v31_schema(db, index)
    db.close()

    init_multitf_schema(multitf_db_path)

    # ── Data source ──
    ds = DataSource(index=index)
    buf = IndicatorBuffer()

    # Warmup indicator buffer from log file
    ohlcv_log = Path("/home/trading_ceo/brahmand/logs") / f"v3_ohlcv_{index}.log"
    if ohlcv_log.exists():
        buf.warmup_from_log(str(ohlcv_log))
        logger.info(f"Warmup: buffer loaded {len(buf.buf)} bars from {ohlcv_log}")

    # ── Redis ──
    redis_client = None
    try:
        redis_client = redis.Redis(
            host="localhost", port=6379, db=0, decode_responses=True
        )
        redis_client.ping()
        logger.info("Redis connected")
    except Exception as e:
        logger.warning(f"Redis unavailable: {e}")

    # ── In-memory bar buffer (ring buffer for multi-TF aggregation) ──
    bar_buffer = deque(maxlen=400)

    # ── Pre-check imports for optional modules ──
    smc_imported, st_imported, adv_imported = False, False, False
    try:
        import varaha_smc_and_logger  # noqa

        smc_imported = True
    except Exception:
        pass
    try:
        import varaha_multiframe_supertrend  # noqa

        st_imported = True
    except Exception:
        pass
    try:
        import varaha_advanced_indicators  # noqa

        adv_imported = True
    except Exception:
        pass

    # ── State ──
    daily_done = False
    iterations = 0
    prev_day_data = None
    last_date = None
    open_price = None
    prev_close = None
    last_aggregation_ts = None
    _last_ema_ts = None

    # CSV logger
    try:
        from varaha_smc_and_logger import CSVLogger, export_to_csv

        csv_logger = CSVLogger(data_dir="/home/trading_ceo/data/csv", retention_days=14)
    except Exception:
        csv_logger = None

    # Load EMA aggregator
    try:
        from ema_aggregator import update_ema
    except Exception:
        update_ema = None

    gc.collect()

    # ── Main capture loop ──
    while True:
        if not is_market_hours():
            if datetime.now().time() > dt_time(15, 31):
                logger.info("Market closed — exiting")
                break
            time.sleep(30)
            continue

        now = datetime.now()
        today = now.date()

        # Day change detection
        if prev_day_data is None and not daily_done:
            prev_day = (today - timedelta(days=1)).isoformat()
            try:
                _tmp_db = duckdb.connect(str(v31_db_path), read_only=True)
                try:
                    prev_day_data = get_prev_day_summary(_tmp_db, prev_day, index)
                finally:
                    _tmp_db.close()
            except Exception as e:
                logger.warning(f"prev_day_summary fetch failed: {e}")
                prev_day_data = None

        if last_date is not None and today != last_date:
            daily_done = False
            buf = IndicatorBuffer()
            bar_buffer.clear()
            open_price = None
            prev_close = None
            last_aggregation_ts = None
            _last_ema_ts = None

        last_date = today

        # Reconnect DuckDB for each write (prevents stale locks)
        try:
            db = duckdb.connect(str(v31_db_path))
            db.execute("PRAGMA memory_limit='128MB'")
        except Exception as e:
            logger.error(f"DuckDB v3.1 connect failed: {e}")
            time.sleep(5)
            continue

        try:
            snap, captured_daily = capture_one_minute(
                db,
                ds,
                buf,
                daily_done,
                prev_day_data,
                open_price,
                prev_close,
                redis_client,
                bar_buffer,
                smc_imported,
                st_imported,
                adv_imported,
            )
            if captured_daily:
                daily_done = True
                if open_price is None and "open_price" in snap:
                    open_price = snap["open_price"]
                if prev_close is None and "prev_close" in snap:
                    prev_close = snap["prev_close"]

            iterations += 1
            logger.info(
                f"[{iterations}] {index} Spot: {snap['spot']} | Buffer: {len(buf.buf)}"
            )
        except Exception as e:
            logger.error(f"Capture error: {type(e).__name__}: {e}", exc_info=True)
        finally:
            try:
                db.close()
            except Exception:
                pass

        # ── Multi-TF Aggregation (every 60 seconds) ──
        now = datetime.now()
        if (
            last_aggregation_ts is None
            or (now - last_aggregation_ts).total_seconds() >= 60
        ):
            try:
                if len(bar_buffer) > 0:
                    bars = list(bar_buffer)

                    # Update 1-min EMA (only new bars since last cycle)
                    if update_ema:
                        last_ts = None
                        for bar in bars:
                            if _last_ema_ts and bar["timestamp"] <= _last_ema_ts:
                                continue
                            try:
                                update_ema(bar["close"], tf="1min")
                                last_ts = bar["timestamp"]
                            except Exception:
                                pass
                        if last_ts:
                            _last_ema_ts = last_ts

                    # Aggregate and write each timeframe
                    for tf_min in MULTITF_MINUTES:
                        agg_bars = aggregate_multitf(bars, tf_min, index)
                        if agg_bars:
                            write_multitf_bars(multitf_db_path, agg_bars)

                            # Update multi-TF EMA (exclude last/in-progress bar)
                            tf_name = MULTITF_EMA_MAP.get(tf_min)
                            if update_ema and tf_name and len(agg_bars) > 1:
                                for bar in agg_bars[:-1]:
                                    try:
                                        update_ema(bar["close"], tf=tf_name)
                                    except Exception:
                                        pass

                    logger.debug(
                        f"Aggregated {len(bars)} 1-min bars to {MULTITF_MINUTES} multi-TF"
                    )
            except Exception as e:
                logger.error(f"Aggregation error: {type(e).__name__}: {e}")
            last_aggregation_ts = now
            gc.collect()

        sleep_until_next_minute()

    # ── Clean exit ──
    logger.info(f"Capture exited. {iterations} bars captured for {index}")
    if redis_client:
        try:
            redis_client.close()
        except Exception:
            pass


def main():
    parser = argparse.ArgumentParser(description="Data Capture Combined — Bulletproof")
    parser.add_argument(
        "--index", type=str, default="NIFTY", choices=["NIFTY", "SENSEX"]
    )
    args = parser.parse_args()

    if is_market_holiday():
        logger.info(f"Market holiday today — exiting")
        return

    run_combined(args.index)


if __name__ == "__main__":
    main()
