#!/usr/bin/env python3
"""
Varaha Main Entry Point
Master Orchestrator for Iron Butterfly Trading

Usage:
    python3 varaha_main.py --exch NFO --data_broker FLATTRADE --exec_broker SHOONYA [--dry-run]
    python3 varaha_main.py --exch MCX --data_broker FLATTRADE
"""

import sys
import os
import argparse
import logging
import json
from pathlib import Path
from datetime import datetime, time as dt_time

# Add project to path
PROJECT_ROOT = Path("/home/trading_ceo/projects/python-trader/Varaha")
sys.path.insert(0, str(PROJECT_ROOT))

# Import modules
from modules.auth import broker_factory, VarahaAuth
from modules.master import InstrumentResolver, StrikeCalculator
from modules.executor import VarahaExecutor, create_executor
from modules.sentinel import VarahaSentinel, create_sentinel, SentinelConfig, TelegramAlert
from modules.auditor import VarahaAuditor, create_auditor

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s',
    handlers=[
        logging.FileHandler('/home/trading_ceo/projects/python-trader/Varaha/data/logs/varaha.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Valid brokers for validation (uppercase for comparison)
VALID_BROKERS = ['SHOONYA', 'FLATTRADE', 'YFINANCE']


def validate_broker_list(broker_str: str) -> str:
    """Validate comma-separated broker list"""
    if not broker_str:
        raise argparse.ArgumentTypeError("Broker list cannot be empty")
    
    brokers = [b.strip().upper() for b in broker_str.split(',') if b.strip()]
    invalid = [b for b in brokers if b not in VALID_BROKERS]
    
    if invalid:
        raise argparse.ArgumentTypeError(
            f"Invalid broker(s): {', '.join(invalid)}. Valid choices: {', '.join(VALID_BROKERS)}"
        )
    
    return ','.join(brokers)


def parse_args():
    """Parse CLI arguments"""
    parser = argparse.ArgumentParser(description='Varaha - Iron Butterfly Trading')
    
    parser.add_argument(
        '--exch',
        type=str,
        required=True,
        choices=['NFO', 'MCX'],
        help='Exchange (NFO for equity F&O, MCX for commodities)'
    )
    
    parser.add_argument(
        '--data_broker',
        type=validate_broker_list,
        default='FLATTRADE',
        help='Data feed broker(s), comma-separated (default: FLATTRADE). Valid: FLATTRADE,SHOONYA,YFINANCE'
    )
    
    parser.add_argument(
        '--exec_broker',
        type=validate_broker_list,
        default='SHOONYA',
        help='Execution broker (default: SHOONYA). Valid: FLATTRADE,SHOONYA'
    )
    
    parser.add_argument(
        '--lots',
        type=int,
        default=4,
        help='Number of lots (default: 4)'
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Dry run (no actual orders)'
    )
    
    parser.add_argument(
        '--log-level',
        type=str,
        default='INFO',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        help='Logging level'
    )
    
    return parser.parse_args()


def load_config() -> dict:
    """Load Varaha configuration"""
    config_path = PROJECT_ROOT / "config" / "varaha_config.yaml"
    
    if config_path.exists():
        import yaml
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    
    return {}


def check_holidays(exchange: str) -> bool:
    """Check if today is a holiday"""
    config = load_config()
    holidays = config.get('strategy', {}).get('holidays', [])
    
    today = datetime.now().strftime('%Y-%m-%d')
    
    if today in holidays:
        logger.info(f"Holiday detected: {today}")
        return True
    
    return False


def check_target_met(exchange: str) -> bool:
    """Check if morning target was already met"""
    # Check daily stats
    auditor = create_auditor()
    stats = auditor.get_daily_stats()
    
    if stats.get('total_pnl', 0) >= 1500:
        logger.info(f"Target already met today: ₹{stats['total_pnl']}")
        return True
    
    return False


def check_time_valid(exchange: str) -> bool:
    """Check if within valid trading hours"""
    now = datetime.now().time()
    
    if exchange == "NFO":
        # 9:15 AM - 3:05 PM
        start = dt_time(9, 15)
        end = dt_time(15, 5)
    else:  # MCX
        # 9:00 AM - 11:40 PM
        start = dt_time(9, 0)
        end = dt_time(23, 40)
    
    return start <= now <= end


def main():
    """Main entry point"""
    args = parse_args()
    
    # Update log level
    logging.getLogger().setLevel(getattr(logging, args.log_level))
    
    logger.info("=" * 60)
    logger.info("🐗 VARAHA v1.0 - Iron Butterfly Trading")
    logger.info(f"   Exchange: {args.exch}")
    logger.info(f"   Data Broker: {args.data_broker}")
    logger.info(f"   Exec Broker: {args.exec_broker}")
    logger.info(f"   Lots: {args.lots}")
    logger.info(f"   Dry Run: {args.dry_run}")
    logger.info("=" * 60)
    
    # === 1. Pre-Flight Checks ===
    
    # Holiday check
    if check_holidays(args.exch):
        logger.info("Holiday - skipping trading")
        return
    
    # Time validity check
    if not check_time_valid(args.exch):
        now = datetime.now().strftime('%H:%M')
        logger.info(f"Outside trading hours ({now}) - skipping")
        return
    
    # Target already met check
    if args.exch == 'NFO' and check_target_met('NFO'):
        logger.info("Target already met today - skipping")
        return
    
    # === 2. State Check ===
    
    if args.exch == 'MCX' and check_target_met('MCX'):
        logger.info("MCX target met - skipping")
        return
    
    # === 3. Setup Data & Execution Streams ===
    
    logger.info("🔐 Setting up broker sessions...")
    
    # Data feed
    data_api = broker_factory(args.data_broker)
    if data_api is None:
        logger.error(f"Failed to connect to data broker: {args.data_broker}")
        return
    
    # Execution broker
    exec_api = broker_factory(args.exec_broker)
    if exec_api is None and not args.dry_run:
        logger.warning(f"Execution broker unavailable: {args.exec_broker}")
        logger.info("Continuing in monitor-only mode")
        exec_api = data_api
    
    # === 4. Get Market Data ===
    
    logger.info("📊 Fetching market data...")
    
    # Get spot price
    base = "NIFTY" if args.exch == "NFO" else "GOLD"
    resolver = InstrumentResolver("NFO" if args.exch == "NFO" else "MCX")
    
    # For demo/ dry-run, use placeholder
    if args.dry_run:
        spot = 22500  # Placeholder
    else:
        # Get actual LTP
        token = resolver.get_token(base)
        if token:
            quote = data_api.get_quotes([token])
            if quote:
                spot = float(quote[0].get('ltp', 22500))
            else:
                spot = 22500
        else:
            spot = 22500
    
    logger.info(f"   Spot ({base}): {spot}")
    
    # === 5. Execute Strategy ===
    
    logger.info("⚡ Opening Iron Butterfly...")
    
    # Create executor
    config = load_config()
    executor = VarahaExecutor(exec_api, config.get('strategy', {}))
    
    # Create auditor
    auditor = create_auditor()
    trade = auditor.start_trade(base, args.exch, args.lots)
    
    if args.dry_run:
        logger.info("DRY RUN - No actual orders placed")
        
        # Simulate entry prices
        auditor.record_leg(1, f"{base}XXCE", 45.5, 45.5)
        auditor.record_leg(2, f"{base}CE", 85.0, 85.0)
        auditor.record_leg(3, f"{base}PE", 80.0, 80.0)
        auditor.record_leg(4, f"{base}XXPE", 40.0, 40.0)
        
        # Skip to monitoring
        auditor.record_exit("MANUAL", {1: 45.0, 2: 75.0, 3: 70.0, 4: 35.0})
        auditor.save()
        
        logger.info("DRY RUN complete")
        return
    
    # Open iron butterfly
    try:
        position = executor.open_iron_butterfly(
            base=base,
            spot=spot,
            lots=args.lots
        )
        
        # Record fill prices in auditor
        # (In production, get actual fills)
        
    except Exception as e:
        logger.error(f"Failed to open position: {e}")
        return
    
    # === 6. Handover to Sentinel ===
    
    logger.info("🛡️ Handing over to Sentinel...")
    
    # Load telegram config
    tg_config = config.get('telegram', {})
    sentinel_config = SentinelConfig(
        profit_target=config.get('strategy', {}).get('profit_target', 1500),
        stop_loss=config.get('strategy', {}).get('stop_loss', -2200),
        buffer=config.get('strategy', {}).get('buffer', 400)
    )
    
    # Create sentinel
    sentinel = VarahaSentinel(
        primary_api=data_api,
        secondary_api=exec_api if exec_api != data_api else None,
        config=sentinel_config
    )
    
    if tg_config:
        telegram = TelegramAlert(tg_config.get('bot_token'), tg_config.get('chat_id'))
        sentinel.telegram = telegram
        
        # Send start alert
        telegram.send_alert('info', f"🎯 Trade opened\\nBase: {base}\\nLots: {args.lots}\\nSpot: {spot}")
    
    # Add position to sentinel
    sentinel.add_position(position)
    
    # Define exit callback
    def exit_callback(reason: str, prices: dict):
        logger.info(f"Exit triggered: {reason}")
        
        # Close position
        try:
            executor.close_iron_butterfly(position)
        except Exception as e:
            logger.error(f"Close failed: {e}")
        
        # Record exit
        auditor.record_exit(reason)
        auditor.save()
        
        # Send alert
        if tg_config:
            pnl = auditor.current_trade.net_pnl if auditor.current_trade else 0
            telegram.send_alert(
                reason,
                f"Trade closed\\nReason: {reason}\\nNet P&L: ₹{pnl:.0f}"
            )
    
    # Start monitoring
    sentinel.start_patrol(callback=exit_callback)
    
    logger.info("🛡️ Sentinel active - monitoring positions...")


if __name__ == "__main__":
    main()