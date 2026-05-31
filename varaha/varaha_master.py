"""
🐗 Project Varaha: Step 2 – Master Contract & Symbol Search
High-speed token lookup for Iron Butterfly execution
"""

import requests
import zipfile
import os
import pandas as pd
import logging
from datetime import datetime
from typing import Optional, Dict, List

class VarahaMaster:
    """Master file sync + instant token search for Project Varaha"""
    
    def __init__(self, data_dir: str = None):
        self.root = 'https://shoonya.com'
        # Only downloading what Project Varaha needs
        self.masters = [
            'NSE_symbols.txt.zip', 
            'NFO_symbols.txt.zip', 
            'BSE_symbols.txt.zip', 
            'BFO_symbols.txt.zip', 
            'MCX_symbols.txt.zip'
        ]
        self.data_dir = data_dir or os.getcwd()
        self.data_frames = {}
        self._strike_ranges = {}  # Cache strike ranges per symbol
        
    def sync_masters(self):
        """Downloads and extracts master files based on Shoonya documentation"""
        os.chdir(self.data_dir)
        
        for zip_file in self.masters:    
            logging.info(f'🐗 Varaha: Downloading {zip_file}')
            url = self.root + '/' + zip_file
            try:
                r = requests.get(url, allow_redirects=True, timeout=30)
                with open(zip_file, 'wb') as f:
                    f.write(r.content)
                
                with zipfile.ZipFile(zip_file) as z:
                    z.extractall()
                    logging.info(f"🐗 Varaha: Extracted {zip_file}")
                
                os.remove(zip_file)  # Clean up
            except Exception as e:
                logging.error(f"🐗 Varaha: Error syncing {zip_file} -> {e}")

    def load_data(self):
        """Loads extracted text files into DataFrames for instant searching"""
        os.chdir(self.data_dir)
        
        files_to_load = {
            'NFO': 'NFO_symbols.txt',
            'BFO': 'BFO_symbols.txt',
            'MCX': 'MCX_symbols.txt',
            'NSE': 'NSE_symbols.txt'
        }
        
        for key, file in files_to_load.items():
            if os.path.exists(file):
                try:
                    df = pd.read_csv(file)
                    df.columns = df.columns.str.strip()
                    # Normalize expiry column
                    if 'Expiry' in df.columns:
                        df['Expiry'] = df['Expiry'].str.upper()
                    self.data_frames[key] = df
                    logging.info(f"🐗 Varaha: Loaded {key} ({len(df)} rows)")
                    
                    # Cache strike ranges for each symbol
                    self._cache_strike_ranges(key, df)
                except Exception as e:
                    logging.error(f"🐗 Varaha: Error loading {file} -> {e}")
    
    def _cache_strike_ranges(self, exchange: str, df: pd.DataFrame):
        """Pre-compute available strike ranges per symbol"""
        if 'StrikePrice' not in df.columns or 'Symbol' not in df.columns:
            return
            
        for symbol in df['Symbol'].unique():
            symbol_data = df[df['Symbol'] == symbol]
            strikes = symbol_data['StrikePrice'].dropna()
            if len(strikes) > 0:
                self._strike_ranges[f"{exchange}:{symbol}"] = {
                    'min': float(strikes.min()),
                    'max': float(strikes.max())
                }
    
    def get_available_strikes(self, exchange: str, symbol: str) -> Dict:
        """Returns min/max strikes available for a symbol"""
        key = f"{exchange}:{symbol}"
        return self._strike_ranges.get(key, {'min': 0, 'max': 0})
    
    def is_strike_available(self, exchange: str, symbol: str, strike: float) -> bool:
        """Checks if a specific strike exists in the master data"""
        available = self.get_available_strikes(exchange, symbol)
        return available['min'] <= strike <= available['max']
    
    def _normalize_expiry(self, expiry: str) -> str:
        """Normalize expiry to match Shoonya format (DD-MMM-YYYY)"""
        expiry = expiry.strip().upper()  # Force uppercase
        # Already in correct format (e.g., 28-APR-2026)
        if len(expiry) == 11 and '-' in expiry:
            return expiry
        # Try to parse DD-MMM-YY and convert to DD-MMM-YYYY
        try:
            dt = datetime.strptime(expiry, '%d-%b-%y')
            return dt.strftime('%d-%b-%Y').upper()  # Ensure uppercase
        except:
            return expiry.upper()
    
    def get_nearest_strike(self, exchange: str, symbol: str, target_strike: float, 
                           option_type: str = None, expiry: str = None) -> Optional[float]:
        """Finds the nearest available strike to the target."""
        df = self.data_frames.get(exchange)
        if df is None:
            return None
            
        symbol_data = df[df['Symbol'] == symbol]
        if len(symbol_data) == 0:
            return None
        
        # Apply filters if provided
        if option_type:
            symbol_data = symbol_data[symbol_data['OptionType'] == option_type]
        if expiry:
            expiry_norm = self._normalize_expiry(expiry)
            symbol_data = symbol_data[symbol_data['Expiry'] == expiry_norm]
        
        if len(symbol_data) == 0:
            return None
            
        strikes = symbol_data['StrikePrice'].dropna().unique()
        strikes = sorted([float(s) for s in strikes])
        
        if not strikes:
            return None
            
        # Find nearest strike
        nearest = min(strikes, key=lambda x: abs(x - target_strike))
        logging.info(f"🐗 Varaha: Requested {target_strike}, nearest available: {nearest}")
        return nearest

    def get_contract_details(self, exchange: str, symbol: str, strike: float, 
                            option_type: str, expiry: str, 
                            auto_adjust: bool = True) -> Optional[Dict]:
        """
        Searches memory for the specific token.
        
        Args:
            exchange: NFO, BFO, MCX
            symbol: NIFTY, SENSEX, BANKNIFTY, etc.
            strike: Strike price (e.g., 24000)
            option_type: CE or PE
            expiry: DD-MMM-YYYY or DD-MMM-YY format (e.g., 30-APR-2026 or 28-APR-26)
            auto_adjust: If True, adjust to nearest strike if out of range
            
        Returns:
            Dict with token, tsym, lot_size or None
        """
        df = self.data_frames.get(exchange)
        if df is None:
            logging.error(f"🐗 Varaha: No data loaded for exchange {exchange}")
            return None

        # Normalize inputs
        strike = float(strike)
        expiry_norm = self._normalize_expiry(expiry)
        
        # Check if strike is in range
        if not self.is_strike_available(exchange, symbol, strike):
            if auto_adjust:
                adjusted = self.get_nearest_strike(exchange, symbol, strike, option_type, expiry_norm)
                if adjusted:
                    strike = adjusted
                    logging.warning(f"🐗 Varaha: Strike adjusted to {strike}")
                else:
                    logging.error(f"🐗 Varaha: No available strike for {symbol}")
                    return None
            else:
                logging.error(f"🐗 Varaha: Strike {strike} out of range for {symbol}")
                return None

        # Filter DataFrame
        df['StrikePrice'] = pd.to_numeric(df['StrikePrice'], errors='coerce')
        
        match = df[
            (df['Symbol'] == symbol) & 
            (df['StrikePrice'] == strike) & 
            (df['OptionType'].str.upper() == option_type.upper()) & 
            (df['Expiry'] == expiry_norm)
        ]

        if not match.empty:
            return {
                'token': str(match.iloc[0]['Token']),
                'tsym': match.iloc[0]['TradingSymbol'],
                'lot_size': int(match.iloc[0]['LotSize']),
                'exchange': exchange,
                'strike': strike
            }
        
        logging.warning(f"🐗 Varaha: No contract for {symbol} {strike} {option_type} {expiry_norm}")
        return None
    
    def find_contracts_for_iron_butterfly(self, exchange: str, symbol: str, 
                                           atm_strike: float, expiry: str) -> Optional[Dict]:
        """
        Returns all 4 legs of an Iron Butterfly in one call.
        
        Args:
            exchange: NFO or BFO
            symbol: NIFTY or SENSEX
            atm_strike: ATM strike price
            expiry: DD-MMM-YYYY or DD-MMM-YY
            
        Returns:
            Dict with call_sell, call_buy, put_sell, put_buy details
        """
        # Mapping: User symbol -> Actual master file symbol
        symbol_map = {
            'SENSEX': 'SX50OPT',  # BFO uses SX50OPT
            'NIFTY': 'NIFTY',
            'BANKNIFTY': 'BANKNIFTY'
        }
        
        actual_symbol = symbol_map.get(symbol.upper(), symbol)
        
        # For SENSEX, use BFO exchange
        actual_exchange = 'BFO' if symbol.upper() == 'SENSEX' else exchange
        
        # For SENSEX, try multiple expiry formats since the master has different format
        if symbol.upper() == 'SENSEX':
            # Try different expiry formats for SENSEX
            possible_expiries = [expiry]
            # If user gave 28-APR-2026, also try 30-APR-2026 (weekly expiry)
            if '28-APR' in expiry.upper():
                possible_expiries.append(expiry.replace('28-APR', '30-APR'))
            # Try to find available expiry
            available_expiry = None
            for exp in possible_expiries:
                test = self.get_contract_details(actual_exchange, actual_symbol, atm_strike, 'CE', exp)
                if test:
                    available_expiry = exp
                    break
            
            if not available_expiry:
                logging.error(f"🐗 Varaha: No expiry found for SENSEX")
                return None
            expiry = available_expiry
            logging.info(f"🐗 Varaha: Using SENSEX expiry: {expiry}")
        
        legs = {}
        
        # Buy lower strike PUT (protective)
        legs['put_buy'] = self.get_contract_details(
            actual_exchange, actual_symbol, atm_strike - 1000, 'PE', expiry)
        
        # Sell ATM PUT (income)
        legs['put_sell'] = self.get_contract_details(
            actual_exchange, actual_symbol, atm_strike, 'PE', expiry)
        
        # Sell ATM CALL (income)
        legs['call_sell'] = self.get_contract_details(
            actual_exchange, actual_symbol, atm_strike, 'CE', expiry)
        
        # Buy higher strike CALL (protective)
        legs['call_buy'] = self.get_contract_details(
            actual_exchange, actual_symbol, atm_strike + 1000, 'CE', expiry)
        
        # Check if all legs found
        missing = [k for k, v in legs.items() if v is None]
        if missing:
            logging.error(f"🐗 Varaha: Missing legs: {missing}")
            return None
            
        return legs


# ============================================================
# Verification & Testing
# ============================================================
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    
    print("\n" + "="*60)
    print("🐗 VARAHA MASTER CONTRACT SEARCH - TEST")
    print("="*60)
    
    master = VarahaMaster(data_dir='/home/trading_ceo/python-trader')
    
    # Check if files exist, if not download
    if not os.path.exists('NFO_symbols.txt'):
        print("\n📥 Syncing master files...")
        master.sync_masters()
    
    print("\n📊 Loading data...")
    master.load_data()
    
    # ========================================
    # TEST 1: Check available strike ranges
    # ========================================
    print("\n" + "-"*40)
    print("📈 AVAILABLE STRIKE RANGES")
    print("-"*40)
    
    # NIFTY
    strikes = master.get_available_strikes('NFO', 'NIFTY')
    print(f"  NIFTY (NFO): {strikes['min']:.0f} - {strikes['max']:.0f}")
    
    # SENSEX (BFO uses SX50)
    strikes = master.get_available_strikes('BFO', 'SX50')
    print(f"  SENSEX (BFO): {strikes['min']:.0f} - {strikes['max']:.0f}")
    
    # BANKNIFTY
    strikes = master.get_available_strikes('NFO', 'BANKNIFTY')
    print(f"  BANKNIFTY (NFO): {strikes['min']:.0f} - {strikes['max']:.0f}")
    
    # ========================================
    # TEST 2: Expiry lookup
    # ========================================
    print("\n" + "-"*40)
    print("📅 AVAILABLE EXPIRIES")
    print("-"*40)
    
    df = master.data_frames.get('NFO')
    if df is not None:
        nifty = df[df['Symbol'] == 'NIFTY']
        print(f"  NIFTY expiries: {sorted(nifty['Expiry'].unique())}")
    
    # ========================================
    # TEST 3: Full contract lookup - NIFTY
    # ========================================
    print("\n" + "-"*40)
    print("🔍 NIFTY CONTRACT LOOKUP (28-APR-26)")
    print("-"*40)
    
    # Use actual available expiry
    contract = master.get_contract_details('NFO', 'NIFTY', 24000, 'CE', '28-APR-2026')
    print(f"  NIFTY 24000 CE: {contract}")
    
    contract = master.get_contract_details('NFO', 'NIFTY', 24000, 'PE', '28-APR-2026')
    print(f"  NIFTY 24000 PE: {contract}")
    
    # ========================================
    # TEST 4: SENSEX (BFO)
    # ========================================
    print("\n" + "-"*40)
    print("🔍 SENSEX (BFO) CONTRACT LOOKUP")
    print("-"*40)
    
    contract = master.get_contract_details('BFO', 'SX50', 28000, 'CE', '28-APR-2026')
    print(f"  SENSEX 28000 CE: {contract}")
    
    contract = master.get_contract_details('BFO', 'SX50', 28000, 'PE', '28-APR-2026')
    print(f"  SENSEX 28000 PE: {contract}")
    
    # ========================================
    # TEST 5: Iron Butterfly (all 4 legs)
    # ========================================
    print("\n" + "-"*40)
    print("🦋 IRON BUTTERFLY TEST (ATM 24000)")
    print("-"*40)
    
    # NIFTY Iron Butterfly
    ib = master.find_contracts_for_iron_butterfly('NFO', 'NIFTY', 24000, '28-APR-2026')
    if ib:
        for leg, details in ib.items():
            print(f"  {leg}: {details['tsym']} -> Token {details['token']}")
    else:
        print("  ❌ Iron Butterfly failed")
    
    # SENSEX Iron Butterfly
    print("\n🦋 IRON BUTTERFLY TEST (SENSEX ATM 28000)")
    ib = master.find_contracts_for_iron_butterfly('BFO', 'SENSEX', 28000, '30-APR-2026')
    if ib:
        for leg, details in ib.items():
            print(f"  {leg}: {details['tsym']} -> Token {details['token']}")
    else:
        print("  ❌ Iron Butterfly failed")
    
    # ========================================
    # TEST 6: Out of range (auto-adjust)
    # ========================================
    print("\n" + "-"*40)
    print("🎯 OUT OF RANGE TEST (80000)")
    print("-"*40)
    
    # Test auto-adjust for NIFTY
    contract = master.get_contract_details('NFO', 'NIFTY', 80000, 'CE', '28-APR-2026', auto_adjust=True)
    print(f"  NIFTY 80000 CE (auto): {contract}")
    
    print("\n" + "="*60)
    print("✅ VARAHA MASTER TEST COMPLETE")
    print("="*60 + "\n")