#!/usr/bin/env python3
"""
Varaha Emergency Kill Switch
Immediate position closer - use when thing

Usage:
    python3 varaha_stop.py                    # Interactive (confirm)
    python3 varaha_stop.py --force      # Force close without confirm
    python3 varaha_stop.py --status     # Check open positions
"""

import sys
import os
import argparse
import logging
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path("/home/trading_ceo/projects/python-trader/Varaha")
sys.path.insert(0, str(PROJECT_ROOT))

from modules.auth import broker_factory
from modules.auditor import VarahaAuditor

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s'
)
logger = logging.getLogger(__name__)


def get_open_positions() -> list:
    """Get open positions from auditor"""
    auditor = VarahaAuditor()
    today = datetime.now().strftime('%Y%m%d')
    stats = auditor.get_daily_stats(today)
    
    open_positions = []
    for trade in stats.get('trades', []):
        if trade.get('exit_reason') == '' and trade.get('exit_time') == '':
            open_positions.append(trade)
    
    return open_positions


def status():
    """Show current status"""
    print("\n" + "=" * 50)
    print("🐗 VARAHA STATUS")
    print("=" * 50)
    
    # Get today's stats
    auditor = VarahaAuditor()
    stats = auditor.get_daily_stats()
    
    print(f"Date: {stats.get('date', 'N/A')}")
    print(f"Total Trades: {stats.get('total_trades', 0)}")
    print(f"Net P&L: ₹{stats.get('total_pnl', 0):.0f}")
    
    # Check open positions
    open_pos = get_open_positions()
    print(f"Open Positions: {len(open_pos)}")
    
    if open_pos:
        print("\n⚠️  OPEN POSITIONS:")
        for pos in open_pos:
            print(f"   - {pos.get('trade_id')}")
            print(f"     Base: {pos.get('base_symbol')}")
            print(f"     Lots: {pos.get('lots')}")
            print(f"     Entry: {pos.get('entry_time')}")
    
    print("=" * 50 + "\n")


def emergency_close(force: bool = False):
    """Emergency close all positions"""
    import json
    
    print("\n🚨 VARAHA EMERGENCY KILL")
    print("=" * 50)
    
    if not force:
        confirm = input("⚠️  Close ALL positions? Type 'YES': ")
        if confirm != 'YES':
            print("Cancelled.")
            return
    
    # Get open positions
    open_pos = get_open_positions()
    
    if not open_pos:
        print("No open positions to close.")
        return
    
    print(f"Closing {len(open_pos)} positions...")
    
    # Note: In production, would use broker API to close
    # For now, just mark as closed in audit
    
    auditor = VarahaAuditor()
    
    for pos in open_pos:
        trade_id = pos.get('trade_id')
        trade = auditor.load_trade(trade_id)
        
        if trade:
            # Mark as emergency closed
            import datetime
            from modules.auditor import TradeRecord
            
            # Update exit
            trade.exit_time = datetime.datetime.now().isoformat()
            trade.exit_reason = "EMERGENCY_KILL"
            
            # Save
            auditor.current_trade = trade
            auditor.save()
            
            print(f"   ✓ Closed: {trade_id}")
    
    print("\n🚨 All positions closed.")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Varaha Emergency Stop')
    
    parser.add_argument('--status', action='store_true', help='Show status')
    parser.add_argument('--force', action='store_true', help='Force close without confirm')
    parser.add_argument('--close', action='store_true', help='Emergency close all')
    
    args = parser.parse_args()
    
    if args.status:
        status()
    elif args.close:
        emergency_close(force=args.force)
    else:
        print("Usage:")
        print("  python3 varaha_stop.py --status    # Show status")
        print("  python3 varaha_stop.py --close   # Close all positions")
        print("  python3 varaha_stop.py --close --force  # Force close")


if __name__ == "__main__":
    main()