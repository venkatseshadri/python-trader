# orbiter/utils/yf_adapter.py
"""
Yahoo Finance adapter for getting ADX and other indicators.
Used for:
- Dynamic strategy selection (ADX check at startup)
- Fallback for scoring when broker data insufficient
"""
import yfinance as yf
import talib
import numpy as np
import logging
import time
import os
import json

logger = logging.getLogger("utils.yf_adapter")

# Mapping of indices to Yahoo Finance symbols
YF_INDEX_SYMBOLS = {
    'SENSEX': '^BSESN',
    'NIFTY': '^NSEI',
    'NIFTY_BANK': '^NSEBANK',
    'BANKEX': '^BSEBK',
}

# Cache: {index_name: {'adx': value, 'timestamp': epoch}}
_ADX_CACHE = {}

# Cache expiry in seconds (15 minutes)
CACHE_EXPIRY_SECONDS = 15 * 60

# Cache file path for persistence across restarts
CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'orbiter', 'data')
os.makedirs(CACHE_DIR, exist_ok=True)
CACHE_FILE = os.path.join(CACHE_DIR, 'adx_cache.json')


def _load_cache_from_file():
    """Load ADX cache from file."""
    global _ADX_CACHE
    try:
        if os.path.exists(CACHE_FILE):
            with open(CACHE_FILE, 'r') as f:
                _ADX_CACHE = json.load(f)
            logger.debug(f"Loaded ADX cache from {CACHE_FILE}: {_ADX_CACHE}")
    except Exception as e:
        logger.warning(f"Could not load ADX cache: {e}")


def _save_cache_to_file():
    """Save ADX cache to file."""
    global _ADX_CACHE
    try:
        with open(CACHE_FILE, 'w') as f:
            json.dump(_ADX_CACHE, f)
        logger.debug(f"Saved ADX cache to {CACHE_FILE}")
    except Exception as e:
        logger.warning(f"Could not save ADX cache to file: {e}")


def _is_cache_valid(index_name: str) -> bool:
    """Check if cached ADX is still valid (within expiry time)."""
    if index_name not in _ADX_CACHE:
        return False
    
    cached_time = _ADX_CACHE[index_name].get('timestamp', 0)
    current_time = time.time()
    
    if current_time - cached_time > CACHE_EXPIRY_SECONDS:
        return False
    
    return True


def get_market_adx(index_name: str = 'SENSEX', interval: str = '5m', force_refresh: bool = False) -> float:
    """
    Get current ADX for an index from Yahoo Finance.
    Uses caching to minimize API calls - only fetches if cache is expired.
    
    Args:
        index_name: Index name (SENSEX, NIFTY, BANKEX)
        interval: Candle interval ('1m', '5m', '15m')
        force_refresh: If True, bypass cache and fetch fresh
    
    Returns:
        ADX value, or -1.0 if calculation fails
    """
    global _ADX_CACHE
    
    # Load cache from file on first call
    if not _ADX_CACHE:
        _load_cache_from_file()
    
    # Return cached value if valid and not forcing refresh
    if not force_refresh and _is_cache_valid(index_name):
        cached_adx = _ADX_CACHE[index_name]['adx']
        age_minutes = (time.time() - _ADX_CACHE[index_name]['timestamp']) // 60
        logger.info(f"📊 {index_name} ADX from cache (age: {age_minutes:.0f} min) = {cached_adx}")
        return cached_adx
    
    symbol = YF_INDEX_SYMBOLS.get(index_name.upper(), '^BSESN')
    
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period='1d', interval=interval)
        
        if df.empty:
            logger.warning(f"YF: No data for {symbol}")
            return -1.0
            
        candle_count = len(df)
        logger.info(f"YF: Got {candle_count} candles for {symbol} at {interval}")
        
        # Need at least 14 candles for ADX 14
        if candle_count < 14:
            # Try smaller interval
            if interval == '5m':
                logger.info(f"YF: 5m has {candle_count} candles, trying 1m")
                return get_market_adx(index_name, '1m', force_refresh=True)
            # If 1m also has <14, try period='5d' with 1m
            logger.info(f"YF: 1m has {candle_count} candles, trying 5d period")
            return get_market_adx_5d(index_name, '1m')
        
        high = df['High'].values
        low = df['Low'].values
        close = df['Close'].values
        
        adx = talib.ADX(high, low, close, timeperiod=14)
        adx_value = round(float(adx[-1]), 2)
        
        # Handle NaN
        if np.isnan(adx_value):
            adx_value = 0.0
        
        # Cache the result
        _ADX_CACHE[index_name] = {
            'adx': adx_value,
            'timestamp': time.time()
        }
        _save_cache_to_file()
        
        logger.info(f"📊 {index_name} ADX = {adx_value} [cached]")
        return adx_value
        
    except Exception as e:
        logger.error(f"YF: Error getting ADX for {symbol}: {e}")
        return -1.0


def get_market_adx_5d(index_name: str = 'SENSEX', interval: str = '5m') -> float:
    """
    Fallback: Get ADX using 5-day period to ensure enough candles.
    Called when period='1d' doesn't provide 14+ candles.
    """
    from orbiter.utils.logger import get_logger
    logger = get_logger('yf_adapter')
    
    symbol = YF_INDEX_SYMBOLS.get(index_name.upper(), '^BSESN')
    
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period='5d', interval=interval)
        
        if df.empty:
            logger.warning(f"YF 5d: No data for {symbol}")
            return -1.0
            
        candle_count = len(df)
        logger.info(f"YF 5d: Got {candle_count} candles for {symbol} at {interval}")
        
        if candle_count < 14:
            logger.warning(f"YF 5d: Not enough candles ({candle_count})")
            return -1.0
        
        high = df['High'].values
        low = df['Low'].values
        close = df['Close'].values
        
        adx = talib.ADX(high, low, close, timeperiod=14)
        adx_value = round(float(adx[-1]), 2)
        
        if np.isnan(adx_value):
            adx_value = 0.0
        
        logger.info(f"📊 {index_name} ADX (5d) = {adx_value}")
        return adx_value
        
    except Exception as e:
        logger.error(f"YF 5d: Error for {symbol}: {e}")
        return -1.0


def get_market_regime(index_name: str = 'SENSEX') -> str:
    """
    Determine market regime based on ADX.
    
    Returns:
        'trending' if ADX >= 25
        'sideways' if ADX < 25
    """
    adx = get_market_adx(index_name)
    if adx < 0:
        return 'unknown'
    return 'trending' if adx >= 25 else 'sideways'


def get_all_indicators(index_name: str = 'SENSEX', interval: str = '5m') -> dict:
    """
    Get all technical indicators from Yahoo Finance.
    
    Returns:
        dict with keys: adx, ema_fast, ema_slow, supertrend_dir, supertrend
    """
    symbol = YF_INDEX_SYMBOLS.get(index_name.upper(), '^BSESN')
    
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period='1d', interval=interval)
        
        if df.empty or len(df) < 14:
            # Try smaller interval if 5m doesn't have enough data
            if interval == '5m':
                logger.info(f"YF: Not enough 5m candles ({len(df)}), trying 1m interval")
                ticker_1m = yf.Ticker(symbol)
                df = ticker_1m.history(period='1d', interval='1m')
                if df.empty or len(df) < 14:
                    logger.warning(f"YF: No data for {symbol} (tried 1m, got {len(df)} rows)")
                    return {}
                interval = '1m'
            else:
                logger.warning(f"YF: No data for {symbol}")
                return {}
        
        high = df['High'].values
        low = df['Low'].values
        close = df['Close'].values
        
        # Calculate all indicators
        adx = talib.ADX(high, low, close, timeperiod=14)
        ema_fast = talib.EMA(close, timeperiod=5)
        ema_slow = talib.EMA(close, timeperiod=20)
        
        # Handle NaN in ADX
        adx_value = float(adx[-1])
        if np.isnan(adx_value):
            adx_value = 0.0
        
        # SuperTrend calculation
        atr = talib.ATR(high, low, close, timeperiod=10)
        hl2 = (high + low) / 2
        upper = hl2 + (3 * atr)
        lower = hl2 - (3 * atr)
        
        # Simple SuperTrend direction (1 = bull, -1 = bear)
        st_dir = 1 if close[-1] > lower[-1] else -1
        
        return {
            'adx': round(adx_value, 2),
            'ema_fast': round(float(ema_fast[-1]), 2),
            'ema_slow': round(float(ema_slow[-1]), 2),
            'supertrend_dir': st_dir,
            'supertrend': round(float(atr[-1] * 3), 2),
        }
        
    except Exception as e:
        logger.error(f"YF: Error getting indicators for {symbol}: {e}")
        return {}