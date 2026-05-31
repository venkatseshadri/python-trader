#!/usr/bin/env python3
"""
🐗 Varaha EOD Position Closer
Force closes all intraday (MIS) positions before broker auto-close at 3:20 PM.

Runs at: 3:15 PM IST (15:15)
Purpose: Ensure all Strategy B positions are closed intraday (no overnight holds)

Why 3:15 PM?
- NSE market closes at 3:30 PM
- Most brokers auto-close MIS orders at 3:20 PM
- We close at 3:15 PM to be safe and capture final prices before auto-close

Usage:
  python3 varaha_eod_closer.py [--dry-run]
"""

import sys
import os
import json
import logging
from datetime import datetime, time as dt_time
from pathlib import Path
from typing import Dict, List, Optional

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

logger = logging.getLogger("VarahaEODCloser")
logger.setLevel(logging.DEBUG)
logger.handlers.clear()

# File handler
fh = logging.FileHandler(PROJECT_ROOT / "varaha_eod_closer.log")
fh.setLevel(logging.DEBUG)
fh.setFormatter(logging.Formatter('%(asctime)s | %(levelname)-8s | %(message)s'))
logger.addHandler(fh)

# Console handler
ch = logging.StreamHandler(sys.stdout)
ch.setLevel(logging.INFO)
ch.setFormatter(logging.Formatter('%(levelname)-8s | %(message)s'))
logger.addHandler(ch)

# ============================================================
# CONFIGURATION
# ============================================================

class Config:
    """EOD closer configuration"""
    CLOSE_TIME = dt_time(15, 15)  # 3:15 PM IST
    EXCHANGE = 'NSE'
    RETENTION = 'DAY'

    # Strategy B stocks to close (from CLAUDE.md)
    STRATEGY_B_STOCKS = [
        'DLF-EQ', 'IOC-EQ', 'BANKBARODA-EQ', 'RECLTD-EQ', 'HINDALCO-EQ',
        'GAIL-EQ', 'BEL-EQ', 'HAL-EQ', 'BPCL-EQ', 'PFC-EQ'
    ]

    # Logging files
    ENTRIES_FILE = Path('/tmp/varaha_stock_entries_today.json')
    POSITIONS_FILE = Path('/tmp/varaha_stock_positions_today.json')

# ============================================================
# EOD CLOSER ENGINE
# ============================================================

class VarahaEODCloser:
    """Force closes all intraday positions before broker auto-close"""

    def __init__(self, api: ShoonyaApiPy, dry_run: bool = True):
        self.api = api
        self.dry_run = dry_run
        self.closed_positions = []
        self.close_errors = []

        logger.info(f"VarahaEODCloser initialized (dry_run={dry_run})")

    def check_close_time(self) -> bool:
        """Verify current time is within closing window (3:10-3:20 PM)"""
        now = datetime.now().time()
        # Allow 5 min before and after ideal close time
        close_window_start = dt_time(15, 10)
        close_window_end = dt_time(15, 20)

        if not (close_window_start <= now <= close_window_end):
            logger.warning(f"Not in EOD close window (current: {now}, window: {close_window_start}-{close_window_end})")
            return False

        return True

    def get_open_positions(self) -> List[Dict]:
        """Fetch all open positions from broker"""
        try:
            if not self.api:
                logger.error("No API instance")
                return []

            positions = self.api.get_positions()
            if not positions:
                logger.info("No open positions found")
                return []

            # Filter to only Strategy B stocks (NSE equities)
            strategy_b_positions = [
                p for p in positions
                if p.get('tsym') in Config.STRATEGY_B_STOCKS
            ]

            logger.info(f"Found {len(strategy_b_positions)} Strategy B open positions:")
            for p in strategy_b_positions:
                symbol = p.get('tsym', '?')
                netqty = int(p.get('netqty', 0))
                netavg = float(p.get('netavgprice', 0))
                logger.info(f"  {symbol}: {netqty} @ ₹{netavg:.2f}")

            return strategy_b_positions

        except Exception as e:
            logger.error(f"Error fetching positions: {e}")
            return []

    def close_position(self, position: Dict) -> bool:
        """Close a single position"""
        try:
            symbol = position.get('tsym', '?')
            netqty = int(position.get('netqty', 0))

            if netqty == 0:
                logger.info(f"{symbol}: Already closed (netqty=0)")
                return True

            # Determine side (close long = sell, close short = buy)
            side = 'S' if netqty > 0 else 'B'
            qty = abs(netqty)

            logger.info(f"Closing {symbol}: {side} {qty} @ market")

            if self.dry_run:
                logger.info(f"  [DRY-RUN] Would close {symbol}")
                self.closed_positions.append({
                    'stock': symbol,
                    'qty': qty,
                    'side': side,
                    'status': 'dry_run'
                })
                return True

            # Place close order
            ret = self.api.place_order(
                buy_or_sell=side,
                product_type='MIS',  # Intraday squareoff
                exchange=Config.EXCHANGE,
                tradingsymbol=symbol,
                quantity=qty,
                price_type='MKT',  # Market order for instant close
                retention=Config.RETENTION,
                remarks='varaha_eod_close'
            )

            if ret and ret.get('stat') == 'Ok':
                order_id = ret.get('norenordno', '?')
                logger.info(f"  ✅ {symbol} closed: Order {order_id}")
                self.closed_positions.append({
                    'stock': symbol,
                    'qty': qty,
                    'side': side,
                    'order_id': order_id,
                    'status': 'success'
                })
                return True
            else:
                error_msg = ret.get('emsg', 'Unknown error') if ret else 'No response'
                logger.error(f"  ❌ {symbol} close failed: {error_msg}")
                self.close_errors.append({
                    'stock': symbol,
                    'error': error_msg
                })
                return False

        except Exception as e:
            logger.error(f"Error closing {symbol}: {e}")
            self.close_errors.append({
                'stock': position.get('tsym', '?'),
                'error': str(e)
            })
            return False

    def execute_eod_close(self) -> Dict:
        """Execute EOD close for all open positions"""
        logger.info(f"\n{'='*60}")
        logger.info("🐗 VARAHA EOD POSITION CLOSER")
        logger.info(f"{'='*60}")
        logger.info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
        logger.info(f"Mode: {'DRY-RUN' if self.dry_run else 'LIVE'}")
        logger.info(f"Purpose: Close all MIS positions before broker auto-close at 3:20 PM")

        # Check if it's EOD time
        if not self.check_close_time():
            logger.warning("Not in EOD close time window (3:10-3:20 PM)")
            return {'status': 'skipped', 'reason': 'not_eod_time'}

        # Get open positions
        positions = self.get_open_positions()
        if not positions:
            logger.info("No open Strategy B positions to close")
            return {'status': 'success', 'closed': 0}

        # Close each position
        logger.info(f"\nClosing {len(positions)} positions...")
        for pos in positions:
            self.close_position(pos)

        # Summary
        result = {
            'status': 'success',
            'timestamp': datetime.now().isoformat(),
            'closed': len(self.closed_positions),
            'errors': len(self.close_errors),
            'positions': self.closed_positions,
            'error_details': self.close_errors
        }

        logger.info(f"\n{'='*60}")
        logger.info("EOD CLOSE SUMMARY")
        logger.info(f"{'='*60}")
        logger.info(f"✅ Successfully closed: {len(self.closed_positions)} positions")
        logger.info(f"❌ Errors: {len(self.close_errors)} positions")

        if self.close_errors:
            logger.warning("\nPositions that failed to close (may auto-close at 3:20 PM):")
            for err in self.close_errors:
                logger.warning(f"  {err['stock']}: {err['error']}")

        # Save results
        self.save_results(result)

        return result

    def save_results(self, result: Dict):
        """Save EOD close results to file"""
        try:
            output_file = PROJECT_ROOT / 'varaha_eod_close_results.json'
            with open(output_file, 'w') as f:
                json.dump(result, f, indent=2)
            logger.info(f"\nResults saved to {output_file}")
        except Exception as e:
            logger.error(f"Failed to save results: {e}")

# ============================================================
# AUTHENTICATION & MAIN
# ============================================================

def authenticate(dry_run: bool = True) -> Optional[ShoonyaApiPy]:
    """Authenticate with Shoonya API"""
    logger.info("🔐 Authenticating with Shoonya...")

    try:
        # Load OAuth credentials
        cred_file = PROJECT_ROOT / 'Shoonya_oAuthAPI-py' / 'cred.yml'
        if not cred_file.exists():
            logger.error(f"Credentials file not found: {cred_file}")
            return None

        import yaml
        with open(cred_file) as f:
            cred = yaml.safe_load(f)

        # Initialize API
        api = ShoonyaApiPy()

        # OAuth authentication
        ret = api.set_session(
            userid=cred['UID'],
            accesstoken=cred['Access_token']
        )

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
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description='Varaha EOD Position Closer')
    parser.add_argument('--dry-run', action='store_true', default=True, help='Dry-run mode (no real orders)')
    parser.add_argument('--live', action='store_true', help='Live mode (place real orders)')
    args = parser.parse_args()

    dry_run = not args.live

    # Authenticate
    api = authenticate(dry_run=dry_run)
    if not api:
        logger.error("Failed to authenticate - exiting")
        sys.exit(1)

    # Initialize EOD closer
    closer = VarahaEODCloser(api, dry_run=dry_run)

    # Execute EOD close
    result = closer.execute_eod_close()

    # Exit with appropriate code
    sys.exit(0 if result['status'] in ['success', 'skipped'] else 1)

if __name__ == '__main__':
    main()
