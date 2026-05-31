"""
Multi-Timeframe SuperTrend Module
==================================

Calculates SuperTrend on 1-min, 5-min, and 15-min timeframes from rolling 1-min candle buffer.

Features:
- Aggregates 1-min candles to 5-min and 15-min OHLC
- Calculates SuperTrend (period=10, multiplier=3) on each timeframe
- Returns direction + value for all three timeframes
- Lightweight: O(50) complexity using rolling buffer

Usage:
  from varaha_multiframe_supertrend import compute_multiframe_supertrend

  # In capture_once(), after indicators calculation:
  st_multi = compute_multiframe_supertrend(buf)

  # st_multi contains:
  # {
  #   'st_1min_direction': 'bullish'/'bearish',
  #   'st_1min_value': 24234.5,
  #   'st_5min_direction': 'bullish'/'bearish',
  #   'st_5min_value': 24234.5,
  #   'st_15min_direction': 'bullish'/'bearish',
  #   'st_15min_value': 24234.5,
  #   'st_consensus': 'bullish'/'bearish'/'mixed'  # 2+ agree
  # }
"""

import numpy as np
from typing import Dict, List, Optional
from collections import deque


def _calculate_atr(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray,
                   period: int = 14) -> np.ndarray:
    """Calculate ATR array."""
    tr = np.zeros_like(closes)
    tr[0] = highs[0] - lows[0]

    for i in range(1, len(closes)):
        tr[i] = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i-1]),
            abs(lows[i] - closes[i-1])
        )

    # Simple moving average of TR
    atr = np.zeros_like(closes)
    atr[:period] = np.mean(tr[:period])

    for i in range(period, len(tr)):
        atr[i] = (atr[i-1] * (period - 1) + tr[i]) / period

    return atr


def _calculate_supertrend(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray,
                         period: int = 10, multiplier: float = 3.0) -> tuple:
    """
    Calculate SuperTrend line and direction.

    Returns: (st_array, direction_array)
      st_array: SuperTrend line values
      direction_array: 1 for bullish, -1 for bearish
    """
    if len(closes) < period + 1:
        return (np.full_like(closes, np.nan), np.zeros_like(closes, dtype=int))

    atr = _calculate_atr(highs, lows, closes, period)
    hl2 = (highs + lows) / 2.0

    # Basic bands
    basic_ub = hl2 + multiplier * atr
    basic_lb = hl2 - multiplier * atr

    # Final bands (with level logic)
    final_ub = np.copy(basic_ub)
    final_lb = np.copy(basic_lb)

    for i in range(1, len(closes)):
        if basic_ub[i] < final_ub[i-1] or closes[i-1] > final_ub[i-1]:
            final_ub[i] = basic_ub[i]
        else:
            final_ub[i] = final_ub[i-1]

        if basic_lb[i] > final_lb[i-1] or closes[i-1] < final_lb[i-1]:
            final_lb[i] = basic_lb[i]
        else:
            final_lb[i] = final_lb[i-1]

    # SuperTrend
    st = np.zeros_like(closes)
    direction = np.zeros_like(closes, dtype=int)

    st[0] = final_ub[0]
    direction[0] = -1  # Start bearish

    for i in range(1, len(closes)):
        if st[i-1] == final_ub[i-1]:
            st[i] = final_ub[i] if closes[i] <= final_ub[i] else final_lb[i]
            direction[i] = -1 if closes[i] <= final_ub[i] else 1
        else:
            st[i] = final_lb[i] if closes[i] >= final_lb[i] else final_ub[i]
            direction[i] = 1 if closes[i] >= final_lb[i] else -1

    return (st, direction)


def _aggregate_to_timeframe(buf: 'IndicatorBuffer', minutes: int) -> tuple:
    """
    Aggregate 1-min candles to N-minute OHLC.

    Returns: (opens, highs, lows, closes, timestamps)
    """
    candles = list(buf.buf)

    if len(candles) < minutes:
        # Not enough data to form one N-min candle
        return (None, None, None, None, None)

    opens = []
    highs = []
    lows = []
    closes = []
    timestamps = []

    # Aggregate in groups of N
    for i in range(minutes - 1, len(candles), minutes):
        start = max(0, i - minutes + 1)
        end = i + 1

        chunk = candles[start:end]
        if len(chunk) >= minutes:
            opens.append(chunk[0]['open'])
            highs.append(max(c['high'] for c in chunk))
            lows.append(min(c['low'] for c in chunk))
            closes.append(chunk[-1]['close'])
            timestamps.append(chunk[-1].get('timestamp', ''))

    if len(closes) < 2:
        # Need at least 2 candles to calculate ST
        return (None, None, None, None, None)

    return (np.array(opens), np.array(highs), np.array(lows),
            np.array(closes), timestamps)


def _st_from_bars(opens: Optional[np.ndarray], highs: Optional[np.ndarray],
                  lows: Optional[np.ndarray], closes: Optional[np.ndarray],
                  period: int = 10, multiplier: float = 3.0) -> Dict:
    """Calculate ST from OHLC bars."""
    if opens is None or closes is None or len(closes) < period:
        return {'direction': None, 'value': None}

    try:
        st_array, direction_array = _calculate_supertrend(
            highs, lows, closes, period=period, multiplier=multiplier
        )

        if st_array is None or len(st_array) == 0:
            return {'direction': None, 'value': None}

        latest_st = float(st_array[-1]) if not np.isnan(st_array[-1]) else None
        latest_dir = direction_array[-1] if direction_array is not None and len(direction_array) > 0 else 0

        # Sanity check: if value is extremely large/small, treat as error
        if latest_st is not None and (abs(latest_st) > 1e10 or np.isnan(latest_st) or np.isinf(latest_st)):
            latest_st = None

        direction_str = 'bullish' if latest_dir > 0 else ('bearish' if latest_dir < 0 else None)

        return {'direction': direction_str, 'value': latest_st}
    except Exception:
        return {'direction': None, 'value': None}


def compute_multiframe_supertrend(buf: 'IndicatorBuffer',
                                  period: int = 10,
                                  multiplier: float = 3.0) -> Dict:
    """
    Compute SuperTrend on 1-min, 5-min, and 15-min timeframes.

    Args:
        buf: IndicatorBuffer with rolling 1-min candles
        period: SuperTrend ATR period (default 10)
        multiplier: SuperTrend multiplier (default 3.0)

    Returns:
        {
            'st_1min_direction': 'bullish' | 'bearish' | None,
            'st_1min_value': float | None,
            'st_5min_direction': 'bullish' | 'bearish' | None,
            'st_5min_value': float | None,
            'st_15min_direction': 'bullish' | 'bearish' | None,
            'st_15min_value': float | None,
            'st_consensus': 'bullish' | 'bearish' | 'mixed' | None
        }
    """

    result = {
        'st_1min_direction': None,
        'st_1min_value': None,
        'st_5min_direction': None,
        'st_5min_value': None,
        'st_15min_direction': None,
        'st_15min_value': None,
        'st_consensus': None
    }

    if len(buf.buf) < period:
        return result

    candles = list(buf.buf)

    # 1-MIN SUPERTREND
    try:
        opens_1m = np.array([c['open'] for c in candles], dtype=float)
        highs_1m = np.array([c['high'] for c in candles], dtype=float)
        lows_1m = np.array([c['low'] for c in candles], dtype=float)
        closes_1m = np.array([c['close'] for c in candles], dtype=float)

        st_1m = _st_from_bars(opens_1m, highs_1m, lows_1m, closes_1m,
                             period=period, multiplier=multiplier)
        result['st_1min_direction'] = st_1m['direction']
        result['st_1min_value'] = st_1m['value']
    except Exception:
        pass

    # 5-MIN SUPERTREND — need at least period+5 aggregated bars for stability
    try:
        opens_5m, highs_5m, lows_5m, closes_5m, _ = _aggregate_to_timeframe(buf, 5)

        if closes_5m is not None and len(closes_5m) >= period + 5:
            st_5m = _st_from_bars(opens_5m, highs_5m, lows_5m, closes_5m,
                                 period=period, multiplier=multiplier)
            result['st_5min_direction'] = st_5m['direction']
            result['st_5min_value'] = st_5m['value']
    except Exception:
        pass

    # 15-MIN SUPERTREND — need at least period+5 aggregated bars for stability
    try:
        opens_15m, highs_15m, lows_15m, closes_15m, _ = _aggregate_to_timeframe(buf, 15)

        if closes_15m is not None and len(closes_15m) >= period + 5:
            st_15m = _st_from_bars(opens_15m, highs_15m, lows_15m, closes_15m,
                                  period=period, multiplier=multiplier)
            result['st_15min_direction'] = st_15m['direction']
            result['st_15min_value'] = st_15m['value']
    except Exception:
        pass

    # CONSENSUS (2+ timeframes agree)
    directions = [
        result['st_1min_direction'],
        result['st_5min_direction'],
        result['st_15min_direction']
    ]

    valid_dirs = [d for d in directions if d is not None]
    if len(valid_dirs) >= 2:
        bullish_count = sum(1 for d in valid_dirs if d == 'bullish')
        bearish_count = sum(1 for d in valid_dirs if d == 'bearish')

        if bullish_count >= 2:
            result['st_consensus'] = 'bullish'
        elif bearish_count >= 2:
            result['st_consensus'] = 'bearish'
        else:
            result['st_consensus'] = 'mixed'

    return result
