#!/usr/bin/env python3
"""
Simple WebSocket Data Collector for Orbiter Testing

Connects directly to Shoonya websocket and saves tick data.
Run during market hours (9:15 AM - 3:30 PM IST)
"""
import json
import time
import argparse
from datetime import datetime, timezone
import requests

# Shoonya WebSocket endpoints (from Orbiter code)
import websocket
import threading


class SimpleWSCollector:
    def __init__(self, output_file, duration_seconds):
        self.output_file = output_file
        self.duration_seconds = duration_seconds
        self.ticks = []
        self.start_time = None
        self.ws = None
        self.running = False
        
    def on_message(self, ws, message):
        """Handle incoming tick"""
        try:
            data = json.loads(message)
            if data.get('t') == 'tf':  # Tick feed
                tick = {
                    'timestamp': datetime.now(timezone.utc).isoformat(),
                    'token': data.get('tk', ''),
                    'last_price': data.get('lp', 0),
                    'open': data.get('o', 0),
                    'high': data.get('h', 0),
                    'low': data.get('l', 0),
                    'volume': data.get('v', 0)
                }
                self.ticks.append(tick)
                
                if len(self.ticks) % 50 == 0:
                    elapsed = time.time() - self.start_time
                    print(f"Collected {len(self.ticks)} ticks in {elapsed:.0f}s")
                    
        except Exception as e:
            print(f"Error: {e}")
    
    def on_error(self, ws, error):
        print(f"WS Error: {error}")
    
    def on_close(self, ws, close_status_code, close_msg):
        print(f"WS Closed: {close_status_code} - {close_msg}")
        self.running = False
    
    def on_open(self, ws):
        """Subscribe to F&O instruments"""
        print("Connected! Subscribing to instruments...")
        
        # Nifty F&O instruments (tokens for NFO)
        instruments = [
            # Indices
            {"tk": "26000", "ts": "NIFTY", "ex": "NFO"},
            {"tk": "26009", "ts": "BANKNIFTY", "ex": "NFO"},
            {"tk": "26037", "ts": "FINNIFTY", "ex": "NFO"},
        ]
        
        # Subscribe
        for inst in instruments:
            sub_msg = {
                "t": "s",
                "tk": inst["tk"],
                "ts": inst["ts"],
                "ex": inst["ex"]
            }
            ws.send(json.dumps(sub_msg))
        
        print(f"Subscribed to {len(instruments)} instruments")
    
    def run(self):
        """Start collecting"""
        print(f"Starting WebSocket collector...")
        print(f"Duration: {self.duration_seconds}s")
        print(f"Output: {self.output_file}")
        
        # WebSocket URL (Shoonya)
        ws_url = "wss://api.shoonya.com/NorenWSTP/"
        
        self.ws = websocket.WebSocketApp(
            ws_url,
            on_message=self.on_message,
            on_error=self.on_error,
            on_close=self.on_close,
            on_open=self.on_open
        )
        
        self.start_time = time.time()
        self.running = True
        
        # Run for duration
        while self.running and (time.time() - self.start_time) < self.duration_seconds:
            self.ws.run_forever(ping_interval=30)
            if self.running and (time.time() - self.start_time) < self.duration_seconds:
                print("Reconnecting...")
                time.sleep(2)
        
        self.save()
    
    def save(self):
        """Save collected data"""
        elapsed = time.time() - self.start_time if self.start_time else 0
        
        data = {
            "collection_time": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": int(elapsed),
            "total_ticks": len(self.ticks),
            "ticks": self.ticks
        }
        
        with open(self.output_file, 'w') as f:
            json.dump(data, f, indent=2)
        
        print(f"\n✅ Saved {len(self.ticks)} ticks to {self.output_file}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--duration', type=int, default=300)
    parser.add_argument('--output', type=str, default='ws_data.json')
    args = parser.parse_args()
    
    collector = SimpleWSCollector(args.output, args.duration)
    collector.run()
