#!/usr/bin/env python3
"""
Simple Raw Tick Data Collector
Saves all websocket ticks to JSON for testing/emulation
"""
import json
import os
import sys
from datetime import datetime

# Add orbiter to path
sys.path.insert(0, '/home/trading_ceo/projects/python-trader')

class RawTickCollector:
    def __init__(self, output_file='raw_ticks.json'):
        self.output_file = output_file
        self.ticks = []
        self.count = 0
        
    def on_tick(self, message, token, exchange):
        """Capture raw tick"""
        tick = {
            'timestamp': datetime.now().isoformat(),
            'token': token,
            'exchange': exchange,
            'data': message
        }
        self.ticks.append(tick)
        self.count += 1
        
        # Print progress
        if self.count % 100 == 0:
            print(f"Collected {self.count} ticks...")
            
        # Save every 500 ticks
        if self.count % 500 == 0:
            self.save()
            
    def save(self):
        """Save to file"""
        with open(self.output_file, 'w') as f:
            json.dump({
                'total': self.count,
                'ticks': self.ticks[-5000:]  # Keep last 5000
            }, f, indent=2)
        print(f"Saved to {self.output_file}")


if __name__ == '__main__':
    from orbiter.core.broker import Broker
    
    collector = RawTickCollector('/home/trading_ceo/raw_ticks.json')
    
    # Symbols to collect
    symbols = [
        'NIFTY', 'BANKNIFTY', 'FINNIFTY',
        'RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'ICICIBANK', 'SBIN'
    ]
    
    print(f"Starting raw tick collection for {len(symbols)} symbols...")
    print("Press Ctrl+C to stop")
    
    broker = Broker()
    broker.start_live_feed(symbols, collector.on_tick)
