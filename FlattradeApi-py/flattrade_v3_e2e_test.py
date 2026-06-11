import json
import time
from NorenRestApiPy.NorenApi import NorenApi
from flattrade_v3_auth import run_automation # Import your V3 Auth logic

def place_test_order():
    # --- STEP 1: GENERATE FRESH TOKEN ---
    print("Step 1: Refreshing Token via V3 Auth...")
    auth_result = run_automation()
    
    if not auth_result or auth_result.get('stat') != 'Ok':
        print("❌ Auth failed. Cannot proceed to order.")
        return

    # --- STEP 2: LOAD TOKEN FROM STORAGE ---
    with open('tokens.json', 'r') as f:
        session = json.load(f)
    
    # --- STEP 3: INITIALIZE API & SESSION ---
    api = NorenApi(host='https://piconnect.flattrade.in/PiConnectAPI/', 
                   websocket='wss://piconnect.flattrade.in/PiConnectWSAPI/')
    
    api.set_session(userid=session['client'], accesstoken=session['token'])
    
    # --- STEP 4: PLACE TEST ORDER (AMO) ---
    print("\nStep 2: Placing Test AMO Order for NIFTYBEES...")
    
    # We use a very low price (250) so it doesn't actually execute 
    # but still checks if the IP and Token are valid.
    order_res = api.place_order(
        buy_or_sell='B',
        product_type='C',        # CNC
        exchange='NSE',
        tradingsymbol='NIFTYBEES-EQ',
        quantity=1,
        price_type='LMT',
        price=250.00,            
        retention='DAY',
        amo='YES'                # CRITICAL for Sunday testing
    )
    
    if order_res.get('stat') == 'Ok':
        print(f"🚀 SUCCESS! Order Placed. ID: {order_res.get('norenordno')}")
        print("The 'Invalid IP' hurdle is officially cleared.")
    else:
        print(f"❌ Order Failed: {order_res.get('emsg')}")

if __name__ == "__main__":
    place_test_order()
