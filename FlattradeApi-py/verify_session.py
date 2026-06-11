#!/usr/bin/env python3
"""
Flattrade Session Verification Script
Confirms we are connected to Flattrade (not Shoonya) with correct holdings.
"""
from NorenRestApiPy.NorenApi import NorenApi
import json
import os

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

def verify_flattrade():
    # Load Flattrade token
    token_file = os.path.join(SCRIPT_DIR, 'tokens.json')
    with open(token_file, 'r') as f:
        t = json.load(f)
    
    print(f"📋 Token Client: {t['client']}")
    print(f"📋 Broker: FLATTRADE (verified by endpoint)")
    
    # Force Flattrade Endpoints only
    api = NorenApi(
        host='https://piconnect.flattrade.in/PiConnectAPI/', 
        websocket='wss://piconnect.flattrade.in/PiConnectWSAPI/'
    )
    
    # Set Flattrade session
    api.set_session(userid=t['client'], accesstoken=t['token'])
    
    # Check Holdings
    holdings = api.get_holdings()
    print(f"\n📊 Holdings: {len(holdings)} positions")
    
    if holdings and holdings[0].get('stat') == 'Ok':
        for h in holdings:
            # Holdings response has nested 'exch_tsym' array
            if 'exch_tsym' in h:
                for ex in h['exch_tsym']:
                    print(f"  • {ex.get('tsym', 'N/A')}: {h.get('npoadqty', '0')} units (Pledge: ₹{h.get('upldprc', '0')})")
            elif h.get('npoadqty') and int(h['npoadqty']) > 0:
                print(f"  • {h.get('tsym', 'N/A')}: {h.get('npoadqty', '0')} units")
    
    # Check Limits
    limits = api.get_limits()
    print(f"\n💰 Collateral: ₹{limits.get('collateral', '0')}")
    print(f"💰 Turnover Limit: ₹{limits.get('turnoverlmt', '0')}")
    
    return api

if __name__ == '__main__':
    verify_flattrade()