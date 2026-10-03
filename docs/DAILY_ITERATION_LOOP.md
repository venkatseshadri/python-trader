# 🔄 Daily Iteration Loop: 3-Month Continuous Refinement

## Philosophy

**Not trying to be perfect on Day 1; trying to improve every day.**

The system launches with MVP (minimal viable product) on Monday. Then:
- You trade and collect real market data
- I analyze daily P&L + EOD reports
- We identify patterns, tweak parameters
- You trade with improvements next day
- Loop repeats → 3 months → Optimized trading machine

---

## Daily Workflow (Mon-Fri, 9:00 AM - 4:00 PM)

### 9:00 AM - Pre-Market Review (15 min)

**Your tasks**:
1. Check overnight global sentiment (from research)
2. Verify market is open (check_market_open.sh)
3. Note any overnight news/events

**My task** (next morning, after reviewing your previous day's trades):
```
Read: /tmp/varaha_scores_today.json
Read: /home/trading_ceo/projects/python-trader/kurma_eod_reports/kurma_eod_*.txt
Analysis:
  - Did yesterday's entry signals work?
  - Which stocks had highest win rates?
  - Were Greeks predictions accurate?
  - Any unexpected market regime?
Send Telegram: "Today's readiness check: [observations]"
```

### 9:15 AM - Daily Score Generation (5 min)

**Automated**:
```bash
15 9 * * 1-5 bash /root/.picoclaw/workspace/scripts/run_varaha_scorer.sh
```

Output: `/tmp/varaha_scores_today.json`

**Your check**: 
- Open the scores file
- See which stocks are STRONG_BUY (score 5.5-6.0)
- Note any surprises or trends

### 9:30 AM - 3:50 PM - Live Trading (4+ hours)

**Strategy A (Index Options)** (Passive monitoring):
- [ ] Entry: If NIFTY score > 5.5 and vol 2-4%, place spread
- [ ] Monitoring: Check P&L every 30 min, note Greeks
- [ ] Exit: Close at 30-50% max profit, or hold for theta

**Strategy B (Stock Futures)** (Active trading):
- [ ] Kurma bot reads daily scores
- [ ] For each STRONG_BUY stock: Enter 1 lot at 9:35 AM
- [ ] Monitor: +1% TP or -2% SL (EOD close mandatory)
- [ ] Manage: Partial exits, trail stops if available

**Telegram Logging** (Send during market):
- 9:35 AM: "Entered DLF ₹XXX, score 5.8, vol 3.8%"
- 11:00 AM: "IOC +0.5%, holding for TP"
- 3:45 PM: "EOD positions: DLF +1.2% ✓, BANKBARODA +0.8% ✓, IOC -1.8% ✗"

### 4:00 PM - End of Day Summary (10 min)

**Your tasks**:
```
Total Trades Today:        5 (3 winners, 2 losers)
Combined P&L:              +₹2,100
Strategy A (Index):        +₹600 (1 spread, partial exit)
Strategy B (Stocks):       +₹1,500 (net from 4 trades)
Win Rate:                  60%

Observations:
- Which stocks worked best?
- Which struck out early?
- Any unexpected news impact?
- Greeks estimate vs actual?
```

Send via Telegram as daily summary.

### 4:00 PM - 5:00 PM: Kurma Commodity Research (Parallel)
- Commodity momentum research generates
- This is automatic (separate system)
- You observe, don't need to act

### 5:00 PM - 5:30 PM: Kurma Evening Session (Optional Monitoring)
- Kurma bot trades commodities (MCX 5 PM - 11:20 PM)
- Separate from your strategies
- Check if it's making money (separate P&L)

### 6:00 PM - I Review Your Day (My evening analysis)

**Analysis I perform** (takes 30 min):
```
Read your Telegram daily summary
Read: /home/trading_ceo/projects/python-trader/kurma_eod_reports/kurma_eod_*.txt
Read: /tmp/varaha_scores_today.json

Questions I answer:
1. Did today's score predictions work?
   - DLF scored 5.8 → 83% historical win rate → actual result 60%
   - Why the miss? (slippage, timing, volatility change?)

2. Which entry signal was strongest?
   - STRONG_BUY signals: 100% accuracy?
   - WEAK_BUY signals: 50% accuracy?
   - Action: Maybe require higher threshold?

3. Greeks tracking accurate?
   - Index theta decay as expected?
   - Delta protection working?

4. Risk management working?
   - Hit daily ₹5k limit? No catastrophic losses?
   - Correlation between A & B (both up/down same day)?

5. Variance from backtest?
   - Backtest: 69.5% win rate
   - Live: 60% win rate
   - Expected due to slippage/timing; acceptable or needs tweak?

Send Telegram summary:
  ✓ What worked today
  ✓ What didn't work
  ✓ Suggested tweaks for tomorrow
```

---

## Weekly Deepdive (Every Friday 6:00 PM)

### Analysis Report (2-3 hours)

I compile weekly report covering:

**1. Performance Summary**
```
Week 1 (May 5-9):
  Strategy A:
    - 4 spreads traded
    - 3 winners, 1 loser
    - Win rate: 75% ✓ (target >60%)
    - P&L: +₹2,100
    - Theta decay vs delta: Chart
  
  Strategy B:
    - 20 trades (4 per day)
    - 12 winners, 8 losers
    - Win rate: 60% ✓ (target >55%)
    - P&L: +₹2,800
    - Top stock: BANKBARODA (7/8 win)
    - Bottom stock: PFC (2/5 win)
```

**2. Entry Signal Quality**

```
Varaha Score vs Outcome:
Score 5.5-5.7: 54% win rate (below target)
Score 5.7-6.0: 68% win rate ✓ (above target)
Action: Raise threshold to 5.7 next week?

STRONG_BUY signals (vol > 3.2%): 72% win rate ✓
WEAK_BUY signals (vol < 3.2%): 48% win rate ✗
Action: Skip WEAK_BUY entries, focus on STRONG_BUY only
```

**3. Greeks Accuracy (Index Options)**

```
Theta Decay Prediction:
Expected: +₹75/day from manual estimate
Actual: +₹82/day (EOD reports)
Accuracy: 92% ✓

Delta Prediction:
Expected: 0.25-0.35 after 3 days
Actual: 0.28-0.38 (5% variance)
Accuracy: Acceptable
```

**4. Risk Analysis**

```
Max Daily Loss: ₹3,500 (under ₹5k limit) ✓
Consecutive Loss Days: 1 (Tue, May 6)
Largest Losing Trade: -₹800 (stop loss on RECLTD)
  → Variance acceptable, sample size small

Correlation A vs B:
- Mon: A +₹600, B +₹1,500 (both up, good)
- Tue: A -₹400, B +₹800 (uncorrelated, excellent hedge)
- Wed: A +₹900, B +₹400 (both up, diversified)

Assessment: Low correlation ✓, risk well-distributed
```

**5. Recommended Tweaks for Week 2**

```
MUST DO:
[ ] Raise entry threshold for stocks: Score ≥ 5.7 (from 5.5)
    Reason: 5.5-5.7 range underperforming
    Expected impact: +3-5% win rate

[ ] Skip WEAK_BUY index entries, focus on STRONG_BUY only
    Reason: 48% win rate below breakeven
    Expected impact: +2% overall win rate

NICE TO HAVE:
[ ] Test wider spreads (150 pts vs 100 pts) for index options
    Reason: Collect more premium, theta still works
    Test: 2 spreads next week

[ ] Add IV rank filter: Only trade if IV rank > 40%
    Reason: High IV = better premium
    Test: Check IV rank at entry, log outcome

HOLD OFF:
[ ] Don't add adjustment strategies yet (too early)
[ ] Don't scale position sizes (validation phase)
[ ] Don't trade other stocks beyond top 10 (keep focus)
```

**6. Pending Automation (Tier Tasks Status)**

```
✓ DONE this week:
  - Daily scorer running reliably (0 failures)
  - Scores validating (69.5% → 68% actual, acceptable)
  
⏳ NEXT (Week 2):
  - Greeks calculator: Automated delta/theta tracking
  - Sentiment integration: Auto-read global_sentiment_latest.md
  
🔲 WEEK 3+:
  - Seasonal calendar: Auto-adjust position sizes by month
  - Position sizing engine: Dynamic sizing based on volatility
```

### Summary for You

Simple Telegram message:
```
📊 WEEK 1 RECAP (May 5-9)

Overall: +₹4,900 combined (2.45% return on ₹200k)
Strategy A: +₹2,100 (75% win rate) ✓
Strategy B: +₹2,800 (60% win rate) ✓

✓ What worked:
  - BANKBARODA (7/8 wins)
  - Index spreads profitable 3/4 times
  - Theta decay accurate
  - Risk limits never breached

✗ What needs fixing:
  - PFC underperforming (2/5 wins) - consider removing
  - Low-score entries (5.5-5.7) struggling
  - WEAK_BUY index signals failing

🎯 Week 2 tweaks:
  - Raise stock entry threshold to 5.7 (strict)
  - Remove PFC from universe (start with top 5)
  - Skip WEAK_BUY index entries
  - Test wider spreads (150 pts)

Status: GOOD MOMENTUM, STAY FOCUSED
```

---

## Monthly Review (Last Friday of Month)

### Deep Dive (4-6 hours)

I compile monthly report with:

**1. Full Month Performance Dashboard**
```
Month 1 (May):
  Total Trades: 100+
  Win Rate: 62% (target >55%) ✓
  Total P&L: +₹9,200 (4.6% monthly return)
  Max Drawdown: -₹3,500 (acceptable)
  Best Day: May 15 (+₹2,100)
  Worst Day: May 6 (-₹800)
  
  Strategy A: +₹4,500 (avg +₹450/spread, 65% win rate)
  Strategy B: +₹4,700 (avg +₹235/trade, 60% win rate)
  Kurma (Bonus): +₹3,200 (commodity trading on side)
```

**2. Stock Universe Analysis**

```
Top Performers:
  BANKBARODA: 25 trades, 17 wins (68%), +₹2,100
  DLF: 22 trades, 15 wins (68%), +₹1,800
  IOC: 20 trades, 12 wins (60%), +₹1,200

Underperformers:
  PFC: 15 trades, 6 wins (40%), -₹300
  HAL: 18 trades, 9 wins (50%), -₹200
  
Actions:
  - REMOVE: PFC (below 50% win rate)
  - CONSIDER: HAL (borderline, give 2 more weeks)
  - KEEP: Top 5 (all >65% win rate)
  
New Universe: Top 5 performers only + RECLTD (stable 72%) = 6 stocks
  Expected impact: Remove 2 underperformers, improve from 60% → 63%
```

**3. Greeks & Index Strategy Refinement**

```
Index Spreads Analysis:
  - 20 spreads traded
  - Avg theta decay: +₹82/day (accurate)
  - Avg delta move: 0.28 (protective, good)
  - Avg holding: 3.2 days
  - Win rate: 65% ✓
  
Optimizations for June:
  - Widen spreads to 150-200 pts (from 100)
    Expected: +10-20% more premium
    Risk: Max loss increases to ₹7,500-10,000
    Decision: Test with 1 spread/week first
  
  - Add IV rank filter: Only trade when IV rank > 40%
    Expected: Avoid low-premium environments
    Impact: Skip 1-2 week entries, but better risk/reward
  
  - Implement adjustment strategy: If short call delta > 0.50
    Expected: Save losing spreads, convert to smaller winners
    Complexity: Medium (needs simulation first)
```

**4. Risk Management Validation**

```
Daily Loss Limit (₹5k): Never breached ✓
Weekly Loss Limit (₹7k): Never breached ✓
Max Single Trade Loss: ₹800 (acceptable)
Correlation A vs B: Low (hedge working) ✓
Capital Preservation: Zero blowups ✓

Safe to scale? 
  - Win rate stable? YES (62% consistent)
  - Risk metrics healthy? YES
  - Entry signals reliable? YES (68% accuracy on top 5 stocks)
  
Recommendation: Scale Strategy B to 1.5 lots per trade in June (₹3k risk)
This would: Increase monthly return 50%, but still safe
Timeline: Start week 1 of June with 3-5 trades, validate, then full rollout
```

**5. Roadmap for Month 2 (June)**

```
MUST DO:
  [ ] Remove PFC and HAL, keep top 5 + RECLTD
  [ ] Test wider spreads (150 pts) for index options
  [ ] Implement automated Greeks calculator
  [ ] Scale Strategy B to 1.5 lots (June week 2+)

SHOULD DO:
  [ ] Add IV rank filter (only trade IV rank > 40%)
  [ ] Build seasonal adjustment (Jan-May weak period ending)
  [ ] Create monthly performance dashboard (automated)
  [ ] Document optimal entry times (is 9:30 AM best?)

NICE TO HAVE:
  [ ] Test adjustment strategies (salvage losing spreads)
  [ ] Backtest on 10 additional stocks (Nifty 100)
  [ ] Build ML model for entry signal (next 3 months)
  [ ] Develop options delta hedging (advanced)

ON HOLD:
  [ ] Don't scale Strategy A yet (only 20 spreads sample size)
  [ ] Don't trade options on stocks yet (only index for now)
  [ ] Don't add leverage (cash-secured only)
```

---

## 3-Month Roadmap

### Month 1 (May 5-31): Validation & Discovery
- Launch with MVP (conservative position sizing)
- Collect real market data (100+ trades)
- Identify which stocks/signals work
- Daily iteration, weekly refinement
- **Target**: 60%+ win rate, +₹9,000 P&L, stable risk

### Month 2 (June 1-30): Optimization & Scaling
- Remove underperformers, focus on winners
- Add automation (Greeks calculator, sentiment integration)
- Scale profitable strategies (1 spread → 2, 1 lot → 1.5)
- Test new parameters (wider spreads, IV filters)
- **Target**: 65%+ win rate, +₹15,000 P&L, better Greeks management

### Month 3 (July 1-31): Refinement & Automation
- Fully automated Greeks tracking
- Dynamic position sizing based on volatility
- Test adjustment strategies for index options
- Implement seasonal adjustments
- **Target**: 70%+ win rate, +₹20,000+ P&L, minimal manual monitoring

---

## How I'll Support You (My Daily Task)

Every day at **6:00 PM** (after market close), I'll send you:

1. **Performance Summary** (30 seconds to read)
   ```
   📊 Today: +₹1,200 (Strategy A +₹400, Strategy B +₹800)
   Win rate: 60% (3/5 trades won)
   Best: BANKBARODA +1.2%, Worst: PFC -2.0%
   Status: ✓ All within risk limits
   ```

2. **Daily Insight** (1-2 minutes to read)
   ```
   Observation: STRONG_BUY signals (vol > 3.2%) hit 75% accuracy
   today. WEAK_BUY hit only 40%. Recommendation: Tomorrow, 
   skip any WEAK_BUY entries, focus only on STRONG_BUY.
   ```

3. **Weekly Deepdive** (Friday, 5-10 minutes to read)
   ```
   Week 1 summary: +₹4,900. Strategy A solid (75% win rate).
   Strategy B stable (60%). Action for week 2: Raise entry
   threshold to 5.7, test wider spreads. Details: [link]
   ```

4. **Monthly Deep Review** (End of month, 15-20 minutes to read)
   ```
   Month 1: +₹9,200 (4.6% return). Best stocks identified.
   Greeks accurate. Risk management solid. Roadmap for month 2:
   Scale positions, remove underperformers, automate Greeks.
   Full analysis: [PDF/report]
   ```

---

## What You Need to Do

**Each Day**:
- [ ] Run daily scorer (automatic, 9:15 AM)
- [ ] Monitor live trading (9:30 AM - 3:50 PM)
- [ ] Log daily P&L (4:00 PM, send Telegram)

**Each Week**:
- [ ] Review my Friday deepdive (Friday 6 PM)
- [ ] Confirm tweaks for next week (Friday evening)

**Each Month**:
- [ ] Review my monthly report (Last Friday)
- [ ] Approve roadmap for next month (Last Friday)

---

## Success Metrics

### By End of Month 1
- [ ] 100+ trades executed
- [ ] Win rate ≥ 60%
- [ ] P&L ≥ +₹8,000
- [ ] Zero catastrophic losses
- [ ] Entry signals validated
- [ ] Greeks tracking working

### By End of Month 2
- [ ] Universe refined (best 5-7 stocks)
- [ ] Automation at 80% (Greeks auto-tracked)
- [ ] Position scaling approved (1.5x)
- [ ] Win rate ≥ 65%
- [ ] P&L ≥ +₹15,000

### By End of Month 3
- [ ] Fully optimized strategies
- [ ] Automation at 95%
- [ ] Win rate ≥ 70%
- [ ] P&L ≥ +₹20,000
- [ ] Ready to scale capital 2x
- [ ] System resilient to market regime changes

---

## Communication Channels

- **Daily P&L**: Telegram (quick summaries)
- **Weekly Reports**: Telegram + markdown file
- **Monthly Reports**: PDF + detailed analysis
- **Parameter Tweaks**: Telegram discussion, then implement next day
- **Emergencies** (unexpected loss, system failure): Immediate Telegram alert

---

**Ready to start Monday, May 5.**  
**Excited to refine together for 3 months.**  
**Let's build something great, step by step.**
