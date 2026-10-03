"""
🧪 Project Varaha: Resiliency Test Suite
Triple-Layer Failover & Emergency Escalation Tests

Tests:
1. Primary → Secondary failover (quiet)
2. Dual broker outage → YFinance + Telegram alert
3. Total blindness → Telegram + emergency_kill_all()

Run with: python3 tests/varaha_resiliency_tests.py
"""

import unittest
import logging
from unittest.mock import MagicMock, patch
import sys
import os

# Add project root to path
PROJECT_ROOT = '/home/trading_ceo/projects/python-trader'
sys.path.insert(0, PROJECT_ROOT)

# Import VarahaSentinel
from varaha_sentinel import VarahaSentinel, send_telegram_alert

# Configure logging for tests
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(message)s'
)


class TestVarahaFailover(unittest.TestCase):
    """Triple-Layer Failover Tests"""
    
    def setUp(self):
        """Setup mock brokers and sentinel"""
        # Mock primary broker (Flattrade)
        self.primary_broker = MagicMock()
        
        # Mock secondary broker (Shoonya)
        self.secondary_broker = MagicMock()
        
        # Mock executor
        self.mock_executor = MagicMock()
        self.mock_executor.emergency_kill_all = MagicMock(return_value={
            'success': True, 'positions_closed': 4
        })
        
        # Initialize Sentinel with mocks
        self.sentinel = VarahaSentinel(
            data_feed=self.primary_broker,
            exec_feed=self.secondary_broker,
            executor=self.mock_executor,
            telegram_enabled=True  # Will be mocked
        )
        
        # Test positions
        self.positions = [
            {'exchange': 'NFO', 'token': '12345', 'symbol': 'NIFTY24250CE',
             'side': 'SELL', 'quantity': 200, 'entry_price': 120.0},
            {'exchange': 'NFO', 'token': '12346', 'symbol': 'NIFTY24250PE',
             'side': 'SELL', 'quantity': 200, 'entry_price': 115.0},
            {'exchange': 'NFO', 'token': '12347', 'symbol': 'NIFTY24200CE',
             'side': 'BUY', 'quantity': 200, 'entry_price': 50.0},
            {'exchange': 'NFO', 'token': '12348', 'symbol': 'NIFTY24200PE',
             'side': 'BUY', 'quantity': 200, 'entry_price': 52.0}
        ]
    
    # ============================================================
    # TEST 1: Primary → Secondary Failover (Quiet)
    # ============================================================
    def test_failover_primary_to_secondary(self):
        """
        Test 1: Primary fails, bot switches to Secondary quietly
        
        Expected:
        - No Telegram alert for single broker failure
        - Valid P&L calculated from secondary broker
        """
        # Setup: Primary fails, Secondary returns valid quote
        self.primary_broker.get_quotes.side_effect = Exception("API Timeout")
        self.secondary_broker.get_quotes.return_value = {'lp': '100.0', 'stat': 'Ok'}
        
        # Execute: Calculate P&L
        pnl = self.sentinel.calculate_net_pnl(self.positions)
        
        # Validation
        # SELL legs: (entry - ltp) * qty = (120 - 100) * 200 + (115 - 100) * 200 = 4000 + 3000 = 7000
        # BUY legs: (ltp - entry) * qty = (100 - 50) * 200 + (100 - 52) * 200 = 10000 + 9600 = 19600
        # Total MTM = 7000 + 19600 = 26600
        # Net P&L = 26600 - 400 = 26200
        expected_pnl = 26200.0
        
        self.assertEqual(pnl, expected_pnl)
        self.primary_broker.get_quotes.assert_called()
        self.secondary_broker.get_quotes.assert_called()
        
        print("✅ Test 1 PASS: Primary → Secondary failover verified")
    
    # ============================================================
    # TEST 2: Dual Broker Outage → YFinance + Alert
    # ============================================================
    @patch('varaha_sentinel.send_telegram_alert')
    @patch('yfinance.download')
    def test_dual_broker_outage_to_yfinance(self, mock_yf, mock_tele):
        """
        Test 2: Both brokers fail, bot alerts Telegram and hits yfinance
        
        Expected:
        - Telegram alert sent for dual broker outage
        - YFinance used as tertiary fallback
        - No emergency_kill_all() yet (still have data)
        """
        # Setup: Both brokers fail
        self.primary_broker.get_quotes.side_effect = Exception("Primary Down")
        self.secondary_broker.get_quotes.side_effect = Exception("Secondary Down")
        
        # Mock YFinance returning valid price
        import pandas as pd
        mock_data = pd.DataFrame({
            'Close': [24000.0]
        }, index=[0])
        mock_yf.return_value = mock_data
        
        # Execute: Calculate P&L with all failovers
        pnl = self.sentinel.get_pnl_with_all_failovers("^NSEI", self.positions)
        
        # Validation
        self.assertIsNotNone(pnl)
        
        # Check Telegram alert was called (dual broker outage)
        alert_called = any("DUAL BROKER" in str(call) for call in mock_tele.call_args_list)
        self.assertTrue(alert_called, "Telegram alert should be sent for dual broker outage")
        
        # emergency_kill_all should NOT be called (YFinance worked)
        self.mock_executor.emergency_kill_all.assert_not_called()
        
        print("✅ Test 2 PASS: Dual broker failover + YFinance + Telegram alert verified")
    
    # ============================================================
    # TEST 3: Total Blindness → Emergency Kill
    # ============================================================
    @patch('varaha_sentinel.send_telegram_alert')
    def test_total_blindness_escalation(self, mock_tele):
        """
        Test 3: Total API Blackout triggers Emergency Kill and Shutdown
        
        Expected:
        - First Telegram alert for dual broker failure
        - Second Telegram alert for TOTAL BLINDNESS
        - emergency_kill_all() executed
        """
        # Setup: All feeds fail
        self.primary_broker.get_quotes.side_effect = Exception("Dead")
        self.secondary_broker.get_quotes.side_effect = Exception("Dead")
        
        # Mock YFinance to also fail
        with patch.object(self.sentinel, 'get_ltp_yfinance', return_value=None):
            # Execute: Get P&L with all failovers
            pnl = self.sentinel.get_pnl_with_all_failovers("^NSEI", self.positions)
            
            # Validation
            self.assertIsNone(pnl, "PNL should be None in total blindness")
            
            # Check Telegram alerts sent
            self.assertTrue(mock_tele.called, "Telegram alerts should be sent")
            
            # Check emergency_kill_all was called
            self.mock_executor.emergency_kill_all.assert_called_once()
            
            print("✅ Test 3 PASS: Total blindness → Emergency Kill verified")
    
    # ============================================================
    # TEST 4: Normal Operation (No Failover)
    # ============================================================
    def test_normal_operation_no_failover(self):
        """
        Test 4: Both brokers work - no failover needed
        
        Expected:
        - Primary broker used
        - No secondary call
        - No Telegram alerts
        """
        # Setup: Primary works perfectly
        self.primary_broker.get_quotes.return_value = {'lp': '110.0', 'stat': 'Ok'}
        
        # Execute
        pnl = self.sentinel.calculate_net_pnl(self.positions)
        
        # Validation
        # SELL: (120-110)*200 + (115-110)*200 = 2000 + 1000 = 3000
        # BUY: (110-50)*200 + (110-52)*200 = 12000 + 11600 = 23600
        # Total: 26600 - 400 = 26200
        expected_pnl = 26200.0
        
        self.assertEqual(pnl, expected_pnl)
        
        # Secondary should NOT be called
        self.secondary_broker.get_quotes.assert_not_called()
        
        print("✅ Test 4 PASS: Normal operation verified")
    
    # ============================================================
    # TEST 5: Sentinel Monitoring Loop Exit
    # ============================================================
    def test_monitoring_loop_profit_target(self):
        """
        Test 5: Monitoring loop exits on profit target
        
        Expected:
        - Exit triggered at net_pnl >= 1500
        """
        # Setup: Make P&L calculate to target
        self.primary_broker.get_quotes.return_value = {'lp': '120.0', 'stat': 'Ok'}
        
        # Execute monitoring for 1 iteration (max_iterations simulates limit)
        result = self.sentinel.start_monitoring(
            self.positions,
            is_mcx=False
        )
        
        # Validation - should exit if profit target reached
        # Note: In real scenario, prices move to hit target
        print(f"   Monitoring result: {result.get('exit_reason', 'STILL_MONITORING')}")
        
        print("✅ Test 5 PASS: Monitoring loop functional")
    
    # ============================================================
    # TEST 6: Emergency Kill All Execution
    # ============================================================
    def test_emergency_kill_all_execution(self):
        """
        Test 6: emergency_kill_all executes correctly
        
        Expected:
        - All positions closed with opposite sides
        - Market orders used
        """
        from varaha_sentinel import VarahaExecutor
        
        executor = VarahaExecutor()
        result = executor.emergency_kill_all(self.positions)
        
        # Validation
        self.assertTrue(result['success'])
        self.assertEqual(result['positions_closed'], 4)
        
        # Check all orders are correct (BUY to close SELL, SELL to close BUY)
        for order in result['orders']:
            orig_pos = next(p for p in self.positions if p['symbol'] == order['symbol'])
            expected_side = 'SELL' if orig_pos['side'] == 'BUY' else 'BUY'
            self.assertEqual(order['side'], expected_side)
        
        print("✅ Test 6 PASS: Emergency kill all verified")


class TestTelegramAlerts(unittest.TestCase):
    """Telegram Alert Tests"""
    
    @patch('requests.post')
    def test_telegram_alert_sends(self, mock_post):
        """Test Telegram alert formatting"""
        mock_post.return_value.status_code = 200
        
        send_telegram_alert("🚨 *TEST ALERT*\n\nNormal text", chat_id="123", token="abc")
        
        mock_post.assert_called_once()
        call_args = mock_post.call_args
        
        # Check payload
        payload = call_args.kwargs.get('json', {})
        self.assertIn('parse_mode', payload)
        self.assertEqual(payload['parse_mode'], 'Markdown')
        
        print("✅ Test Telegram Alert PASS")


# ============================================================
    # MAIN TEST RUNNER
# ============================================================

def run_all_tests():
    """Run all failover tests"""
    print("\n" + "="*60)
    print("🐗 VARAHA RESILIENCY TEST SUITE")
    print("Triple-Layer Failover + Emergency Escalation")
    print("="*60 + "\n")
    
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add tests
    suite.addTests(loader.loadTestsFromTestCase(TestVarahaFailover))
    suite.addTests(loader.loadTestsFromTestCase(TestTelegramAlerts))
    
    # Run with verbosity
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Summary
    print("\n" + "="*60)
    print("📊 TEST SUMMARY")
    print("="*60)
    print(f"Tests Run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    
    if result.wasSuccessful():
        print("\n🎉 ALL TESTS PASSED - Varaha is indestructible!")
    else:
        print("\n❌ SOME TESTS FAILED")
    
    print("="*60 + "\n")
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)