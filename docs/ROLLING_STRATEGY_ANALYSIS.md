# 🐗 Varaha Rolling Strategy Analysis

## Overview

Rolling is an **adjustment technique** where, if one side of the Iron Butterfly is losing, you close that leg and reopen it at a closer (more profitable) strike to collect additional premium and reset the risk.

**Goal**: Convert a losing position into a win-win by adjusting unfavorable legs and collecting more theta.

---

## Current Strategy (Before Rolling)

### Static Iron Butterfly
```
      BUY 25600 CE (cost: ₹150)
      |
SELL 25500 CE (collect: ₹200)      Profit Zone: ±100 points
      |
      SELL 25500 PE (collect: ₹210)
      |
      BUY 25400 PE (cost: ₹140)

Entry Cost: 150 + 140 - 200 - 210 = -₹120 (credit received)
Max Profit: ₹120 (if both sides expire worthless)
Max Loss: ₹(100-120) = Not possible (unlimited loss if breached)
```

---

## Rolling Strategy: The Three Phases

### Phase 0: Entry (Same as before)
- Enter at ATM with symmetric wings
- Collect credit of ~₹120
- Start with ₹120 max profit potential

### Phase 1: Monitoring (New - Rolling Decision Point)
When market moves and ONE side is in danger:

```
Scenario: NIFTY drops to 25,350 (Call side losing, Put side winning)

BEFORE ROLLING:
- Call side: BUY 25600 CE | SELL 25500 CE
  Status: LOSING (call prices rising, our short is underwater)
  
- Put side: BUY 25400 PE | SELL 25500 PE  
  Status: WINNING (put prices falling, our short is profitable)

Profit/Loss on each side:
- Call spread: Entry cost 50 → Current cost 100 → LOSS ₹50
- Put spread: Entry cost 30 → Current cost 5 → PROFIT ₹25
- Net: -₹50 + ₹25 = -₹25 (LOSING)
```

### Phase 2: Rolling Decision (NEW)

**Rolling Trigger**: When one side reaches -1.0% or -1.5% loss

```
ROLLING DECISION TREE:

If Call Side Loss > PE Side Profit:
  └─ ROLL CALL SIDE CLOSER
     ├─ Close: BUY 25600 CE | SELL 25500 CE (LOSS: -₹50)
     └─ Reopen: BUY 25550 CE | SELL 25450 CE (NEW CREDIT: +₹80)
     
If PE Side Loss > Call Side Profit:
  └─ ROLL PE SIDE CLOSER
     ├─ Close: BUY 25400 PE | SELL 25500 PE (LOSS: -₹40)
     └─ Reopen: BUY 25350 PE | SELL 25450 PE (NEW CREDIT: +₹90)
```

### Phase 3: After Rolling

```
AFTER ROLLING CALL SIDE:

New position:
- Call: BUY 25550 CE | SELL 25450 CE (closer to money, more premium)
- Put: BUY 25400 PE | SELL 25500 PE (unchanged, still profitable)

Net Effect:
- Realized loss on old call: -₹50
- New credit on rolled call: +₹80
- Net adjustment: +₹30
- New max profit: ₹120 - ₹50 + ₹80 = ₹150

Benefits:
1. Increased theta: Closer strike = faster decay
2. Second chance: More premium to offset original loss
3. Dynamic adjustment: Adapts to market moves
```

---

## Rolling Mechanics: Step-by-Step

### When to Roll

```python
ROLLING TRIGGER CONDITIONS:

1. Time: Only after 30% of expiry elapsed (avoid premature adjustments)
2. Loss: One side loss > ₹100 (absolute) or > 50% of max profit
3. Profit Potential: Other side still has >₹50 remaining profit
4. Direction: Market clearly moved one direction (1%+ move)
5. Frequency: Max 2 rolls per position (avoid over-trading)
```

### Which Leg to Roll?

```python
# The LOSING side gets rolled (moved CLOSER to money)

if abs(call_side_loss) > abs(put_side_profit):
    # Call side is worse → ROLL CALL CLOSER
    old_call_cost = buy_ce_old - sell_ce_old  # e.g., 50
    close_old_call()  # Realizes loss of -50
    
    new_buy_ce = sell_ce_old + 50   # Move 50 points closer (25550)
    new_sell_ce = sell_ce_old - 50  # Move 50 points closer (25450)
    open_new_call()  # Collect new premium (e.g., 80)
    
    net_effect = -50 (closing loss) + 80 (new credit) = +30
else:
    # Put side is worse → ROLL PUT CLOSER
    # Same logic but in opposite direction
```

### Rolling Distance

```
NIFTY (50-point strikes):
├─ Roll distance: 50-100 points closer to money
│  └─ Moving 50-100 points = 1-2 strikes closer
│  └─ Results in higher premium but higher risk
│
SENSEX (100-point strikes):
├─ Roll distance: 100-200 points closer to money
│  └─ Moving 100-200 points = 1-2 strikes closer
└─  Results in higher premium but higher risk
```

---

## Rolling Outcomes: The Win-Win-Lose Matrix

### Outcome 1: SUCCESS ✅
```
Roll Call side closer at 25550 CE / 25450 CE

Market stays between 25450-25550:
- Old loss realized: -₹50
- New position expires worthless: +₹80
- Net: +₹30 gain
- Status: PROFIT (turned loss into gain!)
```

### Outcome 2: BOTH SIDES HIT (Optimal) 🎯
```
Call rolls to 25550/25450
Put still at 25400/25500

Market drops to 25300 (both sides threatened):
- Call spread: BUY 25550 CE bought earlier, now worthless → +₹80
- Put spread: Losing (prices up), hits SL at 25350

Result:
- Call side profit: +₹80
- Put side loss: -₹100
- Net: -₹20 (small controlled loss)
- Status: ACCEPTABLE (limited downside)
```

### Outcome 3: FAILED ❌
```
Roll Call side closer at 25550 CE / 25450 CE

Market rallies to 25650 (call goes deep ITM):
- Old loss: -₹50
- New call spread losses: Call prices much higher → additional loss
- Total loss: > original max profit

Result: WORSE than holding
Status: AVOIDING THIS IS KEY
```

---

## Rolling Rules & Risk Management

### Hard Rules

```python
RULE 1: Only roll ONCE per side
├─ First roll: Move 50-100 points closer
└─ If that fails, close position and move on

RULE 2: Stop rolling if total realized loss > ₹300
├─ Reason: Too much capital already lost
└─ Action: Close entire position, book loss, move to next trade

RULE 3: Don't roll against the trend
├─ If market is trending strongly, don't roll to closer strike
├─ Reason: Closer strike = more risk in trending market
└─ Action: Close and exit if >2% trending move

RULE 4: Roll only if time value remains
├─ Don't roll in last 2-4 hours of expiry
├─ Reason: Not enough time for premium decay
└─ Action: Just hold or close if near expiry
```

### Soft Rules

```python
GUIDELINE 1: Win-ratio for rolling
├─ Expected success rate: 60-70%
├─ Rolling should improve win rate by 10-15%
└─ If success rate < 55%, disable rolling

GUIDELINE 2: Roll only on "easy" moves
├─ Roll after 0.5-1.5% market move (confirmed direction)
├─ Don't roll on 0.1% moves (might reverse)
└─ Wait 30 min after entry before rolling

GUIDELINE 3: Adjust max profit expectations
├─ After rolling: New max profit = collected credits
├─ Realize: You're not looking for max profit anymore
└─ Goal: Avoid loss by adjusting and collecting more premium

GUIDELINE 4: Trail the rolling
├─ If roll is successful, close entire position at 50% profit
├─ Don't let it turn profitable → negative again
└─ Lock in gains after successful roll
```

---

## Implementation Questions

### Q1: Rolling Trigger - Absolute or Percentage?

**Option A: Absolute Loss** (Simpler)
```python
if side_loss > 100:  # ₹100 absolute loss
    roll()
```
- Pro: Easy to understand and code
- Con: Doesn't scale (₹100 loss on ₹50 credit is 200% loss)

**Option B: Percentage of Max Profit** (Better)
```python
if side_loss > 0.5 * max_profit:  # 50% of max profit lost
    roll()
```
- Pro: Adapts to position size
- Con: More complex logic

**Option C: Dynamic Based on Time Remaining** (Best)
```python
time_remaining_pct = (expiry_time - now) / total_duration
if side_loss > (0.3 + time_remaining_pct * 0.7) * max_profit:
    roll()
# Early: Be patient (roll at 70% loss)
# Late: Roll sooner (roll at 30% loss)
```

### Q2: Roll Distance - Fixed or Dynamic?

**Option A: Fixed (50 points for NIFTY)**
```python
new_strike = old_strike ± 50
```
- Pro: Predictable, easy to test
- Con: Doesn't adapt to volatility

**Option B: Dynamic Based on ATR**
```python
roll_distance = current_ATR // 2
new_strike = old_strike ± roll_distance
# High volatility = roll further
# Low volatility = roll closer
```
- Pro: Adapts to market conditions
- Con: More complex

### Q3: When to Disable Rolling?

```python
# Disable rolling if:

if market_trend_strength > 2%:
    # Market is trending strongly
    # Rolling closer = more risk
    return False

if days_to_expiry < 1:
    # Too late to roll effectively
    return False
    
if total_realized_loss > 500:
    # Already lost too much
    return False
    
if rolling_attempts >= 2:
    # Already rolled twice, stop trying
    return False
```

---

## Proposed Implementation Plan

### Phase 1: Basic Rolling (Week 1)
- [ ] Implement rolling trigger (percentage-based)
- [ ] Implement single roll per side
- [ ] Implement rolling stop-loss (max ₹300 loss before disabling)
- [ ] Log all rolling events for analysis

### Phase 2: Advanced Rolling (Week 2)
- [ ] Dynamic roll distance based on ATR
- [ ] Time-aware rolling (earlier in expiry = patient, later = aggressive)
- [ ] Trend detection to disable rolling in strong trends
- [ ] Post-roll profit locking (exit at 50% after successful roll)

### Phase 3: Backtesting (Week 3)
- [ ] Backtest rolling vs no-rolling
- [ ] Measure: Win rate, avg loss, max drawdown, Sharpe ratio
- [ ] Parameter optimization (trigger %, roll distance, max rolls)
- [ ] Compare to current static strategy

### Phase 4: Validation (Week 4)
- [ ] Paper trading 2 weeks with rolling enabled
- [ ] Monitor rolling frequency (should be <1 per 5 trades)
- [ ] Verify profitability improvement
- [ ] Confirm risk management working

---

## Questions for You

Before implementing, please clarify:

1. **Rolling Frequency**: How often did original Varaha roll? (1 per 10 trades? 1 per 3 trades?)
2. **Roll Distance**: Did it roll 50 points closer, or further? (For NIFTY)
3. **Exit After Roll**: Did it hold to expiry, or exit early at profit?
4. **Maximum Rolls**: How many times could one position be rolled?
5. **Disabled Markets**: When was rolling disabled? (Trending markets? Near expiry?)

---

## Test Cases to Add

```python
# test_rolling_strategy.py

def test_roll_when_call_side_loses():
    """Call side -₹50, Put side +₹30 → Roll call closer"""
    
def test_roll_when_put_side_loses():
    """Put side -₹60, Call side +₹20 → Roll put closer"""
    
def test_dont_roll_if_too_much_loss():
    """Total realized loss > ₹300 → Don't roll"""
    
def test_dont_roll_in_strong_trend():
    """Market moving >2% → Don't roll"""
    
def test_dont_roll_near_expiry():
    """<2 hours to expiry → Don't roll"""
    
def test_rolling_improves_win_rate():
    """With rolling: win rate 65% vs without: 55%"""
```

---

## Recommendation

**Start with Option B (Percentage-Based Trigger)**:
- Simple to implement: `if loss > 0.5 * max_profit`
- Scales with position size
- Good starting point for backtesting
- Can enhance to Options C later

**Estimated Impact**:
- Win rate improvement: +10-15%
- Max loss reduction: 30-40%
- Complexity increase: Moderate
- Testing effort: 2-3 days

---

Would you like me to:
1. **Implement rolling in the executor**?
2. **Create rolling tests**?
3. **Backtest rolling vs static**?
4. **Get more details on original Varaha rolling rules** first?

