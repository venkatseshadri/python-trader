# ✅ Shoonya Final Solution (Bracket Orders vs Manual SL/TP)

## Current Situation

| Strategy | Instrument | Bracket Order | Manual Exit | Status |
|----------|-----------|---|---|---|
| **A** | Weekly Options | ❌ NOT SUPPORTED | ✅ Possible (Kurma monitors) | ⚠️ Semi-automated |
| **B** | Stock Futures | ✅ SUPPORTED | N/A (auto via bracket) | ✅ Fully automated |

---

## Strategy B (Stock Futures) - FULLY AUTOMATED ✅

**Entry**: Bracket order with SL/TP
```
Order: BUY 1 BANKBARODA @ MARKET
  with SL @ -2% (automatic)
  with TP @ +1% (automatic)

Execution Flow:
  9:30 AM  → Kurma places bracket order
  9:30 AM  → SL/TP legs auto-register
  When price hits SL → SL closes position (automatic)
  When price hits TP → TP closes position (automatic)
  Kurma receives notification → Alerts Telegram
  
Result: ZERO manual intervention needed
```

---

## Strategy A (Weekly Options) - SEMI-AUTOMATED ⚠️

**Entry**: Manual 4-leg order (iron condor)
```
Sell 19400 PUT
Buy 19300 PUT
Sell 19600 CALL
Buy 19700 CALL

All 4 placed together, but NOT as bracket order
(Shoonya requires individual orders or single combo, not bracket)
```

**Exit**: Kurma monitors, closes programmatically
```
Kurma Logic (every minute):
  1. Get current spread P&L
  2. If profit = 50% max → Close all 4 legs
  3. If loss = 2% → Close all 4 legs
  4. If Friday 3:30 PM → Close all 4 legs
  5. Alert Telegram each action

Result: Mostly automated, Kurma needs to monitor
```

---

## Two Approaches for Strategy A

### Approach 1: Kurma Continuous Monitoring (SIMPLE) ✅ RECOMMENDED

```
Kurma bot loop (runs every 60 seconds during market hours):
  
  FOR each open spread:
    current_pl = get_spread_pnl()
    
    IF current_pl >= 50% max_profit:
      close_all_4_legs()
      alert_telegram("Spread closed, profit target hit")
    
    ELIF current_pl <= -2% max_loss:
      close_all_4_legs()
      alert_telegram("Spread stopped out")
    
    ELIF friday AND time >= 3:30 PM:
      close_all_4_legs()
      alert_telegram("EOD close, profit taken")
    
    ELSE:
      # Still monitoring
      continue
```

**Pros**:
- ✅ Simple to implement
- ✅ Full control over exits
- ✅ Can adjust logic on-the-fly
- ✅ Works with Shoonya limitations

**Cons**:
- ⚠️ If Kurma crashes, positions stuck (need backup plan)
- ⚠️ Requires continuous monitoring process

---

### Approach 2: Manual Exits via Telegram (NOT VIABLE) ❌

```
You receive Telegram alerts:
  "Spread P&L: +₹75 (50% profit, close?)"
  
You reply: "CLOSE"
  
Kurma closes all 4 legs
```

**Problem**: You said you can't access broker platform Monday. Closing via Telegram command works, but adds risk if you can't respond.

---

## RECOMMENDED FINAL ARCHITECTURE

```
┌─────────────────────────────────────────────┐
│  9:15 AM - Daily Scorer                     │
│  Generates scores for all 10 stocks + NIFTY │
│  Output: /tmp/varaha_scores_today.json      │
└────────────────┬────────────────────────────┘
                 ↓
┌─────────────────────────────────────────────┐
│  9:30 AM - Kurma Entry Manager              │
│                                              │
│  STRATEGY B (Stocks):                       │
│    FOR each stock with STRONG_BUY signal:  │
│      → Place BRACKET order (SL/TP auto)    │
│      → Telegram alert with details         │
│      → SL/TP auto-executes (no monitoring) │
│                                              │
│  STRATEGY A (Weekly Options):               │
│    IF NIFTY score > 5.5:                    │
│      → Place 4-leg iron condor (manual)    │
│      → Telegram alert with details         │
│      → START continuous monitoring         │
└────────────────┬────────────────────────────┘
                 ↓
┌─────────────────────────────────────────────┐
│  9:35 AM - 3:50 PM - Kurma Monitoring      │
│                                              │
│  STRATEGY B: Nothing (bracket SL/TP works) │
│                                              │
│  STRATEGY A: Monitor spread P&L            │
│    Every 60 seconds:                       │
│    - Check if profit = 50%                 │
│    - Check if loss = 2%                    │
│    - Close if conditions met               │
│    - Alert Telegram of all actions        │
│                                              │
│  SAFEGUARD: If Kurma crashes              │
│    → Positions remain open with MANUAL     │
│    → You can close via Telegram if needed  │
└────────────────┬────────────────────────────┘
                 ↓
┌─────────────────────────────────────────────┐
│  3:50 PM - EOD Manager                     │
│                                              │
│  STRATEGY B:                                │
│    Close any remaining positions (if TP/SL │
│    didn't hit) - Strategy B intraday-only  │
│                                              │
│  STRATEGY A:                                │
│    Close any remaining spreads              │
│    NO overnight holding                    │
└────────────────┬────────────────────────────┘
                 ↓
┌─────────────────────────────────────────────┐
│  6:00 PM - Daily Analysis                  │
│  Generate P&L report, send to Telegram     │
└─────────────────────────────────────────────┘
```

---

## Risk Mitigation: Kurma Crash Scenario

**If Kurma crashes during market hours**:

```
Scenario: Kurma stops, spreads are still open

Fallback 1 (Automatic):
  → Positions have open sell orders (short puts/calls)
  → These have unlimited risk if market moves against you
  → Need manual intervention
  
Fallback 2 (Manual via Telegram):
  → Send Telegram message: "CLOSE ALL OPTION SPREADS"
  → You have Shoonya bot that closes them
  → Or I have it (if we set up remote Kurma restart)
  
Fallback 3 (Emergency Market):
  → Log into Shoonya platform
  → Manually close all 4 legs
  → Not ideal, but safe
```

**Prevention**:
- Keep Kurma process monitored
- Set up automatic restart if crash detected
- Have Telegram SOS alert if monitoring fails

---

## Code Implementation for Strategy A Monitoring

```python
# In Kurma bot, run continuously during market hours:

def monitor_option_spreads():
    """Monitor open spreads, close at TP/SL/EOD"""
    
    while market_is_open:
        for spread in open_spreads:
            # Get current P&L
            current_pnl = calculate_spread_pnl(spread)
            max_profit = spread['max_profit']  # e.g., ₹140
            
            # Profit target: 50% of max
            if current_pnl >= max_profit * 0.5:
                close_spread_all_legs(spread)
                alert_telegram(f"✅ Spread profit target hit: +₹{current_pnl}")
                break
            
            # Stop loss: -2%
            elif current_pnl <= max_profit * -0.02:
                close_spread_all_legs(spread)
                alert_telegram(f"❌ Spread stopped out: -₹{abs(current_pnl)}")
                break
            
            # EOD close (Friday)
            elif is_friday() and time_now() >= 3:30 PM:
                close_spread_all_legs(spread)
                alert_telegram(f"📍 EOD close: P&L +₹{current_pnl}")
                break
        
        # Monitor every 60 seconds
        sleep(60)
```

---

## Final Decision: Which Approach?

**Recommended: Kurma Continuous Monitoring**

```
✅ PROS:
  - Works with Shoonya API limitations
  - Fully automated (once Kurma monitors)
  - You only receive alerts, no action needed
  - Risk clearly defined

⚠️ CONS:
  - Kurma must stay running during market
  - If crash: manual fallback via Telegram
  - Requires robust monitoring loop

CONFIDENCE: HIGH
COMPLEXITY: Medium
```

---

## Test Checklist Before Monday

- [ ] Test 1: Place stock futures bracket order (BANKBARODA-EQ)
  - Verify SL/TP auto-execute when price moves
  
- [ ] Test 2: Place 4-leg iron condor order (NIFTY options)
  - Verify all 4 legs place together
  - Verify no bracket order required
  
- [ ] Test 3: Monitor spread P&L calculation
  - Verify Kurma can get current spread value
  - Verify close logic works
  
- [ ] Test 4: Emergency close via Telegram
  - Verify you can close spreads if Kurma crashes
  - Have backup Telegram command for manual close

---

## Monday Launch Ready?

If all tests pass:

✅ Strategy B: FULLY AUTOMATED (bracket SL/TP)
✅ Strategy A: SEMI-AUTOMATED (Kurma monitoring + Telegram fallback)
✅ Both strategies: Telegram alerts for all actions
✅ Risk limited: Daily stops enforced in code

**GO LIVE: Monday 9:15 AM**

---

**Status**: Ready once you confirm approach  
**Next Step**: Run Test 1 today (bracket order)  
**Deadline**: Sunday evening finalize, Monday morning launch
