#!/usr/bin/env python3
"""
🐗 Project Varaha: Strategy B – Stock Futures Entry Module
Autonomous entry system for top 10 liquid stocks with bracket orders (SL/TP auto-execution).

Runs at 9:30 AM Monday-Friday.
Reads qualified stocks from varaha_daily_scorer output.
Places bracket orders with -2% SL and +1% TP for each qualified stock.

Entry Criteria:
  - Varaha score: 5.5-6.0 (optimal range from backtests)
  - Liquidity: Top 10 by volume
  - Volatility: ATR% > 3.2% (sweet spot for 71% win rate)
  - Trend: 50-day uptrend filter applied by daily scorer

Risk Management:
  - Max loss per trade: ₹2,000 (-2% SL)
  - Max profit per trade: +1% TP (auto-exit)
  - Daily limit: ₹5,000 hard stop (enforced by supervisor)
  - Position duration: Intraday to EOD (no overnight holds)

Position Structure (Bracket Order):
  1. Entry: Market order at current LTP
  2. Stop Loss: -2% from entry (auto-exit on hit)
  3. Take Profit: +1% from entry (auto-exit on hit)
  4. Duration: DAY (closed at market close if not hit)

Usage:
  python3 varaha_stock_entry.py [--dry-run] [--stocks DLF,IOC,BANKBARODA]
"""

import sys
import os
import json
import time
import logging
from datetime import datetime, time as dt_time
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import argparse

# Add project root to path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / 'ShoonyaApi-py'))

# Import API
try:
    from api_helper import ShoonyaApiPy
except ImportError:
    print("❌ Failed to import ShoonyaApiPy")
    sys.exit(1)

# ============================================================
# LOGGING SETUP
# ============================================================

logger = logging.getLogger("VarahaStockEntry")
logger.setLevel(logging.DEBUG)
logger.handlers.clear()

# File handler - detailed logs
fh = logging.FileHandler(PROJECT_ROOT / "varaha_stock_entry.log")
fh.setLevel(logging.DEBUG)
fh.setFormatter(logging.Formatter('%(asctime)s | %(levelname)-8s | %(message)s'))
logger.addHandler(fh)

# Console handler - info and above
ch = logging.StreamHandler(sys.stdout)
ch.setLevel(logging.INFO)
ch.setFormatter(logging.Formatter('%(levelname)-8s | %(message)s'))
logger.addHandler(ch)

# ============================================================
# CONFIGURATION
# ============================================================

class Config:
    """Strategy B configuration"""

    # Entry window (intraday only)
    ENTRY_START = dt_time(9, 30)   # 9:30 AM IST
    ENTRY_END = dt_time(15, 0)     # 3:00 PM IST (stop new entries)
    EOD_CLOSE_TIME = dt_time(15, 15)  # 3:15 PM IST (force close all positions, before broker auto-close at 3:20 PM)

    # Risk parameters (from CLAUDE.md backtests)
    SL_PERCENT = 2.0                # -2% stop loss
    TP_PERCENT = 1.0                # +1% take profit
    MAX_LOSS_PER_TRADE = 2000       # ₹2,000 max loss per trade (when SL hits)
    MAX_LOSS_DAILY = 5000           # ₹5,000 daily aggregate limit

    # Allow multiple entries per day if SL is hit
    # E.g., if first SL hit = -₹2k, can place 2-3 more orders up to ₹5k total
    MAX_TRADES_PER_DAY = 5          # Allow up to 5 intraday attempts per day

    # Quality thresholds
    MIN_SCORE = 5.5                 # Minimum Varaha score
    MAX_SCORE = 6.0                 # Maximum Varaha score (overshooting reduces alpha)
    MIN_VOLATILITY = 3.2            # ATR% > 3.2% = 71% win rate in backtests

    # Position sizing
    BASE_CAPITAL = 100000           # ₹100k allocated to Strategy B
    QUANTITY_PER_STOCK = 1          # Default: 1 per qualified stock (can be overridden via --qty)

    # API exchange for stock futures (NSE Equities, not NFO)
    EXCHANGE = 'NSE'

    # Order retention (no overnight holds)
    RETENTION = 'DAY'

    # Scoring file location
    SCORES_FILE = Path('/tmp/varaha_scores_today.json')

    # Position tracking file (for EOD close logic)
    POSITIONS_FILE = Path('/tmp/varaha_stock_positions_today.json')

# ============================================================
# STOCK FUTURES ENTRY ENGINE
# ============================================================

class VarahaStockEntry:
    """Autonomous stock futures entry system"""

    def __init__(self, api: ShoonyaApiPy, dry_run: bool = True):
        self.api = api
        self.dry_run = dry_run
        self.entries_today = []
        self.entry_errors = []
        self.daily_loss = 0.0  # Track aggregate loss for the day
        self.trades_placed = 0  # Track number of trades placed today

        logger.info(f"VarahaStockEntry initialized (dry_run={dry_run})")

    def check_market_hours(self) -> bool:
        """Verify current time is within entry window"""
        now = datetime.now().time()
        if not (Config.ENTRY_START <= now <= Config.ENTRY_END):
            logger.warning(f"Not in entry window (current: {now}, window: {Config.ENTRY_START}-{Config.ENTRY_END})")
            return False
        return True

    def check_daily_limits(self) -> bool:
        """Check if we can place another order (daily loss + trade count limits)"""
        # Check daily loss limit
        if self.daily_loss >= Config.MAX_LOSS_DAILY:
            logger.warning(f"Daily loss limit reached: ₹{self.daily_loss:.2f} / ₹{Config.MAX_LOSS_DAILY}")
            return False

        # Check trade count limit
        if self.trades_placed >= Config.MAX_TRADES_PER_DAY:
            logger.warning(f"Daily trade limit reached: {self.trades_placed} / {Config.MAX_TRADES_PER_DAY}")
            return False

        return True

    def is_eod_close_time(self) -> bool:
        """Check if it's time to force close all positions (3:50 PM)"""
        now = datetime.now().time()
        return now >= Config.EOD_CLOSE_TIME

    def force_close_eod_positions(self) -> Dict:
        """Force close all open stock positions before EOD (3:50 PM)"""
        logger.info(f"\n{'='*60}")
        logger.info("🔴 EOD POSITION CLOSE (3:50 PM - Intraday close)")
        logger.info(f"{'='*60}")

        try:
            # Get all open positions
            if not self.api:
                logger.warning("No API instance - cannot close positions")
                return {'status': 'error', 'reason': 'no_api'}

            positions = self.api.get_positions()
            if not positions:
                logger.info("No open positions to close")
                return {'status': 'success', 'closed': 0}

            closed_count = 0
            close_errors = []

            for pos in positions:
                try:
                    symbol = pos.get('tsym', '?')
                    net_qty = int(pos.get('netqty', 0))

                    # Only close Strategy B positions (those placed today by this script)
                    # Check if this symbol is in today's entries
                    entry_symbols = [e['stock'] for e in self.entries_today]
                    if symbol not in entry_symbols:
                        logger.debug(f"Skipping {symbol} - not from today's entries")
                        continue

                    if net_qty == 0:
                        logger.debug(f"{symbol}: Already closed (netqty=0)")
                        continue

                    # Place close order
                    side = 'S' if net_qty > 0 else 'B'  # Close by selling if long
                    logger.info(f"Closing {symbol}: {side} {abs(net_qty)} @ market")

                    if not self.dry_run:
                        ret = self.api.place_order(
                            buy_or_sell=side,
                            product_type='MIS',  # Intraday
                            exchange=Config.EXCHANGE,
                            tradingsymbol=symbol,
                            quantity=abs(net_qty),
                            price_type='MKT',
                            retention='DAY',
                            remarks='varaha_eod_close'
                        )

                        if ret and ret.get('stat') == 'Ok':
                            logger.info(f"  ✅ {symbol} closed: {ret.get('norenordno')}")
                            closed_count += 1
                        else:
                            error = ret.get('emsg', 'Unknown') if ret else 'No response'
                            close_errors.append(f"{symbol}: {error}")
                            logger.error(f"  ❌ {symbol} close failed: {error}")
                    else:
                        logger.info(f"  [DRY-RUN] Would close {symbol}")
                        closed_count += 1

                except Exception as e:
                    logger.error(f"Error closing {symbol}: {e}")
                    close_errors.append(f"{symbol}: {str(e)}")

            result = {
                'status': 'success',
                'timestamp': datetime.now().isoformat(),
                'closed': closed_count,
                'errors': close_errors
            }

            logger.info(f"\nEOD Close Summary:")
            logger.info(f"  ✅ Closed: {closed_count} positions")
            logger.info(f"  ❌ Errors: {len(close_errors)}")

            return result

        except Exception as e:
            logger.error(f"EOD close error: {e}")
            return {'status': 'error', 'reason': str(e)}

    def load_qualified_stocks(self) -> List[str]:
        """Load qualified stocks from varaha_daily_scorer output"""
        if not Config.SCORES_FILE.exists():
            logger.error(f"Scores file not found: {Config.SCORES_FILE}")
            return []

        try:
            with open(Config.SCORES_FILE) as f:
                scores_data = json.load(f)

            qualified = scores_data.get('summary', {}).get('qualified_for_entry', [])
            logger.info(f"Loaded {len(qualified)} qualified stocks: {qualified}")

            # Log all scores for debugging
            all_scores = scores_data.get('scores', {})
            logger.debug(f"All scores: {json.dumps(all_scores, indent=2)}")

            return qualified
        except Exception as e:
            logger.error(f"Failed to load scores: {e}")
            return []

    def get_current_price(self, symbol: str) -> Optional[float]:
        """Fetch current LTP for a stock"""
        try:
            # Stock symbols format: STOCKNAME-EQ (e.g., BANKBARODA-EQ)
            quote = self.api.get_quotes(Config.EXCHANGE, symbol)

            if not quote or quote.get('stat') != 'Ok':
                logger.warning(f"Quote failed for {symbol}: {quote}")
                return None

            ltp = float(quote.get('lp', 0))
            if ltp <= 0:
                logger.warning(f"Invalid LTP for {symbol}: {ltp}")
                return None

            logger.debug(f"{symbol} LTP: ₹{ltp:.2f}")
            return ltp

        except Exception as e:
            logger.error(f"Error fetching price for {symbol}: {e}")
            return None

    def calculate_sl_tp(self, entry_price: float) -> Tuple[float, float]:
        """Calculate stop loss and take profit levels"""
        sl = entry_price * (1 - Config.SL_PERCENT / 100)
        tp = entry_price * (1 + Config.TP_PERCENT / 100)

        # Round to 2 decimals (paisa precision)
        sl = round(sl, 2)
        tp = round(tp, 2)

        return sl, tp

    def place_mis_order(self, symbol: str, quantity: int,
                       entry_price: float, sl_price: float,
                       tp_price: float) -> Optional[Dict]:
        """
        Place MIS (Margin Intraday Squared-off) order with SL/TP

        Benefits:
        - Lower margin requirement (intraday benefit, ~25% of bracket order margin)
        - Auto-squared off at 3:20 PM by broker (no manual closure needed)
        - SL/TP still set for semi-automated exits before 3:20 PM

        Returns:
            Order response dict if successful, None otherwise
        """
        logger.info(f"Placing MIS order: {symbol}")
        logger.info(f"  Qty: {quantity} | Entry: ₹{entry_price:.2f} | SL: ₹{sl_price:.2f} | TP: ₹{tp_price:.2f}")
        logger.info(f"  (Auto-squared off by broker at 3:20 PM if still open)")

        try:
            # For dry run, simulate the order
            if self.dry_run:
                logger.info(f"  [DRY-RUN] Would place MIS order")
                return {
                    'stat': 'Ok',
                    'norenordno': f'DRY_{symbol}_{int(time.time())}',
                    'emsg': 'Dry run order'
                }

            # Real order placement via Shoonya API
            # MIS = Margin Intraday Squared-off
            # - product_type='MIS' = Intraday order with lower margin
            # - bookloss_price = Stop loss level
            # - bookprofit_price = Take profit level
            # - Broker auto-closes at 3:20 PM (no overnight risk)
            ret = self.api.place_order(
                buy_or_sell='B',                  # Buy
                product_type='MIS',               # MIS = Lower margin intraday order
                exchange=Config.EXCHANGE,         # NSE
                tradingsymbol=symbol,             # e.g., BANKBARODA-EQ
                quantity=quantity,
                discloseqty=0,                    # Full disclosure
                price_type='MKT',                 # Market order (instant entry)
                price=entry_price,                # Indicative (ignored for MKT)
                trigger_price=None,               # Not used for entry
                retention=Config.RETENTION,       # DAY (close at EOD)
                bookloss_price=sl_price,          # Stop loss price ← KEY
                bookprofit_price=tp_price,        # Take profit price ← KEY
                remarks=f'varaha_mis_{symbol}'
            )

            if ret and ret.get('stat') == 'Ok':
                order_id = ret.get('norenordno', '?')
                logger.info(f"✅ MIS order placed: {order_id}")
                logger.info(f"   Will auto-square-off at 3:20 PM if not exited")
                return ret
            else:
                error_msg = ret.get('emsg', 'Unknown error') if ret else 'No response'
                logger.error(f"❌ Order failed: {error_msg}")
                return None

        except Exception as e:
            logger.error(f"❌ Exception placing order: {e}")
            import traceback
            traceback.print_exc()
            return None

    def execute_entry(self, stock: str) -> bool:
        """Execute entry for a single qualified stock"""
        logger.info(f"\n{'='*60}")
        logger.info(f"PROCESSING: {stock}")
        logger.info(f"{'='*60}")

        # Check if we can place another order today
        if not self.check_daily_limits():
            logger.warning(f"Daily limits exceeded - skipping {stock}")
            self.entry_errors.append(f"{stock}: Daily limits exceeded")
            return False

        # Check if it's past EOD close time
        if self.is_eod_close_time():
            logger.warning(f"Past EOD close time (3:50 PM) - skipping new entries")
            self.entry_errors.append(f"{stock}: Past EOD close time")
            return False

        # Step 1: Get current price
        ltp = self.get_current_price(stock)
        if ltp is None:
            self.entry_errors.append(f"{stock}: Failed to get price")
            return False

        # Step 2: Calculate SL/TP
        sl, tp = self.calculate_sl_tp(ltp)

        # Step 3: Place MIS order (lower margin, auto-squared at 3:20 PM)
        ret = self.place_mis_order(
            symbol=stock,
            quantity=Config.QUANTITY_PER_STOCK,
            entry_price=ltp,
            sl_price=sl,
            tp_price=tp
        )

        if ret and ret.get('stat') == 'Ok':
            # Calculate max loss for this trade
            max_loss = ltp * (Config.SL_PERCENT / 100) * Config.QUANTITY_PER_STOCK

            # Record successful entry
            entry_record = {
                'timestamp': datetime.now().isoformat(),
                'stock': stock,
                'entry_price': ltp,
                'sl_price': sl,
                'tp_price': tp,
                'order_id': ret.get('norenordno'),
                'quantity': Config.QUANTITY_PER_STOCK,
                'max_loss': round(max_loss, 2),
                'max_profit': round(ltp * (Config.TP_PERCENT / 100) * Config.QUANTITY_PER_STOCK, 2)
            }
            self.entries_today.append(entry_record)
            self.trades_placed += 1
            self.daily_loss += max_loss  # Track potential loss (worst case)

            logger.info(f"✅ Entry recorded: {entry_record}")
            logger.info(f"   Daily loss tracking: ₹{self.daily_loss:.2f} / ₹{Config.MAX_LOSS_DAILY} (trades: {self.trades_placed}/{Config.MAX_TRADES_PER_DAY})")
            return True
        else:
            self.entry_errors.append(f"{stock}: Order placement failed")
            return False

    def execute_all_entries(self, stocks: List[str]) -> Dict:
        """Execute entries for all qualified stocks"""
        logger.info(f"\n{'='*60}")
        logger.info(f"🐗 STRATEGY B: STOCK FUTURES ENTRY")
        logger.info(f"{'='*60}")
        logger.info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
        logger.info(f"Dry-run: {self.dry_run}")
        logger.info(f"Entry window: {Config.ENTRY_START.strftime('%H:%M')} - {Config.ENTRY_END.strftime('%H:%M')}")
        logger.info(f"Stocks to process: {len(stocks)}")

        # Reset counters
        self.entries_today = []
        self.entry_errors = []

        # Check market hours
        if not self.check_market_hours():
            logger.error("Not in entry window - aborting")
            return {'status': 'error', 'reason': 'outside_entry_window'}

        # Process each qualified stock
        for stock in stocks:
            try:
                self.execute_entry(stock)
                # Small delay to avoid API rate limiting
                time.sleep(0.5)
            except Exception as e:
                logger.error(f"Unexpected error processing {stock}: {e}")
                self.entry_errors.append(f"{stock}: {str(e)}")

        # Summary
        result = {
            'status': 'success',
            'timestamp': datetime.now().isoformat(),
            'entries_placed': len(self.entries_today),
            'entries_failed': len(self.entry_errors),
            'entries': self.entries_today,
            'errors': self.entry_errors
        }

        logger.info(f"\n{'='*60}")
        logger.info(f"SUMMARY")
        logger.info(f"{'='*60}")
        logger.info(f"✅ Successful entries: {len(self.entries_today)}")
        logger.info(f"❌ Failed entries: {len(self.entry_errors)}")

        if self.entries_today:
            logger.info(f"\nSuccessful entries:")
            for entry in self.entries_today:
                logger.info(f"  {entry['stock']}: ₹{entry['entry_price']:.2f} (SL: {entry['sl_price']:.2f}, TP: {entry['tp_price']:.2f})")

        if self.entry_errors:
            logger.info(f"\nErrors:")
            for error in self.entry_errors:
                logger.info(f"  ❌ {error}")

        # Save results to JSON
        self.save_results(result)

        return result

    def save_results(self, result: Dict):
        """Save entry results to file for monitoring"""
        try:
            output_file = PROJECT_ROOT / 'varaha_stock_entries_today.json'
            with open(output_file, 'w') as f:
                json.dump(result, f, indent=2)
            logger.info(f"Results saved to {output_file}")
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
    parser = argparse.ArgumentParser(description='Strategy B: Stock Futures Entry (MIS Orders)')
    parser.add_argument('--dry-run', action='store_true', default=True, help='Dry-run mode (no real orders)')
    parser.add_argument('--live', action='store_true', help='Live mode (place real orders)')
    parser.add_argument('--stocks', type=str, help='Comma-separated stock list (override scored stocks)')
    parser.add_argument('--qty', type=int, default=1, help='Quantity per stock (default: 1). Example: --qty 2')
    parser.add_argument('--max-daily-loss', type=float, default=5000, help='Max daily loss (default: ₹5000)')
    args = parser.parse_args()

    dry_run = not args.live

    # Authenticate
    api = authenticate(dry_run=dry_run)
    if not api:
        logger.error("Failed to authenticate - exiting")
        sys.exit(1)

    # Initialize entry engine
    entry_engine = VarahaStockEntry(api, dry_run=dry_run)

    # Apply command-line overrides
    Config.QUANTITY_PER_STOCK = args.qty
    Config.MAX_LOSS_DAILY = args.max_daily_loss

    logger.info(f"Configuration: qty={Config.QUANTITY_PER_STOCK}, daily_loss_limit=₹{Config.MAX_LOSS_DAILY:.0f}")

    # Get qualified stocks
    if args.stocks:
        # Manual stock list
        stocks = [s.strip() for s in args.stocks.split(',')]
        logger.info(f"Using manual stock list: {stocks}")
    else:
        # Load from scorer output
        stocks = entry_engine.load_qualified_stocks()

    if not stocks:
        logger.warning("No qualified stocks found - exiting")
        sys.exit(0)

    # Execute entries
    result = entry_engine.execute_all_entries(stocks)

    # Exit with appropriate code
    sys.exit(0 if result['status'] == 'success' else 1)

if __name__ == '__main__':
    main()
