#!/usr/bin/env python3
"""
🐗 Test Suite: Varaha Rolling Strategy

Tests for the defensive rolling mechanism:
When one side hits SL, roll the WINNING side to a closer strike
to collect additional premium and offset losses.
"""

import unittest
import logging
from varaha_rolling import RollingManager

logging.basicConfig(level=logging.INFO)


class TestRollingStrategy(unittest.TestCase):
    """Test rolling mechanics"""

    def setUp(self):
        self.roller = RollingManager(index_type="NIFTY")

    def test_roll_when_pe_hits_sl_ce_still_profitable(self):
        """
        TEST 1: PE hits SL, CE is profitable → Roll CE to closer strike

        Scenario:
        - Market drops from 25000 to 24700 (-300 points)
        - PE at 25000 hits SL (loses ₹100)
        - CE at 25000 still has most of its premium (₹180/₹200 remaining)
        - Action: Roll CE from 25000 to 24900 to capture more decay
        """
        position = {
            'sell_ce_strike': 25000,
            'sell_pe_strike': 25000,
            'CE_pnl': 180,    # Profitable
            'PE_pnl': -100,   # Hit SL
            'CE_premium_collected': 200,
            'CE_current_premium': 180,  # 90% remaining
            'CE_new_premium_estimate': 50,
            'quantity': 50,
            'time_to_expiry_hours': 6,
            'market_move_percent': -1.2,
            'total_realized_loss': 0
        }

        roll_plan = self.roller.plan_roll(position, losing_side='PE')

        self.assertIsNotNone(roll_plan, "Should recommend rolling CE when PE hits SL")
        self.assertEqual(roll_plan['rolled_side'], 'CE', "Should roll the profitable CE side")
        self.assertEqual(roll_plan['old_strike'], 25000, "Old CE strike should be 25000")
        self.assertEqual(roll_plan['new_strike'], 24950, "New CE strike should be 50 points closer")
        self.assertEqual(len(roll_plan['steps']), 3, "Should have 3 steps: close CE, open new CE, close PE")

        print(f"\n✅ TEST 1 PASSED: {roll_plan['rolled_side']} rolled from {roll_plan['old_strike']} to {roll_plan['new_strike']}")

    def test_dont_roll_if_winning_side_decayed_too_much(self):
        """
        TEST 2: PE hits SL, but CE has decayed >30% → Don't roll, close position

        Scenario:
        - Market has moved significantly against CE
        - CE premium has decayed from ₹200 to ₹100 (50% decay - exceeds 30% threshold)
        - PE hits SL
        - Action: Close both sides, don't roll
        """
        position = {
            'sell_ce_strike': 25000,
            'sell_pe_strike': 25000,
            'CE_pnl': 50,     # Smaller profit due to decay
            'PE_pnl': -100,   # Hit SL
            'CE_premium_collected': 200,
            'CE_current_premium': 100,  # Only 50% remaining (>30% decay)
            'CE_new_premium_estimate': 30,
            'quantity': 50,
            'time_to_expiry_hours': 6,
            'market_move_percent': -1.2,
            'total_realized_loss': 0
        }

        roll_plan = self.roller.plan_roll(position, losing_side='PE')

        self.assertIsNone(roll_plan, "Should NOT recommend rolling if winning side decayed >30%")

        print(f"\n✅ TEST 2 PASSED: Rolling blocked when premium decay exceeds 30%")

    def test_dont_roll_near_expiry(self):
        """
        TEST 3: PE hits SL, but only 1 hour to expiry → Don't roll

        Scenario:
        - Time to expiry: < 2 hours
        - Rolling doesn't have enough time to decay additional premium
        - Action: Close position instead
        """
        position = {
            'sell_ce_strike': 25000,
            'sell_pe_strike': 25000,
            'CE_pnl': 180,
            'PE_pnl': -100,
            'CE_premium_collected': 200,
            'CE_current_premium': 180,
            'CE_new_premium_estimate': 50,
            'quantity': 50,
            'time_to_expiry_hours': 1,  # Too close to expiry
            'market_move_percent': -1.2,
            'total_realized_loss': 0
        }

        roll_plan = self.roller.plan_roll(position, losing_side='PE')

        self.assertIsNone(roll_plan, "Should NOT recommend rolling near expiry")

        print(f"\n✅ TEST 3 PASSED: Rolling blocked near expiry")

    def test_dont_roll_if_too_much_loss_already_realized(self):
        """
        TEST 4: PE hits SL, but already realized ₹500 loss → Don't roll more

        Scenario:
        - Previous rolls or trades have already realized ₹500 loss
        - Max realized loss threshold is ₹500
        - Action: Stop rolling, close position
        """
        position = {
            'sell_ce_strike': 25000,
            'sell_pe_strike': 25000,
            'CE_pnl': 180,
            'PE_pnl': -100,
            'CE_premium_collected': 200,
            'CE_current_premium': 180,
            'CE_new_premium_estimate': 50,
            'quantity': 50,
            'time_to_expiry_hours': 6,
            'market_move_percent': -1.2,
            'total_realized_loss': 500  # At max threshold
        }

        roll_plan = self.roller.plan_roll(position, losing_side='PE')

        self.assertIsNone(roll_plan, "Should NOT recommend rolling if realized loss ≥ max")

        print(f"\n✅ TEST 4 PASSED: Rolling blocked at max realized loss threshold")

    def test_roll_distance_calculation(self):
        """
        TEST 5: Roll distance calculation

        NIFTY uses 50-point strikes, so rolling down PE should be +50 points
        """
        position = {
            'sell_ce_strike': 25000,
            'sell_pe_strike': 25000,
            'CE_pnl': 180,
            'PE_pnl': -100,
            'CE_premium_collected': 200,
            'CE_current_premium': 180,
            'CE_new_premium_estimate': 50,
            'quantity': 50,
            'time_to_expiry_hours': 6,
            'market_move_percent': -1.2,
            'total_realized_loss': 0
        }

        roll_plan = self.roller.plan_roll(position, losing_side='PE')

        # For CE (call side, moves down), new strike = old - 50
        self.assertEqual(
            roll_plan['new_strike'],
            roll_plan['old_strike'] - 50,
            "Call side should move 50 points closer (down)"
        )

        print(f"\n✅ TEST 5 PASSED: Roll distance = 50 points (NIFTY strike width)")

    def test_sensex_roll_distance(self):
        """
        TEST 6: SENSEX rolling (100-point strikes)

        SENSEX uses 100-point strikes, so roll distance should be 100 points
        """
        roller_sensex = RollingManager(index_type="SENSEX")

        position = {
            'sell_ce_strike': 75000,
            'sell_pe_strike': 75000,
            'CE_pnl': 180,
            'PE_pnl': -100,
            'CE_premium_collected': 200,
            'CE_current_premium': 180,
            'CE_new_premium_estimate': 50,
            'quantity': 50,
            'time_to_expiry_hours': 6,
            'market_move_percent': -1.2,
            'total_realized_loss': 0
        }

        roll_plan = roller_sensex.plan_roll(position, losing_side='PE')

        # For SENSEX, roll distance should be 100 points
        self.assertEqual(
            roll_plan['new_strike'],
            roll_plan['old_strike'] - 100,
            "SENSEX: Call side should move 100 points closer (down)"
        )

        print(f"\n✅ TEST 6 PASSED: SENSEX roll distance = 100 points")

    def test_rolling_history_tracking(self):
        """
        TEST 7: Rolling history is tracked correctly
        """
        position = {
            'sell_ce_strike': 25000,
            'sell_pe_strike': 25000,
            'CE_pnl': 180,
            'PE_pnl': -100,
            'CE_premium_collected': 200,
            'CE_current_premium': 180,
            'CE_new_premium_estimate': 50,
            'quantity': 50,
            'time_to_expiry_hours': 6,
            'market_move_percent': -1.2,
            'total_realized_loss': 0
        }

        roll_plan = self.roller.plan_roll(position, losing_side='PE')
        self.roller.record_roll(roll_plan, actual_premium_new=50)

        summary = self.roller.get_rolling_summary()
        self.assertEqual(summary['total_rolls'], 1, "Should have 1 roll recorded")
        self.assertEqual(summary['rolls_by_side']['CE'], 1, "Should have 1 CE roll")

        print(f"\n✅ TEST 7 PASSED: Rolling history tracked correctly")

    def test_roll_purpose_clarity(self):
        """
        TEST 8: Rolling plan clearly states its purpose

        The plan should explain: rolling the WINNING side to offset LOSING side's SL
        """
        position = {
            'sell_ce_strike': 25000,
            'sell_pe_strike': 25000,
            'CE_pnl': 180,
            'PE_pnl': -100,
            'CE_premium_collected': 200,
            'CE_current_premium': 180,
            'CE_new_premium_estimate': 50,
            'quantity': 50,
            'time_to_expiry_hours': 6,
            'market_move_percent': -1.2,
            'total_realized_loss': 0
        }

        roll_plan = self.roller.plan_roll(position, losing_side='PE')

        self.assertIn(
            'offset',
            roll_plan['purpose'].lower(),
            "Purpose should mention offsetting the losing side's SL"
        )
        self.assertEqual(
            roll_plan['losing_side'],
            'PE',
            "Should track which side hit SL"
        )
        self.assertEqual(
            roll_plan['rolled_side'],
            'CE',
            "Should track which side is being rolled (the winning one)"
        )

        print(f"\n✅ TEST 8 PASSED: Rolling plan purpose is clear")


def run_tests():
    """Run all rolling strategy tests"""

    print("\n" + "="*70)
    print("🐗 VARAHA ROLLING STRATEGY TEST SUITE")
    print("="*70)

    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestRollingStrategy)

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    print("\n" + "="*70)
    if result.wasSuccessful():
        print("✅ ALL ROLLING STRATEGY TESTS PASSED!")
        print("   Defensive rolling mechanism is working correctly")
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
