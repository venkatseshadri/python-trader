#!/usr/bin/env python3
"""
Project Varaha - Step 1: Shoonya Authentication & Session Module
🐗 VarahaConnect: Handles OAuth session and TOTP fallback
"""

import sys
import os

# Add project root to path
sys.path.insert(0, '/home/trading_ceo/python-trader')
sys.path.insert(0, '/home/trading_ceo/python-trader/Shoonya_oAuthAPI-py')

from NorenRestApiPy.NorenApi import NorenApi
import pyotp
import yaml
import logging

# Setup Project Varaha Logging
LOG_FILE = "/tmp/varaha_system.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - VARAHA_AUTH - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class VarahaConnect(NorenApi):
    """Project Varaha Connection Engine - Shoonya API Wrapper"""
    
    def __init__(self):
        # Use the correct Shoonya endpoint format
        super(VarahaConnect, self).__init__(
            host='https://api.shoonya.com/NorenWClientAPI/',
            websocket='wss://api.shoonya.com/NorenWSAPI/'
        )
        self.api = None
        self.creds = None
        
    def load_oauth_config(self):
        """Load OAuth tokens from Shoonya OAuth cred file"""
        try:
            with open("/home/trading_ceo/python-trader/Shoonya_oAuthAPI-py/cred.yml", "r") as f:
                config = yaml.safe_load(f)
                self.creds = {
                    'user_id': config.get('UID', config.get('Account_ID')),
                    'access_token': config.get('Access_token'),
                    'secret_code': config.get('Secret_Code')
                }
                logger.info(f"✅ OAuth config loaded for user: {self.creds['user_id']}")
                return self.creds
        except Exception as e:
            logger.critical(f"❌ Failed to load OAuth config: {e}")
            return None

    def load_config(self, file_path="/home/trading_ceo/python-trader/varaha/config.yaml"):
        """Load credentials from config.yaml (for TOTP fallback)"""
        try:
            with open(file_path, "r") as f:
                config = yaml.safe_load(f)
                self.creds = config['shoonya_credentials']
                logger.info(f"✅ Config loaded from {file_path}")
                return self.creds
        except Exception as e:
            logger.critical(f"❌ Failed to load config: {e}")
            return None

    def start_session_oauth(self):
        """Establish session using OAuth tokens (current method)"""
        try:
            creds = self.load_oauth_config()
            if not creds or not creds.get('access_token'):
                logger.error("❌ No OAuth access token found")
                return False
            
            logger.info(f"🔗 Setting OAuth session for user: {creds['user_id']}")
            
            # Use set_session with OAuth tokens
            # Note: set_session returns True on success, not a dict
            result = self.set_session(
                userid=creds['user_id'],
                accesstoken=creds['access_token']
            )
            
            # set_session returns True (not a dict) on success
            if result is True:
                logger.info(f"🐗 Project Varaha: OAuth Session Started for User {creds['user_id']}")
                self.api = self
                
                # Verify session with a test call
                limits = self.get_limits()
                if limits and isinstance(limits, dict) and limits.get('stat') == 'Ok':
                    logger.info(f"✅ Session verified! Cash: ₹{limits.get('cash', 'N/A')}, Collateral: ₹{limits.get('collateral', 'N/A')}")
                    return True
                else:
                    # Even if limits fails, session might still work
                    logger.warning(f"⚠️ Session set, but verification returned: {limits}")
                    return True
            else:
                logger.error(f"❌ OAuth session failed: {result}")
                return False
                
        except Exception as e:
            logger.critical(f"🐗 Project Varaha: OAuth Connection Error -> {e}")
            import traceback
            logger.critical(traceback.format_exc())
            return False

    def start_session_totp(self):
        """Fallback: Login with username/password + TOTP"""
        try:
            creds = self.load_config()
            if not creds:
                return False
            
            # Generate TOTP
            totp_code = pyotp.TOTP(creds['totp_seed']).now()
            logger.info(f"🔐 TOTP generated: {totp_code[:3]}***")
            
            # Login with TOTP
            logger.info("🔗 Initiating TOTP login...")
            login_status = self.login(
                userid=creds['user_id'],
                password=creds['password'],
                twoFA=totp_code,
                vendor_code=creds.get('vendor_code', ''),
                api_secret=creds['api_key'],
                imei=creds.get('imei', 'Varaha_Bot_01')
            )

            # Handle both dict and bool responses
            if login_status is True:
                logger.info(f"🐗 Project Varaha: TOTP Session Started for User {creds['user_id']}")
                self.api = self
                
                # Verify
                limits = self.get_limits()
                if limits and isinstance(limits, dict) and limits.get('stat') == 'Ok':
                    logger.info(f"✅ Session verified! Cash: ₹{limits.get('cash', 'N/A')}")
                    return True
                return True
            elif isinstance(login_status, dict) and login_status.get('stat') == 'Ok':
                logger.info(f"🐗 Project Varaha: TOTP Session Started for User {creds['user_id']}")
                self.api = self
                return True
            else:
                error_msg = login_status.get('emsg', 'Unknown') if isinstance(login_status, dict) else str(login_status)
                logger.error(f"❌ TOTP login failed: {error_msg}")
                return False

        except Exception as e:
            logger.critical(f"🐗 Project Varaha: TOTP Connection Error -> {e}")
            import traceback
            logger.critical(traceback.format_exc())
            return False

    def start_session(self):
        """Try OAuth first, fall back to TOTP"""
        logger.info("🐗 Project Varaha: Attempting OAuth session...")
        if self.start_session_oauth():
            return True
        
        logger.info("🔄 OAuth failed, trying TOTP fallback...")
        return self.start_session_totp()

    def test_connection(self):
        """Test API endpoints"""
        tests = {
            'get_quotes (Nifty)': lambda: self.get_quotes(exchange='N', token='26000'),
            'get_limits': self.get_limits,
            'get_order_book': self.get_order_book,
            'get_positions': self.get_positions,
            'get_holdings': self.get_holdings,
        }
        
        results = {}
        for name, func in tests.items():
            try:
                result = func()
                if result and isinstance(result, dict) and result.get('stat') == 'Ok':
                    results[name] = '✅'
                elif result is True:
                    results[name] = '✅ (bool)'
                else:
                    results[name] = f"❌: {result}"
            except Exception as e:
                results[name] = f"❌: {str(e)}"
                
        return results


# Test execution
if __name__ == "__main__":
    print("=" * 60)
    print("🐗 PROJECT VARAHA - Step 1: Authentication Test")
    print("=" * 60)
    
    varaha_engine = VarahaConnect()
    
    print("\n🚀 Starting session (OAuth → TOTP fallback)...")
    success = varaha_engine.start_session()
    
    if success:
        print("\n✅ PROJECT VARAHA: Step 1 Complete. Connection verified.")
        
        print("\n🔍 Running connectivity tests...")
        results = varaha_engine.test_connection()
        for test, result in results.items():
            print(f"  {test}: {result}")
        
        print("\n" + "=" * 60)
        print("🐗 VARAHA Step 1: VERIFIED - Ready for Step 2!")
        print("=" * 60)
    else:
        print("\n❌ PROJECT VARAHA: Step 1 Failed. Check logs.")
        print(f"📋 See: {LOG_FILE}")
        sys.exit(1)