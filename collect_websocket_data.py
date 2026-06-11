#!/usr/bin/env python3
"""
WebSocket Data Collector for Orbiter Testing

Purpose:
- Collect real-time tick data from Shoonya websocket
- Store for later testing/mocking
- Run for 5 minutes to capture market data

Usage:
    python3 collect_websocket_data.py --duration 300 --output data.json

Output Format:
    {
        "collection_time": "2026-03-16T03:30:00Z",
        "duration_seconds": 300,
        "ticks": [
            {
                "timestamp": "2026-03-16T03:30:05Z",
                "token": "12345",
                "symbol": "NIFTY",
                "exchange": "NFO",
                "ltp": 24500.00,
                "open": 24450.00,
                "high": 24520.00,
                "low": 24430.00,
                "volume": 1500000
            }
        ]
    }
"""
import json
import time
import argparse
from datetime import datetime, timezone
from pathlib import Path

# Add orbiter to path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / 'python-trader'))

from orbiter.core.broker import Broker


class WebSocketDataCollector:
    """Collects websocket data for F&O instruments"""
    
    def __init__(self, output_file: str, duration_seconds: int = 300):
        self.output_file = output_file
        self.duration_seconds = duration_seconds
        self.ticks = []
        self.start_time = None
        self.broker = None
        
    def get_fno_instruments(self):
        """Get list of Nifty F&O instruments to subscribe to"""
        # Nifty 50 + Banknifty + FinNifty + Stocks
        instruments = [
            # Nifty Indices
            "NIFTY", "BANKNIFTY", "FINNIFTY",
            # Nifty 50 Stocks
            "RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK", 
            "SBIN", "KOTAKBANK", "BAJFINANCE", "HINDUNILVR", "ITC",
            "LT", "M&M", "TATAMOTORS", "SUNPHARMA", "AXISBANK",
            "MARUTI", "TATASTEEL", "HDFCLIFE", "SBILIFE", "ONGC",
            "POWERGRID", "NTPC", "COALINDIA", "GRASIM", "ADANIPORTS",
            "CIPLA", "DRREDDY", "BHARTIARTL", "ASIANPAINT", "DIVISLAB",
            "ULTRACEMCO", "TITAN", "WIPRO", "HCLTECH", "TECHM",
            "ADANI", "SHRIRAMFIN", "TATACONSUM", "SIEMENS", "ZOMATO",
            "VEDL", "JINDALSTEL", "IOB", "PNB", "IDEA",
            "HAL", "COFORGE", "LTIM", "MFL", "CANBK"
        ]
        return instruments
    
    def on_tick(self, message, token, exchange):
        """Callback for each tick"""
        tick_data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "token": token,
            "exchange": exchange,
            "message": message
        }
        self.ticks.append(tick_data)
        
        # Print progress every 100 ticks
        if len(self.ticks) % 100 == 0:
            elapsed = time.time() - self.start_time
            print(f"Collected {len(self.ticks)} ticks in {elapsed:.0f}s")
    
    def run(self):
        """Start collecting data"""
        print(f"Starting WebSocket data collection...")
        print(f"Instruments: {len(self.get_fno_instruments())}")
        print(f"Duration: {self.duration_seconds}s")
        print(f"Output: {self.output_file}")
        
        self.start_time = time.time()
        
        try:
            # Initialize broker (will login via Shoonya)
            from orbiter.utils import get_broker
            self.broker = get_broker()
            
            # Start websocket feed
            instruments = self.get_fno_instruments()
            self.broker.start_live_feed(
                symbols=instruments,
                on_tick_callback=self.on_tick
            )
            
            # Collect for specified duration
            while time.time() - self.start_time < self.duration_seconds:
                time.sleep(1)
                elapsed = time.time() - self.start_time
                if int(elapsed) % 30 == 0:
                    print(f"Collecting... {int(elapsed)}s / {self.duration_seconds}s")
            
        except KeyboardInterrupt:
            print("\nInterrupted by user")
        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self.save_data()
    
    def save_data(self):
        """Save collected data to JSON file"""
        elapsed = time.time() - self.start_time if self.start_time else 0
        
        data = {
            "collection_time": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": int(elapsed),
            "instruments_count": len(self.get_fno_instruments()),
            "total_ticks": len(self.ticks),
            "ticks": self.ticks
        }
        
        with open(self.output_file, 'w') as f:
            json.dump(data, f, indent=2)
        
        print(f"\n✅ Data saved to {self.output_file}")
        print(f"   Duration: {int(elapsed)}s")
        print(f"   Total ticks: {len(self.ticks)}")


def main():
    parser = argparse.ArgumentParser(description='Collect WebSocket data for testing')
    parser.add_argument('--duration', type=int, default=300, help='Duration in seconds (default: 300)')
    parser.add_argument('--output', type=str, default='websocket_test_data.json', help='Output file')
    args = parser.parse_args()
    
    collector = WebSocketDataCollector(
        output_file=args.output,
        duration_seconds=args.duration
    )
    collector.run()


if __name__ == '__main__':
    main()
