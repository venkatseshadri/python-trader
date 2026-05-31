"""
🐗 Project Varaha: Phase 4 – Monitoring & Exit Engine
Live P&L Tracking and Exit Management

Phase 4: Monitor Net P&L and trigger exit conditions
- Profit Target: +₹1,500 net
- Stop Loss: -₹2,200 net
- Time Exit: 15:05 PM (EOD)
"""

import time
import logging
from datetime import datetime, time as dt_time


class VarahaMonitor:
    """Monitors open positions and triggers exits based on P&L thresholds"""
    
    def __init__(self, api_instance=None, executor_instance=None):
        self.api = api_instance
        self.executor = executor_instance
        
        # Exit thresholds
        self.net_target = 1500      # Exit when net profit >= ₹1,500
        self.max_loss = -2200       # Exit when net loss <= -₹2,200
        self.cost_buffer = 400      # Brokerage, STT, and slippage buffer
        self.eod_exit_time = dt_time(15, 5)  # 3:05 PM
        
        # Monitoring state
        self.is_monitoring = False
        self.mtm_history = []  # For debugging/analysis
        
    def calculate_leg_pnl(self, position: dict, current_ltp: float) -> float:
        """
        Calculate P&L for a single leg
        
        For BUY legs: (LTP - Entry) * Qty
        For SELL legs: (Entry - LTP) * Qty
        """
        entry = position['entry_price']
        qty = position['quantity']
        
        if position['side'] == 'BUY':
            pnl = (current_ltp - entry) * qty
        else:  # SELL
            pnl = (entry - current_ltp) * qty
            
        return pnl
    
    def get_total_mtm(self, open_positions: list, fake_ltp: dict = None) -> float:
        """
        Calculate total unrealized P&L for all open positions
        
        Args:
            open_positions: List of position dicts with side, entry_price, quantity, token, exchange
            fake_ltp: Optional dict for testing {token: ltp}
            
        Returns:
            Total MTM in rupees
        """
        total_pnl = 0.0
        
        for pos in open_positions:
            token = pos.get('token')
            exchange = pos.get('exchange', 'NFO')
            
            # Use fake LTP for testing, or fetch real quote
            if fake_ltp and token in fake_ltp:
                ltp = fake_ltp[token]
            else:
                try:
                    if self.api:
                        quote = self.api.get_quotes(exchange, token)
                        ltp = float(quote.get('lp', 0))
                    else:
                        ltp = pos.get('current_price', pos['entry_price'])
                except Exception as e:
                    logging.warning(f"Failed to get quote for {token}: {e}")
                    ltp = pos.get('current_price', pos['entry_price'])
            
            leg_pnl = self.calculate_leg_pnl(pos, ltp)
            total_pnl += leg_pnl
            
        return total_pnl
    
    def get_net_pnl(self, mtm: float) -> float:
        """Calculate net P&L after cost buffer"""
        return mtm - self.cost_buffer
    
    def check_exit_conditions(self, net_pnl: float, current_time: dt_time = None) -> dict:
        """
        Check all exit conditions
        
        Returns:
            dict with trigger (if any) and reason
        """
        # Use current time if not provided
        if current_time is None:
            now = datetime.now()
            current_time = now.time()
        
        # Check profit target
        if net_pnl >= self.net_target:
            return {
                'trigger': True,
                'reason': 'PROFIT_TARGET',
                'exit_price': net_pnl,
                'message': f"🎯 Target Reached: Net P&L ₹{net_pnl:.2f}"
            }
        
        # Check stop loss
        if net_pnl <= self.max_loss:
            return {
                'trigger': True,
                'reason': 'STOP_LOSS',
                'exit_price': net_pnl,
                'message': f"🛡️ Stop Loss Hit: Net P&L ₹{net_pnl:.2f}"
            }
        
        # Check EOD time
        if current_time >= self.eod_exit_time:
            return {
                'trigger': True,
                'reason': 'EOD_EXIT',
                'exit_price': net_pnl,
                'message': f"🌅 EOD Exit: Time {current_time.strftime('%H:%M')}"
            }
        
        return {
            'trigger': False,
            'reason': 'MONITORING',
            'exit_price': net_pnl,
            'message': f"Monitoring... Net P&L: ₹{net_pnl:.2f}"
        }
    
    def start_monitoring(self, open_positions: list, fake_time: dt_time = None,
                        fake_ltp: dict = None, max_iterations: int = None) -> dict:
        """
        Main monitoring loop
        
        Args:
            open_positions: List of position dicts
            fake_time: For testing - override current time
            fake_ltp: For testing - override LTP values
            max_iterations: For testing - max loop iterations (None = infinite)
            
        Returns:
            dict with exit result
        """
        self.is_monitoring = True
        iteration = 0
        
        print(f"\n{'='*60}")
        print(f"🐗 VARAHA MONITOR - PHASE 4")
        print(f"{'='*60}")
        print(f"Target: +₹{self.net_target} | Stop: -₹{abs(self.max_loss)}")
        print(f"Cost Buffer: ₹{self.cost_buffer} | EOD Time: {self.eod_exit_time}")
        print(f"{'='*60}\n")
        
        while self.is_monitoring:
            iteration += 1
            
            # Get current time (real or fake for testing)
            if fake_time:
                current_time = fake_time
            else:
                current_time = datetime.now().time()
            
            # Calculate MTM and Net P&L
            mtm = self.get_total_mtm(open_positions, fake_ltp)
            net_pnl = self.get_net_pnl(mtm)
            
            # Record for history
            self.mtm_history.append({
                'iteration': iteration,
                'time': current_time.strftime("%H:%M:%S"),
                'mtm': mtm,
                'net_pnl': net_pnl
            })
            
            # Display current status
            status = f"🔄 [{iteration:02d}] {current_time.strftime('%H:%M:%S')} | MTM: ₹{mtm:+.2f} | Net: ₹{net_pnl:+.2f}"
            print(status, end='\r')
            
            # Check exit conditions
            exit_check = self.check_exit_conditions(net_pnl, current_time)
            
            if exit_check['trigger']:
                print(f"\n\n{'='*60}")
                print(f"🚨 EXIT TRIGGERED: {exit_check['reason']}")
                print(f"💰 Net P&L: ₹{net_pnl:.2f}")
                print(f"{'='*60}\n")
                
                # Execute exit (close all positions)
                if self.executor:
                    close_result = self.executor.close_all_positions(open_positions)
                else:
                    close_result = self._simulate_close(open_positions)
                
                self.is_monitoring = False
                
                return {
                    'success': True,
                    'exit_reason': exit_check['reason'],
                    'net_pnl': net_pnl,
                    'mtm': mtm,
                    'iterations': iteration,
                    'close_result': close_result
                }
            
            # Sleep between checks (2 seconds)
            time.sleep(2)
            
            # Exit if max iterations reached (for testing)
            if max_iterations and iteration >= max_iterations:
                logging.info(f"Test complete: max iterations {max_iterations} reached")
                self.is_monitoring = False
                return {
                    'success': False,
                    'exit_reason': 'MAX_ITERATIONS',
                    'net_pnl': net_pnl,
                    'mtm': mtm,
                    'iterations': iteration
                }
        
        return {'success': False, 'exit_reason': 'STOPPED', 'iterations': iteration}
    
    def _simulate_close(self, open_positions: list) -> dict:
        """Simulate position close for testing"""
        print(f"\n📌 SIMULATING POSITION CLOSE")
        print("-" * 40)
        
        for pos in open_positions:
            print(f"   Close: {pos['side']} {pos['symbol']} @ market")
        
        print("-" * 40)
        print("✅ All positions closed (SIMULATED)\n")
        
        return {'simulated': True, 'positions_closed': len(open_positions)}
    
    def print_mtm_history(self):
        """Print MTM history for analysis"""
        if not self.mtm_history:
            print("No monitoring history available")
            return
            
        print(f"\n{'='*60}")
        print(f"🐗 MTM HISTORY")
        print(f"{'='*60}")
        print(f"{'Iter':<6} {'Time':<10} {'MTM':<15} {'Net P&L':<15}")
        print("-" * 60)
        
        for entry in self.mtm_history:
            print(f"{entry['iteration']:<6} {entry['time']:<10} ₹{entry['mtm']:+12.2f} ₹{entry['net_pnl']:+12.2f}")
        
        print(f"{'='*60}\n")


# ============================================================
# PHASE 4 SAFETY TESTS
# ============================================================

def test_4_1_mtm_calculation():
    """
    Test 4.1: MTM Calculation
    Feed fake LTP where total profit is ₹2,000
    Net P&L should be ₹1,600 (2000 - 400) → triggers exit
    """
    print("\n" + "="*60)
    print("🧪 TEST 4.1: MTM CALCULATION")
    print("="*60)
    
    # Create monitor
    monitor = VarahaMonitor(api_instance=None, executor_instance=None)
    
    # Open positions with entry prices
    positions = [
        {'side': 'SELL', 'symbol': 'NIFTY24250CE', 'token': '12345', 
         'entry_price': 125.0, 'quantity': 200, 'exchange': 'NFO'},
        {'side': 'SELL', 'symbol': 'NIFTY24250PE', 'token': '12346',
         'entry_price': 118.0, 'quantity': 200, 'exchange': 'NFO'},
        {'side': 'BUY', 'symbol': 'NIFTY24230CE', 'token': '12347',
         'entry_price': 48.0, 'quantity': 200, 'exchange': 'NFO'},
        {'side': 'BUY', 'symbol': 'NIFTY24230PE', 'token': '12348',
         'entry_price': 52.0, 'quantity': 200, 'exchange': 'NFO'}
    ]
    
    # Fake LTP: Prices moved in our favor
    # Sell CE: 125 → 115 (-10 * 200 = +2000)
    # Sell PE: 118 → 108 (-10 * 200 = +2000)
    # Buy CE: 48 → 58 (+10 * 200 = +2000)  
    # Buy PE: 52 → 62 (+10 * 200 = +2000)
    # Total MTM = 8000
    fake_ltp = {
        '12345': 115.0,  # SELL CE: +2000
        '12346': 108.0,  # SELL PE: +2000
        '12347': 58.0,   # BUY CE: +2000
        '12348': 62.0    # BUY PE: +2000
    }
    
    mtm = monitor.get_total_mtm(positions, fake_ltp)
    net_pnl = monitor.get_net_pnl(mtm)
    
    print(f"Total MTM: ₹{mtm:.2f}")
    print(f"Net P&L (after ₹400 buffer): ₹{net_pnl:.2f}")
    print(f"Target: ₹{monitor.net_target}")
    
    # Check exit conditions
    exit_check = monitor.check_exit_conditions(net_pnl)
    
    print(f"\nExit Triggered: {exit_check['trigger']}")
    print(f"Reason: {exit_check['reason']}")
    
    assert mtm == 8000.0, f"Expected MTM ₹8000, got ₹{mtm}"
    assert net_pnl == 7600.0, f"Expected Net P&L ₹7600, got ₹{net_pnl}"
    assert exit_check['trigger'] == True, "Exit should trigger at +₹1500"
    assert exit_check['reason'] == 'PROFIT_TARGET', "Should be PROFIT_TARGET"
    
    print("\n✅ TEST 4.1: PASS")
    print("   MTM calculation correct")
    print("   Net P&L: ₹7600 (> ₹1500 target) → EXIT TRIGGERED")
    return True


def test_4_2_time_exit():
    """
    Test 4.2: Time Exit
    Set fake time to 15:06 and ensure loop exits
    """
    print("\n" + "="*60)
    print("🧪 TEST 4.2: TIME EXIT")
    print("="*60)
    
    monitor = VarahaMonitor(api_instance=None, executor_instance=None)
    
    positions = [
        {'side': 'SELL', 'symbol': 'NIFTY24250CE', 'token': '12345',
         'entry_price': 125.0, 'quantity': 200, 'exchange': 'NFO'}
    ]
    
    fake_time = dt_time(15, 6)  # 3:06 PM
    
    # Check exit conditions with fake time
    exit_check = monitor.check_exit_conditions(net_pnl=500, current_time=fake_time)
    
    print(f"Fake Time: {fake_time.strftime('%H:%M')}")
    print(f"EOD Exit Time: {monitor.eod_exit_time.strftime('%H:%M')}")
    print(f"Net P&L: ₹500 (not at target/stop)")
    print(f"\nExit Triggered: {exit_check['trigger']}")
    print(f"Reason: {exit_check['reason']}")
    
    assert exit_check['trigger'] == True, "Exit should trigger at 15:06"
    assert exit_check['reason'] == 'EOD_EXIT', "Should be EOD_EXIT"
    
    print("\n✅ TEST 4.2: PASS")
    print("   Time-based exit triggers correctly at 15:05+")
    return True


def test_4_3_stop_loss():
    """
    Test 4.3: Stop Loss
    Net P&L of -2500 should trigger stop loss exit
    """
    print("\n" + "="*60)
    print("🧪 TEST 4.3: STOP LOSS")
    print("="*60)
    
    monitor = VarahaMonitor(api_instance=None, executor_instance=None)
    
    # Net P&L below stop loss threshold
    exit_check = monitor.check_exit_conditions(net_pnl=-2500)
    
    print(f"Net P&L: ₹-2500")
    print(f"Stop Loss Threshold: ₹{monitor.max_loss}")
    print(f"\nExit Triggered: {exit_check['trigger']}")
    print(f"Reason: {exit_check['reason']}")
    
    assert exit_check['trigger'] == True, "Stop loss should trigger"
    assert exit_check['reason'] == 'STOP_LOSS', "Should be STOP_LOSS"
    
    print("\n✅ TEST 4.3: PASS")
    print("   Stop loss triggers at -₹2200 threshold")
    return True


def run_all_tests():
    """Run all Phase 4 safety tests"""
    print("\n" + "="*60)
    print("🐗 VARAHA PHASE 4 - SAFETY TESTS")
    print("="*60)
    
    results = []
    
    try:
        results.append(("4.1 MTM Calculation", test_4_1_mtm_calculation()))
    except Exception as e:
        print(f"❌ TEST 4.1 FAILED: {e}")
        results.append(("4.1 MTM Calculation", False))
    
    try:
        results.append(("4.2 Time Exit", test_4_2_time_exit()))
    except Exception as e:
        print(f"❌ TEST 4.2 FAILED: {e}")
        results.append(("4.2 Time Exit", False))
    
    try:
        results.append(("4.3 Stop Loss", test_4_3_stop_loss()))
    except Exception as e:
        print(f"❌ TEST 4.3 FAILED: {e}")
        results.append(("4.3 Stop Loss", False))
    
    # Summary
    print("\n" + "="*60)
    print("📊 PHASE 4 TEST SUMMARY")
    print("="*60)
    
    for name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status} | {name}")
    
    all_passed = all(r[1] for r in results)
    print("="*60)
    print(f"Overall: {'🎉 ALL TESTS PASSED' if all_passed else '❌ SOME TESTS FAILED'}")
    print("="*60 + "\n")
    
    return all_passed


# ============================================================
# MAIN
# ============================================================
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    run_all_tests()