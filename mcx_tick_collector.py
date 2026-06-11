#!/usr/bin/env python3
"""
Direct MCX WebSocket Collector
Captures raw ticks from Shoonya for testing
"""
import json
import websocket
import time
import requests
import threading

OUTPUT_FILE = '/home/trading_ceo/mcx_ticks.json'
ticks = []
ws = None

def login():
    """Get session token"""
    url = "https://api.shoonya.com/NorenWClientTP/Login"
    data = {"uid": "FA333160", "pwd": "Taknev80*", "factor2": "365012"}
    r = requests.post(url, json=data, timeout=10)
    return r.json().get('susertoken', '')

def on_message(ws, message):
    try:
        data = json.loads(message)
        if data.get('t') == 'tf':  # Tick feed
            tick = {
                'ts': time.time(),
                'token': data.get('tk', ''),
                'lp': data.get('lp', 0),
                'v': data.get('v', 0),
                'o': data.get('o', 0),
                'h': data.get('h', 0),
                'l': data.get('l', 0),
            }
            ticks.append(tick)
            if len(ticks) % 100 == 0:
                print(f"Collected {len(ticks)} ticks")
                # Save periodically
                with open(OUTPUT_FILE, 'w') as f:
                    json.dump({'ticks': ticks, 'count': len(ticks)}, f)
    except:
        pass

def on_error(ws, error):
    print(f"Error: {error}")

def on_close(ws, close_status_code, close_msg):
    print(f"Closed: {close_status_code}")
    # Save on close
    with open(OUTPUT_FILE, 'w') as f:
        json.dump({'ticks': ticks, 'count': len(ticks)}, f)
    print(f"Saved {len(ticks)} ticks to {OUTPUT_FILE}")

def on_on_close(ws, close_status_code, close_msg):
    on_close(ws, close_status_code, close_msg)

def on_open(ws):
    print("Connected, subscribing to MCX...")
    # MCX commodity futures tokens
    mcx_tokens = [
        {"tk": "487655", "ts": "CRUDEOIL", "ex": "MCX"},
        {"tk": "487657", "ts": "GOLD", "ex": "MCX"},
        {"tk": "487667", "ts": "SILVER", "ex": "MCX"},
        {"tk": "488803", "ts": "NATURALGAS", "ex": "MCX"},
        {"tk": "477176", "ts": "COPPER", "ex": "MCX"},
        {"tk": "477174", "ts": "ZINC", "ex": "MCX"},
        {"tk": "477904", "ts": "ALUMINIUM", "ex": "MCX"},
        {"tk": "487659", "ts": "NICKEL", "ex": "MCX"},
        {"tk": "472790", "ts": "LEAD", "ex": "MCX"},
    ]
    for t in mcx_tokens:
        ws.send(json.dumps({"t": "s", "tk": t["tk"], "ts": t["ts"], "ex": t["ex"]}))
    print(f"Subscribed to {len(mcx_tokens)} MCX instruments")

if __name__ == '__main__':
    session = login()
    print(f"Session: {session[:20]}...")
    
    ws = websocket.WebSocketApp("wss://api.shoonya.com/NorenWSTP/",
        on_message=on_message, on_error=on_error, on_close=on_on_close, on_open=on_open)
    
    print(f"Collecting MCX ticks for 5 minutes...")
    ws.run_forever(ping_interval=30)
