import os
import sys
import yaml
import json
import logging
import base64
import hmac
import hashlib
import struct
import time
import threading
from typing import Dict, Optional, Any, List

# Add both API paths
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
shoonya_path = os.path.join(os.path.dirname(base_dir), 'ShoonyaApi-py')
flattrade_path = os.path.join(os.path.dirname(base_dir), 'FlattradeApi-py')

# Add Flattrade dist to path first (so its NorenApi takes precedence if needed)
sys.path.insert(0, os.path.join(flattrade_path, 'dist'))
sys.path.insert(0, flattrade_path)
sys.path.insert(0, shoonya_path)

# Import both broker helpers
from api_helper import ShoonyaApiPy as ShoonyaApi

try:
    from NorenRestApiPy.NorenApi import NorenApi as FlattradeNorenApi
    FLATTRADE_API_AVAILABLE = True
except ImportError as e:
    print(f"⚠️ Flattrade NorenApi not available: {e}")
    FLATTRADE_API_AVAILABLE = False

try:
    import pyotp
except ImportError:
    pyotp = None

logger = logging.getLogger("ConnectionManager")

# Broker configurations
BROKER_CONFIGS = {
    'shoonya': {
        'host': 'https://api.shoonya.com/NorenWClientAPI/',
        'websocket': 'wss://api.shoonya.com/NorenWClientAPI/',
        'login_type': 'password'  # password + TOTP
    },
    'flattrade': {
        'host': 'https://piconnect.flattrade.in/PiConnectAPI/',
        'websocket': 'wss://piconnect.flattrade.in/PiConnectWSAPI/',
        'login_type': 'oauth'  # OAuth token
    }
}

def get_broker_type() -> str:
    """Determine which broker to use based on available credentials."""
    # Check for Flattrade token first
    flattrade_token_file = os.path.join(flattrade_path, 'tokens.json')
    if os.path.exists(flattrade_token_file):
        with open(flattrade_token_file) as f:
            tokens = json.load(f)
            if tokens.get('token'):
                return 'flattrade'
    
    # Check for Shoonya credentials
    shoonya_cred_files = [
        os.path.join(shoonya_path, 'cred.yml'),
        os.path.join(shoonya_path, 'cred.shoonya.yml'),
    ]
    for cred_file in shoonya_cred_files:
        if os.path.exists(cred_file):
            return 'shoonya'
    
    # Default to shoonya
    return 'shoonya'

class ConnectionManager:
    MAX_RECONNECT_ATTEMPTS = 10
    INITIAL_RECONNECT_DELAY = 1
    MAX_RECONNECT_DELAY = 60
    
    @staticmethod
    def _generate_totp(secret: str, interval: int = 30, digits: int = 6) -> Optional[str]:
        """Generate TOTP from a base32 secret."""
        try:
            clean = (secret or "").replace(" ", "").upper()
            if not clean:
                return None
            key = base64.b32decode(clean, casefold=True)
            counter = int(time.time() // interval)
            msg = struct.pack(">Q", counter)
            digest = hmac.new(key, msg, hashlib.sha1).digest()
            offset = digest[-1] & 0x0F
            binary = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
            otp = binary % (10 ** digits)
            return str(otp).zfill(digits)
        except Exception:
            return None

    def __init__(self, config_path: str = '../cred.yml', broker: str = None):
        # Determine broker type
        self.broker_type = broker or get_broker_type()
        print(f"🎯 Using broker: {self.broker_type}")
        
        self.api = None
        self.socket_opened = False
        self._reconnect_attempts = 0
        self._reconnect_thread = None
        self._should_reconnect = True
        self._symbols_to_subscribe = []
        self._on_tick_callback = None
        self._pending_reconnect = False
        self.tick_handler = None
        
        if self.broker_type == 'flattrade':
            self._init_flattrade()
        else:
            self._init_shoonya(config_path)

    def _init_flattrade(self):
        """Initialize Flattrade API - just store paths, create API at login time."""
        if not FLATTRADE_API_AVAILABLE:
            raise RuntimeError("Flattrade API not available")
        
        # Load user config for user ID
        flattrade_cred_file = os.path.join(flattrade_path, 'cred.yml')
        self.cred = {}
        if os.path.exists(flattrade_cred_file):
            with open(flattrade_cred_file) as f:
                self.cred = yaml.load(f, Loader=yaml.FullLoader) or {}
        
        self.user_id = self.cred.get('user', 'FT055702')
        
        # Don't create API here - we'll create fresh at login time
        self.api = None
        self.tokens = {}
        
        print(f"🚀 Flattrade initialized (will create API at login): {self.user_id}")

    def _init_shoonya(self, config_path: str):
        """Initialize Shoonya API with password+TOTP."""
        self.api = ShoonyaApi()
        
        # Load credentials
        possible_creds = []
        
        if config_path:
            if os.path.isabs(config_path):
                possible_creds.append(config_path)
            else:
                orbiter_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                possible_creds.append(os.path.abspath(os.path.join(orbiter_root, config_path)))
                project_root = os.path.dirname(orbiter_root)
                possible_creds.append(os.path.join(project_root, config_path.lstrip('../')))
                possible_creds.append(os.path.join(project_root, 'ShoonyaApi-py', config_path.lstrip('../')))
        
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        possible_creds.extend([
            os.path.join(project_root, 'ShoonyaApi-py', 'cred.shoonya.yml'),
            os.path.join(project_root, 'ShoonyaApi-py', 'cred.yml'),
            os.path.join(project_root, 'cred.shoonya.yml'),
            os.path.join(project_root, 'cred.yml'),
        ])
        
        self.config_file = None
        for cred_file in possible_creds:
            if cred_file and os.path.exists(cred_file):
                self.config_file = cred_file
                break
        
        if not self.config_file:
            raise FileNotFoundError(f"Credentials file not found. Tried: {possible_creds}")
        
        with open(self.config_file) as f:
            self.cred = yaml.load(f, Loader=yaml.FullLoader)
        
        # Inject username early
        setattr(self.api, '_NorenApi__username', self.cred['user'])
        setattr(self.api, '_NorenApi__accountid', self.cred['user'])
        
        # Enable logging
        logging.getLogger("NorenRestApiPy").setLevel(logging.DEBUG)
        logging.getLogger("urllib3").setLevel(logging.DEBUG)
        logging.getLogger("websocket").setLevel(logging.DEBUG)
        
        print(f"🚀 Shoonya Connection Initialized: {self.cred['user']}")

    def login(self, factor2_override: Optional[str] = None) -> bool:
        print("🔐 Authenticating...")
        
        if self.broker_type == 'flattrade':
            return self._login_flattrade()
        else:
            return self._login_shoonya(factor2_override)

    def _login_flattrade(self) -> bool:
        """Login to Flattrade - exec v4 module directly in same context."""
        import importlib.util
        import logging
        
        try:
            # Disable verbose logging
            for name in ['selenium', 'urllib3', 'websocket', 'NorenRestApiPy']:
                logging.getLogger(name).setLevel(logging.CRITICAL)
            
            print("🔄 Running Flattrade OAuth...")
            
            # Import v4_e2e as module (same process = same context)
            spec = importlib.util.spec_from_file_location(
                "flattrade_v4_e2e", 
                os.path.join(flattrade_path, 'flattrade_v4_e2e.py')
            )
            e2e_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(e2e_module)
            
            # Run it (this does auth + sets session internally)
            # The v4 module has set_session called already
            # We need to get its API for our use
            
            # Alternative: get token and recreate API
            with open(os.path.join(flattrade_path, 'tokens.json'), 'r') as f:
                self.tokens = json.load(f)
            
            # Create our API with same token
            self.api = FlattradeNorenApi(
                host='https://piconnect.flattrade.in/PiConnectAPI/',
                websocket='wss://piconnect.flattrade.in/PiConnectWSAPI/'
            )
            
            # Get user from loaded file
            user = self.tokens.get('client', 'FT055702')
            token = self.tokens.get('token')
            
            # Set session using the token from same run
            result = self.api.set_session(userid=user, accesstoken=token)
            
            if result:
                print("✅ Flattrade session established")
                return True
            else:
                print(f"❌ Session set failed")
                return False
                
        except Exception as e:
            print(f"❌ Login error: {e}")
            import traceback
            traceback.print_exc()
            return False

    def _login_shoonya(self, factor2_override: Optional[str] = None) -> bool:
        """Login to Shoonya using password+TOTP."""
        two_fa = ""
        
        # Priority 1: Manual override
        if factor2_override:
            two_fa = factor2_override.strip()
        elif os.environ.get("ORBITER_2FA"):
            two_fa = os.environ.get("ORBITER_2FA", "").strip()
        
        # Priority 2: Automated TOTP
        elif self.cred.get('totp_key'):
            try:
                if pyotp:
                    totp = pyotp.TOTP(self.cred['totp_key'].replace(" ", ""))
                    two_fa = totp.now()
                else:
                    two_fa = self._generate_totp(self.cred.get('totp_key', '')) or ""
                if two_fa:
                    print("🤖 Automated TOTP generated")
            except Exception as e:
                print(f"⚠️ TOTP generation failed: {e}")

        # Priority 3: Interactive input
        if not two_fa:
            try:
                current = self.cred.get('factor2', '')
                two_fa = input(f"Enter 2FA (current: {current}) or press Enter to keep: ").strip()
                if not two_fa:
                    two_fa = current
            except (EOFError, RuntimeError):
                two_fa = self.cred.get('factor2', '')
                if not two_fa:
                    print("❌ No 2FA provided")
                    return False

        if two_fa:
            self.cred['factor2'] = two_fa
            try:
                with open(self.config_file, 'w') as f:
                    yaml.dump(self.cred, f)
            except Exception: pass

        ret = self.api.login(
            userid=self.cred['user'],
            password=self.cred['pwd'],
            twoFA=self.cred['factor2'],
            vendor_code=self.cred.get('vc', ''),
            api_secret=self.cred.get('apikey', ''),
            imei=self.cred.get('imei', '')
        )
        
        if not ret or str(ret.get('stat', '')).lower() != 'ok':
            reason = ret.get('emsg') or ret.get('reason') if isinstance(ret, dict) else ''
            print(f"❌ Login failed{': ' + reason if reason else ''}")
            return False
        
        # Inject credentials
        setattr(self.api, '_NorenApi__username', self.cred['user'])
        setattr(self.api, '_NorenApi__accountid', self.cred['user'])
        
        return True

    def _is_session_expired(self, response) -> bool:
        """Check if response indicates session expired."""
        if isinstance(response, dict):
            stat = response.get('stat', '')
            if stat == 'Not_Ok':
                emsg = response.get('emsg', '')
                if 'session' in emsg.lower():
                    return True
        return False

    def handle_api_call(self, api_method, *args, max_retries=2, **kwargs):
        """Wrapper for API calls that handles session expiry."""
        for attempt in range(max_retries):
            try:
                response = api_method(*args, **kwargs)
                
                if self._is_session_expired(response):
                    if attempt < max_retries - 1:
                        logger.warning(f"🔑 Session expired. Re-authenticating...")
                        if self.login():
                            logger.info(f"✅ Re-login successful")
                            continue
                    logger.error(f"❌ Session expired and re-auth failed")
                    return False, response
                return True, response
                
            except Exception as e:
                if attempt < max_retries - 1:
                    logger.warning(f"API call failed: {e}. Retrying...")
                    continue
                logger.error(f"API call failed after {max_retries} attempts: {e}")
                return False, None

    def start_live_feed(self, symbols: List[Any], on_tick_callback, verbose=False):
        logger.debug(f"[{self.__class__.__name__}.start_live_feed] - Starting for {len(symbols)} symbols")
        
        self._symbols_to_subscribe = symbols
        self._on_tick_callback = on_tick_callback
        
        token_to_exch = {}
        for s in symbols:
            if isinstance(s, dict):
                tk = str(s.get('token'))
                ex = s.get('exchange', 'NSE')
                token_to_exch[tk] = ex
            elif '|' in str(s):
                ex, tk = str(s).split('|')
                token_to_exch[tk] = ex

        def on_tick(message):
            if 'lp' not in message: 
                return
            token = str(message.get('tk', ''))
            exch = token_to_exch.get(token) or message.get('e', 'NSE')
            on_tick_callback(message, token, exch)
        
        def on_open():
            self.socket_opened = True
            self._reconnect_attempts = 0
            logger.info("🚀 WEBSOCKET LIVE!")
            
            formatted_symbols = []
            for s in symbols:
                if isinstance(s, dict):
                    tk = s.get('token')
                    ex = s.get('exchange', 'NSE')
                    formatted_symbols.append(f"{ex}|{tk}")
                elif '|' in str(s):
                    formatted_symbols.append(str(s))
                else:
                    formatted_symbols.append(f"NSE|{s}")
            
            self.api.subscribe(formatted_symbols, feed_type='d')
            self.api.subscribe_orders()
        
        def on_close():
            logger.warning(f"🔌 WebSocket closed. Reconnecting...")
            self.socket_opened = False
            self._schedule_reconnect()
        
        self.api.start_websocket(
            subscribe_callback=on_tick,
            socket_open_callback=on_open,
            socket_close_callback=on_close,
            order_update_callback=lambda x: logger.info(f"📋 ORDER: {x}")
        )

    def _schedule_reconnect(self):
        if not self._should_reconnect:
            return
        if self._reconnect_attempts >= self.MAX_RECONNECT_ATTEMPTS:
            logger.error(f"❌ Max reconnection attempts reached")
            return
        if self._pending_reconnect:
            return
            
        self._pending_reconnect = True
        delay = min(self.INITIAL_RECONNECT_DELAY * (2 ** self._reconnect_attempts), self.MAX_RECONNECT_DELAY)
        self._reconnect_attempts += 1
        logger.info(f"⏳ Reconnecting in {delay}s...")
        
        def delayed_reconnect():
            self._pending_reconnect = False
            if not self._should_reconnect:
                return
            try:
                self.start_live_feed(self._symbols_to_subscribe, self._on_tick_callback)
            except Exception as e:
                logger.error(f"❌ Reconnection failed: {e}")
                self._schedule_reconnect()
        
        self._reconnect_thread = threading.Timer(delay, delayed_reconnect)
        self._reconnect_thread.daemon = True
        self._reconnect_thread.start()

    def close(self):
        self._should_reconnect = False
        if self._reconnect_thread:
            self._reconnect_thread.cancel()
        if self.socket_opened:
            self.api.close_websocket()
            print("🔌 Connection closed")