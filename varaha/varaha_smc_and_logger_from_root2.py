"""
Varaha SMC + CSV Logger Integration Module
==========================================

This module provides two key features for data_capture_v3_duckdb.py:

1. SMC (Smart Money Concepts) Analysis:
   - Order blocks, Fair value gaps, Liquidity levels
   - Market structure analysis, SMC strength scoring
   - Lightweight implementation using 50-candle rolling window

2. CSV Logger:
   - Rolling daily CSV files (14/30 day retention)
   - Automatic compression of old files
   - Automatic cleanup of expired files
   - Real-time data export for accessibility

Usage:
  In data_capture_v3_duckdb.py:

  # At top of file:
  from varaha_smc_and_logger import compute_smc_indicators, CSVLogger, export_to_csv

  # In capture_once(), after indicators calculation:
  smc = compute_smc_indicators(buf)

  # Add smc columns to database INSERT and values

  # After database INSERT:
  export_to_csv(csv_logger, db, timestamp, date_str, index_name)
"""

import csv
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import gzip
import shutil
from collections import deque


# ============================================================================
# SECTION 1: SMC (Smart Money Concepts) ANALYSIS
# ============================================================================

def compute_smc_indicators(buf: 'IndicatorBuffer') -> Dict:
    """
    Lightweight SMC analysis on rolling buffer (last 50 candles).

    Detects:
    - Order blocks (consolidation zones)
    - Fair value gaps (unmitigated)
    - Liquidity levels (swing highs/lows)
    - Market structure (HH/HL/LL/LH)
    - SMC strength score (0-100)

    Args:
        buf: IndicatorBuffer instance with rolling candle data

    Returns:
        Dict with SMC indicators:
        {
            'ob_zone_high': float,
            'ob_zone_low': float,
            'ob_strength': int,
            'fvg_high': float,
            'fvg_low': float,
            'fvg_mitigated': bool,
            'swing_high': float,
            'swing_low': float,
            'liquidity_swept': bool,
            'structure_type': str,  # 'HH' | 'HL' | 'LL' | 'LH'
            'structure_confirmed': bool,
            'next_target': float,
            'smc_strength': float  # 0-100
        }
    """
    if len(buf.buf) < 5:
        return {
            'ob_zone_high': None, 'ob_zone_low': None, 'ob_strength': 0,
            'fvg_high': None, 'fvg_low': None, 'fvg_mitigated': False,
            'swing_high': None, 'swing_low': None, 'liquidity_swept': False,
            'structure_type': None, 'structure_confirmed': False,
            'next_target': None, 'smc_strength': None
        }

    result = {}
    window = 50
    candles = list(buf.buf)[-window:]

    # 1. ORDER BLOCK DETECTION (O(50))
    result.update(_find_order_blocks(candles))

    # 2. FAIR VALUE GAP (O(50))
    result.update(_find_fvg(candles))

    # 3. LIQUIDITY LEVELS (O(50))
    result.update(_find_liquidity_levels(candles))

    # 4. MARKET STRUCTURE (O(10))
    result.update(_analyze_structure(candles[-10:]))

    # 5. SMC STRENGTH SCORE
    result['smc_strength'] = _score_smc(result)

    return result


def _find_order_blocks(candles: List[Dict]) -> Dict:
    """Find consolidation zones (order blocks)."""
    if len(candles) < 10:
        return {'ob_zone_high': None, 'ob_zone_low': None, 'ob_strength': 0}

    closes = [c['close'] for c in candles[-20:]]
    atr = _calculate_atr(candles[-14:])

    for i in range(len(closes) - 4):
        window = closes[i:i+4]
        if max(window) - min(window) <= atr * 0.5:
            return {
                'ob_zone_high': max(window),
                'ob_zone_low': min(window),
                'ob_strength': len(window)
            }

    return {'ob_zone_high': None, 'ob_zone_low': None, 'ob_strength': 0}


def _find_fvg(candles: List[Dict]) -> Dict:
    """Find Fair Value Gaps (unmitigated)."""
    if len(candles) < 2:
        return {'fvg_high': None, 'fvg_low': None, 'fvg_mitigated': False}

    current = candles[-1]
    prev = candles[-2]
    atr = _calculate_atr(candles[-14:])

    # Bullish FVG
    if prev['low'] < current['high'] and prev['close'] < current['low']:
        gap_size = current['low'] - prev['high']
        if gap_size > atr * 0.2:
            return {
                'fvg_high': current['low'],
                'fvg_low': prev['high'],
                'fvg_mitigated': current['low'] <= prev['close']
            }

    # Bearish FVG
    if prev['high'] > current['low'] and prev['close'] > current['high']:
        gap_size = prev['low'] - current['high']
        if gap_size > atr * 0.2:
            return {
                'fvg_high': prev['low'],
                'fvg_low': current['high'],
                'fvg_mitigated': current['high'] >= prev['close']
            }

    return {'fvg_high': None, 'fvg_low': None, 'fvg_mitigated': False}


def _find_liquidity_levels(candles: List[Dict]) -> Dict:
    """Find recent swing highs/lows (liquidity levels)."""
    if len(candles) < 5:
        return {'swing_high': None, 'swing_low': None, 'liquidity_swept': False}

    last_20 = candles[-20:]
    swing_high = max(c['high'] for c in last_20)
    swing_low = min(c['low'] for c in last_20)
    current_close = candles[-1]['close']

    liquidity_swept = (current_close > swing_high or current_close < swing_low)

    return {
        'swing_high': swing_high,
        'swing_low': swing_low,
        'liquidity_swept': liquidity_swept
    }


def _analyze_structure(recent: List[Dict]) -> Dict:
    """Analyze market structure (HH/HL/LL/LH)."""
    if len(recent) < 2:
        return {'structure_type': None, 'structure_confirmed': False, 'next_target': None}

    highs = [c['high'] for c in recent]
    lows = [c['low'] for c in recent]

    if highs[-1] > highs[-2] and lows[-1] > lows[-2]:
        structure = 'HH'
    elif highs[-1] < highs[-2] and lows[-1] < lows[-2]:
        structure = 'LL'
    else:
        structure = 'HH' if highs[-1] > highs[-2] else 'LL'

    next_target = None
    if structure == 'HH':
        next_target = highs[-1] + (highs[-1] - highs[-2])
    elif structure == 'LL':
        next_target = lows[-1] - (lows[-2] - lows[-1])

    return {
        'structure_type': structure,
        'structure_confirmed': len(recent) >= 4,
        'next_target': next_target
    }


def _calculate_atr(candles: List[Dict], period: int = 14) -> float:
    """Quick ATR calculation."""
    if len(candles) < period:
        return 0
    tr_values = []
    for i in range(len(candles)):
        if i == 0:
            tr = candles[i]['high'] - candles[i]['low']
        else:
            tr = max(
                candles[i]['high'] - candles[i]['low'],
                abs(candles[i]['high'] - candles[i-1]['close']),
                abs(candles[i]['low'] - candles[i-1]['close'])
            )
        tr_values.append(tr)
    return sum(tr_values[-period:]) / period


def _score_smc(smc: Dict) -> Optional[float]:
    """SMC strength score (0-100)."""
    score = 0
    count = 0

    if smc.get('ob_strength', 0) >= 3:
        score += 25
        count += 1
    if smc.get('fvg_high') and not smc.get('fvg_mitigated'):
        score += 25
        count += 1
    if smc.get('liquidity_swept'):
        score += 25
        count += 1
    if smc.get('structure_confirmed'):
        score += 25
        count += 1

    return (score / (count * 25) * 100) if count > 0 else None


# ============================================================================
# SECTION 2: CSV LOGGER
# ============================================================================

class CSVLogger:
    """
    Rolling daily CSV logger with automatic compression and cleanup.

    Features:
    - Daily CSV files (separate for market_data and option_snapshots)
    - Automatic gzip compression of old files
    - Automatic deletion of expired files
    - Configurable retention period (14 or 30 days)
    """

    def __init__(self, data_dir: str = '/home/trading_ceo/data/csv',
                 retention_days: int = 14,
                 compress_old: bool = True):
        """
        Initialize CSV logger.

        Args:
            data_dir: Directory to store CSV files
            retention_days: Keep CSV files for N days, then delete
            compress_old: Gzip yesterday's files at startup
        """
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.retention_days = retention_days
        self.compress_old = compress_old

        # Initialize on startup
        self._ensure_today_files()
        self._cleanup_old_files()
        if compress_old:
            self._compress_yesterday_files()

    def _get_today_path(self, data_type: str) -> Path:
        """Get path for today's CSV file."""
        today = datetime.now().strftime('%Y-%m-%d')
        return self.data_dir / f"{today}_{data_type}.csv"

    def _get_yesterday_path(self, data_type: str) -> Path:
        """Get path for yesterday's CSV file."""
        yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
        return self.data_dir / f"{yesterday}_{data_type}.csv"

    def _ensure_today_files(self):
        """Create today's CSV files if they don't exist."""
        for data_type in ['market', 'options']:
            path = self._get_today_path(data_type)
            if not path.exists():
                path.touch()

    def write_market_data(self, columns: list, rows: list):
        """Write market data to daily CSV."""
        if not rows:
            return

        path = self._get_today_path('market')
        is_empty = path.stat().st_size == 0

        with open(path, 'a', newline='') as f:
            writer = csv.writer(f)
            if is_empty:
                writer.writerow(columns)
            writer.writerows(rows)

    def write_options_data(self, columns: list, rows: list):
        """Write options data to daily CSV."""
        if not rows:
            return

        path = self._get_today_path('options')
        is_empty = path.stat().st_size == 0

        with open(path, 'a', newline='') as f:
            writer = csv.writer(f)
            if is_empty:
                writer.writerow(columns)
            writer.writerows(rows)

    def _cleanup_old_files(self):
        """Delete CSV files older than retention_days."""
        cutoff_date = datetime.now() - timedelta(days=self.retention_days)

        for file in self.data_dir.glob('*_market.csv'):
            try:
                date_str = file.stem.split('_')[0]
                file_date = datetime.strptime(date_str, '%Y-%m-%d')
                if file_date < cutoff_date:
                    file.unlink()
            except (ValueError, IndexError):
                pass

        for file in self.data_dir.glob('*_options.csv'):
            try:
                date_str = file.stem.split('_')[0]
                file_date = datetime.strptime(date_str, '%Y-%m-%d')
                if file_date < cutoff_date:
                    file.unlink()
            except (ValueError, IndexError):
                pass

    def _compress_yesterday_files(self):
        """Gzip yesterday's CSV files to save space."""
        for data_type in ['market', 'options']:
            path = self._get_yesterday_path(data_type)
            gz_path = Path(str(path) + '.gz')

            if path.exists() and not gz_path.exists():
                with open(path, 'rb') as f_in:
                    with gzip.open(gz_path, 'wb') as f_out:
                        shutil.copyfileobj(f_in, f_out)
                path.unlink()

    def get_file_sizes(self) -> dict:
        """Get current CSV storage usage."""
        sizes = {'uncompressed': 0, 'compressed': 0}

        for file in self.data_dir.glob('*.csv'):
            sizes['uncompressed'] += file.stat().st_size

        for file in self.data_dir.glob('*.csv.gz'):
            sizes['compressed'] += file.stat().st_size

        return {
            'uncompressed_mb': sizes['uncompressed'] / (1024**2),
            'compressed_mb': sizes['compressed'] / (1024**2),
            'total_mb': (sizes['uncompressed'] + sizes['compressed']) / (1024**2)
        }


def export_to_csv(csv_logger: CSVLogger, db, timestamp: str, date_str: str, index_name: str = 'NIFTY'):
    """
    Export data to daily CSV files.

    Call this after database INSERT in capture_once().

    Args:
        csv_logger: CSVLogger instance
        db: DuckDB connection
        timestamp: ISO timestamp of the capture
        date_str: Date in YYYY-MM-DD format
        index_name: Index name (NIFTY or SENSEX)
    """
    # Get latest market data row
    market_row = db.execute("""
        SELECT timestamp, date, time, trading_day, index_name, spot, futures,
               open_price, prev_close, atm_strike, expiry_weekly, days_to_weekly,
               expiry_next_weekly, days_to_next_weekly, expiry_monthly, days_to_monthly,
               ema_5, ema_20, ema_50, supertrend_value, supertrend_direction,
               adx, atr, rsi, india_vix, vwap, bb_pct_b, bb_width, ema20_slope,
               gap_pct, prev_day_high, prev_day_low, prev_day_range,
               intraday_high, intraday_low, pivot_pp, pivot_r1, pivot_r2, pivot_r3,
               pivot_s1, pivot_s2, pivot_s3, fib_0, fib_236, fib_382, fib_50,
               fib_618, fib_786, fib_100, open_range_high, open_range_low,
               ob_zone_high, ob_zone_low, ob_strength,
               fvg_high, fvg_low, fvg_mitigated,
               swing_high, swing_low, liquidity_swept,
               structure_type, structure_confirmed, next_target, smc_strength,
               iv_current, iv_52w_high, iv_52w_low, iv_rank, iv_regime,
               iv_short, iv_long, iv_slope,
               hv_20, hv_60,
               agg_delta, agg_gamma, agg_vega, agg_theta, wings_delta, body_delta,
               cluster_support, cluster_resistance, distance_to_support, distance_to_resistance,
               session_phase, open_to_current_pct, distance_to_pivot_pct, distance_to_r1_pct, distance_to_s1_pct,
               pcr_total, pcr_atm, sentiment,
               max_pain_strike, call_oi_concentration, put_oi_concentration, oi_skew,
               data_source, buffer_bars
        FROM market_data
        WHERE timestamp = ? AND index_name = ?
        ORDER BY timestamp DESC LIMIT 1
    """, [timestamp, index_name]).fetchall()

    if market_row:
        columns = [
            'timestamp', 'date', 'time', 'trading_day', 'index_name', 'spot', 'futures',
            'open_price', 'prev_close', 'atm_strike', 'expiry_weekly', 'days_to_weekly',
            'expiry_next_weekly', 'days_to_next_weekly', 'expiry_monthly', 'days_to_monthly',
            'ema_5', 'ema_20', 'ema_50', 'supertrend_value', 'supertrend_direction',
            'adx', 'atr', 'rsi', 'india_vix', 'vwap', 'bb_pct_b', 'bb_width', 'ema20_slope',
            'gap_pct', 'prev_day_high', 'prev_day_low', 'prev_day_range',
            'intraday_high', 'intraday_low', 'pivot_pp', 'pivot_r1', 'pivot_r2', 'pivot_r3',
            'pivot_s1', 'pivot_s2', 'pivot_s3', 'fib_0', 'fib_236', 'fib_382', 'fib_50',
            'fib_618', 'fib_786', 'fib_100', 'open_range_high', 'open_range_low',
            'ob_zone_high', 'ob_zone_low', 'ob_strength',
            'fvg_high', 'fvg_low', 'fvg_mitigated',
            'swing_high', 'swing_low', 'liquidity_swept',
            'structure_type', 'structure_confirmed', 'next_target', 'smc_strength',
            'iv_current', 'iv_52w_high', 'iv_52w_low', 'iv_rank', 'iv_regime',
            'iv_short', 'iv_long', 'iv_slope',
            'hv_20', 'hv_60',
            'agg_delta', 'agg_gamma', 'agg_vega', 'agg_theta', 'wings_delta', 'body_delta',
            'cluster_support', 'cluster_resistance', 'distance_to_support', 'distance_to_resistance',
            'session_phase', 'open_to_current_pct', 'distance_to_pivot_pct', 'distance_to_r1_pct', 'distance_to_s1_pct',
            'pcr_total', 'pcr_atm', 'sentiment',
            'max_pain_strike', 'call_oi_concentration', 'put_oi_concentration', 'oi_skew',
            'data_source', 'buffer_bars'
        ]
        csv_logger.write_market_data(columns, market_row)

    # Get option snapshots for this minute
    time_prefix = timestamp[:16]  # e.g. '2026-05-05T09:45'
    option_rows = db.execute("""
        SELECT timestamp, date, expiry_label, expiry_date, strike, strike_offset,
               option_type, ltp, volume, oi, iv
        FROM option_snapshots
        WHERE date = ? AND SUBSTRING(timestamp, 1, 16) = ?
    """, [date_str, time_prefix]).fetchall()

    if option_rows:
        columns = [
            'timestamp', 'date', 'expiry_label', 'expiry_date', 'strike', 'strike_offset',
            'option_type', 'ltp', 'volume', 'oi', 'iv'
        ]
        csv_logger.write_options_data(columns, option_rows)
