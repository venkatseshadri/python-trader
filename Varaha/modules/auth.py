"""
Varaha Module: auth.py
Dual Broker Handshake - Manages login sessions for Shoonya and Flattrade
"""

import os
import json
import logging
import hashlib
import pyotp
import requests
from datetime import datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

# Broker API endpoints
BROKER_ENDPOINTS = {
    "flattrade": {
        "base": "https://api.flattrade.in",
        "auth": "/Trade/APIAuth",
        "token": "/trade/apitoken"
    },
    "shoonya": {
        "base": "https://api.shoonya.com/NorenWClientAPI",
        "auth": "/GenAcsTok",
        "token": "/GenAcsTok"
    }
}


class VarahaAuth:
    """Dual broker authentication handler"""
    
    def __init__(self, config_path: str = None):
        self.config = self._load_config(config_path)
        self.sessions = {}
        self.tokens = {}
    
    def _load_config(self, config_path: str) -> dict:
        """Load configuration from YAML"""
        if config_path is None:
            config_path = "/home/trading_ceo/projects/python-trader/Varaha/config/varaha_config.yaml"
        
        import yaml
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    
    def login(self, broker: str) -> bool:
        """
        Login to broker and establish session
        Returns: True if successful, False otherwise
        """
        broker = broker.lower()
        
        if broker == "flattrade":
            return self._login_flattrade()
        elif broker == "shoonya":
            return self._login_shoonya()
        else:
            logger.error(f"Unknown broker: {broker}")
            return False
    
    def _login_flattrade(self) -> bool:
        """Login to Flattrade using OAuth tokens"""
        creds = self.config.get('credentials', {}).get('flattrade', {})
        user_id = creds.get('user_id', os.environ.get('FLATTRADE_USER', 'FT055702'))
        
        # Try loading from tokens file first
        token_file = Path("/home/trading_ceo/projects/python-trader/FlattradeApi-py/tokens.json")
        if token_file.exists():
            with open(token_file, 'r') as f:
                tokens = json.load(f)
                self.tokens['flattrade'] = tokens.get('token')
                logger.info("Flattrade: Loaded tokens from file")
                return True
        
        # If no tokens, need OAuth flow (manual for now)
        logger.warning("Flattrade: No tokens found - OAuth flow required")
        return False
    
    def _login_shoonya(self) -> bool:
        """Login to Shoonya using OAuth"""
        # Check if OAuth tokens exist
        cred_file = Path("/home/trading_ceo/projects/python-trader/Shoonya_oAuthAPI-py/cred.yml")
        if cred_file.exists():
            with open(cred_file, 'r') as f:
                content = f.read()
                if 'access_token:' in content:
                    # Parse YAML for access token
                    import yaml
                    content = yaml.safe_load(content)
                    self.tokens['shoonya'] = content.get('access_token', '')
                    logger.info("Shoonya: OAuth tokens loaded")
                    return True
        
        logger.warning("Shoonya: Account blocked - need support contact")
        return False
    
    def get_session(self, broker: str):
        """Get active session for broker"""
        return self.sessions.get(broker)
    
    def get_token(self, broker: str) -> str:
        """Get access token for broker"""
        return self.tokens.get(broker, '')
    
    def is_authenticated(self, broker: str) -> bool:
        """Check if broker session is active"""
        return broker in self.tokens and bool(self.tokens[broker])


def broker_factory(broker_name: str, config_path: str = None):
    """
    Factory function to create broker session
    Usage: api = broker_factory('flattrade')
    """
    auth = VarahaAuth(config_path)
    
    if auth.login(broker_name):
        # Return API helper with session
        from api_helper import ShoonyaApiPy
        api = ShoonyaApiPy(broker=broker_name)
        
        token = auth.get_token(broker_name)
        if token:
            user_id = auth.config.get('credentials', {}).get(broker_name, {}).get('user_id', '')
            api.set_session(userid=user_id, password='', usertoken=token)
            logger.info(f"{broker_name}: Session established")
            return api
    
    return None


# Quick access functions
def get_flattrade_api():
    """Get Flattrade API session"""
    return broker_factory('flattrade')


def get_shoonya_api():
    """Get Shoonya API session"""
    return broker_factory('shoonya')


if __name__ == "__main__":
    # Test authentication
    logging.basicConfig(level=logging.INFO)
    
    print("🔐 Testing VarahaAuth...")
    
    auth = VarahaAuth()
    flattrade_ok = auth.login('flattrade')
    shoonya_ok = auth.login('shoonya')
    
    print(f"   Flattrade: {'✅ Authenticated' if flattrade_ok else '❌ Failed'}")
    print(f"   Shoonya:  {'✅ Authenticated' if shoonya_ok else '❌ Failed'}")