#!/usr/bin/env python3
"""
test_single_user_session.py - With CLASS-LEVEL LOGGING

Each module/class gets its own named logger for easy filtering:
    journalctl -u picoclaw | grep "SessionManager"
    journalctl -u picoclaw | grep "ShoonyaAPI"
"""
import os, sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import logging

# ============================================================
# GLOBAL LOGGING SETUP (Director's Hierarchical Config)
# ============================================================
# Set up once at the top - creates hierarchy like:
#   trading_bot.api.shoonya
#   trading_bot.api.order_manager
#   trading_bot.tests.session
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/tmp/orbiter_session_test.log'),
        logging.StreamHandler()
    ]
)

# Get the test script logger (this file)
logger = logging.getLogger(__name__)  # Will show: __main__
logger.info("="*70)
logger.info("TEST: Single User Session - Class-Level Logging")
logger.info("="*70)

# ============================================================
# TRACE: Import modules
# ============================================================
logger.info("Importing modules...")

from api_helper import ShoonyaApiPy
import time
import yaml
import pyotp
import json

# Create logger for each component
api_logger = logging.getLogger("ShoonyaAPI")
creds_logger = logging.getLogger("CredentialsManager")
totp_logger = logging.getLogger("TOTPGenerator")
session_logger = logging.getLogger("SessionManager")
websocket_logger = logging.getLogger("WebSocketManager")

logger.info("All imports successful")

# ============================================================
# TRACE: Load credentials
# ============================================================
logger.info("Loading cred.yml...")
creds_logger.debug("Reading ../cred.yml")

with open('../cred.yml') as f:
    creds_user1 = yaml.load(f, Loader=yaml.FullLoader)

creds_logger.debug(f"Loaded credentials for user: {creds_user1.get('user', 'N/A')}")

# Mask sensitive values in logs
for k, v in creds_user1.items():
    if k == 'pwd':
        creds_logger.debug(f"  {k} = {'*'*len(v)} (masked)")
    elif k == 'apikey':
        creds_logger.debug(f"  {k} = '{v}'")
    else:
        creds_logger.debug(f"  {k} = '{v}'")

# ============================================================
# TRACE: Generate TOTP
# ============================================================
logger.info("Generating TOTP from totp_key...")
totp_logger.debug(f"totp_key = '{creds_user1['totp_key'].strip()}'")

totp = pyotp.TOTP(creds_user1['totp_key'].strip())
twoFA = totp.now()
totp_logger.info(f"TOTP generated = '{twoFA}'")

# ============================================================
# TRACE: Create API instance
# ============================================================
logger.info("Creating ShoonyaApiPy instance...")

# Set NorenApi library logger to DEBUG to see JSON payloads
logging.getLogger('NorenRestApiPy.NorenApi').setLevel(logging.DEBUG)

# Silence noisy connection pool logs
logging.getLogger('urllib3.connectionpool').setLevel(logging.WARNING)

user1 = ShoonyaApiPy()
api_logger.info(f"ShoonyaApiPy instance created: {type(user1)}")

# ============================================================
# TRACE: Prepare login parameters
# ============================================================
logger.info("Preparing login parameters...")

uid = creds_user1['user']
pwd_raw = creds_user1['pwd']
api_secret = creds_user1['apikey']
vc = creds_user1['vc']
imei = creds_user1['imei']

session_logger.debug(f"uid (user)     = '{uid}'")
session_logger.debug(f"pwd_raw        = '{pwd_raw}'")
session_logger.debug(f"api_secret     = '{api_secret}'")
session_logger.debug(f"vc             = '{vc}'")
session_logger.debug(f"imei           = '{imei}'")
session_logger.debug(f"twoFA (TOTP)   = '{twoFA}'")

# ============================================================
# TRACE: Build final payload
# ============================================================
logger.info("Building final jData payload...")

payload = {
    "source": "API",
    "apkversion": "1.0.0",
    "uid": uid,
    "pwd": pwd_raw,
    "factor2": twoFA,
    "vc": vc,
    "api_secret": api_secret,
    "imei": imei
}

session_logger.debug(f"Final jData payload:\n{json.dumps(payload, indent=2)}")

# ============================================================
# TRACE: Call login() - THIS IS WHERE IT CONNECTS
# ============================================================
logger.info(">>> CALLING user1.login() <<<")
api_logger.info(f"Login attempt for user: {uid}")

ret = user1.login(
    userid=uid,
    password=pwd_raw,
    twoFA=twoFA,
    vendor_code=vc,
    api_secret=api_secret,
    imei=imei
)

api_logger.debug(f"login() returned: {ret}")

# ============================================================
# TRACE: Process response
# ============================================================
logger.info("Processing login response...")

logger.debug(f"ret = {ret}")
logger.debug(f"type(ret) = {type(ret)}")

if not ret:
    logger.critical("LOGIN FAILED - ret is None/False")
    logger.critical("Cannot start websocket. Exiting.")
    api_logger.error("Login failed! Check credentials and API key.")
    sys.exit(1)

logger.info("Login SUCCESS - continuing...")

# ============================================================
# TRACE: WebSocket setup
# ============================================================
logger.info("Setting up WebSocket callbacks...")

def user1_socket_order_update(message):
    logger.debug(f"OrderInfo Received for User1: {message}")

def user1_socket_quote_update(message):
    logger.debug(f"Quote Received for User1: {message}")

def user1_socket_open():
    logger.info("WebSocket opened for User1 - subscribing to NSE|26000")
    user1.subscribe('NSE|26000')

websocket_logger.info("WebSocket callbacks defined")

# ============================================================
# TRACE: Start WebSocket
# ============================================================
logger.info("Starting WebSocket...")

user1.start_websocket(
    order_update_callback=user1_socket_order_update,
    subscribe_callback=user1_socket_quote_update,
    socket_open_callback=user1_socket_open
)

websocket_logger.debug("start_websocket() called")
time.sleep(2)

logger.info("="*70)
logger.info("TEST: All initialization complete!")
logger.info("Accounts initialized, quotes/order updates should come for user.")
logger.info("="*70)

# ============================================================
# FILTERING EXAMPLES (for when you read the logs)
# ============================================================
# 
# To see only API issues:
#   grep "ShoonyaAPI" /tmp/orbiter_session_test.log
#
# To see only session issues:
#   grep "SessionManager" /tmp/orbiter_session_test.log
#
# To see only TOTP issues:
#   grep "TOTPGenerator" /tmp/orbiter_session_test.log
#
# To see warnings/errors:
#   grep -E "WARNING|ERROR|CRITICAL" /tmp/orbiter_session_test.log
#

prompt1 = input('what shall we do? ').lower()