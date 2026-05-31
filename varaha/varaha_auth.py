"""
🐗 Project Varaha: Authentication Module
Supports multiple brokers with fallback chain:
- Trade broker: s (Shoonya), f (Flattrade)
- Datafeed broker: s (Shoonya), f (Flattrade), y (YahooFinance)

Usage:
    Trade with Shoonya, Data from Flattrade:
        vc = VarahaConnect(trade_broker='s', datafeed_broker='f')
    
    Trade with Shoonya, Data fallback (Shoonya -> Flattrade -> YF):
        vc = VarahaConnect(trade_broker='s', datafeed_broker='s,f,y')
"""

import os
import sys
import yaml
import logging
import pyotp
from datetime import datetime
from typing import Optional, List

# Add API to path
import sys
sys.path.insert(0, '/home/trading_ceo/python-trader/Shoonya_oAuthAPI-py')

# Import the local API helper
from api_helper import NorenApiPy as ShoonyaApi

# Setup logging
log_file = 'varaha_system.log'
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler()
    ]
)


class VarahaConnect:
    """Varaha authentication wrapper with multi-broker support"""
    
    # Broker mappings
    BROKER_NAMES = {
        's': 'Shoonya',
        'f': 'Flattrade', 
        'y': 'YahooFinance'
    }
    
    def __init__(self, cred_file: str = None, 
                 trade_broker: str = 's', datafeed_broker: str = 'f'):
        self.api = None
        self.connected = False
        self.trade_broker = trade_broker
        self.datafeed_broker = datafeed_broker
        
        # Datafeed chain (parsed from comma-separated string)
        self.datafeed_chain = [x.strip() for x in datafeed_broker.split(',')]
        
        self.creds_file = cred_file or '/home/trading_ceo/python-trader/Shoonya_oAuthAPI-py/cred.yml'
        self.config = None
        
        # Trade broker for logging
        trade_name = self.BROKER_NAMES.get(trade_broker, trade_broker)
        df_name = ' -> '.join([self.BROKER_NAMES.get(x, x) for x in self.datafeed_chain])
        logging.info(f"🐗 Varaha: Trade=$trade_name, Datafeed=$df_name")
        
    def load_config(self) -> dict:
        """Load credentials from config file"""
        if not os.path.exists(self.creds_file):
            # Try alternate location
            alt = '/home/trading_ceo/python-trader/ShoonyaApi-py/cred.yml'
            if os.path.exists(alt):
                self.creds_file = alt
        
        with open(self.creds_file, 'r') as f:
            self.config = yaml.safe_load(f)
        
        return self.config
    
    def start_session(self) -> bool:
        """Establish session with trade broker
        
        Tries brokers in priority order based on trade_broker chain.
        """
        # Parse trade broker chain
        trade_chain = [x.strip() for x in self.trade_broker.split(',')]
        
        for broker in trade_chain:
            broker_name = self.BROKER_NAMES.get(broker, broker)
            logging.info(f"🐗 Varaha: Trying trade broker: {broker_name}")
            
            if broker == 's':
                success = self._connect_shoonya()
                if success:
                    return True
            elif broker == 'f':
                success = self._connect_flattrade()
                if success:
                    return True
            else:
                logging.warning(f"🐗 Unknown trade broker: {broker}")
        
        logging.error("🐗 All trade brokers failed")
        return False
    
    def _connect_shoonya(self) -> bool:
        """Connect to Shoonya"""
        try:
            creds = self.load_config()
            
            if ShoonyaApi is None:
                logging.error("🐗 No Shoonya API library available")
                return False
            
            self.api = ShoonyaApi()
            logging.info("🐗 Varaha: Connecting to Shoonya...")
            
            # OAuth header injection
            ret = self.api.injectOAuthHeader(
                creds.get('Access_token'),
                creds.get('UID'),
                creds.get('Account_ID')
            )
            
            logging.info(f"🐗 Varaha: Shoonya login response: {ret}")
            
            if ret:
                limits = self.api.get_limits()
                if limits and limits.get('stat') == 'Ok':
                    self.connected = True
                    logging.info("🐗 Varaha: ✅ Shoonya session established")
                    return True
            
            logging.error("🐗 Shoonya login failed")
            return False
                
        except Exception as e:
            logging.error(f"🐗 Shoonya session error: {e}")
            return False
    
    def _connect_flattrade(self) -> bool:
        """Connect to Flattrade"""
        try:
            # Load Flattrade credentials
            ft_creds_file = '/home/trading_ceo/python-trader/FlattradeApi-py/tokens.json'
            if not os.path.exists(ft_creds_file):
                logging.error("🐗 Flattrade tokens not found")
                return False
            
            with open(ft_creds_file, 'r') as f:
                import json
                ft_tokens = json.load(f)
            
            # Import Flattrade API
            sys.path.insert(0, '/home/trading_ceo/python-trader/FlattradeApi-py')
            from api_helper import NorenApiPy as FlattradeApi
            
            self.api = FlattradeApi()
            logging.info("🐗 Varaha: Connecting to Flattrade...")
            
            # Use access token
            ret = self.api.set_session(
                userid='FT055702',
                password='',
                usertoken=ft_tokens.get('token')
            )
            
            if ret and ret.get('stat') == 'Ok':
                self.connected = True
                logging.info("🐗 Varaha: ✅ Flattrade session established")
                return True
            
            logging.error("🐗 Flattrade login failed")
            return False
                
        except Exception as e:
            logging.error(f"🐗 Flattrade session error: {e}")
            return False
    
    def get_profile(self) -> dict:
        """Fetch user profile / limits"""
        if not self.connected or not self.api:
            return {'stat': 'Not Connected'}
        
        try:
            # Use get_limits as profile equivalent
            limits = self.api.get_limits()
            logging.info(f"🐗 Varaha: Limits retrieved - {limits.get('stat')}")
            return limits
        except Exception as e:
            logging.error(f"🐗 Varaha: Profile error - {e}")
            return {'stat': 'Error', 'message': str(e)}
    
    def get_index_spot(self, index: str, use_yf_fallback: bool = True) -> float:
        """Get current spot price for index
        
        Tries broker API first, falls back to Yahoo Finance if enabled.
        """
        if not self.connected:
            return 0.0
        
        # Map index names to exchange and search text
        index_tokens = {
            'Nifty 50': ('NSE', 'NIFTY'),
            'NIFTY 50': ('NSE', 'NIFTY'),
            'NIFTY': ('NSE', 'NIFTY'),
            'Nifty': ('NSE', 'NIFTY'),
            'Sensex': ('BSE', 'SENSEX'),
            'SENSEX': ('BSE', 'SENSEX'),
            'BankNifty': ('NSE', 'NIFTY BANK'),
            'BANKNIFTY': ('NSE', 'NIFTY BANK'),
        }
        
        exchange, index_token = index_tokens.get(index, ('NSE', index))
        
        try:
            # Use searchscrip to find token
            result = self.api.searchscrip(exchange=exchange, searchtext=index_token)
            
            if result and result.get('values'):
                token = result['values'][0]['token']
                # Get quote
                quote = self.api.get_quotes(exchange, token)
                ltp = float(quote.get('lp', 0))
                if ltp > 0:
                    logging.info(f"🐗 Varaha: {index} = {ltp} (broker)")
                    return ltp
                    
        except Exception as e:
            logging.error(f"🐗 Varaha: Spot price error - {e}")
        
        # Fallback to Yahoo Finance
        if use_yf_fallback:
            logging.info(f"🐗 Varaha: Trying YF fallback for {index}")
            return self.get_index_spot_yf(index)
        
        return 0.0
    
    def get_quotes(self, exchange: str, token: str) -> dict:
        """Get quotes using datafeed broker chain with fallback
        
        Tries brokers in priority order based on datafeed_chain.
        """
        if not self.connected:
            return {'stat': 'Not Connected'}
        
        last_error = None
        
        for broker in self.datafeed_chain:
            broker_name = self.BROKER_NAMES.get(broker, broker)
            
            try:
                if broker == 's':
                    quote = self._get_quotes_shoonya(exchange, token)
                elif broker == 'f':
                    quote = self._get_quotes_flattrade(exchange, token)
                elif broker == 'y':
                    quote = self._get_quotes_yahoo(exchange, token)
                else:
                    continue
                
                if quote and quote.get('stat') != 'Not_Connected':
                    logging.info(f"🐗 Quote from {broker_name}: {quote.get('lp', 'N/A')}")
                    return quote
                    
            except Exception as e:
                last_error = e
                logging.warning(f"🐗 {broker_name} quote failed: {e}")
                continue
        
        logging.error(f"🐗 All datafeed brokers failed: {last_error}")
        return {'stat': 'Error', 'message': str(last_error)}
    
    def _get_quotes_shoonya(self, exchange: str, token: str) -> dict:
        """Get quote from Shoonya"""
        if not self.api:
            return {'stat': 'Not Connected'}
        return self.api.get_quotes(exchange, token)
    
    def _get_quotes_flattrade(self, exchange: str, token: str) -> dict:
        """Get quote from Flattrade"""
        # Use existing connection if already Flattrade
        return self.api.get_quotes(exchange, token)
    
    def _get_quotes_yahoo(self, exchange: str, token: str) -> dict:
        """Get quote from Yahoo Finance
        
        Yahoo Finance symbol mapping:
        - Indices: ^NSEI (Nifty), ^BSESN (Sensex), ^NSEBANK (BankNifty)
        - Stocks: SYMBOL.NS (NSE) or SYMBOL.BO (BSE)
        - Options: Not available on YF - returns error to trigger next broker
        """
        try:
            import yfinance as yf
            
            # Map exchange + token to yfinance symbol
            yf_symbol = self._map_to_yf_symbol(exchange, token)
            
            if not yf_symbol:
                return {'stat': 'Error', 'message': 'Could not map token to yfinance symbol'}
            
            ticker = yf.Ticker(yf_symbol)
            
            # Try fast_info first (faster)
            try:
                info = ticker.fast_info
                ltp = info.get('last_price') or info.get('regular_market_price')
                if ltp and ltp > 0:
                    return {
                        'stat': 'Ok',
                        'lp': float(ltp),
                        'ltp': float(ltp),
                        'symbol': yf_symbol
                    }
            except:
                pass
            
            # Fallback: use history
            hist = ticker.history(period='1d', interval='1m')
            if not hist.empty:
                ltp = hist['Close'].iloc[-1]
                return {
                    'stat': 'Ok',
                    'lp': float(ltp),
                    'ltp': float(ltp),
                    'symbol': yf_symbol
                }
            
            return {'stat': 'Error', 'message': 'No data available'}
                
        except Exception as e:
            logging.error(f"🐗 Yahoo Finance error: {e}")
            return {'stat': 'Error', 'message': str(e)}
    
    def _map_to_yf_symbol(self, exchange: str, token: str) -> Optional[str]:
        """Map broker exchange + token to Yahoo Finance symbol"""
        
        # Index symbols (direct mapping)
        index_tokens = {
            'NSE': {'26000': '^NSEI', 'NIFTY': '^NSEI'},
            'BSE': {'SENSEX': '^BSESN', 'BSESN': '^BSESN'},
        }
        
        # Try to find in index mapping first
        if exchange in index_tokens:
            if token in index_tokens[exchange]:
                return index_tokens[exchange][token]
        
        # Try to find trading symbol from master data
        if hasattr(self, 'master') and self.master:
            for row in getattr(self.master, 'DERIVATIVE_OPTIONS', []):
                if row.get('token') == token and row.get('exchange') == exchange:
                    tsym = row.get('tradingsymbol', '')
                    if tsym:
                        # Determine suffix based on exchange
                        suffix = '.NS' if exchange.upper() in ('NSE', 'NFO') else '.BO'
                        # Remove special characters, keep alphanumeric
                        clean_sym = ''.join(c for c in tsym if c.isalnum())
                        return f"{clean_sym}{suffix}"
        
        # Try as direct symbol input (for indices)
        if token.upper() in ('NIFTY', '^NSEI'):
            return '^NSEI'
        if token.upper() in ('SENSEX', '^BSESN'):
            return '^BSESN'
        if token.upper() in ('BANKNIFTY', 'BANK NIFTY', '^NSEBANK'):
            return '^NSEBANK'
        
        # If it looks like a yfinance symbol already, return as-is
        if token.startswith('^') or token.endswith('.NS') or token.endswith('.BO'):
            return token
        
        # Last resort: assume NSE stock and format
        return f"{token}.NS"
    
    def get_index_spot_yf(self, index_name: str) -> float:
        """Get index spot price using Yahoo Finance
        
        Args:
            index_name: 'NIFTY', 'SENSEX', 'BANKNIFTY'
        """
        index_map = {
            'NIFTY': '^NSEI',
            'Nifty': '^NSEI',
            'SENSEX': '^BSESN',
            'Sensex': '^BSESN',
            'BANKNIFTY': '^NSEBANK',
            'BankNifty': '^NSEBANK',
        }
        
        yf_symbol = index_map.get(index_name, f'^{index_name.upper()}')
        
        try:
            import yfinance as yf
            ticker = yf.Ticker(yf_symbol)
            
            # Try fast_info first
            try:
                info = ticker.fast_info
                ltp = info.get('last_price') or info.get('regular_market_price')
                if ltp and ltp > 0:
                    logging.info(f"🐗 YF {index_name} = {ltp}")
                    return float(ltp)
            except:
                pass
            
            # Fallback: use history
            hist = ticker.history(period='1d', interval='1m')
            if not hist.empty:
                ltp = hist['Close'].iloc[-1]
                logging.info(f"🐗 YF {index_name} = {ltp}")
                return float(ltp)
                
        except Exception as e:
            logging.error(f"🐗 YF spot error for {index_name}: {e}")
        
        return 0.0
    
    def is_connected(self) -> bool:
        """Check connection status"""
        return self.connected


# ============================================================
# Quick Test
# ============================================================
if __name__ == "__main__":
    print("\n" + "="*60)
    print("🐗 VARAHA AUTH CONNECTION TEST")
    print("="*60)
    
    varaha = VarahaConnect()
    
    # Test connection
    print("\n📡 Testing connection...")
    if varaha.start_session():
        print("✅ Connected!")
        
        # Test profile
        print("\n👤 Testing profile...")
        profile = varaha.get_profile()
        print(f"   Profile: {profile}")
        
        # Test TOTP
        print("\n🔐 Testing TOTP...")
        import pyotp
        totp = pyotp.TOTP("HQ5233H3XG5YEWZ3F47CJ43XON6755AR").now()
        print(f"   TOTP: {totp}")
        
        # Test spot
        print("\n📊 Testing spot price...")
        spot = varaha.get_index_spot('Nifty 50')
        print(f"   NIFTY 50: {spot}")
        
    else:
        print("❌ Connection failed!")
    
    print("\n" + "="*60)
    print("✅ TEST COMPLETE")
    print("="*60 + "\n")


# Backward compatibility alias
Varaha = VarahaConnect