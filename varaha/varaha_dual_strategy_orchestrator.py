#!/usr/bin/env python3
"""
🐗 Varaha Dual-Strategy Orchestrator
Runs both Strategy A (NIFTY options) and Strategy B (stock futures) in sequence.

Monday Morning Timeline:
- 9:15 AM: Strategy A entry (NIFTY Iron Butterfly)
- 9:30 AM: Strategy B entry (Stock futures from top 10)
- 9:30 AM - 3:50 PM: Active monitoring (WebSocket-based)
- 3:50 PM: EOD close all positions

This script runs at 9:15 AM via cron, then:
1. Executes varaha_main.py (Strategy A)
2. Waits until 9:30 AM
3. Runs varaha_stock_entry.py (Strategy B)
4. Hands off to monitoring loop

Usage:
  python3 varaha_dual_strategy_orchestrator.py [--dry-run]
"""

import subprocess
import sys
import time
import logging
from datetime import datetime, time as dt_time
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent

# ============================================================
# LOGGING
# ============================================================

logger = logging.getLogger("VarahaDualOrchestrator")
logger.setLevel(logging.DEBUG)
logger.handlers.clear()

# File handler
fh = logging.FileHandler(PROJECT_ROOT / "varaha_orchestrator.log")
fh.setLevel(logging.DEBUG)
fh.setFormatter(logging.Formatter('%(asctime)s | %(levelname)-8s | %(message)s'))
logger.addHandler(fh)

# Console handler
ch = logging.StreamHandler(sys.stdout)
ch.setLevel(logging.INFO)
ch.setFormatter(logging.Formatter('%(levelname)-8s | %(message)s'))
logger.addHandler(ch)

# ============================================================
# ORCHESTRATOR
# ============================================================

class VarahaDualOrchestrator:
    """Coordinates execution of both strategies"""

    def __init__(self, dry_run: bool = True):
        self.dry_run = dry_run
        self.strategy_a_status = None
        self.strategy_b_status = None

    def wait_until_time(self, target_time: dt_time):
        """Wait until a specific time"""
        now = datetime.now().time()
        if now >= target_time:
            logger.info(f"Target time {target_time.strftime('%H:%M')} already passed, proceeding immediately")
            return

        wait_seconds = (
            datetime.combine(datetime.now().date(), target_time) -
            datetime.now()
        ).total_seconds()

        minutes = int(wait_seconds // 60)
        seconds = int(wait_seconds % 60)
        logger.info(f"Waiting {minutes}m {seconds}s until {target_time.strftime('%H:%M')}...")

        while datetime.now().time() < target_time:
            time.sleep(1)

    def run_daily_scorer(self) -> bool:
        """Generate Varaha scores for all 10 stocks"""
        logger.info(f"\n{'='*60}")
        logger.info("PRE-ENTRY: Varaha Daily Score Calculator")
        logger.info(f"{'='*60}")

        try:
            cmd = [
                'python3',
                str(PROJECT_ROOT / 'varaha_daily_scorer.py'),
            ]

            logger.info(f"Running: {' '.join(cmd)}")
            result = subprocess.run(cmd, cwd=PROJECT_ROOT, timeout=120)  # 2 min timeout

            success = result.returncode == 0
            logger.info(f"Daily Scorer {'✅ COMPLETED' if success else '⚠️  COMPLETED WITH WARNINGS'} (exit code: {result.returncode})")
            return success

        except subprocess.TimeoutExpired:
            logger.error("Daily Scorer timeout (exceeded 2 minutes)")
            return False
        except Exception as e:
            logger.error(f"Daily Scorer error: {e}")
            return False

    def run_strategy_a(self) -> bool:
        """Execute Strategy A (NIFTY Iron Butterfly)"""
        logger.info(f"\n{'='*60}")
        logger.info("STRATEGY A: NIFTY Iron Butterfly")
        logger.info(f"{'='*60}")

        try:
            cmd = [
                'python3',
                str(PROJECT_ROOT / 'varaha_main.py'),
            ]

            if self.dry_run:
                cmd.append('--dry-run')

            logger.info(f"Running: {' '.join(cmd)}")
            result = subprocess.run(cmd, cwd=PROJECT_ROOT, timeout=600)  # 10 min timeout

            success = result.returncode == 0
            logger.info(f"Strategy A {'✅ COMPLETED' if success else '❌ FAILED'} (exit code: {result.returncode})")
            self.strategy_a_status = success
            return success

        except subprocess.TimeoutExpired:
            logger.error("Strategy A timeout (exceeded 10 minutes)")
            self.strategy_a_status = False
            return False
        except Exception as e:
            logger.error(f"Strategy A error: {e}")
            self.strategy_a_status = False
            return False

    def run_strategy_b(self) -> bool:
        """Execute Strategy B (Stock Futures)"""
        logger.info(f"\n{'='*60}")
        logger.info("STRATEGY B: Stock Futures Entry")
        logger.info(f"{'='*60}")

        try:
            cmd = [
                'python3',
                str(PROJECT_ROOT / 'varaha_stock_entry.py'),
            ]

            if self.dry_run:
                cmd.append('--dry-run')
            else:
                cmd.append('--live')

            logger.info(f"Running: {' '.join(cmd)}")
            result = subprocess.run(cmd, cwd=PROJECT_ROOT, timeout=300)  # 5 min timeout

            success = result.returncode == 0
            logger.info(f"Strategy B {'✅ COMPLETED' if success else '❌ FAILED'} (exit code: {result.returncode})")
            self.strategy_b_status = success
            return success

        except subprocess.TimeoutExpired:
            logger.error("Strategy B timeout (exceeded 5 minutes)")
            self.strategy_b_status = False
            return False
        except Exception as e:
            logger.error(f"Strategy B error: {e}")
            self.strategy_b_status = False
            return False

    def run_orchestration(self) -> bool:
        """Orchestrate both strategies"""
        logger.info("🐗 VARAHA DUAL-STRATEGY ORCHESTRATOR")
        logger.info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
        logger.info(f"Mode: {'DRY-RUN' if self.dry_run else 'LIVE'}")
        logger.info(f"{'='*60}")

        # Phase 0: Calculate Varaha scores (9:15 AM)
        logger.info(f"\nPhase 0: Pre-Entry Score Generation")
        scorer_ok = self.run_daily_scorer()

        if not scorer_ok:
            logger.warning("⚠️  Daily scorer encountered issues, but continuing")

        # Phase 1: Strategy A (9:15 AM)
        logger.info(f"\nPhase 1: Strategy A (NIFTY options)")
        strategy_a_ok = self.run_strategy_a()

        if not strategy_a_ok:
            logger.warning("⚠️  Strategy A encountered issues, but continuing with Strategy B")

        # Phase 2: Wait for 9:30 AM
        self.wait_until_time(dt_time(9, 30))

        # Phase 3: Strategy B (9:30 AM)
        logger.info(f"\nPhase 2: Strategy B (Stock futures)")
        strategy_b_ok = self.run_strategy_b()

        # Summary
        logger.info(f"\n{'='*60}")
        logger.info("ORCHESTRATION SUMMARY")
        logger.info(f"{'='*60}")
        logger.info(f"Daily Scorer:               {'✅ SUCCESS' if scorer_ok else '⚠️  WARNED'}")
        logger.info(f"Strategy A (NIFTY options): {'✅ SUCCESS' if strategy_a_ok else '❌ FAILED'}")
        logger.info(f"Strategy B (Stock futures): {'✅ SUCCESS' if strategy_b_ok else '❌ FAILED'}")

        overall_success = strategy_a_ok and strategy_b_ok
        logger.info(f"\nOverall: {'✅ DUAL STRATEGY LAUNCH SUCCESSFUL' if overall_success else '❌ PARTIAL FAILURE'}")

        return overall_success

def main():
    import argparse

    parser = argparse.ArgumentParser(description='Varaha Dual-Strategy Orchestrator')
    parser.add_argument('--dry-run', action='store_true', default=True, help='Dry-run mode (no real orders)')
    parser.add_argument('--live', action='store_true', help='Live mode (place real orders)')
    args = parser.parse_args()

    dry_run = not args.live

    orchestrator = VarahaDualOrchestrator(dry_run=dry_run)
    success = orchestrator.run_orchestration()

    sys.exit(0 if success else 1)

if __name__ == '__main__':
    main()
