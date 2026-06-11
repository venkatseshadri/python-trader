"""
🐗 Varaha TSL Test - Verify ₹200 Gap Logic

This test validates the Trailing Stop Loss with ₹200 gaps works correctly
when profit crosses step thresholds.
"""

from varaha_sentinel import VarahaSentinel


def test_tsl_rupee_gap():
    """
    Test that the TSL maintains a ₹200 gap below current profit level.
    
    Scenario:
    - Starting from -₹600 loss
    - Crosses -₹500 step → New SL = -₹500 - ₹200 = -₹700
    - Then profit rises to +₹200 → Gap maintained
    - Then profit rises to +₹1000 → New SL = +₹1000 - ₹200 = +₹800
    """
    print("\n" + "="*60)
    print("🐗 TSL RUPEE GAP TEST")
    print("="*60)
    
    sentinel = VarahaSentinel(telegram_enabled=False)
    
    # Test cases: (current_pnl_rs, expected_new_sl_rs, description)
    test_cases = [
        # From deep loss, moving toward profit
        (-600, None, "Starting below first step"),
        (-500, -700, "Cross -₹500 → SL = -500 - 200 = -700"),
        (-300, -500, "Cross -₹300 → SL = -300 - 200 = -500"),
        (0, -200, "Cross ₹0 → SL = 0 - 200 = -200"),
        (200, 0, "At +₹200 → SL stays at 0 (already above current profit? No, 200-200=0)"),
        (500, 300, "Cross +₹500 → SL = 500 - 200 = 300"),
        (1000, 800, "Cross +₹1000 → SL = 1000 - 200 = 800"),
        (1500, 1300, "Cross +₹1500 → SL = 1500 - 200 = 1300"),
    ]
    
    print(f"\n📊 Initial SL: ₹{sentinel.current_sl:.0f}")
    print(f"📊 Buffer gap: ₹200")
    print("-" * 60)
    
    all_passed = True
    
    for pnl, expected_sl, description in test_cases:
        result = sentinel.update_tsl(pnl)
        
        if expected_sl is not None:
            # Check if step triggered
            if result['tsl_triggered']:
                actual_sl = result['new_sl_rs']
                status = "✅ PASS" if actual_sl == expected_sl else "❌ FAIL"
                if actual_sl != expected_sl:
                    all_passed = False
                print(f"{status} | P&L: ₹{pnl:+5} | SL: ₹{actual_sl:+.0f} | Expected: ₹{expected_sl:+.0f} | {description}")
            else:
                # No step trigger - check current SL
                current_sl = sentinel.current_sl
                # If P&L is below current SL, no change should happen
                print(f"⏭️  HOLD | P&L: ₹{pnl:+5} | SL: ₹{current_sl:+.0f} | {description}")
        else:
            print(f"⏭️  START | P&L: ₹{pnl:+5} | SL: ₹{sentinel.current_sl:+.0f} | {description}")
    
    print("-" * 60)
    
    # Verify the gap calculation
    print("\n📐 GAP VERIFICATION:")
    print(f"   When P&L = +₹1000, SL should be +₹800 (gap = ₹200)")
    print(f"   When P&L = +₹1500, SL should be +₹1300 (gap = ₹200)")
    
    # Final verification
    sentinel.current_sl = sentinel.max_loss  # Reset
    sentinel.update_tsl(1000)  # Cross +₹1000 step
    final_sl = sentinel.current_sl
    
    gap = 1000 - final_sl
    print(f"\n📊 Final Test: P&L=₹1000 → SL=₹{final_sl:.0f} → Gap=₹{gap:.0f}")
    
    if gap == 200 and all_passed:
        print("\n✅ ₹200 GAP LOGIC VERIFIED!")
    else:
        print("\n❌ GAP LOGIC NEEDS FIX")
    
    print("="*60 + "\n")
    return all_passed


def test_ratchet_effect():
    """
    Test that SL only moves UP, never down (ratchet effect).
    """
    print("\n" + "="*60)
    print("🐗 RATCHET EFFECT TEST")
    print("="*60)
    
    sentinel = VarahaSentinel(telegram_enabled=False)
    
    # Start at max loss
    print(f"📊 Initial SL: ₹{sentinel.current_sl:.0f}")
    
    # Cross to -₹500 → SL moves to -₹700
    sentinel.update_tsl(-500)
    sl_after_500 = sentinel.current_sl
    print(f"📊 After P&L=-₹500: SL = ₹{sl_after_500:.0f}")
    
    # Drop back to -₹400 (not a step) → SL should NOT move
    sentinel.update_tsl(-400)
    sl_after_400 = sentinel.current_sl
    print(f"📊 After P&L=-₹400: SL = ₹{sl_after_400:.0f}")
    
    # Drop to -₹600 (going backward) → SL should NOT move
    sentinel.update_tsl(-600)
    sl_after_600 = sentinel.current_sl
    print(f"📊 After P&L=-₹600: SL = ₹{sl_after_600:.0f}")
    
    ratchet_ok = (sl_after_500 == sl_after_400 == sl_after_600 == -700)
    
    if ratchet_ok:
        print("\n✅ RATCHET EFFECT VERIFIED! (SL only moves up)")
    else:
        print("\n❌ RATCHET BROKEN!")
    
    print("="*60 + "\n")
    return ratchet_ok


if __name__ == "__main__":
    test1 = test_tsl_rupee_gap()
    test2 = test_ratchet_effect()
    
    if test1 and test2:
        print("🎉 ALL TESTS PASSED!")
    else:
        print("💥 SOME TESTS FAILED!")