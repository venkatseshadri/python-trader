"""
🐗 Project Varaha - Shoonya Connect & Strike Selection
Step 1: Authentication & Session
Step 2: Dynamic Strike Selection

Author: Kubera 🦞
Date: Apr 20, 2026
"""

import sys
import os
import math
import logging
import yaml
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from NorenRestApiPy.NorenApi import NorenApi
import pyotp

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - VARAHA - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("/tmp/varaha_system.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class VarahaConnect(NorenApi):
    """Varaha Connection Engine - Shoonya API wrapper"""
    
    def __init__(self):
        # Initialize Shoonya NorenApi
        super(VarahaConnect, self).__init__(
            host='https://api.shoonya.com/NorenWClientAPI/',
            websocket='wss://api.shoonya.com/NorenWSAPI/'
        )
        self.config = None
        self.connected = False
        self.user_id = None
        
    def load_config(self, config_path=None):
        """Load configuration from YAML file"""
        if config_path is None:
            parent_dir = os.path.dirname(os.path.abspath(__file__))
            config_path = os.path.join(parent_dir, 'config.yaml')
        
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        logger.info(f"Config loaded from {config_path}")
        return self.config
    
    def load_oauth_token(self, creds_path=None):
        """Load OAuth token from cred.yml"""
        if creds_path is None:
            # Get parent directory of varaha/
            parent_dir = os.path.dirname(os.path.abspath(__file__))
            creds_path = os.path.join(parent_dir, '..', 'Shoonya_oAuthAPI-py', 'cred.yml')
        
        # Try to load from OAuth credentials
        paths_to_try = [
            creds_path,
            '/home/trading_ceo/python-trader/Shoonya_oAuthAPI-py/cred.yml'
        ]
        
        for fpath in paths_to_try:
            fpath = os.path.normpath(fpath)
            if os.path.exists(fpath):
                with open(fpath, 'r') as f:
                    oauth_creds = yaml.safe_load(f)
                if oauth_creds and 'Access_token' in oauth_creds:
                    logger.info(f"Loaded OAuth token from {fpath}")
                    return oauth_creds.get('Access_token')
        
        logger.warning("No OAuth token found")
        return None
    
    def start_session(self):
        """Authenticate with Shoonya - OAuth or TOTP method"""
        try:
            creds = self.load_config()
            shoonya_creds = creds.get('shoonya_credentials', {})
            self.user_id = shoonya_creds.get('user_id')
            
            # Try OAuth token first
            access_token = self.load_oauth_token()
            
            if access_token:
                # Use OAuth authentication
                logger.info(f"Using OAuth authentication for {self.user_id}")
                ret = self.set_session(
                    userid=self.user_id,
                    accesstoken=access_token
                )
                # set_session returns True on success, check if we can make API calls
                if ret is True:
                    # Verify session works with a simple call
                    test = self.get_limits()
                    if test and test.get('stat') == 'Ok':
                        logger.info(f"✅ VARAHA: Session started for {self.user_id}")
                        self.connected = True
                        return True
            else:
                # Fallback to TOTP
                logger.info(f"Using TOTP authentication for {self.user_id}")
                totp_gen = pyotp.TOTP(
                    shoonya_creds.get('totp_seed')
                ).now()
                
                ret = self.login(
                    userid=self.user_id,
                    password=shoonya_creds.get('password'),
                    twoFA=totp_gen,
                    vendor_code=shoonya_creds.get('vendor_code', ''),
                    api_secret=shoonya_creds.get('api_key'),
                    imei=shoonya_creds.get('imei', 'Varaha_Bot_01')
                )
            
            logger.error(f"❌ VARAHA: Auth failed - {ret}")
            return False
                
        except Exception as e:
            logger.critical(f"❌ VARAHA: Critical error - {e}")
            return False
    
    def verify_connection(self):
        """Verify connection with a simple API call"""
        if not self.connected:
            return False
        
        try:
            # Get account limits to verify session
            ret = self.get_limits()
            if ret and ret.get('stat') == 'Ok':
                logger.info("✅ VARAHA: Connection verified")
                return True
            else:
                logger.warning(f"Connection check failed: {ret}")
                return False
        except Exception as e:
            logger.error(f"Connection error: {e}")
            return False


class VarahaStrategist:
    """Step 2: Dynamic Strike Selection"""
    
    def __init__(self, api_instance):
        self.api = api_instance
        
        # Standard Shoonya token IDs
        self.INDEX_TOKENS = {
            'NIFTY': ('NSE', '26000'),    # Nifty 50
            'SENSEX': ('BSE', '1')       # Sensex
        }
        
        # Instrument tokens (from exchange master)
        self.EXCHANGE_TOKENS = {
            'NSE': 'NSE',
            'BSE': 'BSE', 
            'NFO': 'NFO',   # NSE F&O
            'BFO': 'BFO'    # BSE F&O
        }
    
    def get_index_spot(self, index_name):
        """Fetch current spot price of index"""
        if index_name not in self.INDEX_TOKENS:
            logger.error(f"Unknown index: {index_name}")
            return None
        
        exchange, token = self.INDEX_TOKENS[index_name]
        
        try:
            quote = self.api.get_quotes(exchange=exchange, token=token)
            
            if quote and quote.get('stat') == 'Ok':
                ltp = float(quote.get('lp', 0))
                logger.info(f"{index_name} spot: {ltp}")
                return ltp
            else:
                logger.error(f"Failed to get quote: {quote}")
                return None
                
        except Exception as e:
            logger.error(f"Error fetching {index_name}: {e}")
            return None
    
    def get_atm_strike(self, spot, index_name):
        """Calculate ATM strike with proper rounding"""
        if index_name == 'NIFTY':
            # Round to nearest 50
            return round(spot / 50) * 50
        elif index_name == 'SENSEX':
            # Round to nearest 100
            return round(spot / 100) * 100
        else:
            return None
    
    def search_option_symbol(self, index, expiry, strike, opt_type):
        """
        Search for option symbol using Shoonya searchscrip
        Returns: trading symbol and token
        
        Shoonya format: NIFTY21APR26C24350 (Index + Day + Month + Year + Type + Strike)
        """
        # Search by just strike number (works better with API)
        search_text = str(strike)
        
        try:
            # Search in NFO (NSE F&O)
            result = self.api.searchscrip(
                exchange='NFO',
                searchtext=search_text
            )
            
            if result and result.get('stat') == 'Ok' and result.get('values'):
                # Filter by strike AND index name AND option type
                values = result['values']
                for v in values:
                    tsym = v.get('tsym', '')
                    # Check matches: has correct strike, index name, and option type
                    if (str(strike) in tsym and 
                        v.get('optt') == opt_type and
                        index in v.get('symname', '')):
                        sym = v.get('tsym', '')
                        token = v.get('token', '')
                        logger.info(f"Found: {sym} (token: {token})")
                        return {'symbol': sym, 'token': token}
                
                # If exact match not found, try without index filter
                for v in values:
                    tsym = v.get('tsym', '')
                    if str(strike) in tsym and v.get('optt') == opt_type:
                        sym = v.get('tsym', '')
                        token = v.get('token', '')
                        logger.info(f"Found (alt): {sym} (token: {token})")
                        return {'symbol': sym, 'token': token}
                        
        except Exception as e:
            logger.error(f"Search error: {e}")
        
        return None
    
    def get_iron_butterfly_strikes(self, index_name, expiry='APR'):
        """
        Get all 4 strikes for Iron Butterfly
        Returns: dict with sell_ce, buy_ce, sell_pe, buy_pe
        """
        # Get spot price
        spot = self.get_index_spot(index_name)
        if not spot:
            logger.error("Cannot get spot price")
            return None
        
        # Calculate ATM
        atm = self.get_atm_strike(spot, index_name)
        
        # Wing offsets
        if index_name == 'NIFTY':
            offset = 300
        else:
            offset = 1000
        
        # Build strikes
        strikes = {
            'atm': atm,
            'sell_ce': atm,        # Sell ATM Call
            'sell_pe': atm,        # Sell ATM Put  
            'buy_ce': atm + offset,  # Buy OTM Call (higher)
            'buy_pe': atm - offset   # Buy OTM Put (lower)
        }
        
        logger.info(f"🍀 {index_name} Iron Butterfly:")
        logger.info(f"   ATM: {atm}, Spot: {spot}")
        logger.info(f"   Sell CE: {atm}, Buy CE: {atm + offset}")
        logger.info(f"   Sell PE: {atm}, Buy PE: {atm - offset}")
        
        return strikes


# Test function
def test_varaha():
    """Test Step 1 and Step 2"""
    print("\n" + "="*50)
    print("🐗 PROJECT VARAHA - TEST")
    print("="*50 + "\n")
    
    # Step 1: Authentication
    print("📡 Step 1: Authentication...")
    varaha = VarahaConnect()
    
    if varaha.start_session():
        print("✅ Step 1: Authentication SUCCESS")
        
        # Verify connection
        if varaha.verify_connection():
            print("✅ Connection verified")
    else:
        print("❌ Step 1: Authentication FAILED")
        return False
    
    # Step 2: Strike Selection
    print("\n📊 Step 2: Strike Selection...")
    strategist = VarahaStrategist(varaha)
    
    # Test Nifty
    print("\n--- Testing NIFTY ---")
    nifty_strikes = strategist.get_iron_butterfly_strikes('NIFTY')
    if nifty_strikes:
        print("✅ Nifty strikes loaded")
    else:
        print("❌ Nifty failed")
    
    # Test Sensex
    print("\n--- Testing SENSEX ---")
    sensex_strikes = strategist.get_iron_butterfly_strikes('SENSEX')
    if sensex_strikes:
        print("✅ Sensex strikes loaded")
    else:
        print("❌ Sensex failed")
    
    return True


if __name__ == "__main__":
    test_varaha()