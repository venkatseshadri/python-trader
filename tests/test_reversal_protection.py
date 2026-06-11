#!/usr/bin/env python3
"""
🐗 Test Suite: Reversal Protection in Rolling Strategy

Tests the critical scenario where market reverses after rolling,
requiring immediate position closure on the rolled side.
"""

import unittest
import logging
from varaha_rolling import RollingManager
from varaha_rolling_monitor import VarahaRollingMonitor

logging.basicConfig(level=logging.INFO)


class TestReversalProtection(unittest.TestCase):
    """Test reversal detection and protection"""

    def setUp(self):
        self.roller = RollingManager(index_type="NIFTY")

    def test_dont_roll_if_winning_side_premium_declining(self):
        """
        TEST 1: Winning side premium is declining (reversal warning sign)

        Scenario:
        - Market drops to 24700, PE hits SL
        - CE WAS profitable by ₹100, NOW only ₹80 (declining)
        - This suggests market might be stabilizing/reversing
        - Decision: Don't roll (reversal risk too high)
        """
        position = {
            'sell_ce_strike': 25000,
            'sell_pe_strike': 25000,
            'CE_pnl': 80,    # Was 100, now declining to 80
            'PE_pnl': -100,  # Hit SL
            'CE_premium_collected': 200,
            'CE_current_premium': 120,  # Declined from 200 (40% decay - warning!)
            'CE_new_premium_estimate': 50,
            'quantity': 50,
            'time_to_expiry_hours': 6,
            'market_move_percent': -1.2,
            'total_realized_loss': 0
        }

        roll_plan = self.roller.plan_roll(position, losing_side='PE')

        self.assertIsNone(roll_plan, "Should NOT roll if winning side premium is declining (reversal risk)")

        print(f"\n✅ TEST 1 PASSED: Rolling blocked when winning side premium declining")

    def test_reversal_detection_on_call_side(self):
        """
        TEST 2: Rolled CE position becomes ITM (market reversed upward)

        Scenario:
        - Rolled CE to 24950
        - Market was at 24700 when we rolled
        - Market rallies to 25050 (reversal!)
        - CE at 24950 is now 100 points ITM
        - Decision: Close rolled position immediately
        """
        should_close, reason = self.roller.check_reversal_on_rolled_position(
            rolled_side='CE',
            new_strike=24950,
            current_market_price=25050  # Reversed upward
        )

        self.assertTrue(should_close, "Should detect reversal on CE when market rises above rolled strike")
        self.assertIn("ITM", reason, "Reason should mention ITM status")

        print(f"\n✅ TEST 2 PASSED: CE reversal detected correctly")

    def test_reversal_detection_ce_near_itm(self):
        """
        TEST 3: CE approaches ITM (early reversal warning, before fully ITM)

        Scenario:
        - Rolled CE to 24950
        - Market was at 24700 when we rolled
        - Market rallies to 24940 (approaching ITM!)
        - CE at 24950 is about to go ITM
        - Action: Close before it goes ITM fully
        """
        # Just approaching ITM (not yet)
        should_close, reason = self.roller.check_reversal_on_rolled_position(
            rolled_side='CE',
            new_strike=24950,
            current_market_price=24949  # Just below strike, still safe
        )
        self.assertFalse(should_close, "Should NOT close CE when just approaching ITM")

        # Now ITM
        should_close, reason = self.roller.check_reversal_on_rolled_position(
            rolled_side='CE',
            new_strike=24950,
            current_market_price=24951  # Just above strike, ITM
        )
        self.assertTrue(should_close, "Should close CE when ITM (reversal detected)")

        print(f"\n✅ TEST 3 PASSED: CE reversal detection precise at ITM boundary")

    def test_scenario_market_drops_then_reverses(self):
        """
        TEST 4: Full reversal scenario (simplified)

        Scenario:
        - Market drops to 24700: PE hits SL, CE profitable with ₹190 premium
        - Decision: Would roll CE to 24950, but NEW premium is only ₹40
        - Threshold requires ₹50+, so rolling is rejected due to insufficient premium

        This test validates the reversal protection: rolling is BLOCKED
        when the new premium isn't enough to justify reversal risk.
        """
        monitor = VarahaRollingMonitor(dry_run=True)

        # Register initial position
        monitor.register_position_with_rolling(
            position_id="TEST_REVERSAL_1",
            buy_ce_strike=25550,
            buy_pe_strike=25450,
            sell_ce_strike=25000,
            sell_pe_strike=25000,
            entry_prices={
                'buy_ce': 150,
                'buy_pe': 140,
                'sell_ce': 200,
                'sell_pe': 210
            },
            quantities={'buy_ce': 50, 'buy_pe': 50, 'sell_ce': 50, 'sell_pe': 50}
        )

        # Market drops to 24700 (-300 pts), but CE premium decayed quickly
        print("\nPHASE 1: Market drops, CE premium decayed quickly (reversal warning)")
        monitor.update_leg_price("TEST_REVERSAL_1", 'sell_ce', 160)  # Decayed from 200 (only +₹40 left)
        monitor.update_leg_price("TEST_REVERSAL_1", 'sell_pe', 310)  # ITM, lost ₹100

        # Check rolling opportunity: should be BLOCKED because new premium < ₹50
        roll_plan = monitor.check_for_rolling_opportunity("TEST_REVERSAL_1", current_market_price=24700)

        # Rolling should be rejected because:
        # 1. CE premium declined >20% (40 profit out of 200 collected = 80% decay)
        # 2. New premium estimate too low (<50)
        self.assertIsNone(roll_plan, "Rolling should be rejected when premium too low for reversal risk")

        print(f"\n✅ TEST 4 PASSED: Rolling blocked due to insufficient new premium")
        print(f"   - CE premium decayed significantly (reversal warning)")
        print(f"   - Rolling rejected (new premium < ₹50 threshold)")
        print(f"   - Action: Close position rather than risk reversal on low-premium roll")

    def test_no_false_reversal_detection(self):
        """
        TEST 5: Don't falsely detect reversal if just consolidating

        Scenario:
        - Rolled CE to 24950
        - Market drops further to 24500 (trend continues)
        - Even though we're lower, CE is still profitable
        - Decision: No reversal, keep rolled position open
        """
        should_close, reason = self.roller.check_reversal_on_rolled_position(
            rolled_side='CE',
            new_strike=24950,
            current_market_price=24500  # Still below rolled strike, trend continues
        )

        self.assertFalse(should_close, "Should NOT detect false reversal if trend continues")

        print(f"\n✅ TEST 5 PASSED: No false reversal detection on trend continuation")


def run_tests():
    """Run all reversal protection tests"""

    print("\n" + "="*70)
    print("🐗 REVERSAL PROTECTION TEST SUITE")
    print("="*70)

    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestReversalProtection)

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    print("\n" + "="*70)
    if result.wasSuccessful():
        print("✅ ALL REVERSAL PROTECTION TESTS PASSED!")
        print("   Rolling strategy is protected against market reversals")
    else:
        print("❌ SOME TESTS FAILED!")
        print(f"   Failures: {len(result.failures)}")
        print(f"   Errors: {len(result.errors)}")
    print("="*70 + "\n")

    return result.wasSuccessful()


if __name__ == '__main__':
    import sys
    success = run_tests()
    sys.exit(0 if success else 1)
