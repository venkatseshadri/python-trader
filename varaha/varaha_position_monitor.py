#!/usr/bin/env python3
"""
🐗 Varaha Position Monitor - WebSocket-Based Profit Locking

Monitors Iron Butterfly positions via WebSocket and:
1. Tracks real-time P&L updates
2. Locks in profits by adjusting SL upward (₹500, ₹1000, ₹1500, etc.)
3. Closes position on TP hit or SL hit
4. Handles multiple positions concurrently

Architecture:
- Single WebSocket connection (Shoonya API limit = 1 per account)
- All price updates routed to on_price_update() callback
- All order updates routed to on_order_update() callback
- SL order modified via api.modify_order() as P&L improves

Usage:
  python3 varaha_position_monitor.py [--dry-run]

Runs automatically during market hours (9:30 AM - 3:50 PM IST)
"""

import sys
import os
import json
import time
import logging
from datetime import datetime, time as dt_time
from pathlib import Path
from typing import Dict, List, Optional
import argparse

# Add project root to path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / 'ShoonyaApi-py'))

try:
    from api_helper import ShoonyaApiPy
except ImportError:
    print("❌ Failed to import ShoonyaApiPy")
    sys.exit(1)

# ============================================================
# LOGGING
# ============================================================

logger = logging.getLogger("VarahaMonitor")
logger.setLevel(logging.DEBUG)
logger.handlers.clear()

# File handler
fh = logging.FileHandler(PROJECT_ROOT / "varaha_monitor.log")
fh.setLevel(logging.DEBUG)
fh.setFormatter(logging.Formatter('%(asctime)s | %(levelname)-8s | %(message)s'))
logger.addHandler(fh)

# Console handler
ch = logging.StreamHandler(sys.stdout)
ch.setLevel(logging.INFO)
ch.setFormatter(logging.Formatter('%(levelname)-8s | %(message)s'))
logger.addHandler(ch)

# ============================================================
# GLOBAL STATE
# ============================================================

# Track all open positions being monitored
# Key format: 'symbol' (e.g., 'NIFTY50', 'SENSEX')
active_positions = {}

# Configuration
PROFIT_LOCK_THRESHOLDS = [500, 1000, 1500, 2000]  # Lock in profits at these amounts
MARKET_CLOSE_TIME = dt_time(15, 50)  # Force close by 3:50 PM

# ============================================================
# POSITION MONITOR CLASS
# ============================================================

class VarahaPositionMonitor:
    """Monitors Iron Butterfly positions and locks in profits"""

    def __init__(self, api: ShoonyaApiPy, dry_run: bool = True):
        self.api = api
        self.dry_run = dry_run
        self.websocket_open = False
        self.positions = {}  # Tracking dict

        logger.info(f"VarahaPositionMonitor initialized (dry_run={dry_run})")

    def register_position(self, symbol: str, entry_price: float, entry_qty: int,
                         sl_trigger: float, tp_trigger: float,
                         sl_order_id: str, tp_order_id: str,
                         exchange: str = 'NFO') -> None:
        """Register a new Iron Butterfly position for monitoring"""

        position = {
            'symbol': symbol,
            'exchange': exchange,
            'entry_price': entry_price,
            'entry_qty': entry_qty,
            'current_price': entry_price,
            'current_pnl': 0.0,
            'sl_trigger': sl_trigger,
            'tp_trigger': tp_trigger,
            'sl_order_id': sl_order_id,
            'tp_order_id': tp_order_id,
            'locked_profits': {},  # {threshold: new_sl_price}
            'last_sl_update': datetime.now().isoformat(),
            'status': 'open'
        }

        self.positions[symbol] = position
        logger.info(f"✅ Registered position: {symbol}")
        logger.info(f"   Entry: ₹{entry_price:.2f} | SL: ₹{sl_trigger:.2f} | TP: ₹{tp_trigger:.2f}")

    def on_price_update(self, message: Dict) -> None:
        """
        Called on every WebSocket price update.
        Message format: {'e': 'NFO', 'tk': '12345', 'lp': '5000.50', ...}
        """
        try:
            exchange = message.get('e', 'NFO')
            token = message.get('tk', '')
            ltp = float(message.get('lp', 0))

            # For now, we track by symbol name, not token
            # In production, would need token-to-symbol mapping
            # This is a simplified version

            # Check all positions for price updates
            for symbol, pos in list(self.positions.items()):
                if pos['exchange'] == exchange:
                    pos['current_price'] = ltp
                    self.check_and_lock_profits(symbol)

        except Exception as e:
            logger.error(f"Error in price update: {e}")

    def check_and_lock_profits(self, symbol: str) -> None:
        """
        Check if profit thresholds hit and modify SL order.
        Called on every price update via WebSocket.
        """
        if symbol not in self.positions:
            return

        pos = self.positions[symbol]

        try:
            # Fetch current P&L from broker (REST API call, not WebSocket)
            positions = self.api.get_positions()
            broker_pos = next((p for p in positions if p.get('tsym', '').startswith(symbol)), None)

            if not broker_pos:
                logger.warning(f"Position {symbol} not found - may have been closed")
                pos['status'] = 'closed'
                return

            # Update P&L
            current_pnl = float(broker_pos.get('urmtom', 0))
            pos['current_pnl'] = current_pnl

            # Check profit thresholds
            for threshold in PROFIT_LOCK_THRESHOLDS:
                if current_pnl >= threshold and threshold not in pos['locked_profits']:
                    # Lock in profits by raising SL
                    self.lock_profit(symbol, threshold)

            # Log status
            pnl_pct = (current_pnl / (pos['entry_price'] * pos['entry_qty'])) * 100 if pos['entry_price'] > 0 else 0
            logger.debug(f"📊 {symbol}: Price ₹{pos['current_price']:.2f} | P&L ₹{current_pnl:.0f} ({pnl_pct:.1f}%)")

        except Exception as e:
            logger.error(f"Error checking profits for {symbol}: {e}")

    def lock_profit(self, symbol: str, threshold: float) -> None:
        """
        Lock in profit by raising SL trigger price.
        When P&L reaches threshold, modify SL order to lock in 50% of profit.
        """
        if symbol not in self.positions:
            return

        pos = self.positions[symbol]

        try:
            # Calculate new SL that locks in profit
            profit_to_lock = threshold / 2  # Lock in 50% of threshold
            new_sl = pos['entry_price'] + profit_to_lock

            logger.info(f"🔒 {symbol}: Locking ₹{threshold:.0f} profit → New SL: ₹{new_sl:.2f}")

            if self.dry_run:
                logger.info(f"   [DRY-RUN] Would modify SL order {pos['sl_order_id']}")
                pos['locked_profits'][threshold] = new_sl
                return

            # Modify SL order via REST API
            response = self.api.modify_order(
                orderno=pos['sl_order_id'],
                newprice_type='SL-LMT',
                newprice=new_sl - 0.5,  # Limit price slightly below trigger
                newtrigger_price=new_sl,
                newquantity=pos['entry_qty']
            )

            if response and response.get('stat') == 'Ok':
                pos['locked_profits'][threshold] = new_sl
                pos['sl_trigger'] = new_sl
                pos['last_sl_update'] = datetime.now().isoformat()
                logger.info(f"   ✅ SL modified: {response.get('norenordno')}")
            else:
                error = response.get('emsg', 'Unknown error') if response else 'No response'
                logger.error(f"   ❌ SL modification failed: {error}")

        except Exception as e:
            logger.error(f"Error locking profit for {symbol}: {e}")

    def on_order_update(self, message: Dict) -> None:
        """Called when any order status changes"""
        try:
            order_id = message.get('norenordno', '')
            status = message.get('ordstatus', '')

            # Check if any monitored position's SL/TP order was filled
            for symbol, pos in list(self.positions.items()):
                if order_id == pos['sl_order_id'] and status == 'COMPLETE':
                    logger.info(f"✅ {symbol}: SL order filled - position CLOSED")
                    pos['status'] = 'closed_sl'
                    break
                elif order_id == pos['tp_order_id'] and status == 'COMPLETE':
                    logger.info(f"✅ {symbol}: TP order filled - position CLOSED")
                    pos['status'] = 'closed_tp'
                    break

        except Exception as e:
            logger.error(f"Error in order update: {e}")

    def force_close_eod(self) -> Dict:
        """Force close all remaining positions before market close (3:50 PM)"""
        logger.info(f"\n{'='*60}")
        logger.info("🔴 EOD FORCE CLOSE")
        logger.info(f"{'='*60}")

        closed = 0
        errors = []

        try:
            for symbol, pos in list(self.positions.items()):
                if pos['status'] == 'open':
                    logger.info(f"Closing {symbol} at market...")

                    if not self.dry_run:
                        # Place market close order for the entire position
                        ret = self.api.place_order(
                            buy_or_sell='S',  # Exit
                            product_type='MIS',
                            exchange=pos['exchange'],
                            tradingsymbol=symbol,
                            quantity=pos['entry_qty'],
                            price_type='MKT',
                            remarks='varaha_eod_close'
                        )

                        if ret and ret.get('stat') == 'Ok':
                            logger.info(f"  ✅ {symbol} closed")
                            pos['status'] = 'closed_eod'
                            closed += 1
                        else:
                            error = ret.get('emsg', 'Unknown') if ret else 'No response'
                            errors.append(f"{symbol}: {error}")
                    else:
                        logger.info(f"  [DRY-RUN] Would close {symbol}")
                        closed += 1

            return {'closed': closed, 'errors': errors}

        except Exception as e:
            logger.error(f"EOD close error: {e}")
            return {'closed': closed, 'errors': [str(e)]}

    def start_monitoring(self) -> None:
        """Start WebSocket monitoring loop"""
        logger.info(f"\n{'='*60}")
        logger.info("🐗 VARAHA POSITION MONITOR - WebSocket Active")
        logger.info(f"{'='*60}")
        logger.info(f"Monitoring {len(self.positions)} position(s)")
        logger.info(f"Profit lock thresholds: ₹{PROFIT_LOCK_THRESHOLDS}")

        try:
            # Start WebSocket
            ret = self.api.start_websocket(
                order_update_callback=self.on_order_update,
                subscribe_callback=self.on_price_update
            )

            logger.info(f"WebSocket start result: {ret}")

            # Monitor until market close or positions closed
            start_time = time.time()
            while True:
                now = datetime.now().time()

                # Check if it's EOD close time
                if now >= MARKET_CLOSE_TIME:
                    logger.info("Market close time reached - forcing close")
                    self.force_close_eod()
                    break

                # Check if all positions closed
                open_count = sum(1 for p in self.positions.values() if p['status'] == 'open')
                if open_count == 0:
                    logger.info("All positions closed - exiting monitor")
                    break

                time.sleep(5)  # Check every 5 seconds

        except Exception as e:
            logger.error(f"Monitoring error: {e}")
        finally:
            try:
                self.api.close_websocket()
                logger.info("WebSocket closed")
            except:
                pass

# ============================================================
# MAIN
# ============================================================

def authenticate(dry_run: bool = True) -> Optional[ShoonyaApiPy]:
    """Authenticate with Shoonya API"""
    logger.info("🔐 Authenticating with Shoonya...")

    try:
        cred_file = PROJECT_ROOT / 'Shoonya_oAuthAPI-py' / 'cred.yml'
        if not cred_file.exists():
            logger.error(f"Credentials file not found: {cred_file}")
            return None

        import yaml
        with open(cred_file) as f:
            cred = yaml.safe_load(f)

        api = ShoonyaApiPy()
        ret = api.set_session(userid=cred['UID'], accesstoken=cred['Access_token'])

        if ret:
            logger.info(f"✅ Authenticated as {cred['UID']}")
            return api
        else:
            logger.error("❌ Authentication failed")
            return None

    except Exception as e:
        logger.error(f"Authentication error: {e}")
        return None

def main():
    parser = argparse.ArgumentParser(description='Varaha Position Monitor')
    parser.add_argument('--dry-run', action='store_true', default=True)
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()

    dry_run = not args.live

    api = authenticate(dry_run=dry_run)
    if not api:
        logger.error("Failed to authenticate")
        sys.exit(1)

    monitor = VarahaPositionMonitor(api, dry_run=dry_run)

    # Example: Register a position
    # (In production, this would be called by varaha_main.py after entry)
    # monitor.register_position(
    #     symbol='NIFTY50',
    #     entry_price=19500.00,
    #     entry_qty=75,
    #     sl_trigger=19110.00,  # -2%
    #     tp_trigger=25350.00,  # +30%
    #     sl_order_id='ORD123',
    #     tp_order_id='ORD124',
    #     exchange='NFO'
    # )

    # Start monitoring
    monitor.start_monitoring()

if __name__ == '__main__':
    main()
