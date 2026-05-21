#!/usr/bin/env python3
"""
Mock Broker Client - Replays recorded data for testing Orbiter off-hours

Modes (--mode):
    simulation (default): Captured data, no broker hits
    paper: Live data, no order execution
    live: Full trading with real orders

Usage:
    # Default - simulation mode (captured data, no broker hits)
    python -m orbiter.main --strategyCode=n1
    python -m orbiter.main --mode=simulation --strategyCode=n1

    # Paper trading - Live market data, no actual orders
    python -m orbiter.main --mode=paper --strategyCode=n1

    # Live trading - Real orders placed
    python -m orbiter.main --mode=live --strategyCode=n1

With custom data file:
    python -m orbiter.main --mode=simulation --strategyCode=n1 --mock_data_file=/path/to/data.json
"""
import os
import json
import logging
import time
from typing import Dict, Optional, Any, List, Callable
from pathlib import Path

logger = logging.getLogger(__name__)


class MockExecutor:
    def get_positions(self):
        return []

    def get_order_history(self):
        return []

    def place_future_order(self, *args, **kwargs):
        return {'ok': True, 'mock': True}

    def place_option_order(self, *args, **kwargs):
        return {'ok': True, 'mock': True}

    def place_spread(self, *args, **kwargs):
        return {'ok': True, 'mock': True}


class MockBrokerClient:
    """
    Mock BrokerClient that replays pre-recorded candle/tick data.
    Used for testing Orbiter outside market hours.
    """

    @property
    def executor(self):
        return MockExecutor()
    
    _DEFAULT_DATA_FILES = {
        'nfo': 'orbiter/test_data/nfo_index_data.json',
        'bfo': 'orbiter/test_data/bfo_index_data.json',
        'mcx': 'orbiter/test_data/mcx_instrument_data.json',
    }
    
    _LEGACY_DATA_FILES = {
        'nfo': '/root/.openclaw/agents/main/workspace/memory/OrbiterTestData/nfo_data.json',
        'bfo': '/root/.openclaw/agents/main/workspace/memory/OrbiterTestData/bfo_data.json',
        'mcx': '/root/.openclaw/agents/main/workspace/memory/OrbiterTestData/mcx_data.json',
    }
    
    def __init__(self, project_root: str = None, config_path: str = None, segment_name: str = 'nfo', simulation_date: str = None, strategy_id: str = None):
        self.project_root = project_root or os.getcwd()
        self.segment_name = segment_name.lower()
        self.constants = None
        self.SYMBOLDICT: Dict[str, Dict[str, Any]] = {}
        self._tick_callbacks = []
        self._priming_interval = 5
        self._data_file = None
        self._candle_data = {}
        self._replay_index = 0
        self._replaying = False
        self._simulation_date = simulation_date
        self._strategy_id = strategy_id
        self._zip_cache = {}  # Cache for zip data
        
        # Add mock resolver and master for compatibility
        self.resolver = MockResolver()
        self.master = MockMaster()
        
        # Add mock margin calculator for compatibility
        from orbiter.utils.margin.margin_calculator import MarginCalculator
        self.margin = MarginCalculator(self.master, cache_path=None)
        
        self.conn = MockConnection(self)
        
        self._load_data()
        self._init_constants()
    
    def _init_constants(self):
        """Initialize constants manager"""
        from orbiter.utils.constants_manager import ConstantsManager
        self.constants = ConstantsManager.get_instance()
    
    def _get_zip_dates(self) -> list:
        """Get sorted list of all available dates in intraday_data.zip"""
        import zipfile
        
        zip_path = '/home/trading_ceo/data/intraday_data.zip'
        if not os.path.exists(zip_path):
            return []
        
        try:
            zf = zipfile.ZipFile(zip_path)
            dates = set()
            for name in zf.namelist():
                if name.startswith('intraday1pct/') and name.endswith('.json') and '__MACOSX' not in name:
                    # Extract date from filename like RELIANCE_2025-03-15.json
                    parts = name.split('_')
                    if len(parts) >= 2:
                        date_str = parts[-1].replace('.json', '')
                        # Only include valid dates (YYYY-MM-DD format)
                        if len(date_str) == 10 and date_str[4] == '-':
                            dates.add(date_str)
            return sorted(list(dates))
        except Exception as e:
            logger.warning(f"Could not read dates from zip: {e}")
            return []
    
    def _get_random_simulation_date(self) -> str:
        """Pick a random date from available intraday data"""
        import random
        
        dates = self._get_zip_dates()
        if not dates:
            logger.warning("intraday_data.zip not found or has no dates, using fallback date")
            return '2025-03-30'
        
        selected = random.choice(dates)
        logger.info(f"🎲 Random simulation date selected: {selected} (from {len(dates)} available dates)")
        return selected
    
    def _load_data(self):
        """Load recorded data based on strategy type"""
        use_zip_for_stocks = self._uses_zip_data()
        use_silver_csv = self._uses_silver_csv()
        
        logger.info(f"MockBrokerClient: _load_data called - strategy_id={self._strategy_id}, segment={self.segment_name}, use_zip={use_zip_for_stocks}, use_mcx_csv={use_silver_csv}")
        
        if use_zip_for_stocks:
            self._load_from_zip()
        
        if use_silver_csv:
            self._load_from_mcx_csv()
        else:
            self._load_from_static_files()
    
    def _uses_zip_data(self) -> bool:
        """Check if strategy uses zip data (n1/s1 for stock scanning)"""
        stock_strategies = ['nifty_fno_topn_trend', 'bsensex_bfo_topn_trend']
        stock_codes = ['n1', 's1', 'x1']
        
        strat_id = self._strategy_id or ''
        
        # Check strategy_id (full name)
        if strat_id in stock_strategies:
            return True
        
        # Check strategy code (short code like n1, s1)
        if strat_id in stock_codes:
            return True
        
        config_path = os.path.join(self.project_root, 'orbiter', 'config', 'strategies.json')
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    config = json.load(f)
                    codes = config.get('strategy_codes', {})
                    for code, strategy_name in codes.items():
                        if strategy_name in stock_strategies and code in stock_codes:
                            if strat_id == code:  # Fixed: compare to code, not strategy_name
                                return True
            except:
                pass
        
        return False
    
    def _uses_silver_csv(self) -> bool:
        """Check if strategy uses silver CSV data (m1 for MCX commodities)"""
        mcx_strategies = ['mcx_trend_follower']
        mcx_codes = ['m1', 'x2']
        
        strat_id = self._strategy_id or ''
        
        if strat_id in mcx_strategies:
            return True
        if strat_id in mcx_codes:
            return True
        
        config_path = os.path.join(self.project_root, 'orbiter', 'config', 'strategies.json')
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    config = json.load(f)
                    codes = config.get('strategy_codes', {})
                    for code, strategy_name in codes.items():
                        if strategy_name in mcx_strategies and code in mcx_codes:
                            if strat_id == code:
                                return True
            except:
                pass
        
        return False
    
    def _is_index_token(self, token: str) -> bool:
        """Check if token is an index (NIFTY, BANKNIFTY, etc.)"""
        index_tokens = {'26013', '5851', '26037', '26074', '26013'}
        return str(token) in index_tokens
    
    def _load_from_zip(self):
        """Load data from intraday_data.zip for stock strategies"""
        import zipfile
        
        zip_path = '/home/trading_ceo/data/intraday_data.zip'
        if not os.path.exists(zip_path):
            logger.error(f"MockBrokerClient: intraday_data.zip not found at {zip_path}")
            return
        
        # Get simulation date (random if not set)
        sim_date = self._simulation_date
        if not sim_date:
            sim_date = self._get_random_simulation_date()
        
        # If date not in zip, keep trying random dates until we find one with data
        max_retries = 10
        retry_count = 0
        
        try:
            zf = zipfile.ZipFile(zip_path)
            
            while retry_count < max_retries:
                self._simulation_date = sim_date
                logger.info(f"MockBrokerClient: Loading data for date {sim_date} from zip")
                
                # Load candles for all stocks for the given date
                loaded_count = 0
                for name in zf.namelist():
                    if '__MACOSX' in name:
                        continue
                    
                    # Match files for the simulation date - format: intraday1pct/RELIANCE/RELIANCE_2025-03-24.json
                    if f"_{sim_date}.json" in name:
                        # Extract symbol from path like intraday1pct/RELIANCE/RELIANCE_2025-03-15.json
                        parts = name.split('/')
                        if len(parts) >= 2:
                            symbol = parts[1]  # e.g., RELIANCE
                        
                        with zf.open(name) as f:
                            candles = json.load(f)
                        
                        # Convert to standard format
                        formatted_candles = self._format_candles_from_zip(candles, symbol)
                        
                        # Store in SYMBOLDICT for broker interface
                        # Use symbol name as token (for zip data)
                        key = f"NSE|{symbol}"
                        self.SYMBOLDICT[key] = {
                            'symbol': symbol,
                            'token': symbol,  # Use symbol name as token for zip data
                            'exchange': 'NSE',
                            'candles': formatted_candles
                        }
                        # Store with multiple keys for flexible lookup
                        self.SYMBOLDICT[symbol] = self.SYMBOLDICT[key]
                        self.SYMBOLDICT[f"NSE|{symbol.upper()}"] = self.SYMBOLDICT[key]
                        
                        # Also add BFO/BSE mappings for s1 strategy (same stocks, different exchange)
                        self.SYMBOLDICT[f"BSE|{symbol}"] = self.SYMBOLDICT[key]
                        self.SYMBOLDICT[f"BFO|{symbol}"] = self.SYMBOLDICT[key]
                        
                        # Also try to add numeric tokens from instruments.json
                        strategy_paths = [
                            os.path.join(self.project_root, 'orbiter', 'strategies', 'nifty_fno_topn_trend', 'instruments.json'),
                            os.path.join(self.project_root, 'orbiter', 'strategies', 'bsensex_bfo_topn_trend', 'instruments.json'),
                            os.path.join(self.project_root, 'orbiter', 'strategies', 'mcx_trend_follower', 'instruments.json'),
                        ]
                        for instruments_path in strategy_paths:
                            if os.path.exists(instruments_path):
                                try:
                                    with open(instruments_path, 'r') as f:
                                        instruments = json.load(f)
                                    for inst in instruments:
                                        if inst.get('symbol', '').upper() == symbol.upper():
                                            numeric_token = inst.get('token', '')
                                            if numeric_token:
                                                # NSE mapping
                                                self.SYMBOLDICT[f"NSE|{numeric_token}"] = self.SYMBOLDICT[key]
                                                # BFO mapping for s1 strategy (same stocks, different exchange)
                                                self.SYMBOLDICT[f"BFO|{numeric_token}"] = self.SYMBOLDICT[key]
                                                self.SYMBOLDICT[f"BSE|{numeric_token}"] = self.SYMBOLDICT[key]
                                except:
                                    pass
                        
                        loaded_count += 1
                
                # If no data loaded, pick a new random date and retry
                if loaded_count == 0:
                    retry_count += 1
                    sim_date = self._get_random_simulation_date()
                    logger.warning(f"MockBrokerClient: No data for {self._simulation_date}, retrying with {sim_date} (attempt {retry_count}/{max_retries})")
                    continue
                
                # Success - found data
                logger.info(f"MockBrokerClient: Loaded {loaded_count} symbols from zip for {sim_date}")
                break
            
        except Exception as e:
            logger.error(f"MockBrokerClient: Failed to load from zip: {e}")
    
    def _format_candles_from_zip(self, candles: list, symbol: str) -> list:
        """Convert zip format to broker format"""
        formatted = []
        for c in candles:
            formatted.append({
                'stat': 'Ok',
                'time': c.get('date', ''),
                'into': str(c.get('open', 0)),
                'inth': str(c.get('high', 0)),
                'intl': str(c.get('low', 0)),
                'intc': str(c.get('close', 0)),
                'intvwap': '0.00',
                'intv': str(c.get('volume', 0)),
                'intoi': '0',
                'v': str(c.get('volume', 0)),
                'oi': '0'
            })
        return formatted
    
    def _load_from_static_files(self):
        """Load data from static JSON files (for n2/s2/m1)"""
        # Priority: env var > local project location > legacy location
        custom_file = os.environ.get('ORBITER_MOCK_DATA_FILE')
        if custom_file and os.path.exists(custom_file):
            self._data_file = custom_file
            logger.info(f"MockBrokerClient: Using custom data file from env: {self._data_file}")
        else:
            # Try local project directory first
            default_file = self._DEFAULT_DATA_FILES.get(self.segment_name, self._DEFAULT_DATA_FILES['nfo'])
            local_file = os.path.join(self.project_root, default_file)
            if os.path.exists(local_file):
                self._data_file = local_file
                logger.info(f"MockBrokerClient: Using local data file: {self._data_file}")
            else:
                # Fallback to legacy location
                legacy_file = self._LEGACY_DATA_FILES.get(self.segment_name)
                if legacy_file and os.path.exists(legacy_file):
                    self._data_file = legacy_file
                    logger.info(f"MockBrokerClient: Using legacy data file: {self._data_file}")
                else:
                    logger.warning(f"MockBrokerClient: No data file found. Using synthetic data.")
            return
        
        try:
            with open(self._data_file, 'r') as f:
                data = json.load(f)
            
            # Parse candle format data
            for symbol, info in data.items():
                if isinstance(info, dict) and 'candles' in info:
                    exchange = info.get('exchange', 'NSE')
                    token = info.get('token', '')
                    candles = info.get('candles', [])
                    
                    key = f"{exchange}|{token}"
                    self.SYMBOLDICT[key] = {
                        'symbol': symbol,
                        'token': token,
                        'exchange': exchange,
                        'candles': candles
                    }
                    
                    # Also store by symbol name
                    short_symbol = symbol.split('_')[-1] if '_' in symbol else symbol
                    self.SYMBOLDICT[f"{exchange}|{short_symbol}"] = self.SYMBOLDICT[key]
                    self.SYMBOLDICT[short_symbol] = self.SYMBOLDICT[key]
            
            logger.info(f"MockBrokerClient: Loaded {len(self.SYMBOLDICT)} instruments from {self._data_file}")
        except Exception as e:
            logger.error(f"MockBrokerClient: Failed to load data: {e}")
    
    def _load_from_silver_csv(self):
        """Load MCX silver data from 1-min CSV file"""
        csv_path = '/home/trading_ceo/data/Silver_1min.csv'
        if not os.path.exists(csv_path):
            csv_path = '/home/trading_ceo/data/Silver_IST_Final.csv'
            if not os.path.exists(csv_path):
                logger.error(f"MockBrokerClient: Silver CSV not found")
                return
        
        logger.info(f"MockBrokerClient: Loading silver from {csv_path}")
        
        try:
            import csv
            candles = []
            with open(csv_path, 'r') as f:
                reader = csv.reader(f)
                header = next(reader)
                for row in reader:
                    if len(row) >= 6:
                        candles.append({
                            'stat': 'Ok',
                            'time': row[0],
                            'into': row[1],
                            'inth': row[2],
                            'intl': row[3],
                            'intc': row[4],
                            'intvwap': '0.00',
                            'intv': row[5],
                            'intoi': '0',
                            'v': row[5],
                            'oi': '0'
                        })
            
            self.SYMBOLDICT['SILVER'] = {
                'symbol': 'SILVER',
                'token': 'SILVER',
                'exchange': 'MCX',
                'candles': candles
            }
            self.SYMBOLDICT['MCX|SILVER'] = self.SYMBOLDICT['SILVER']
            # Add token mappings for instruments.json symbols
            self.SYMBOLDICT['457532'] = self.SYMBOLDICT['SILVER']  # SILVER token
            self.SYMBOLDICT['457533'] = self.SYMBOLDICT['SILVER']  # SILVERM token
            self.SYMBOLDICT['457534'] = self.SYMBOLDICT['SILVER']  # SILVERMIC token
            
            logger.info(f"MockBrokerClient: Loaded {len(candles)} silver candles from CSV")
        except Exception as e:
            logger.error(f"MockBrokerClient: Failed to load silver CSV: {e}")
    
    def _aggregate_to_1min(self, rows: list) -> list:
        """Aggregate 5-second candles into 1-minute candles"""
        from collections import defaultdict
        
        minute_bars = defaultdict(lambda: {'open': None, 'high': float('-inf'), 'low': float('inf'), 'close': None, 'volume': 0})
        
        for row in rows:
            if len(row) < 6:
                continue
            dt_str = row[0]
            try:
                dt_part = dt_str.split()[1]  # Get time part
                minute = dt_part[:5]  # Get HH:MM
            except:
                continue
            
            open_price = float(row[1])
            high_price = float(row[2])
            low_price = float(row[3])
            close_price = float(row[4])
            volume = int(row[5])
            
            bar = minute_bars[minute]
            if bar['open'] is None:
                bar['open'] = open_price
            bar['high'] = max(bar['high'], high_price)
            bar['low'] = min(bar['low'], low_price)
            bar['close'] = close_price
            bar['volume'] += volume
        
        candles = []
        for minute in sorted(minute_bars.keys()):
            bar = minute_bars[minute]
            candles.append({
                'stat': 'Ok',
                'time': f"2025-01-01 {minute}:00",
                'into': str(bar['open']),
                'inth': str(bar['high']),
                'intl': str(bar['low']),
                'intc': str(bar['close']),
                'intvwap': '0.00',
                'intv': str(bar['volume']),
                'intoi': '0',
                'v': str(bar['volume']),
                'oi': '0'
            })
        
        return candles
    
    def _load_from_gold_csv(self):
        """Load MCX gold data from 1-min CSV file"""
        csv_path = '/home/trading_ceo/data/Gold_1min.csv'
        if not os.path.exists(csv_path):
            csv_path = '/home/trading_ceo/data/Gold_IST_Final.csv'
            if not os.path.exists(csv_path):
                logger.error(f"MockBrokerClient: Gold CSV not found")
                return
        
        logger.info(f"MockBrokerClient: Loading gold from {csv_path}")
        
        try:
            import csv
            candles = []
            with open(csv_path, 'r') as f:
                reader = csv.reader(f)
                header = next(reader)
                for row in reader:
                    if len(row) >= 6:
                        candles.append({
                            'stat': 'Ok',
                            'time': row[0],
                            'into': row[1],
                            'inth': row[2],
                            'intl': row[3],
                            'intc': row[4],
                            'intvwap': '0.00',
                            'intv': row[5],
                            'intoi': '0',
                            'v': row[5],
                            'oi': '0'
                        })
            
            self.SYMBOLDICT['GOLD'] = {
                'symbol': 'GOLD',
                'token': 'GOLD',
                'exchange': 'MCX',
                'candles': candles
            }
            self.SYMBOLDICT['MCX|GOLD'] = self.SYMBOLDICT['GOLD']
            # Add token mappings for instruments.json symbols
            self.SYMBOLDICT['454818'] = self.SYMBOLDICT['GOLD']  # GOLD token from instruments.json
            self.SYMBOLDICT['457519'] = self.SYMBOLDICT['GOLD']  # GOLDM token
            self.SYMBOLDICT['457523'] = self.SYMBOLDICT['GOLD']  # GOLDTEN token
            self.SYMBOLDICT['487664'] = self.SYMBOLDICT['GOLD']  # GOLDGUINEA token
            
            logger.info(f"MockBrokerClient: Loaded {len(candles)} gold candles from CSV")
        except Exception as e:
            logger.error(f"MockBrokerClient: Failed to load gold CSV: {e}")
    
    def _load_from_mcx_csv(self):
        """Load MCX commodities (gold and silver) from CSV files"""
        self._load_from_gold_csv()
        self._load_from_silver_csv()
    
    def register_tick_callback(self, callback: Callable):
        """Register a callback to be called on every tick."""
        self._tick_callbacks.append(callback)
        logger.debug(f"MockBrokerClient: Registered tick callback: {callback.__name__}")
    
    def load_symbol_mapping(self):
        """No-op for mock - just satisfy interface"""
        pass
    
    def download_scrip_master(self, exchange: str):
        """No-op for mock - just satisfy interface"""
        pass
    
    def start_live_feed(self, symbols: List[Any], on_tick_callback: Callable = None, verbose: bool = False):
        """
        Simulate live feed by replaying candle data as ticks.
        Uses both _candle_data (static files) and SYMBOLDICT (zip data).
        """
        logger.info(f"MockBrokerClient: Starting live feed for {len(symbols)} symbols...")
        
        callback = on_tick_callback or (self._tick_callbacks[0] if self._tick_callbacks else None)
        if not callback:
            logger.warning("MockBrokerClient: No callback provided for live feed")
            return
        
        self._replaying = True
        
        # Flatten all candles into chronological list
        all_candles = []
        
        # Collect from both _candle_data (static) and SYMBOLDICT (zip)
        data_sources = {}
        data_sources.update(self._candle_data)
        # Also add from SYMBOLDICT (exclude entries without candles)
        for key, info in self.SYMBOLDICT.items():
            if isinstance(info, dict) and 'candles' in info and key not in data_sources:
                data_sources[key] = info
        
        for symbol in symbols:
            symbol_key = f"NSE|{symbol}" if '|' not in str(symbol) else symbol
            
            for key, info in data_sources.items():
                if symbol.upper() in key.upper() or symbol in info.get('symbol', '').upper():
                    for candle in info.get('candles', []):
                        all_candles.append({
                            'candle': candle,
                            'symbol': info.get('symbol', key),
                            'token': info.get('token', ''),
                            'exchange': info.get('exchange', 'NSE'),
                            'time': candle.get('time', '')
                        })
        
        # Sort by time
        all_candles.sort(key=lambda x: x['time'])
        
        logger.info(f"MockBrokerClient: Replaying {len(all_candles)} candles...")
        
        for item in all_candles:
            if not self._replaying:
                break
                
            candle = item['candle']
            ltp = float(candle.get('intc', 0))
            
            # Build tick message
            tick_msg = {
                'lp': ltp,
                'last_price': ltp,
                'o': float(candle.get('into', 0)),
                'h': float(candle.get('inth', 0)),
                'l': float(candle.get('intl', 0)),
                'c': ltp,
                'v': candle.get('intv', '0'),
                'oi': candle.get('oi', '0'),
                'time': candle.get('time', ''),
                'ssboe': candle.get('ssboe', '0')
            }
            
            # Update SYMBOLDICT
            key = f"{item['exchange']}|{item['token']}"
            sym = item['symbol']
            self.SYMBOLDICT[key] = {
                'symbol': sym,
                't': sym,
                'token': item['token'],
                'exchange': item['exchange'],
                'ltp': ltp,
                'high': tick_msg['h'],
                'low': tick_msg['l'],
                'volume': int(candle.get('intv', 0)),
                'candles': [candle]
            }
            
            # Call callbacks
            for cb in self._tick_callbacks:
                try:
                    cb(sym, self.SYMBOLDICT[key])
                except Exception as e:
                    logger.error(f"MockBrokerClient: Callback error: {e}")
            
            # Control pace - 50ms per candle
            time.sleep(0.05)
        
        logger.info(f"MockBrokerClient: Replay complete. Sent {len(all_candles)} ticks.")
    
    def prime_candles(self, symbols: List[Any], lookback_mins: int = 120):
        """
        Load historical candle data into SYMBOLDICT.
        This mimics the broker's prime_candles but uses recorded data.
        Uses flexible matching - matches by symbol name regardless of token.
        """
        logger.debug(f"MockBrokerClient: Priming {len(symbols)} symbols...")
        
        matched_count = 0
        
        # Build a mapping from symbol name to data
        # Check both _candle_data (static files) and SYMBOLDICT (zip data)
        symbol_to_data = {}
        
        # First, build from SYMBOLDICT (zip data)
        for key, info in self.SYMBOLDICT.items():
            if isinstance(info, dict) and 'candles' in info:
                data_symbol = info.get('symbol', '')
                if data_symbol:
                    short_name = data_symbol.split('_')[-1] if '_' in data_symbol else data_symbol
                    symbol_to_data[short_name.upper()] = (key, info)
                    symbol_to_data[data_symbol.upper()] = (key, info)
        
        # Then, build from _candle_data (static files)
        for key, info in self._candle_data.items():
            data_symbol = info.get('symbol') or key
            short_name = data_symbol.split('_')[-1] if '_' in data_symbol else data_symbol
            if short_name.upper() not in symbol_to_data:
                symbol_to_data[short_name.upper()] = (key, info)
            if data_symbol.upper() not in symbol_to_data:
                symbol_to_data[data_symbol.upper()] = (key, info)
        
        for item in symbols:
            # Get symbol name (could be in various formats)
            symbol_name = item.get('symbol', '') if isinstance(item, dict) else str(item)
            token = item.get('token', '') if isinstance(item, dict) else str(item)
            exch = item.get('exchange', 'NSE') if isinstance(item, dict) else 'NSE'
            
            # Try to find matching data by symbol name
            lookup_key = symbol_name.upper()
            
            if lookup_key in symbol_to_data:
                key, info = symbol_to_data[lookup_key]
                data_token = info.get('token', token)
                candles = info.get('candles', [])[-lookback_mins:]
                sym = info.get('symbol', key)
                
                # Store with multiple keys for compatibility
                entry = {
                    'symbol': symbol_name,
                    't': symbol_name,
                    'token': data_token,
                    'exchange': exch,
                    'ltp': float(candles[-1]['intc']) if candles else 0,
                    'high': float(candles[-1].get('inth', 0)) if candles else 0,
                    'low': float(candles[-1].get('intl', 0)) if candles else 0,
                    'volume': int(candles[-1].get('intv', 0)) if candles else 0,
                    'candles': candles
                }
                
                self.SYMBOLDICT[f"{exch}|{data_token}"] = entry
                self.SYMBOLDICT[f"NSE|{data_token}"] = entry
                self.SYMBOLDICT[f"NFO|{data_token}"] = entry
                self.SYMBOLDICT[f"MCX|{data_token}"] = entry
                self.SYMBOLDICT[symbol_name] = entry
                self.SYMBOLDICT[key] = entry
                
                matched_count += 1
                logger.debug(f"MockBrokerClient: Primed {symbol_name} (token:{data_token}) with {len(candles)} candles")
        
        if matched_count == 0:
            logger.warning(f"MockBrokerClient: No symbols matched! Data has: {list(symbol_to_data.keys())}")
        
        logger.info(f"MockBrokerClient: Primed {matched_count}/{len(symbols)} symbols")
    
    def get_symbol(self, token, exchange='NSE'):
        """Get symbol for token"""
        key = f"{exchange}|{token}"
        if key in self._candle_data:
            return self._candle_data[key].get('symbol', key)
        return key
    
    def get_company_name(self, token, exchange='NSE'):
        """Get company name for token"""
        return self.get_symbol(token, exchange)
    
    def get_token(self, symbol):
        """Get token for symbol"""
        for key, info in self._candle_data.items():
            if symbol.upper() in info.get('symbol', '').upper():
                return info.get('token', symbol)
        return symbol
    
    def get_ltp(self, key):
        """Get last traded price"""
        return self.SYMBOLDICT.get(key, {}).get('ltp', 0)
    
    def get_dk_levels(self, key):
        """Get dk levels"""
        d = self.SYMBOLDICT.get(key, {})
        return {'ltp': d.get('ltp', 0), 'high': d.get('high', 0), 'low': d.get('low', 0)}
    
    @property
    def TOKEN_TO_SYMBOL(self):
        """Provide dict-like access for compatibility"""
        return {v.get('token'): v.get('symbol') for v in self._candle_data.values()}
    
    @property
    def SYMBOL_TO_TOKEN(self):
        """Provide dict-like access for compatibility"""
        return {v.get('symbol'): v.get('token') for v in self._candle_data.values()}
    
    @property
    def TOKEN_TO_COMPANY(self):
        """Provide dict-like access for compatibility"""
        return {v.get('token'): v.get('symbol') for v in self._candle_data.values()}
    
    @property
    def TOKEN_TO_LOTSIZE(self):
        """Provide dict-like access for compatibility"""
        return {}
    
    @property
    def DERIVATIVE_OPTIONS(self):
        """Provide dict-like access for compatibility"""
        return []
    
    @property
    def DERIVATIVE_LOADED(self):
        """Provide dict-like access for compatibility"""
        return True
    
    @property
    def span_cache(self):
        return {}
    
    def login(self, factor2_override=None):
        """Mock login always succeeds"""
        logger.info("MockBrokerClient: Login successful (mock)")
        return True
    
    def close(self):
        """Close mock connection"""
        self._replaying = False
        logger.info("MockBrokerClient: Connection closed")
    
    def get_limits(self):
        """Return mock limits"""
        return {
            'liquid_cash': 1000000,
            'collateral_value': 0,
            'margin_used': 0,
            'total_power': 1000000,
            'available': 1000000,
            'payin': 0
        }
    
    def get_positions(self):
        """Return empty positions"""
        return []
    
    def get_order_history(self):
        """Return empty order history"""
        return []
    
    def place_put_credit_spread(self, **kwargs):
        """Mock - return success without placing"""
        logger.info(f"MockBrokerClient: place_put_credit_spread (mock, no actual order)")
        return {'ok': True, 'mock': True}
    
    def place_call_credit_spread(self, **kwargs):
        """Mock - return success without placing"""
        logger.info(f"MockBrokerClient: place_call_credit_spread (mock, no actual order)")
        return {'ok': True, 'mock': True}
    
    def place_future_order(self, **kwargs):
        """Mock - return success without placing"""
        logger.info(f"MockBrokerClient: place_future_order (mock, no actual order)")
        return {'ok': True, 'mock': True}
    
    def place_spread(self, spread_details: Dict = None, execute: bool = False, product_type: str = 'C', price_type: str = 'L', *args, **kwargs):
        """Mock - return success without placing"""
        logger.info(f"MockBrokerClient: place_spread (mock, no actual order)")
        return {'ok': True, 'mock': True}
    
    def get_option_theta(self, symbol: str, expiry_date: str, strike_price: float, option_type: str) -> Optional[float]:
        """Mock theta return"""
        return -0.5
    
    def get_near_future(self, symbol, exchange='NFO'):
        """Mock near future"""
        return {'token': 'mock_token', 'tsym': symbol}
    
    def get_credit_spread_contracts(self, symbol, ltp, side, hedge_steps=4, expiry_type="monthly", instrument="OPTSTK"):
        """Mock credit spread contracts"""
        return {'ok': False, 'reason': 'mock_mode'}
    
    def calculate_span_for_spread(self, spread, product_type="I", haircut=0.20):
        """Mock span calculation"""
        return 0
    
    def calculate_future_margin(self, future_details, product_type="I", haircut=0.20):
        """Mock margin calculation"""
        return 0
    
    def get_option_ltp_by_symbol(self, tsym):
        """Mock option LTP"""
        return 0
    
    def load_nfo_futures_map(self):
        """No-op for mock"""
        pass
    
    def set_span_cache_path(self, path):
        """No-op for mock"""
        pass
    
    def load_span_cache(self):
        """No-op for mock"""
        pass
    
    def save_span_cache(self):
        """No-op for mock"""
        pass
    
    @property
    def api(self):
        """Return a mock API object"""
        return MockApi()
    
    @property
    def exchange_config(self):
        """Return empty exchange config"""
        return {}


class MockApi:
    """Mock API object for compatibility"""
    
    def get_time_price_series(self, exchange, token, starttime, endtime, interval):
        """Return empty - data comes from SYMBOLDICT"""
        return []
    
    def get_quotes(self, exchange, token):
        """Return mock quote"""
        return {'lp': 0, 'ltp': 0}
    
    def option_greek(self, **kwargs):
        """Return mock greek"""
        return {'stat': 'Ok', 'theta': '-0.5'}
    
    def get_limits(self):
        """Return mock limits"""
        return {'stat': 'Ok', 'cash': '1000000', 'collateral': '0', 'marginused': '0'}
    
    def get_positions(self):
        """Return empty positions"""
        return []
    
    def get_order_book(self):
        """Return empty order book"""
        return []


class MockConnection:
    def __init__(self, client):
        self.client = client
        self.tick_handler = MockTickHandler(client)
        self.api = MockApi()
        self.cred = {'user': 'mock_user'}


class MockTickHandler:
    def __init__(self, client):
        self.client = client
        self.SYMBOLDICT = client.SYMBOLDICT


class MockResolver:
    """Mock resolver for contract lookups"""
    
    def __init__(self):
        pass
    
    def get_near_future(self, symbol, exchange, api):
        return {'token': 'mock_token', 'tsym': symbol}
    
    def get_credit_spread_contracts(self, symbol, ltp, side, hedge_steps, expiry_type, instrument):
        return {'ok': False, 'reason': 'mock_mode'}
    
    def resolve_option_symbol(self, *args, **kwargs):
        return {'ok': False, 'reason': 'mock_mode'}
    
    def resolve_futures_symbol(self, *args, **kwargs):
        return {'token': 'mock_token', 'tsym': 'mock'}
    
    def get_option_contracts(self, *args, **kwargs):
        return []


class MockMaster:
    """Mock scrip master for token lookups"""
    
    def __init__(self):
        self.TOKEN_TO_SYMBOL = {}
        self.SYMBOL_TO_TOKEN = {}
        self.TOKEN_TO_COMPANY = {}
        self.TOKEN_TO_LOTSIZE = {}
        self.DERIVATIVE_OPTIONS = []
        self.DERIVATIVE_LOADED = True
    
    def load_mappings(self, segment_name):
        pass
