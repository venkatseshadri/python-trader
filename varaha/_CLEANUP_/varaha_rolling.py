#!/usr/bin/env python3
"""
🐗 Varaha Rolling/Adjustment Strategy

Rolling mechanics: When one side (CE or PE) hits SL, check if the WINNING side
still has >70% of its original premium. If yes, roll the WINNING side to a
CLOSER strike to collect more premium and offset the losing side's SL impact.

Example:
- Initial: SELL CE at 25000 (collect ₹200), SELL PE at 25000 (collect ₹210)
- Market drops to 24700 → PE at 25000 loses value, hits SL at -₹100
- BUT: CE at 25000 still has ₹180/₹200 premium remaining (only 10% decay, well below 30% threshold)
- DECISION: PE will hit SL and get closed
- ACTION: Before closing PE entirely, roll the WINNING CE side:
  1. Close CE at 25000 (lock remaining ₹180)
  2. Open new CE at 24900 (collect ₹50 more premium)
  3. Close PE at 25000 (realize -₹100 loss)
- Net result: -₹100 (PE loss) + ₹180 (CE close) + ₹50 (new CE open) = +₹130 net

Why this works:
- Profitable side hasn't decayed much (>70% premium remaining)
- Rolling it closer captures more theta decay
- Extra premium from rolling offsets the losing side's SL
- You end up with a net profit or smaller loss
"""

import logging
from typing import Dict, List, Tuple, Optional
from datetime import datetime

logger = logging.getLogger("Varaha")


class RollingManager:
    """Manages rolling/adjustment of losing legs"""

    def __init__(self, index_type: str = "NIFTY"):
        """
        Args:
            index_type: "NIFTY" (50-point strikes) or "SENSEX" (100-point strikes)
        """
        self.index_type = index_type
        self.strike_width = 50 if index_type == "NIFTY" else 100
        self.roll_distance = self.strike_width  # Roll 50 or 100 points closer
        self.rolling_history = []  # Track all rolls
        self.max_rolls_per_side = 3  # Max times one side can be rolled
        self.max_realized_loss = 500  # Stop rolling if realized loss exceeds this

    def should_roll(self, winning_pnl: float, winning_side: str,
                   losing_pnl: float, position_state: dict) -> Tuple[bool, str]:
        """
        Determine if we should roll the WINNING side when the opposite side hits SL.

        Args:
            winning_pnl: P&L of the winning side (the one we'll roll)
            winning_side: 'CE' or 'PE' (the profitable side)
            losing_pnl: P&L of the losing side (the one hitting SL)
            position_state: Current position state dict

        Returns:
            (should_roll: bool, reason: str)
        """

        # Rule 0: CRITICAL - Winning side must still have >70% of original premium
        # This is checked in plan_roll() before calling this method

        # Rule 1: Only roll if one side hits SL (losing_pnl < -₹100)
        # This is enforced by the monitoring loop - it only calls this when SL is hit

        # Rule 1b: CRITICAL - Don't roll if reversal risk is high
        # If winning side premium is ALREADY declining (means market reversing), don't roll
        # Example: CE was +₹100, now +₹80 (declining) = market reversing
        # In this case, rolling CE at closer strike = disaster if market continues reversing
        original_winning_premium = position_state.get(f'{winning_side}_premium_collected', 100)
        current_winning_premium = position_state.get(f'{winning_side}_current_premium', 100)
        premium_decline = (1 - current_winning_premium / original_winning_premium) * 100

        # If premium is declining AFTER the loss occurred, market might be reversing
        # Only roll if market moved in ONE direction (loss on one side, profit on other consistent)
        if premium_decline > 20:
            # Premium declined >20% = either extreme move or reversal starting
            # Better to close position than risk reversal on rolled strike
            return False, f"Winning side premium declining {premium_decline:.0f}% - reversal risk too high"

        # Rule 2: Don't roll if already rolled too many times
        roll_count = len([r for r in self.rolling_history if r['side'] == winning_side])
        if roll_count >= self.max_rolls_per_side:
            return False, f"Already rolled {winning_side} {roll_count} times (max {self.max_rolls_per_side})"

        # Rule 3: Don't roll if already lost too much cumulatively
        total_realized = position_state.get('total_realized_loss', 0)
        if total_realized >= self.max_realized_loss:
            return False, f"Realized loss ₹{total_realized} meets/exceeds max ₹{self.max_realized_loss}"

        # Rule 4: Don't roll near expiry (< 2 hours remaining)
        time_to_expiry = position_state.get('time_to_expiry_hours', 24)
        if time_to_expiry < 2:
            return False, "Too close to expiry (< 2 hours) - hold/close instead"

        # Rule 5: Don't roll in very strong trends (> 2% move from entry)
        # NOTE: This is conservative - rolling works best in 0.5-1.5% trends
        market_trend = position_state.get('market_move_percent', 0)
        if abs(market_trend) > 2.0:
            return False, f"Extreme trend ({market_trend:.2f}%) - reversal risk, don't roll"

        # Rule 6: Only roll if rolling gives you enough time value to recover
        # Need at least ₹50+ of new premium collected to justify the ₹35 cost and reversal risk
        new_premium_estimate = position_state.get(f'{winning_side}_new_premium_estimate', 0)
        if new_premium_estimate < 50:
            return False, f"New premium ₹{new_premium_estimate:.0f} < ₹50 threshold (not enough to justify reversal risk)"

        # If all checks pass, roll the WINNING side!
        return True, f"Rolling {winning_side} (winning side) to closer strike to offset {['PE', 'CE'][winning_side == 'PE']} SL"

    def get_next_strike(self, current_strike: int, direction: str) -> int:
        """
        Get the next (closer) strike for rolling.

        Args:
            current_strike: Current strike price
            direction: 'CE' (move closer to money from above) or 'PE' (move closer from below)

        Returns:
            New strike price
        """
        if direction == 'CE':
            # Call side: Move DOWN (closer to ATM)
            return current_strike - self.roll_distance
        else:  # PE
            # Put side: Move UP (closer to ATM)
            return current_strike + self.roll_distance

    def calculate_roll_pnl(self, old_strike: int, new_strike: int,
                          old_premium: float, new_premium: float) -> float:
        """
        Calculate the net P&L impact of rolling.

        Args:
            old_strike: Strike we're closing
            new_strike: Strike we're opening
            old_premium: Premium collected on old strike (realized loss on close)
            new_premium: Premium collected on new strike

        Returns:
            Net P&L change from the roll
        """
        # When we close a losing position, we realize the loss
        # When we open a new position, we collect new premium
        # The net is: -old_loss + new_premium

        realized_loss = old_premium  # Negative if we lost money
        new_credit = new_premium

        net_roll_pnl = realized_loss + new_credit
        return net_roll_pnl

    def plan_roll(self, current_position: dict, losing_side: str) -> Optional[Dict]:
        """
        Plan a roll action on the WINNING side (opposite of losing side).

        When one side hits SL, if the winning side still has >70% of its original
        premium, roll it to a closer strike to collect more premium and offset losses.

        Args:
            current_position: Current position dict with strikes, premiums, P&Ls
            losing_side: 'CE' or 'PE' - which side hit SL

        Returns:
            Roll plan dict or None if rolling not recommended
        """

        # Determine WINNING side (opposite of losing side)
        winning_side = 'PE' if losing_side == 'CE' else 'CE'

        # Get P&L for both sides
        losing_pnl = current_position.get(f'{losing_side}_pnl', 0)
        winning_pnl = current_position.get(f'{winning_side}_pnl', 0)

        # Check if we should roll the WINNING side
        should_roll_flag, reason = self.should_roll(
            winning_pnl, winning_side, losing_pnl, current_position
        )

        if not should_roll_flag:
            logger.info(f"🚫 Rolling {winning_side} rejected: {reason}")
            return None

        # CRITICAL: Check if winning side still has enough premium left
        # Only roll if it hasn't decayed more than 30% (has >70% remaining)
        original_premium = current_position.get(f'{winning_side}_premium_collected', 100)
        current_premium = current_position.get(f'{winning_side}_current_premium', 70)
        premium_decay_percent = (1 - current_premium / original_premium) * 100

        if premium_decay_percent > 30:
            logger.info(f"🚫 {winning_side} premium decayed {premium_decay_percent:.0f}% (>30%) - close position instead")
            return None

        logger.info(f"✅ {winning_side} premium decayed only {premium_decay_percent:.0f}% (<30%) - good to roll")

        # Get current and new strikes for the WINNING side
        winning_strike = current_position.get(f'sell_{winning_side.lower()}_strike')
        new_strike = self.get_next_strike(winning_strike, winning_side)

        # Estimate premiums on new strike (would come from live option chain)
        current_premium_remaining = current_position.get(f'{winning_side}_current_premium', 70)
        new_premium_estimate = current_position.get(f'{winning_side}_new_premium_estimate', 40)

        # Calculate impact: we're closing the old position (at a loss or profit)
        # and opening a new one at a closer strike (collect new premium)
        net_new_premium = new_premium_estimate - current_premium_remaining

        roll_plan = {
            'action': 'ROLL_WINNING_SIDE',
            'timestamp': datetime.now().strftime("%H:%M:%S"),
            'losing_side': losing_side,
            'rolled_side': winning_side,
            'old_strike': winning_strike,
            'new_strike': new_strike,
            'old_premium_remaining': current_premium_remaining,
            'new_premium': new_premium_estimate,
            'net_additional_premium': net_new_premium,
            'purpose': 'Collect more premium on winning side to offset losing side SL',
            'steps': [
                {
                    'step': 1,
                    'action': 'CLOSE',
                    'symbol': f'NIFTY{winning_strike}{winning_side}',
                    'side': 'BUY',  # Buy to close short
                    'quantity': current_position.get('quantity', 50),
                    'reason': f'Close {winning_side} (winning side) to lock gains'
                },
                {
                    'step': 2,
                    'action': 'OPEN',
                    'symbol': f'NIFTY{new_strike}{winning_side}',
                    'side': 'SELL',  # Sell to open new short
                    'quantity': current_position.get('quantity', 50),
                    'reason': f'Roll {winning_side} to {new_strike} (closer strike) for more premium'
                },
                {
                    'step': 3,
                    'action': 'CLOSE',
                    'symbol': f'NIFTY{current_position.get(f"sell_{losing_side.lower()}_strike")}{losing_side}',
                    'side': 'BUY',  # Buy to close short
                    'quantity': current_position.get('quantity', 50),
                    'reason': f'Close {losing_side} (losing side) at SL'
                }
            ]
        }

        logger.info(f"""
🔄 ROLLING PLAN: {winning_side} Side (Winning) → Closer Strike
   Side to Roll: {winning_side} (was profitable, hedge against {losing_side} SL)
   Old Strike: {winning_strike}
   New Strike: {new_strike}
   Distance: {abs(new_strike - winning_strike)} points (closer to money)
   Premium Remaining on {winning_side}: ₹{current_premium_remaining:.0f} (only {100-premium_decay_percent:.0f}% decayed)
   New Premium Estimate on {new_strike}: ₹{new_premium_estimate:.0f}
   Additional Premium to Capture: ₹{net_new_premium:.0f}
   Purpose: Offset {losing_side} SL loss with additional {winning_side} theta
""")

        return roll_plan

    def record_roll(self, roll_plan: dict, actual_premium_new: float = None):
        """
        Record a completed roll in history.

        Args:
            roll_plan: The roll plan that was executed
            actual_premium_new: Actual premium collected on new strike (vs estimate)
        """
        record = {
            'timestamp': roll_plan.get('timestamp'),
            'side': roll_plan.get('rolled_side'),  # The side that was actually rolled (winning side)
            'losing_side': roll_plan.get('losing_side'),  # Track which side hit SL
            'old_strike': roll_plan.get('old_strike'),
            'new_strike': roll_plan.get('new_strike'),
            'estimated_pnl': roll_plan.get('net_additional_premium'),
            'actual_pnl': actual_premium_new,  # Will be updated when actual P&L known
            'status': 'open'  # Can be: open, closed_profit, closed_reversal, closed_expiry
        }
        self.rolling_history.append(record)
        logger.info(f"✅ Roll recorded: {record}")

    def check_reversal_on_rolled_position(self, rolled_side: str,
                                         new_strike: int,
                                         current_market_price: float) -> Tuple[bool, str]:
        """
        Check if a rolled position should be closed due to reversal.

        After rolling a side to a closer strike, if the market reverses back,
        the rolled position becomes ITM quickly. Better to close it immediately
        than wait for further losses.

        Args:
            rolled_side: 'CE' or 'PE' (the side we rolled)
            new_strike: The new strike we rolled to
            current_market_price: Current market price of the underlying

        Returns:
            (should_close: bool, reason: str)
        """
        # For CE: Close if market rises above rolled strike (becomes ITM)
        # For PE: Close if market falls below rolled strike (becomes ITM)

        if rolled_side == 'CE' and current_market_price > new_strike:
            # CE at closer strike is now ITM, market reversed upward
            distance_itm = current_market_price - new_strike
            return True, f"Market reversed up: CE at {new_strike} is {distance_itm:.0f}pts ITM - CLOSE immediately"

        elif rolled_side == 'PE' and current_market_price < new_strike:
            # PE at closer strike is now ITM, market reversed downward
            distance_itm = new_strike - current_market_price
            return True, f"Market reversed down: PE at {new_strike} is {distance_itm:.0f}pts ITM - CLOSE immediately"

        return False, "No reversal detected on rolled position"

    def get_rolling_summary(self) -> Dict:
        """Get summary of all rolls performed"""
        if not self.rolling_history:
            return {
                'total_rolls': 0,
                'rolls_by_side': {},
                'total_estimated_pnl': 0
            }

        ce_rolls = [r for r in self.rolling_history if r['side'] == 'CE']
        pe_rolls = [r for r in self.rolling_history if r['side'] == 'PE']

        # Sum estimated PNL, handling None values
        total_pnl = sum([r.get('estimated_pnl', 0) or 0 for r in self.rolling_history])

        return {
            'total_rolls': len(self.rolling_history),
            'rolls_by_side': {
                'CE': len(ce_rolls),
                'PE': len(pe_rolls)
            },
            'total_estimated_pnl': total_pnl,
            'rolls': self.rolling_history
        }


class RollingDecisionLoop:
    """
    Monitoring loop that decides when to roll.

    This runs continuously during market hours and triggers rolling
    when a side hits its stop loss.
    """

    def __init__(self, executor, rolling_manager: RollingManager):
        """
        Args:
            executor: VarahaExecutor instance for order placement
            rolling_manager: RollingManager for roll decisions
        """
        self.executor = executor
        self.rolling_manager = rolling_manager
        self.position_state = {}

    def update_position_pnl(self, current_prices: Dict[str, float],
                           entry_prices: Dict[str, float]):
        """
        Update position P&L based on current market prices.

        Args:
            current_prices: Dict with 'buy_ce_price', 'buy_pe_price', 'sell_ce_price', 'sell_pe_price'
            entry_prices: Dict with entry prices for each leg
        """
        # Calculate P&L for each leg
        # For short legs (sell), P&L = entry_price - current_price
        # For long legs (buy), P&L = current_price - entry_price

        self.position_state['sell_ce_pnl'] = entry_prices.get('sell_ce', 0) - current_prices.get('sell_ce', 0)
        self.position_state['sell_pe_pnl'] = entry_prices.get('sell_pe', 0) - current_prices.get('sell_pe', 0)
        self.position_state['buy_ce_pnl'] = current_prices.get('buy_ce', 0) - entry_prices.get('buy_ce', 0)
        self.position_state['buy_pe_pnl'] = current_prices.get('buy_pe', 0) - entry_prices.get('buy_pe', 0)

        # Net P&L
        self.position_state['net_pnl'] = (
            self.position_state['sell_ce_pnl'] +
            self.position_state['sell_pe_pnl'] +
            self.position_state['buy_ce_pnl'] +
            self.position_state['buy_pe_pnl']
        )

    def check_for_rolling_opportunity(self, atm_price: float, sl_loss: float = -100) -> Optional[str]:
        """
        Check if any side has hit SL and should be rolled.

        Args:
            atm_price: Current ATM price (market price)
            sl_loss: Stop loss threshold in ₹ (default -₹100)

        Returns:
            Side name ('CE' or 'PE') to roll, or None if no rolling opportunity
        """
        ce_pnl = self.position_state.get('sell_ce_pnl', 0)
        pe_pnl = self.position_state.get('sell_pe_pnl', 0)

        # Check if either side hit SL
        if ce_pnl < sl_loss and pe_pnl > 0:
            # CE lost, PE still profitable → Roll CE
            logger.info(f"🚨 CE SL HIT: P&L = ₹{ce_pnl:.0f} (threshold: ₹{sl_loss})")
            return 'CE'
        elif pe_pnl < sl_loss and ce_pnl > 0:
            # PE lost, CE still profitable → Roll PE
            logger.info(f"🚨 PE SL HIT: P&L = ₹{pe_pnl:.0f} (threshold: ₹{sl_loss})")
            return 'PE'

        return None

    def execute_roll(self, roll_plan: dict) -> bool:
        """
        Execute the rolling steps (close old strike, open new strike).

        Args:
            roll_plan: Plan from rolling_manager.plan_roll()

        Returns:
            True if successful, False otherwise
        """
        try:
            # Step 1: Close the losing side
            step1 = roll_plan['steps'][0]
            logger.info(f"Step 1: {step1['action']} {step1['symbol']} {step1['quantity']} shares")
            # Place closing order via executor
            # close_order = self.executor.place_varaha_order(...)

            # Step 2: Open the new side
            step2 = roll_plan['steps'][1]
            logger.info(f"Step 2: {step2['action']} {step2['symbol']} {step2['quantity']} shares")
            # Place opening order via executor
            # open_order = self.executor.place_varaha_order(...)

            # Record the roll
            self.rolling_manager.record_roll(roll_plan)

            return True
        except Exception as e:
            logger.error(f"❌ Roll execution failed: {e}")
            return False


# ============================================================
# Example Usage
# ============================================================
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Create rolling manager for NIFTY (50-point strikes)
    roller = RollingManager(index_type="NIFTY")

    # Example: Market drops, PE hits SL, but CE still has premium
    position = {
        'sell_ce_strike': 25000,
        'sell_pe_strike': 25000,
        'CE_pnl': 180,    # Still profitable (only ₹20 decay of original ₹200)
        'PE_pnl': -100,   # Hit SL (lost ₹100)
        'CE_premium_collected': 200,
        'CE_current_premium': 180,  # 90% remaining (decay < 30% threshold)
        'CE_new_premium_estimate': 50,  # Estimate for rolling to 24900
        'PE_premium_collected': 210,
        'quantity': 50,
        'time_to_expiry_hours': 6,
        'market_move_percent': -0.8,  # Market dropped 0.8%
        'total_realized_loss': 0
    }

    # Plan a roll
    roll_plan = roller.plan_roll(position, losing_side='PE')

    if roll_plan:
        print(f"\n✅ Roll planned:")
        print(f"   Step 1: {roll_plan['steps'][0]['action']} {roll_plan['steps'][0]['symbol']}")
        print(f"   Step 2: {roll_plan['steps'][1]['action']} {roll_plan['steps'][1]['symbol']}")
        print(f"   Step 3: {roll_plan['steps'][2]['action']} {roll_plan['steps'][2]['symbol']}")
        print(f"   Additional Premium from Rolling: ₹{roll_plan['net_additional_premium']:.0f}")
    else:
        print(f"\n❌ Rolling not recommended")
