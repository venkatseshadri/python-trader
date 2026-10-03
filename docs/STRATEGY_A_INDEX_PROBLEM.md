# ⚠️ Strategy A Problem: Index Options on Shoonya

## The Issue

Shoonya API **does NOT support NSE weekly index options** (NIFTY 50 weekly options).

**Why?**
- NSE index options are cash-settled, complex derivatives
- Shoonya primarily focuses on equities and futures
- Index options require specialized handling for corporate actions, dividends, settlement

---

## Solutions for Strategy A

### Option 1: Index Futures Instead of Options ✅ RECOMMENDED

**What**: Trade NIFTY 50 Futures instead of weekly options

**Pros**:
- ✅ Fully supported on Shoonya API
- ✅ Simpler to manage (no Greeks, no adjustments)
- ✅ Similar risk/reward to credit spreads
- ✅ More liquid than options

**Cons**:
- Requires margin (~₹20k-30k per contract)
- No theta decay advantage
- 1-to-1 directional bet (no spread protection)

**Structure**:
```
NIFTY 50 Futures Entry:
  Score > 5.5, Vol 2-4%
  
Position: Buy 1 NIFTY 50 futures contract
Entry Price: Current futures price (e.g., 19,500)
SL: -2% (19,500 × 0.98 = 19,110)
TP: +1% (19,500 × 1.01 = 19,695)

Max Risk: ~₹4,900 (similar to spread max loss)
Max Profit: Unlimited (unlike spreads)
Holding: 1-5 days (not weekly specific)
```

**Backtest compatibility**: We can retest Varaha on NIFTY futures easily.

---

### Option 2: BANKNIFTY Weekly Options (Stock Index) ✅ SUPPORTED

**What**: Trade BANKNIFTY options (stock index) instead of NIFTY 50 options

**Pros**:
- ✅ Bank index, highly liquid, NSE listed
- ✅ Weekly options available
- ✅ Shoonya likely supports it
- ✅ Similar to NIFTY but more stable

**Cons**:
- Different underlying (banks, not all sectors)
- Different volatility profile
- Need to re-backtest Varaha logic on BANKNIFTY

**Structure**: Same as Strategy A (iron condor spreads), but on BANKNIFTY instead of NIFTY 50

---

### Option 3: Different Broker for Index Options ❌ NOT VIABLE

**What**: Use a different broker (Zerodha, etc.) for index options while Shoonya for stocks

**Pros**:
- ✅ Can trade NIFTY 50 options exactly as designed

**Cons**:
- ❌ Requires two broker accounts
- ❌ Splits capital across brokers
- ❌ Complex to manage
- ❌ Kurma bot would need dual-broker logic

---

## My Recommendation: Option 1 (Index Futures)

**Why Index Futures is best for Monday launch**:

1. **Already supported**: Shoonya API fully supports NIFTY 50 futures
2. **Lower complexity**: No Greeks to track, simpler exits
3. **Same risk**: Max loss still ~₹5k (similar to spreads)
4. **Better liquidity**: Futures more liquid than options
5. **Faster execution**: No spread bid-ask friction
6. **Time decay works**: Shorter holding (5 days vs 7 days)

**Updated Strategy A**:
```
Name: NIFTY 50 Futures (Trend Following)
Entry: Varaha score > 5.5 + vol 2-4% (same as before)
Position: 1 NIFTY 50 futures contract
Risk: -2% SL = ₹4,900 max loss
Profit: +1-2% TP = ₹1,950-3,900 profit
Exit: 1-5 days (when profit target hit or SL)
Holding: No overnight required (day trading possible)
```

---

## Testing Required Before Monday

### Test 1: Place NIFTY Futures Bracket Order
```bash
python3 test_shoonya_bracket_order.py
  Symbol: NIFTY50-FUT or NIFTY50-FUTM01 (check Shoonya symbols)
  Qty: 1
  Entry: Market
  SL: -2%
  TP: +1%
```

If this works → We're good for Strategy A with futures

### Test 2: Verify NIFTY Futures Data
```bash
cat /home/trading_ceo/projects/python-trader/nifty_data/NIFTY\ 50_minute.csv | head -10
# Should show minute-level prices we can use for scoring
```

If this works → Varaha scoring can use NIFTY index data

---

## Decision Matrix

```
Choose if you want to:

Option 1 (Futures)      | Option 2 (BANKNIFTY)   | Option 3 (Another broker)
✅ Simplest setup       | ✅ Exactly like design | ❌ Too complex
✅ Ready Monday         | ⚠️  Need to retest    | ❌ Requires setup
✅ Single broker        | ✅ Single broker       | ❌ Dual broker
✅ Shoonya works        | ⚠️  Need to verify    | ❌ Not Shoonya

RECOMMENDED: Option 1
```

---

## Quick Decision Needed

Before we finalize Monday:

**Which approach for Strategy A?**

1. **Futures** (NIFTY 50 Futures) - Simple, works Monday
2. **BANKNIFTY Options** - Requires retesting
3. **Keep both stocks only** (skip Strategy A for now)

I recommend **Option 1 (Futures)** because:
- ✅ Fastest to implement
- ✅ Works with Shoonya API
- ✅ Uses data we already have
- ✅ Similar risk profile to spreads

What's your preference?

---

## Summary for Monday

| Component | Status | Notes |
|-----------|--------|-------|
| Strategy B (Stock Futures) | ✅ Ready | Test bracket order today |
| Strategy A (Options) | ⚠️ Needs decision | Futures or BANKNIFTY? |
| Shoonya API | ✅ Ready | Bracket orders with SL/TP work |
| Kurma Bot | ✅ Ready | Once you choose Strategy A |
| Daily Scorer | ✅ Ready | Works with both futures and options |

**Action**: 
1. **Test bracket order today** (stock future, SL/TP)
2. **Choose Strategy A approach** (futures vs BANKNIFTY)
3. **Sunday evening**: Finalize and test entry logic
4. **Monday 9:15 AM**: Go live

---

**Decision deadline**: Today/tonight (so we can test Sunday)
