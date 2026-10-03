#!/usr/bin/env python3
"""
Raw WebSocket Tick Collector
Connects directly to Shoonya WS and saves all ticks
"""
import json
import websocket
import threading
import requests
import time
import os
from pathlib import Path

class RawTickCollector:
    def __init__(self, output_file='raw_ticks.json', duration_seconds=300):
        self.output_file = output_file
        self.duration = duration_seconds
        self.ticks = []
        self.ws = None
        self.running = False
        self.session = None
        self.feed_token = None
        
    def login(self):
        """Login to Shoonya"""
        # Load credentials
        creds_path = Path('/home/trading_ceo/projects/python-trader/orbiter/config/creds.json')
        if not creds_path.exists():
            print("No credentials file")
            return False
            
        import json
        with open(creds_path) as f:
            creds = json.load(f)
        
        uid = creds.get('user_id', 'FA333160')
        pwd = creds.get('password', '')
        twofa = creds.get('twofa', '')
        
        # Login
        url = "https://api.shoonya.com/NorenWClientTP/Login"
        data = {"uid": uid, "pwd": pwd, "factor2": twofa, "vc": "", "app_key": "", "imei": "", "otp": ""}
        
        try:
            r = requests.post(url, json=data, timeout=10)
            result = r.json()
            if result.get('stat') == 'Ok':
                self.session = result.get('susertoken')
                print(f"Logged in, session: {self.session[:20]}...")
                return True
            else:
                print(f"Login failed: {result}")
                return False
        except Exception as e:
            print(f"Login error: {e}")
            return False
    
    def on_message(self, ws, message):
        try:
            data = json.loads(message)
            if data.get('t') == 'tf':  # Tick feed
                tick = {
                    'ts': time.time(),
                    'token': data.get('tk', ''),
                    'lp': data.get('lp', 0),  # Last price
                    'o': data.get('o', 0),    # Open
                    'h': data.get('h', 0),    # High
                    'l': data.get('l', 0),    # Low
                    'v': data.get('v', 0),    # Volume
                    'ap': data.get('ap', 0),   # Ask price
                    'bp': data.get('bp', 0),   # Bid price
                    'as': data.get('as', 0),   # Ask size
                    'bs': data.get('bs', 0),   # Bid size
                }
                self.ticks.append(tick)
                
                if len(self.ticks) % 50 == 0:
                    print(f"Collected {len(self.ticks)} ticks...")
                    
        except Exception as e:
            pass
    
    def on_error(self, ws, error):
        print(f"WS Error: {error}")
    
    def on_close(self, ws, close_status_code, close_msg):
        print(f"WS Closed: {close_status_code}")
        self.running = False
    
    def on_open(self, ws):
        """Subscribe to symbols"""
        print("Connected, subscribing...")
        
        # NFO symbols
        symbols = [
            {"tk": "26000", "ts": "NIFTY", "ex": "NFO"},
            {"tk": "26009", "ts": "BANKNIFTY", "ex": "NFO"},
            {"tk": "26037", "ts": "FINNIFTY", "ex": "NFO"},
        ]
        
        for s in symbols:
            ws.send(json.dumps({"t": "s", "tk": s["tk"], "ts": s["ts"], "ex": s["ex"]}))
        
        print(f"Subscribed to {len(symbols)} symbols")
    
    def run(self):
        if not self.login():
            return
            
        # WebSocket URL
        ws_url = "wss://api.shoonya.com/NorenWSTP/"
        
        self.ws = websocket.WebSocketApp(
            ws_url,
            on_message=self.on_message,
            on_error=self.on_error,
            on_close=self.on_close,
            on_open=self.on_open
        )
        
        self.running = True
        start_time = time.time()
        
        print(f"Collecting for {self.duration} seconds...")
        
        while self.running and (time.time() - start_time) < self.duration:
            self.ws.run_forever(ping_interval=30)
            if self.running and (time.time() - start_time) < self.duration:
                print("Reconnecting...")
                time.sleep(2)
        
        self.save()
    
    def save(self):
        with open(self.output_file, 'w') as f:
            json.dump({
                'collected_at': time.time(),
                'duration': self.duration,
                'total_ticks': len(self.ticks),
                'ticks': self.ticks
            }, f, indent=2)
        print(f"\n✅ Saved {len(self.ticks)} ticks to {self.output_file}")


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--duration', type=int, default=300)
    parser.add_argument('--output', default='/home/trading_ceo/raw_ticks.json')
    args = parser.parse_args()
    
    collector = RawTickCollector(args.output, args.duration)
    collector.run()
