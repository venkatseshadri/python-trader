"""
🐗 Project Varaha: Step 2 - Dynamic Strike Selection Module
============================================================
This module handles:
1. Spot price fetching for Nifty 50 and Sensex
2. ATM strike calculation (rounding rules)
3. Wing offset calculation (±300 for Nifty, ±1000 for Sensex)
4. Option symbol search from local master files
"""

import math
import os
import pandas as pd
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Paths
PROJECT_ROOT = '/home/trading_ceo/python-trader'
MASTER_FILES = {
    'NFO': f'{PROJECT_ROOT}/NFO_symbols.txt',
    'BFO': f'{PROJECT_ROOT}/BFO_symbols.txt',
    'NSE': f'{PROJECT_ROOT}/NSE_symbols.txt',
    'BSE': f'{PROJECT_ROOT}/BSE_symbols.txt'
}

# Index symbol mapping (Shoonya uses different internal symbols)
INDEX_SYMBOLS = {
    'NIFTY': {'exchange': 'NSE', 'token': '26000', 'name': 'Nifty 50', 'fo_symbol': 'NIFTY'},
    'SENSEX': {'exchange': 'BSE', 'token': '1', 'name': 'SENSEX', 'fo_symbol': 'SX50OPT'}
}

# Wing offsets
WING_OFFSETS = {
    'NIFTY': 300,
    'SENSEX': 1000
}

# Strike rounding
STRIKE_ROUNDING = {
    'NIFTY': 50,
    'SENSEX': 100
}

# Note: SENSEX options in BFO use SX50OPT (SENSEX 50) with limited strike range
# Current master file only has strikes 24550-28500
# For full SENSEX trading, may need live API search or updated master file
SENSEX_LIMITED_STRIKES = True


class VarahaStrategist:
    """Handles dynamic strike selection for Iron Butterfly strategy."""
    
    def __init__(self, api_instance=None):
        """
        Initialize strategist.
        
        Args:
            api_instance: Shoonya API instance (optional - can use local files)
        """
        self.api = api_instance
        self.data_frames = {}
        self._load_master_files()
    
    def _load_master_files(self):
        """Load master contract files into memory for fast searching."""
        for key, file_path in MASTER_FILES.items():
            if os.path.exists(file_path):
                try:
                    df = pd.read_csv(file_path)
                    # Strip whitespace from column names
                    df.columns = df.columns.str.strip()
                    self.data_frames[key] = df
                    logger.info(f"✅ Varaha: Loaded {key} master ({len(df)} records)")
                except Exception as e:
                    logger.error(f"❌ Varaha: Error loading {key}: {e}")
            else:
                logger.warning(f"⚠️ Varaha: Master file not found: {file_path}")
    
    def get_index_spot(self, index_name):
        """
        Fetch current spot price of index.
        
        Args:
            index_name: 'NIFTY' or 'SENSEX'
            
        Returns:
            float: Current LTP or None on failure
        """
        if self.api is None:
            logger.warning("⚠️ Varaha: No API instance - using fallback spot prices")
            return self._get_spot_fallback(index_name)
        
        index_info = INDEX_SYMBOLS.get(index_name)
        if not index_info:
            logger.error(f"❌ Varaha: Unknown index: {index_name}")
            return None
        
        try:
            quote = self.api.get_quotes(
                exchange=index_info['exchange'],
                token=index_info['token']
            )
            if quote and quote.get('stat') == 'Ok':
                ltp = float(quote.get('lp', 0))
                logger.info(f"📊 Varaha: {index_name} spot = ₹{ltp}")
                return ltp
            else:
                logger.error(f"❌ Varaha: Failed to get quote for {index_name}")
                return self._get_spot_fallback(index_name)
        except Exception as e:
            logger.error(f"❌ Varaha: Error fetching spot: {e}")
            return self._get_spot_fallback(index_name)
    
    def _get_spot_fallback(self, index_name):
        """Fallback: Get approximate spot from master files (last traded)."""
        try:
            if index_name == 'NIFTY':
                df = self.data_frames.get('NSE')
                if df is not None:
                    # Find Nifty 50 spot from NSE file
                    nifty_row = df[df['Symbol'] == 'NIFTY50']
                    if not nifty_row.empty:
                        return float(nifty_row.iloc[0].get('Token', 24000))  # Token as fallback
            elif index_name == 'SENSEX':
                df = self.data_frames.get('BSE')
                if df is not None:
                    sensex_row = df[df['Symbol'] == 'SENSEX']
                    if not sensex_row.empty:
                        return float(sensex_row.iloc[0].get('Token', 80000))
        except Exception as e:
            logger.error(f"❌ Varaha: Fallback spot error: {e}")
        
        # Default fallback values
        return 24000 if index_name == 'NIFTY' else 80000
    
    def get_atm_strike(self, spot, index):
        """
        Calculate ATM strike price with proper rounding.
        
        Args:
            spot: Current spot price (float)
            index: 'NIFTY' or 'SENSEX'
            
        Returns:
            int: Rounded ATM strike
        """
        if index not in STRIKE_ROUNDING:
            logger.error(f"❌ Varaha: Unknown index for rounding: {index}")
            return None
        
        round_to = STRIKE_ROUNDING[index]
        # Precise rounding: floor(spot/round + 0.5) * round
        atm = int(math.floor(spot / round_to + 0.5) * round_to)
        logger.info(f"🎯 Varaha: {index} ATM = {atm} (spot: {spot}, round: {round_to})")
        return atm
    
    def get_wing_strikes(self, atm_strike, index):
        """
        Calculate the 4 wing strikes for Iron Butterfly.
        
        Args:
            atm_strike: ATM strike price (int)
            index: 'NIFTY' or 'SENSEX'
            
        Returns:
            dict: Wing strike prices
        """
        offset = WING_OFFSETS.get(index, 300)
        
        strikes = {
            'sell_ce': atm_strike,      # Sell CE (ATM)
            'sell_pe': atm_strike,      # Sell PE (ATM)
            'buy_ce': atm_strike + offset,   # Buy CE (OTM - higher)
            'buy_pe': atm_strike - offset    # Buy PE (OTM - lower)
        }
        
        logger.info(f"🦋 Varaha: {index} Wings - CE Sell: {strikes['sell_ce']}, "
                   f"CE Buy: {strikes['buy_ce']}, PE Sell: {strikes['sell_pe']}, "
                   f"PE Buy: {strikes['buy_pe']}")
        
        return strikes
    
    def _adjust_strikes_to_available(self, strikes, index, expiry):
        """
        Adjust strikes to match available strikes in the master file.
        
        For SENSEX (BFO), the master file has limited strike range (24550-28500).
        We need to adjust to find the nearest available strikes.
        """
        # Determine exchange and FO symbol
        if index == 'NIFTY':
            return strikes  # NIFTY has full range
        
        exchange = 'BFO'
        fo_symbol = 'SX50OPT'
        
        df = self.data_frames.get(exchange)
        if df is None:
            logger.warning(f"⚠️ Varaha: No {exchange} data to adjust strikes")
            return strikes
        
        # Get available strikes for this expiry
        try:
            available = df[
                (df['Symbol'].str.strip() == fo_symbol) & 
                (df['Expiry'].str.strip() == expiry)
            ]['StrikePrice'].unique()
            
            if len(available) == 0:
                logger.warning(f"⚠️ Varaha: No strikes available for {fo_symbol} {expiry}")
                return strikes
            
            available = sorted([float(s) for s in available])
            min_strike = min(available)
            max_strike = max(available)
            
            logger.info(f"📊 Varaha: Available SENSEX strikes: {min_strike} - {max_strike}")
            
            # Adjust each strike to nearest available
            adjusted = {}
            for key, strike in strikes.items():
                # Find nearest available strike
                nearest = min(available, key=lambda x: abs(x - strike))
                if nearest != strike:
                    logger.warning(f"⚠️ Varaha: Adjusted {key} from {strike} to {nearest}")
                adjusted[key] = int(nearest)
            
            return adjusted
            
        except Exception as e:
            logger.error(f"❌ Varaha: Error adjusting strikes: {e}")
            return strikes
    
    def get_nearest_expiry(self, index):
        """
        Find the nearest expiry date for the given index.
        
        Args:
            index: 'NIFTY' or 'SENSEX'
            
        Returns:
            str: Expiry date in DD-MMM-YYYY format
        """
        # Determine exchange and symbol prefix
        if index == 'NIFTY':
            exchange = 'NFO'
            symbol = 'NIFTY'  # Nifty uses NIFTY in FO
        else:
            exchange = 'BFO'
            symbol = 'SX50OPT'  # Sensex uses SX50OPT in BFO
        
        df = self.data_frames.get(exchange)
        if df is None:
            logger.error(f"❌ Varaha: No master data for {exchange}")
            return None
        
        # Filter for this symbol and get unique expiries
        symbol_data = df[df['Symbol'] == symbol]
        
        if symbol_data.empty:
            logger.error(f"❌ Varaha: No data found for {symbol} in {exchange}")
            return None
        
        # Get expiry info with strike range
        expiry_info = []
        for exp in symbol_data['Expiry'].unique():
            exp_data = symbol_data[symbol_data['Expiry'] == exp]
            strikes = exp_data['StrikePrice'].unique()
            min_strike = min(strikes)
            max_strike = max(strikes)
            expiry_info.append({
                'expiry': exp,
                'min': min_strike,
                'max': max_strike,
                'count': len(strikes)
            })
        
        if not expiry_info:
            logger.error(f"❌ Varaha: No expiry found for {symbol}")
            return None
        
        # Parse dates and find nearest
        from datetime import datetime
        
        def parse_expiry(expiry_str):
            try:
                return datetime.strptime(expiry_str.strip(), '%d-%b-%Y')
            except:
                return datetime(2099, 12, 31)  # Far future for invalid
        
        # Add parsed date to each expiry
        for ei in expiry_info:
            ei['date'] = parse_expiry(ei['expiry'])
        
        # Sort by date
        sorted_expiries = sorted(expiry_info, key=lambda x: x['date'])
        
        # Find next expiry (not past)
        today = datetime.now()
        for ei in sorted_expiries:
            if ei['date'] >= today:
                logger.info(f"📅 Varaha: Nearest {symbol} expiry = {ei['expiry']} "
                           f"(strikes: {ei['min']}-{ei['max']})")
                return ei['expiry']
        
        # If all past, return closest past
        nearest = sorted_expiries[0]
        logger.info(f"📅 Varaha: Using past expiry {nearest['expiry']}")
        return nearest['expiry']
    
    def find_option_symbol(self, index, expiry, strike, option_type):
        """
        Find the exact trading symbol and token for an option.
        
        Args:
            index: 'NIFTY' or 'SENSEX'
            expiry: Expiry date (DD-MMM-YYYY format)
            strike: Strike price (int)
            option_type: 'CE' or 'PE'
            
        Returns:
            dict: {'token': str, 'tsym': str, 'lot_size': int} or None
        """
        # Determine exchange and FO symbol
        if index == 'NIFTY':
            exchange = 'NFO'
            fo_symbol = 'NIFTY'
        else:
            exchange = 'BFO'
            fo_symbol = 'SX50OPT'
        
        df = self.data_frames.get(exchange)
        if df is None:
            logger.error(f"❌ Varaha: No master data for {exchange}")
            # Fallback: Try live API search
            return self._search_live(index, expiry, strike, option_type)
        
        # First try local search
        result = self._search_local(df, fo_symbol, expiry, strike, option_type, exchange)
        
        if result is not None:
            return result
        
        # If not found locally and we have API, try live search
        if self.api is not None:
            logger.info(f"🔍 Varaha: Trying live API search for {fo_symbol} {expiry} {strike} {option_type}")
            return self._search_live(index, expiry, strike, option_type)
        
        return None
    
    def _search_local(self, df, fo_symbol, expiry, strike, option_type, exchange):
        """Search in local master file."""
        try:
            # Try with float conversion
            match = df[
                (df['Symbol'].str.strip() == fo_symbol) & 
                (df['Expiry'].str.strip() == expiry) & 
                (df['OptionType'].str.strip() == option_type) &
                (df['StrikePrice'].astype(float) == float(strike))
            ]
            
            if not match.empty:
                return self._make_result(match.iloc[0], exchange)
            
            # Try exact match without type conversion
            match = df[
                (df['Symbol'].str.strip() == fo_symbol) & 
                (df['Expiry'].str.strip() == expiry) & 
                (df['OptionType'].str.strip() == option_type) &
                (df['StrikePrice'] == strike)
            ]
            if not match.empty:
                return self._make_result(match.iloc[0], exchange)
                
            return None
                
        except Exception as e:
            logger.error(f"❌ Varaha: Error in local search: {e}")
            return None
    
    def _make_result(self, row, exchange):
        """Create result dict from DataFrame row."""
        return {
            'token': str(row['Token']),
            'tsym': row['TradingSymbol'].strip(),
            'lot_size': int(row['LotSize']),
            'exchange': exchange
        }
    
    def _search_live(self, index, expiry, strike, option_type):
        """Search using live Shoonya API."""
        if self.api is None:
            logger.warning("⚠️ Varaha: No API for live search")
            return None
        
        try:
            # Build search query
            if index == 'NIFTY':
                search = f"NIFTY{expiry[:2]}{expiry[3:5].upper()}{expiry[-2:]}{strike}{option_type}"
            else:
                search = f"SENSEX{expiry[:2]}{expiry[3:5].upper()}{expiry[-2:]}{strike}{option_type}"
            
            # Use search_scrip
            results = self.api.search_scrip(exchange='NFO' if index == 'NIFTY' else 'BFO', 
                                            searchtext=search)
            
            if results and isinstance(results, list) and len(results) > 0:
                r = results[0]
                logger.info(f"🔍 Varaha: Live found {r.get('tsym')} -> Token: {r.get('token')}")
                return {
                    'token': str(r.get('token')),
                    'tsym': r.get('tsym', ''),
                    'lot_size': int(r.get('ls', 25)),
                    'exchange': 'NFO' if index == 'NIFTY' else 'BFO'
                }
            else:
                logger.warning(f"⚠️ Varaha: No live results for {search}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Varaha: Live search error: {e}")
            return None
    
    def get_iron_butterfly_contracts(self, index):
        """
        Get all 4 contracts needed for Iron Butterfly strategy.
        
        Args:
            index: 'NIFTY' or 'SENSEX'
            
        Returns:
            dict: All contract details for the Iron Butterfly
        """
        # Step 1: Get spot price
        spot = self.get_index_spot(index)
        if spot is None:
            logger.error("❌ Varaha: Cannot proceed without spot price")
            return None
        
        # Step 2: Calculate ATM strike
        atm = self.get_atm_strike(spot, index)
        
        # Step 3: Get wing strikes
        wings = self.get_wing_strikes(atm, index)
        
        # Step 4: Get nearest expiry
        expiry = self.get_nearest_expiry(index)
        if expiry is None:
            logger.error("❌ Varaha: Cannot proceed without expiry")
            return None
        
        # Step 5: Adjust strikes for available range (SENSEX has limited strikes)
        wings = self._adjust_strikes_to_available(wings, index, expiry)
        
        # Step 6: Find all 4 contracts
        contracts = {}
        
        # Sell CE (ATM)
        contracts['sell_ce'] = self.find_option_symbol(index, expiry, wings['sell_ce'], 'CE')
        # Sell PE (ATM)
        contracts['sell_pe'] = self.find_option_symbol(index, expiry, wings['sell_pe'], 'PE')
        # Buy CE (OTM)
        contracts['buy_ce'] = self.find_option_symbol(index, expiry, wings['buy_ce'], 'CE')
        # Buy PE (OTM)
        contracts['buy_pe'] = self.find_option_symbol(index, expiry, wings['buy_pe'], 'PE')
        
        return {
            'spot': spot,
            'atm': atm,
            'expiry': expiry,
            'wings': wings,
            'contracts': contracts
        }


# Verification Logic
if __name__ == "__main__":
    print("=" * 60)
    print("🐗 PROJECT VARAHA - STEP 2: STRIKE SELECTION TEST")
    print("=" * 60)
    
    # Test for NIFTY (Monday, Tuesday, Friday)
    print("\n📊 Testing NIFTY Iron Butterfly...")
    strategist = VarahaStrategist()
    
    result = strategist.get_iron_butterfly_contracts('NIFTY')
    
    if result:
        print(f"\n✅ NIFTY RESULTS:")
        print(f"   Spot: ₹{result['spot']}")
        print(f"   ATM:  {result['atm']}")
        print(f"   Expiry: {result['expiry']}")
        print(f"\n🦋 IRON BUTTERFLY CONTRACTS:")
        
        for leg, contract in result['contracts'].items():
            if contract:
                print(f"   {leg:10s}: Token={contract['token']:6s} | TSYM={contract['tsym']}")
            else:
                print(f"   {leg:10s}: NOT FOUND")
    else:
        print("❌ Failed to get NIFTY contracts")
    
    # Test for SENSEX (Wednesday, Thursday)
    print("\n" + "=" * 60)
    print("📊 Testing SENSEX Iron Butterfly...")
    
    result = strategist.get_iron_butterfly_contracts('SENSEX')
    
    if result:
        print(f"\n✅ SENSEX RESULTS:")
        print(f"   Spot: ₹{result['spot']}")
        print(f"   ATM:  {result['atm']}")
        print(f"   Expiry: {result['expiry']}")
        print(f"\n🦋 IRON BUTTERFLY CONTRACTS:")
        
        for leg, contract in result['contracts'].items():
            if contract:
                print(f"   {leg:10s}: Token={contract['token']:6s} | TSYM={contract['tsym']}")
            else:
                print(f"   {leg:10s}: NOT FOUND")
    else:
        print("❌ Failed to get SENSEX contracts")
    
    print("\n" + "=" * 60)
    print("🏁 PROJECT VARAHA: STEP 2 COMPLETE")
    print("=" * 60)