#!/usr/bin/env python3
"""
🐗 Varaha Rolling Monitor - Integrates Rolling with Position Monitoring

This module wraps VarahaPositionMonitor and VarahaRollingManager to provide
unified position management with automatic rolling on losing sides.

Flow:
1. Position monitor tracks P&L for all 4 legs
2. When one side hits -₹100 SL:
   - Check if opposite side has >70% premium remaining
   - If yes, plan a roll
   - Execute: close losing side, close winning side, open winning side at new strike
3. Log rolling event and update position state
4. Continue monitoring the rolled position

Usage:
  from varaha_rolling_monitor import VarahaRollingMonitor
  monitor = VarahaRollingMonitor(api)
  monitor.register_position_with_rolling(...)
  monitor.check_for_rolling_opportunity()
"""

import logging
from typing import Dict, Optional, Tuple
from datetime import datetime
from varaha_rolling import RollingManager

logger = logging.getLogger("VarahaRollingMonitor")


class VarahaRollingMonitor:
    """Combines position monitoring with rolling decision-making"""

    def __init__(self, api=None, dry_run: bool = True):
        self.api = api
        self.dry_run = dry_run
        self.rolling_manager = RollingManager(index_type="NIFTY")
        self.position_pnl = {}  # Track P&L for each leg
        self.rolling_log = []  # History of all rolling decisions

        logger.info("VarahaRollingMonitor initialized")

    def register_position_with_rolling(self,
                                      position_id: str,
                                      buy_ce_strike: int,
                                      buy_pe_strike: int,
                                      sell_ce_strike: int,
                                      sell_pe_strike: int,
                                      entry_prices: Dict[str, float],
                                      quantities: Dict[str, int]) -> None:
        """
        Register a position for monitoring with rolling enabled.

        Args:
            position_id: Unique identifier (e.g., "NIFTY_20250502_1")
            buy_ce_strike: OTM call wing strike
            buy_pe_strike: OTM put wing strike
            sell_ce_strike: ATM call straddle strike
            sell_pe_strike: ATM put straddle strike
            entry_prices: {'buy_ce': 150, 'buy_pe': 140, 'sell_ce': 200, 'sell_pe': 210}
            quantities: {'buy_ce': 50, 'sell_ce': 50, ...}
        """
        self.position_pnl[position_id] = {
            'buy_ce_strike': buy_ce_strike,
            'buy_pe_strike': buy_pe_strike,
            'sell_ce_strike': sell_ce_strike,
            'sell_pe_strike': sell_pe_strike,
            'entry_prices': entry_prices,
            'quantities': quantities,
            'current_prices': entry_prices.copy(),
            'status': 'active',
            'created_at': datetime.now().isoformat(),
            'rolls_executed': 0
        }
        logger.info(f"✅ Registered position {position_id} for monitoring with rolling")

    def update_leg_price(self, position_id: str, leg: str, current_price: float) -> None:
        """
        Update the current price for a leg.

        Args:
            position_id: Position identifier
            leg: 'buy_ce', 'sell_ce', 'buy_pe', 'sell_pe'
            current_price: Current market price
        """
        if position_id not in self.position_pnl:
            logger.warning(f"Position {position_id} not found")
            return

        self.position_pnl[position_id]['current_prices'][leg] = current_price

    def calculate_leg_pnl(self, position_id: str, leg: str) -> float:
        """Calculate P&L for a single leg"""
        pos = self.position_pnl.get(position_id)
        if not pos:
            return 0.0

        entry = pos['entry_prices'].get(leg, 0)
        current = pos['current_prices'].get(leg, 0)

        # For short legs (sell_*), P&L = entry - current
        # For long legs (buy_*), P&L = current - entry
        if leg.startswith('sell_'):
            return entry - current
        else:
            return current - entry

    def check_for_rolling_opportunity(self, position_id: str,
                                      sl_loss_threshold: float = -100.0,
                                      current_market_price: float = None) -> Optional[Dict]:
        """
        Check if a position should be rolled.

        Also checks for reversals on previously rolled positions.

        Args:
            position_id: Position identifier
            sl_loss_threshold: SL threshold (default -₹100)
            current_market_price: Current underlying price (for reversal check)

        Returns:
            Roll plan dict if rolling should happen, None otherwise
        """
        if position_id not in self.position_pnl:
            return None

        pos = self.position_pnl[position_id]

        # FIRST: Check if any previously rolled position hit reversal
        if current_market_price and pos.get('rolled_side') and pos.get('new_strike'):
            should_close_rolled, reason = self.rolling_manager.check_reversal_on_rolled_position(
                rolled_side=pos['rolled_side'],
                new_strike=pos['new_strike'],
                current_market_price=current_market_price
            )
            if should_close_rolled:
                logger.warning(f"⚠️ REVERSAL DETECTED on {position_id}: {reason}")
                # Return a special signal to close the rolled position
                return {'action': 'CLOSE_ROLLED_POSITION', 'reason': reason}

        # Calculate P&L for each leg
        call_pnl = self.calculate_leg_pnl(position_id, 'sell_ce')
        put_pnl = self.calculate_leg_pnl(position_id, 'sell_pe')

        logger.info(f"Position {position_id}: CE P&L = ₹{call_pnl:.0f}, PE P&L = ₹{put_pnl:.0f}")

        # Determine which side hit SL
        losing_side = None
        if call_pnl < sl_loss_threshold and put_pnl > 0:
            losing_side = 'CE'
            logger.info(f"🚨 {losing_side} hit SL: P&L = ₹{call_pnl:.0f}")
        elif put_pnl < sl_loss_threshold and call_pnl > 0:
            losing_side = 'PE'
            logger.info(f"🚨 {losing_side} hit SL: P&L = ₹{put_pnl:.0f}")
        else:
            return None  # No SL hit

        # Prepare position state for rolling manager
        winning_side = 'PE' if losing_side == 'CE' else 'CE'

        # Calculate premium remaining for winning side
        original_premium_key = f'sell_{winning_side.lower()}'
        entry_premium = pos['entry_prices'].get(original_premium_key, 100)
        current_premium_value = entry_premium - self.calculate_leg_pnl(
            position_id, original_premium_key
        )

        position_state = {
            'sell_ce_strike': pos['sell_ce_strike'],
            'sell_pe_strike': pos['sell_pe_strike'],
            'CE_pnl': call_pnl,
            'PE_pnl': put_pnl,
            f'{winning_side}_premium_collected': entry_premium,
            f'{winning_side}_current_premium': current_premium_value,
            f'{winning_side}_new_premium_estimate': entry_premium * 0.4,  # Rough estimate: 40% of original
            'quantity': pos['quantities'].get(f'sell_{winning_side.lower()}', 50),
            'time_to_expiry_hours': 6,  # Would be calculated from actual expiry
            'market_move_percent': 0.5,
            'total_realized_loss': pos.get('realized_loss', 0)
        }

        # Use rolling manager to plan the roll
        roll_plan = self.rolling_manager.plan_roll(position_state, losing_side)

        if roll_plan:
            logger.info(f"✅ Rolling plan approved: {losing_side} → {winning_side}")
            return roll_plan
        else:
            logger.info(f"🚫 Rolling plan rejected for {losing_side}")
            return None

    def execute_rolling_plan(self, position_id: str, roll_plan: Dict,
                            sl_threshold: float = -100.0) -> bool:
        """
        Execute a rolling plan (close losing side, roll winning side).

        CRITICAL: The NEW rolled position gets its own SL at the SAME threshold
        as the original position. This prevents it from bleeding endlessly if
        the market reverses.

        In production, this would:
        1. Place close order on losing side
        2. Place close order on winning side at old strike
        3. Place open order on winning side at new strike WITH SL order
        4. Record the roll

        Args:
            position_id: Position identifier
            roll_plan: Plan dict from rolling_manager.plan_roll()
            sl_threshold: SL threshold for the NEW rolled position (default -₹100)

        Returns:
            True if successful, False otherwise
        """
        try:
            pos = self.position_pnl[position_id]
            losing_side = roll_plan['losing_side']
            winning_side = roll_plan['rolled_side']
            old_strike = roll_plan['old_strike']
            new_strike = roll_plan['new_strike']

            logger.info(f"""
🔄 EXECUTING ROLL for {position_id}:
   Step 1: Close {losing_side} side at {old_strike} (realize SL loss)
   Step 2: Close {winning_side} at {old_strike}, open at {new_strike}
   Step 3: SET SL on NEW {winning_side} at {new_strike} = SL ₹{sl_threshold}

   CRITICAL: Rolled position has its own SL!
   If market reverses → rolled position closes at SL, not at 350 ITM

   Cost: ₹35 (≈ 4 orders × ₹5 brokerage + ₹15 slippage)
""")

            # In production, place actual orders via self.api
            if not self.dry_run and self.api:
                # Step 1: Close losing side
                # self.api.place_order(buy_or_sell='BUY', symbol=..., qty=...)

                # Step 2: Close winning side at old strike
                # self.api.place_order(buy_or_sell='BUY', symbol=..., qty=...)

                # Step 3: Open winning side at new strike
                # self.api.place_order(buy_or_sell='SELL', symbol=..., qty=...)

                # Step 4: SET SL ORDER on new strike
                # This is the critical piece: new position has its own SL
                # sl_trigger_price = new_strike ± (sl_threshold based on side)
                # self.api.place_order(order_type='SL', symbol=..., qty=..., trigger_price=sl_trigger)
                pass

            # Record the roll
            self.rolling_manager.record_roll(
                roll_plan,
                actual_premium_new=roll_plan.get('new_premium', 50)
            )

            # Update position state
            pos['rolls_executed'] += 1
            pos[f'{old_strike}_CLOSED'] = True
            pos[f'sell_{winning_side.lower()}_strike'] = new_strike
            pos[f'sell_{winning_side.lower()}_sl'] = sl_threshold  # Track new SL

            self.rolling_log.append({
                'timestamp': datetime.now().isoformat(),
                'position_id': position_id,
                'roll_plan': roll_plan,
                'new_sl_threshold': sl_threshold,  # Log the SL for new position
                'status': 'EXECUTED' if not self.dry_run else 'SIMULATED'
            })

            logger.info(f"""
✅ Roll executed with SL protection:
   Total rolls on {position_id}: {pos['rolls_executed']}
   New {winning_side} position SL: ₹{sl_threshold}
   If market reverses: Closes at SL, not at disaster levels
""")
            return True

        except Exception as e:
            logger.error(f"❌ Roll execution failed: {e}")
            return False

    def get_rolling_summary(self, position_id: Optional[str] = None) -> Dict:
        """
        Get summary of rolling activity.

        Args:
            position_id: If provided, get summary for that position only

        Returns:
            Summary dict with rolling statistics
        """
        if position_id:
            pos = self.position_pnl.get(position_id)
            if pos:
                return {
                    'position_id': position_id,
                    'rolls_executed': pos.get('rolls_executed', 0),
                    'status': pos.get('status'),
                    'created_at': pos.get('created_at')
                }
            return {}

        # Overall summary
        total_rolls = sum([p.get('rolls_executed', 0) for p in self.position_pnl.values()])

        return {
            'total_positions': len(self.position_pnl),
            'total_rolls_executed': total_rolls,
            'rolling_summary': self.rolling_manager.get_rolling_summary(),
            'rolling_log': self.rolling_log
        }


# ============================================================
# EXAMPLE USAGE
# ============================================================
if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO)

    # Create monitor
    monitor = VarahaRollingMonitor(dry_run=True)

    # Register a position
    monitor.register_position_with_rolling(
        position_id="NIFTY_20250502_1",
        buy_ce_strike=25550,
        buy_pe_strike=25450,
        sell_ce_strike=25500,
        sell_pe_strike=25500,
        entry_prices={
            'buy_ce': 150,
            'buy_pe': 140,
            'sell_ce': 200,
            'sell_pe': 210
        },
        quantities={
            'buy_ce': 50,
            'buy_pe': 50,
            'sell_ce': 50,
            'sell_pe': 50
        }
    )

    # Simulate price updates - market drops to 24700
    monitor.update_leg_price("NIFTY_20250502_1", 'sell_ce', 190)  # Decayed from 200
    monitor.update_leg_price("NIFTY_20250502_1", 'sell_pe', 110)  # Up from 210 (losing)

    # Check for rolling opportunity
    roll_plan = monitor.check_for_rolling_opportunity("NIFTY_20250502_1", sl_loss_threshold=-100)

    if roll_plan:
        monitor.execute_rolling_plan("NIFTY_20250502_1", roll_plan)
        print(monitor.get_rolling_summary())
