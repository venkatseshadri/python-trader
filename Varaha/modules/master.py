"""
Varaha Module: master.py
Token & Strike Lookup - Maps symbols to broker tokens
"""

import json
import logging
from pathlib import Path
from typing import Optional, List, Dict

logger = logging.getLogger(__name__)

# Master file paths
MASTER_FILES = {
    "NFO": "/home/trading_ceo/projects/python-trader/Varaha/data/masters/nfo contracts.txt",
    "MCX": "/home/trading_ceo/projects/python-trader/Varaha/data/masters/mcx contracts.txt",
    "BFO": "/home/trading_ceo/projects/python-trader/Varaha/data/masters/bse contracts.txt"
}


class VarahaMaster:
    """Master file handler for token and strike lookups"""
    
    def __init__(self, exchange: str = "NFO"):
        self.exchange = exchange.upper()
        self.contracts = {}
        self._load_contracts()
    
    def _load_contracts(self):
        """Load contracts from master file"""
        master_path = MASTER_FILES.get(self.exchange)
        
        if master_path is None or not Path(master_path).exists():
            # Try loading from project master files
            project_masters = "/home/trading_ceo/projects/python-trader/orbiter/config/instruments.json"
            if Path(project_masters).exists():
                with open(project_masters, 'r') as f:
                    data = json.load(f)
                    # Filter by exchange
                    for item in data:
                        if item.get('exch') == self.exchange:
                            self.contracts[item['tsym']] = item
                logger.info(f"Loaded {len(self.contracts)} contracts from instruments.json")
            else:
                logger.warning(f"No master file found for {self.exchange}")
            return
        
        # Load from text master file
        try:
            with open(master_path, 'r') as f:
                for line in f:
                    parts = line.strip().split('|')
                    if len(parts) >= 4:
                        # Format: token|symbol|exch|...
                        self.contracts[parts[1]] = {
                            'token': parts[0],
                            'symbol': parts[1],
                            'exchange': parts[2]
                        }
            logger.info(f"Loaded {len(self.contracts)} contracts from master file")
        except Exception as e:
            logger.error(f"Error loading master file: {e}")
    
    def get_token(self, symbol: str) -> Optional[str]:
        """Get broker token for symbol"""
        contract = self.contracts.get(symbol)
        return contract.get('token') if contract else None
    
    def get_symbol(self, token: str) -> Optional[str]:
        """Get symbol for broker token"""
        for sym, data in self.contracts.items():
            if data.get('token') == token:
                return sym
        return None
    
    def search(self, query: str) -> List[Dict]:
        """Search contracts by symbol name"""
        query = query.upper()
        results = []
        for sym, data in self.contracts.items():
            if query in sym:
                results.append(data)
        return results


class StrikeCalculator:
    """Calculate strike prices for options"""
    
    @staticmethod
    def get_atm_strike(spot: float, step: float = 50) -> int:
        """Get ATM strike (nearest to spot)"""
        return int(round(spot / step) * step)
    
    @staticmethod
    def get_otm_strike(spot: float, steps: int, step: float = 50, is_call: bool = True) -> int:
        """
        Get OTM strike
        
        Args:
            spot: Current spot price
            steps: Number of steps away (1 = 1 step, 2 = 2 steps)
            step: Strike step (50 for Nifty, 100 for Sensex)
            is_call: True for Call, False for Put
        
        Returns:
            Strike price
        """
        atm = StrikeCalculator.get_atm_strike(spot, step)
        
        if is_call:
            return atm + (steps * step)  # Call > spot
        else:
            return atm - (steps * step)  # Put < spot
    
    @staticmethod
    def get_strike_symbol(base: str, strike: int, is_call: bool = True, expiry: str = None) -> str:
        """
        Get options symbol
        
        Args:
            base: Base symbol (e.g., 'NIFTY', 'BANKNIFTY')
            strike: Strike price
            is_call: True for CE, False for PE
            expiry: Expiry date (e.g., '30APR2026')
        
        Returns:
            Trading symbol
        """
        opt_type = "CE" if is_call else "PE"
        
        if expiry:
            return f"{base}{expiry}{strike}{opt_type}"
        else:
            return f"{base}{strike}{opt_type}"


class InstrumentResolver:
    """Resolve complete instrument details for trading"""
    
    def __init__(self, exchange: str = "NFO"):
        self.exchange = exchange.upper()
        self.master = VarahaMaster(exchange)
    
    def resolve(self, base_symbol: str, expiry: str = None, strike: int = None, 
               is_call: bool = True) -> Optional[Dict]:
        """
        Resolve full instrument details
        
        Args:
            base_symbol: Base symbol (NIFTY, BANKNIFTY, etc.)
            expiry: Expiry date (30APR2026)
            strike: Strike price
            is_call: True for Call, False for Put
        
        Returns:
            Dict with token, symbol, lot_size, etc.
        """
        # Build symbol name
        if strike:
            opt_type = "CE" if is_call else "PE"
            if expiry:
                symbol = f"{base_symbol}{expiry}{strike}{opt_type}"
            else:
                symbol = f"{base_symbol}{strike}{opt_type}"
        else:
            symbol = base_symbol
        
        # Get token
        token = self.master.get_token(symbol)
        
        if token:
            return {
                'symbol': symbol,
                'token': token,
                'exchange': self.exchange,
                'strike': strike,
                'is_call': is_call,
                'expiry': expiry
            }
        
        # Try searching
        search_results = self.master.search(symbol)
        if search_results:
            return search_results[0]
        
        logger.warning(f"Instrument not found: {symbol}")
        return None


# Quick access functions
def get_nfo_token(symbol: str) -> Optional[str]:
    """Get NFO token for symbol"""
    master = VarahaMaster("NFO")
    return master.get_token(symbol)


def get_mcx_token(symbol: str) -> Optional[str]:
    """Get MCX token for symbol"""
    master = VarahaMaster("MCX")
    return master.get_token(symbol)


def calculate_strikes(spot: float, steps_away: int = 2) -> Dict:
    """Calculate iron butterfly strikes"""
    atm = StrikeCalculator.get_atm_strike(spot)
    
    return {
        'buy_call': atm + (steps_away * 50),  # OTM Call
        'sell_call': atm,                      # ATM Call
        'sell_put': atm,                       # ATM Put
        'buy_put': atm - (steps_away * 50)     # OTM Put
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    print("📊 Testing VarahaMaster...")
    
    # Test NFO
    nfo = VarahaMaster("NFO")
    print(f"   NFO Contracts: {len(nfo.contracts)}")
    
    # Test strike calculator
    strikes = calculate_strikes(22500)
    print(f"   Strikes (spot=22500): {strikes}")
    
    # Test instrument resolver
    resolver = InstrumentResolver("NFO")
    inst = resolver.resolve("NIFTY", strike=22500, is_call=True)
    print(f"   Resolved: {inst}")