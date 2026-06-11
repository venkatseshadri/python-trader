# 📈 Strategy A: NIFTY 50 Index Weekly Options (Credit Spreads)

## Overview

Strategy A trades **weekly iron condor spreads** on NIFTY 50 index options, collecting theta decay (time value profit) over 5-7 days.

**Key Difference from Strategy B**: Weekly holding period, lower trade frequency, passive income via theta.

---

## Entry Rules (MVP: Week 1)

### Tier 1: Market Conditions
- **Varaha Score**: NIFTY index score > 5.5 (from daily scorer at 9:15 AM)
- **Volatility**: 2-4% (sweet spot for spreads; too low = no premium, too high = risky)
- **Confidence**: Wait for clear trend, don't enter on chop

### Tier 2: Structure Selection
- **Contract**: Current week expiry (Mon-Thu) OR next week (Fri-Sun)
- **Strike Width**: ±100-150 points from current NIFTY close
- **Example** (NIFTY @ 19,500):
  - Sell 19,400 Put (OTM, low risk)
  - Buy 19,300 Put (protection)
  - Sell 19,600 Call (OTM, low risk)
  - Buy 19,700 Call (protection)
  - Max risk: ₹5,000 (100-point width × ₹50/point)

### Tier 3: Risk Gate
- If daily loss from Strategy B > ₹3,000, reduce Strategy A size 50%
- If daily loss from both > ₹5,000, skip new Strategy A entry that day
- Never enter if portfolio drawdown > 10% (weekly reset check)

---

## Exit Rules (MVP: Week 1)

### Profit Target Exit (Preferred)
- **Exit at 30-50% of max profit**: This is the sweet spot for theta decay
  - Example: Max risk ₹5,000 → Exit when profit reaches ₹1,500-2,500
  - Time to exit: Usually 2-3 days (theta accelerates near expiry)
  - Reason: 50-100% of remaining time decay still exists; lock & move on

### Stop Loss Exit
- **Exit at -2% adverse move**: 
  - From entry mid-price, if spreads breach SL
  - Example: Entered at ₹2,000 mid → SL at ₹1,960
  - Reason: Protects against gap moves, volatility spikes

### Time-Based Exit
- **Friday EOD (before expiry)**: Must exit all positions
  - Don't let spreads expire in-the-money (assignment risk)
  - Gamma risk (non-linear P&L) explodes on final day
  - Exit Wednesday/Thursday for safety

---

## Position Sizing (MVP: Week 1)

**Fixed Allocation**: ₹100,000 capital

| Risk Level | Position Size | Max Loss | Suitable For |
|------------|--------------|----------|-------------|
| Conservative | 1 spread | ₹5,000 | Week 1-2, Testing |
| Moderate | 2 spreads | ₹10,000 | Week 3+, After validation |
| Aggressive | 3 spreads | ₹15,000 | Week 4+, Only if >70% win rate |

**Week 1 Recommendation**: 1 spread = ₹5,000 max risk (5% of capital)

---

## Greeks Tracking (Week 1 Manual, Week 2 Automated)

### What to Track Daily

| Greek | Target | Monitoring |
|-------|--------|-----------|
| **Delta** | 0.25-0.35 (each leg) | If >0.50, too close to strike; close |
| **Theta** | +50-100 rupees/day | Decay working in our favor ✓ |
| **Vega** | Negative (short vega) | IV rise hurts spreads; acceptable |
| **Gamma** | Small (near strike bad) | Watch after 3 days (gamma acceleration) |

### Manual Greeks Calculation (Week 1)

Use free tools to estimate:
1. **Black-Scholes calculator** (Google "options calculator")
2. **Broker platform**: Most show Greeks live (Zerodha Kite, Shoonya)
3. **Manual tracking**: Spreadsheet with date, IV, theta decay

**Daily Checklist (Week 1)**:
- [ ] 9:30 AM: Log entry Greeks (delta, theta)
- [ ] 3:50 PM: Log exit Greeks (check theta decay so far)
- [ ] EOD: Update P&L spreadsheet

**Week 2**: Automated Greeks calculator (Tier 1 task #2)

---

## Variance from Strategy B: Why Weekly vs Intraday?

| Factor | Strategy A (Weekly) | Strategy B (Intraday) |
|--------|-------------------|-------------------|
| **Holding Period** | 5-7 days | Same day (EOD close) |
| **Profit Driver** | Theta (time decay) | Delta (price momentum) |
| **Trade Frequency** | 1-2 per week | 3-5 per day |
| **Max Risk** | ₹5,000 per trade | ₹2,000 per trade |
| **Best Market** | Any (collect premium) | Trending (capture moves) |
| **Entry Timing** | Anytime during week | Only 9:30-11:30 AM |
| **Exit Timing** | Flexible (30-50% profit) | EOD mandatory |
| **Greeks Matter** | YES (theta critical) | Somewhat (delta main) |

**Synergy**: If Monday stock trades down 1%, maybe NIFTY stays flat → spreads profit (theta works)

---

## Week 1 Target: Validate Entry Quality

**Not trying to make money Week 1; trying to validate signal quality**

### Success Metrics (Week 1 Only)

- [ ] At least 1 profitable spread (validate entry works)
- [ ] At least 1 loss (test stop loss, see slippage)
- [ ] Greeks tracking works (can estimate delta/theta manually)
- [ ] Position sizing feels right (no fear, no overconfidence)

### Failure Conditions (Week 1)

- ❌ Win rate < 40% by week 2 → Review entry logic
- ❌ Average loss > ₹3,000 → Spreads too wide, tighten width
- ❌ Can't estimate Greeks → Simplify to delta < 0.40 only
- ❌ Entering on chop (non-trending days) → Stricter Varaha score (> 5.7)

---

## Advanced Optimizations (Week 2+)

These are NOT in Week 1; they're in Tier 2 tasks:

### Diagonal Spreads (Instead of Iron Condor)
- Sell 1-week expiry, buy 4-week expiry
- Collect premium from 1-week, hedge with 4-week
- Slightly lower risk, higher management
- Implement: Week 3 (after 10+ spreads traded)

### Adjustment Strategies
- If one side breaches (e.g., put side threatened):
  - Buy back the sold put, sell call side tighter
  - Reduces max profit but caps max loss
- Implement: Week 2 (after observing 5+ threatened positions)

### Seasonal Calendar Overlay
- Jan-May: Weak markets → Reduce spread width (lower premium)
- Jun-Aug: Summer bounce → Wider spreads (higher premium)
- Sep-Nov: Strong markets → Aggressive spreads
- Dec: Profit-taking → Tighter spreads
- Implement: Week 3 (after seasonal calendar created)

---

## Daily Execution Checklist (Strategy A)

### Before Market Open (9:00 AM)

- [ ] Check previous spreads P&L (tracking in Telegram)
- [ ] Calculate NIFTY Varaha score (from daily scorer)
- [ ] Check IV rank (is volatility high/low relative to history?)
  - High IV? → Wider spreads, more premium
  - Low IV? → Tighter spreads, lower risk
- [ ] Decision: Enter new spread TODAY? YES/NO

### If Entering (9:15 AM - 3:30 PM Window)

- [ ] Identify correct strikes (±100-150 pts from current)
- [ ] Check bid-ask spread for each leg
- [ ] Estimate Greeks (delta < 0.35, theta > +50/day)
- [ ] Place order (all 4 legs as single order if possible)
- [ ] Confirm entry price, log to Telegram + spreadsheet

### Daily Monitoring (Each Morning)

- [ ] Check P&L: Is position up (theta working)?
- [ ] Check Greeks: Did delta move? Did theta decay accelerate?
- [ ] Decision: Close at 30-50% profit? Hold for more theta?
- [ ] If threatened (delta > 0.50 on short leg): Consider closing or adjusting

### Exit Decision (When P&L Hits Target)

- [ ] Close when profit = 30-50% of max risk
- [ ] Update spreadsheet, log exit Greeks
- [ ] Note: "Theta decay effective, position size OK" or flag issues

---

## Data Collection (For Week 1 Refinement)

Each trade, track:
```
Date | Strike | Entry Price | Entry Greeks (Delta, Theta) | Days Held |
Exit Price | Exit Greeks | Final P&L | Win/Loss | Notes

Example:
5/5 | 19400P/19300P/19600C/19700C | ₹2,100 | D:0.30, T:+75 | 3 days |
₹1,500 | D:0.15, T:+120 | +₹600 | WIN | Theta worked, exited early
```

Why? 
- Validates that Greeks are predictive (theta → profit)
- Confirms entry strikes are consistently good
- Identifies if certain expiries work better

---

## Integration with Strategy B

**Both strategies share same capital bucket** (₹200k total)

**Risk Gating**:
```
Max daily loss: ₹5,000 combined
If Strategy B loses ₹3,000:
  → Strategy A reduced to 0.5 spread (₹2,500 max risk)
If combined loss hits ₹5,000:
  → Both paused for rest of day
```

**Margin Efficiency**:
- Index spreads require margin (not cash): ~₹5,000 per spread
- Stock futures require margin: ~₹2,000 per lot
- Total margin needed: ₹10,000 (5 spreads + 5 stocks)
- Available from ₹200k capital: ✓ No issue

---

## Week 2 Enhancements (After First Week of Live Data)

By end of Week 1, you'll have:
- 5-10 spreads executed
- Real Greeks data (delta, theta actual vs estimated)
- Win/loss patterns (which strikes work best?)

**Week 2 improvements**:
1. **Automated Greeks calculator**: Log daily automatically
2. **Strike selection optimizer**: "These strikes have higher theta decay"
3. **IV rank filter**: "Only trade when IV rank > 50%"
4. **Adjustment playbook**: "When short call delta > 0.40, do this..."

---

## Success Criteria (4-Week Target)

By end of Month 1:

| Metric | Target | Status |
|--------|--------|--------|
| Total spreads traded | 8-12 | — |
| Win rate | >60% | — |
| Average profit per spread | ₹500-1,000 | — |
| Monthly P&L | +₹4,000-8,000 | — |
| Greeks accuracy | ±10% error | — |
| Max daily loss | < ₹3,000 | — |

If ANY metric fails: Pause, analyze, adjust. Don't scale until validated.

---

## Common Pitfalls (Week 1-4 Learning)

| Pitfall | What Happens | Fix |
|---------|-------------|-----|
| **Entering on chop** | Gamma eats profit, spreads don't decay | Require Varaha score > 5.7 |
| **Spreads too tight** | Premium too small, not worth risk | Widen to 150-200 points |
| **Holding into Friday** | Gamma blows up, assignment surprise | Exit Wednesday/Thursday |
| **Ignoring IV** | High IV bought high, premiums collapse | Check IV rank before entry |
| **Not tracking Greeks** | Can't tell if delta protecting spread | Use broker Greeks (Week 1) |
| **Over-adjusting** | More contracts, higher risk, blown SL | Max 1 adjustment per spread |

---

## Next Steps

1. **Monday**: First spread entry (if Varaha score > 5.5)
2. **Daily**: Track Greeks, P&L, Telegram updates
3. **End of Week 1**: Analyze 5-10 spreads, identify patterns
4. **Week 2**: Implement automated Greeks, IV rank filter
5. **Week 3**: Add adjustment strategies if needed
6. **Week 4**: Scale to 2 spreads if win rate > 60%

---

**Status**: Ready for Monday Launch  
**Mode**: Conservative (1 spread, manual Greeks, fixed strikes)  
**Goal**: Validate theta decay works in live market, refine entry logic daily  
**Owner**: You (trading) + Me (daily analysis)
