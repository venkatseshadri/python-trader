"""
ORBITER CONFIG: NIFTY 50 F&O STOCKS ONLY (All have active F&O contracts)
"""

from datetime import time as dt_time

# 🔥 NIFTY 50 F&O TOKENS (from ind_nifty50list.csv + nse_token_map.json)
SYMBOLS_UNIVERSE = [
    'NSE|25',  # ADANIENT
    'NSE|15083',  # ADANIPORTS
    'NSE|157',  # APOLLOHOSP
    'NSE|236',  # ASIANPAINT
    'NSE|5900',  # AXISBANK
    'NSE|16669',  # BAJAJ-AUTO
    'NSE|317',  # BAJFINANCE
    'NSE|16675',  # BAJAJFINSV
    'NSE|383',  # BEL
    'NSE|10604',  # BHARTIARTL
    'NSE|694',  # CIPLA
    'NSE|20374',  # COALINDIA
    'NSE|881',  # DRREDDY
    'NSE|910',  # EICHERMOT
    'NSE|5097',  # ETERNAL
    'NSE|1232',  # GRASIM
    'NSE|7229',  # HCLTECH
    'NSE|1333',  # HDFCBANK
    'NSE|467',  # HDFCLIFE
    'NSE|1363',  # HINDALCO
    'NSE|1394',  # HINDUNILVR
    'NSE|4963',  # ICICIBANK
    'NSE|1660',  # ITC
    'NSE|1594',  # INFY
    'NSE|11195',  # INDIGO
    'NSE|11723',  # JSWSTEEL
    'NSE|18143',  # JIOFIN
    'NSE|1922',  # KOTAKBANK
    'NSE|11483',  # LT
    'NSE|2031',  # M&M
    'NSE|10999',  # MARUTI
    'NSE|22377',  # MAXHEALTH
    'NSE|11630',  # NTPC
    'NSE|17963',  # NESTLEIND
    'NSE|2475',  # ONGC
    'NSE|14977',  # POWERGRID
    'NSE|2885',  # RELIANCE
    'NSE|21808',  # SBILIFE
    'NSE|4306',  # SHRIRAMFIN
    'NSE|3045',  # SBIN
    'NSE|3351',  # SUNPHARMA
    'NSE|11536',  # TCS
    'NSE|3432',  # TATACONSUM
    'NSE|3456',  # TATA MOTORS PASSENGER VEHICLES
    'NSE|3499',  # TATASTEEL
    'NSE|13538',  # TECHM
    'NSE|3506',  # TITAN
    'NSE|1964',  # TRENT
    'NSE|11532',  # ULTRACEMCO
    'NSE|3787',  # WIPRO
]

# 🔥 CONFIGURATION
TOP_N = 1                    # Execute TOP 1 highest scoring
#TRADE_SCORE = 45             # Minimum score (out of 63pts)
TRADE_SCORE = 20             # Minimum score (out of 63pts)
ENTRY_WEIGHTS = [1.0, 1.0, 0.0]
MARKET_OPEN = dt_time(9, 15)
MARKET_CLOSE = dt_time(15, 30)
OPTION_EXECUTE = False
OPTION_PRODUCT_TYPE = 'I'
OPTION_PRICE_TYPE = 'MKT'
OPTION_EXPIRY = 'monthly'
OPTION_INSTRUMENT = 'OPTSTK'
HEDGE_STEPS = 4
UPDATE_INTERVAL = 5          # Seconds between scans
VERBOSE_LOGS = False

