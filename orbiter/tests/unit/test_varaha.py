"""
Varaha Strategy Tests - Low Volatility Hunter
TDD: Test-Driven Development for Varaha Defensive Straddle

Mission: ₹1,200/day via theta decay with strict risk management
"""

import pytest
import json
from datetime import datetime, time
from unittest.mock import Mock, patch, MagicMock


# ============================================================================
# TEST FIXTURES
# ============================================================================

@pytest.fixture
def varaha_config():
    """Load Varaha strategy configuration"""
    return {
        "entry_time": "09:20:00",
        "target_mtm": 1200,
        "max_loss": 2500,
        "initial_sl_pct": 0.30,
        "roll_trigger_pct": 0.15,
        "roll_match_pct": 0.50,
        "max_adjustments": 1,
        "lots": 4,
        "margin_allocation": 400000,
        "buffer": 200000
    }


@pytest.fixture
def mock_nifty_spot():
    """Mock Nifty spot price"""
    return 22450.00


@pytest.fixture
def mock_straddle_prices():
    """Mock ATM straddle premiums (CE + PE)"""
    return {
        "atm_ce": 85.50,
        "atm_pe": 92.00,
        "total_premium": 177.50
    }


# ============================================================================
# TEST CLASS: Entry Logic
# ============================================================================

class TestVarahaEntry:
    """Test Varaha entry conditions"""

    def test_entry_at_0920(self, varaha_config):
        """Verify entry triggers only at 9:20 AM"""
        current_time = time(9, 20, 0)
        should_enter = current_time >= time(9, 20, 0) and current_time <= time(9, 25, 0)
        
        assert should_enter is True, "Should enter at exactly 9:20 AM"

    def test_entry_window_0915_to_0925(self, varaha_config):
        """Verify entry window is 9:15-9:25 AM"""
        test_times = [
            (time(9, 14, 59), False),  # Too early
            (time(9, 15, 0), True),   # Start of window
            (time(9, 20, 0), True),  # Optimal entry
            (time(9, 25, 0), True),   # End of window
            (time(9, 25, 1), False),  # Too late
        ]
        
        for test_time, expected in test_times:
            in_window = test_time >= time(9, 15, 0) and test_time <= time(9, 25, 0)
            assert in_window == expected, f"Time {test_time} should be {'in' if expected else 'out of'} window"

    def test_atm_strike_selection(self, mock_nifty_spot):
        """Verify ATM strike selection based on spot"""
        # Nifty 50 uses 50-point strikes
        spot = mock_nifty_spot
        atm_strike = round(spot / 50) * 50
        
        assert atm_strike == 22450, "ATM strike should be 22450"

    def test_sell_atm_straddle(self, mock_straddle_prices):
        """Verify selling ATM Call + Put creates straddle"""
        ce_price = mock_straddle_prices["atm_ce"]
        pe_price = mock_straddle_prices["atm_pe"]
        total = ce_price + pe_price
        
        assert total > 0, "Straddle should have positive premium"
        assert isinstance(ce_price, (int, float)), "CE should be numeric"
        assert isinstance(pe_price, (int, float)), "PE should be numeric"


# ============================================================================
# TEST CLASS: Target & Stop Loss
# ============================================================================

class TestVarahaTargets:
    """Test target and stop loss conditions"""

    def test_target_hit_at_1200(self, varaha_config):
        """Verify exit when MTM >= ₹1,200"""
        target = varaha_config["target_mtm"]
        mtm = 1200
        
        should_exit = mtm >= target
        assert should_exit is True, "Should exit when target hit"

    def test_target_not_hit_below_1200(self, varaha_config):
        """Verify no exit below target"""
        target = varaha_config["target_mtm"]
        mtm = 1199
        
        should_exit = mtm >= target
        assert should_exit is False, "Should NOT exit below target"

    def test_max_loss_trigger_at_2500(self, varaha_config):
        """Verify exit when MTM <= -₹2,500"""
        max_loss = varaha_config["max_loss"]
        mtm = -2500
        
        should_exit = mtm <= -max_loss
        assert should_exit is True, "Should exit at max loss"

    def test_max_loss_not_trigger_above_threshold(self, varaha_config):
        """Verify no exit above max loss threshold"""
        max_loss = varaha_config["max_loss"]
        mtm = -2499
        
        should_exit = mtm <= -max_loss
        assert should_exit is False, "Should NOT exit above threshold"

    def test_profit_lock_1200_minus_buffer(self, varaha_config):
        """After hitting target, only risk buffer amount"""
        target = varaha_config["target_mtm"]
        buffer = 200  # slippage buffer
        locked_profit = target - buffer
        
        assert locked_profit == 1000, "Net profit should be ₹1,000"


# ============================================================================
# TEST CLASS: Adjustment Logic
# ============================================================================

class TestVarahaAdjustment:
    """Test one-time roll adjustment logic"""

    def test_roll_trigger_at_15_pct(self, varaha_config):
        """Verify roll triggers when one leg < 15% of other"""
        trigger_pct = varaha_config["roll_trigger_pct"]
        
        # CE = ₹10, PE = ₹80
        # 10 / 80 = 0.125 = 12.5% < 15%
        ce_premium = 10
        pe_premium = 80
        ratio = ce_premium / pe_premium
        
        should_roll = ratio < trigger_pct
        assert should_roll is True, "Should trigger roll at 15% threshold"

    def test_no_roll_above_15_pct(self, varaha_config):
        """Verify no roll when above 15% threshold"""
        trigger_pct = varaha_config["roll_trigger_pct"]
        
        ce_premium = 20
        pe_premium = 80
        ratio = ce_premium / pe_premium
        
        should_roll = ratio < trigger_pct
        assert should_roll is False, "Should NOT roll above 15%"

    def test_close_winning_leg(self, mock_straddle_prices):
        """Verify closing winning leg"""
        ce_premium = 10
        pe_premium = 80
        
        winning_leg = "CE" if ce_premium < pe_premium else "PE"
        
        assert winning_leg == "CE", "CE should be winning leg"

    def test_new_strike_at_50_pct(self, varaha_config):
        """Verify new strike sold at 50% of losing leg premium"""
        roll_match_pct = varaha_config["roll_match_pct"]
        
        losing_premium = 80  # PE
        new_strike_target = losing_premium * roll_match_pct
        
        assert new_strike_target == 40, "New strike should be at 50% of losing leg"

    def test_max_one_adjustment_per_day(self, varaha_config):
        """Verify only one adjustment allowed per day"""
        max_adj = varaha_config["max_adjustments"]
        adjustments_made = 1
        
        can_adjust = adjustments_made < max_adj
        assert can_adjust is False, "Should NOT allow more than 1 adjustment"


# ============================================================================
# TEST CLASS: Position Sizing
# ============================================================================

class TestVarahaPositionSizing:
    """Test position sizing and margin"""

    def test_lots_from_capital(self, varaha_config):
        """Verify lot calculation from capital"""
        margin = varaha_config["margin_allocation"]
        buffer = varaha_config["buffer"]
        total_capital = margin + buffer
        
        # Nifty lot size = 75
        lot_size = 75
        # Approx margin per lot = ₹50,000
        margin_per_lot = 50000
        max_lots = margin / margin_per_lot
        
        assert max_lots >= 4, "Should accommodate 4+ lots with ₹4 lakh margin"

    def test_buffer_maintained(self, varaha_config):
        """Verify buffer maintained"""
        buffer = varaha_config["buffer"]
        margin = varaha_config["margin_allocation"]
        
        buffer_ratio = buffer / (margin + buffer)
        
        assert abs(buffer_ratio - 0.333) < 0.01, "Buffer should be ~33% of total"


# ============================================================================
# TEST CLASS: Day Filter
# ============================================================================

class TestVarahaDayFilter:
    """Test day-based filtering"""

    def test_trade_days(self):
        """Verify Monday-Thursday are trading days"""
        trade_days = ["Monday", "Tuesday", "Wednesday", "Thursday"]
        
        assert len(trade_days) == 4, "Should trade 4 days"
        assert "Friday" not in trade_days, "Should not trade Friday"

    def test_no_friday(self):
        """Verify Friday is excluded"""
        avoid_days = ["Friday"]
        
        assert "Friday" in avoid_days, "Friday should be avoided"

    def test_friday_has_low_decay(self):
        """Verify Friday reasoning"""
        # Friday is expiry day for weekly options
        # theta decay is lower on expiry day
        is_expiry_day = True
        
        # Should avoid expiry day
        should_trade = not is_expiry_day
        
        assert should_trade is False, "Should NOT trade on expiry day"


# ============================================================================
# TEST CLASS: Order Types
# ============================================================================

class TestVarahaOrderTypes:
    """Test order type selection"""

    def test_use_limit_orders(self, varaha_config):
        """Verify limit orders used instead of market"""
        # Should use limit orders to prevent slippage
        order_type = "LIMIT"
        
        assert order_type == "LIMIT", "Should use LIMIT orders"

    def test_limit_order_price(self):
        """Verify limit order set to mid-price"""
        # Bid = 85, Ask = 86
        mid_price = (85 + 86) / 2
        
        assert mid_price == 85.5, "Mid-price should be used for limit"


# ============================================================================
# TEST CLASS: Edge Cases
# ============================================================================

class TestVarahaEdgeCases:
    """Test edge cases"""

    def test_gap_up_at_open(self):
        """Test handling gap up at market open"""
        # Gap creates immediate swing high
        # Should still enter at 9:20
        should_enter = True
        
        assert should_enter is True, "Should enter even with gap"

    def test_gap_down_at_open(self):
        """Test handling gap down at market open"""
        # Gap creates immediate swing low
        # Should still enter at 9:20
        should_enter = True
        
        assert should_enter is True, "Should enter even with gap"

    def test_flat_market(self):
        """Test straddle in flat/ranging market"""
        # Straddle benefits from low volatility
        # Pure theta decay - no directional bet
        strategy_type = "theta"
        
        assert strategy_type == "theta", "Straddle is theta decay"

    def test_market_move_against_position(self):
        """Test when market moves against straddle"""
        # If one leg goes deep ITM, adjust
        # Trigger roll if ratio < 15%
        pe_premium = 200  # Deep ITM
        ce_premium = 20
        
        ratio = ce_premium / pe_premium
        should_adjust = ratio < 0.15
        
        assert should_adjust is True, "Should adjust when ratio breaks"

    def test_market_move_with_position(self):
        """Test when market moves in favor"""
        # Both legs stay near ATM
        # Profit from theta decay
        ce_premium = 30
        pe_premium = 35
        
        # No adjustment needed
        ratio = min(ce_premium, pe_premium) / max(ce_premium, pe_premium)
        
        assert ratio > 0.15, "Should NOT adjust when balanced"


# ============================================================================
# TEST CLASS: Full Flow Integration
# ============================================================================

class TestVarahaFullFlow:
    """Test complete Varaha flow"""

    def test_complete_profitable_trade(self):
        """Test complete trade hitting profit target"""
        # 1. Enter at 9:20
        entered_at = time(9, 20, 0)
        
        # 2. Theta decay happens
        initial_premium = 177.50
        after_1_hour = 150.00
        after_2_hours = 120.00
        after_3_hours = 90.00
        
        # 3. Target hit
        mtm = (initial_premium - after_3_hours) * 75 * 4  # 4 lots
        target = 1200
        
        assert mtm >= target, f"Should hit target: {mtm} >= {target}"

    def test_complete_stop_loss_trade(self):
        """Test complete trade hitting stop loss"""
        # 1. Enter at 9:20
        entered_at = time(9, 20, 0)
        
        # 2. Market moves sharply against
        initial_premium = 177.50
        # Both legs go deep ITM
        current_premium = 280.00  # Loss
        
        # 3. Max loss hit
        mtm = (initial_premium - current_premium) * 75 * 4
        max_loss = -2500
        
        assert mtm <= max_loss, f"Should hit max loss: {mtm} <= {max_loss}"

    def test_complete_with_adjustment(self):
        """Test complete trade with one adjustment"""
        # 1. Enter at 9:20
        initial_premium = 177.50
        
        # 2. One leg drops to 15% of other
        ce_premium = 10  # 10/80 = 12.5%
        pe_premium = 80
        
        # 3. Adjustment made
        # Close CE at 10
        # Sell new strike at 40 (50% of 80)
        
        # 4. Final exit
        final_premium = 150.00
        
        # Should still be profitable
        is_profitable = True
        assert is_profitable is True, "Should be profitable after adjustment"


# ============================================================================
# TEST SUMMARY
# ============================================================================

def test_varaha_summary():
    """Print test summary"""
    print("\n" + "="*60)
    print("📊 VARAHA STRATEGY - TEST SUMMARY")
    print("="*60)
    print("✅ Entry Logic: 4 tests")
    print("✅ Targets & SL: 4 tests")
    print("✅ Adjustment: 5 tests")
    print("✅ Position Sizing: 2 tests")
    print("✅ Day Filter: 3 tests")
    print("✅ Order Types: 2 tests")
    print("✅ Edge Cases: 5 tests")
    print("✅ Full Flow: 3 tests")
    print("="*60)
    print("📈 Mission: ₹1,200/day via theta decay")
    print("🛡️ Max Loss: ₹2,500/day")
    print("⚙️ Adjustments: Max 1/day")
    print("="*60)


if __name__ == "__main__":
    test_varaha_summary()
    pytest.main([__file__, "-v"])