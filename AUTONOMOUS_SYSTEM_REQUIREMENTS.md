# 🤖 Autonomous Trading System (Kubera-Only Interface)

## Critical Requirement

**User constraint**: Can only interface via Kubera (Telegram), NOT direct command line or broker platform.

**Solution needed**: 100% automated system with zero manual intervention.

---

## What MUST Be Fully Automatic

### 1. Daily Score Generation ✅
```
Status: READY
Trigger: System cron (9:15 AM daily)
Command: bash /root/.picoclaw/workspace/scripts/run_varaha_scorer.sh
Output: /tmp/varaha_scores_today.json
Failure Fallback: Email alert to Kubera
```

### 2. Entry Decision Making ✅
```
Status: NEEDS VERIFICATION
Trigger: Kurma bot reads scores at 9:30 AM
Logic: 
  - Parse /tmp/varaha_scores_today.json
  - Check each stock: Score 5.5-6.0? Vol > 3.2%? Uptrend?
  - For index: Score > 5.5? Vol 2-4%?
  - Place market orders (stocks) or limit orders (index)
Notification: Telegram alert for each entry
Failure Fallback: Alert to Kubera, STOP trading (don't enter without signal)
```

### 3. Exit Management ⚠️
```
Status: NEEDS CLARIFICATION
Questions:
  - How does Kurma manage exits if you can't access broker?
  - Strategy B EOD close (must happen 3:50 PM) - automated?
  - Strategy A TP/SL management - automated?
  - Does broker platform have trailing stop triggers?
```

### 4. Error Handling ✅
```
Status: NEEDS IMPLEMENTATION
Cases:
  ✓ Daily scorer fails → Kubera alert, don't trade
  ✓ No STRONG_BUY signals → Kubera alert, hold
  ✓ Daily loss hits ₹5,000 → Kubera alert, stop entering
  ✓ Market closed → Kubera alert, skip
  ? Kurma bot crashes → How to recover?
  ? Order doesn't fill → Automatic retry?
  ? Network disconnect → Automatic recovery?
```

### 5. Monitoring & Alerts ✅
```
Status: PARTIALLY READY
Messages needed to Kubera:
  9:15 AM  → "Scores ready. X stocks qualified for entry"
  9:35 AM  → "Entry: DLF +0.5%, IOC PENDING, BANKBARODA +0.8%"
  12:00 PM → "Midday update: P&L +₹800, DLF +1.0% (TP hit, closing)"
  3:50 PM  → "EOD: All positions closed. Daily P&L +₹1,200"
  6:00 PM  → "Analysis: 3 wins, 1 loss. Tomorrow: Focus on vol >3.2%"
```

---

## The Problem: Exits Require User Action

### Strategy B (Intraday Stocks)

```
Entry: 9:35 AM (Kurma bot automatic)
  ✓ Market order @ current price
  ✓ 1 lot each stock
  ✓ Notification: "ENTERED DLF @ ₹315.50"

Exit: 9:30 AM - 3:50 PM (NEEDS AUTOMATION)
  ✗ Target: +1% (need auto-close)
  ✗ Stop Loss: -2% (need auto-close)
  ✗ EOD: 3:50 PM close (need auto-close)
  
Question: Can your broker (Zerodha/Shoonya/FlatTrade) set:
    ✓ Stop loss orders (automated SL exit)?
    ✓ Take profit targets (automated TP exit)?
    ✓ Time-based exit orders (close at 3:50 PM)?
    
If YES: Configure these with entry order → Fully autonomous
If NO: Need manual exit via broker (NOT POSSIBLE if you can't access)
```

### Strategy A (Weekly Options)

```
Entry: Any time 9:30 AM - 3:30 PM (Kurma bot automatic)
  ✓ Combo order (all 4 legs)
  ✓ Credit received
  ✓ Notification: "ENTERED spread 19400/19300/19600/19700 @ ₹140"

Exit: When profit = 30-50% of max (NEEDS AUTOMATION)
  ✗ Monitor P&L daily
  ✗ Close when ₹70-₹100 profit (50% of ₹140 max)
  ✗ Or close Friday EOD
  
Question: Can Kurma bot continuously monitor P&L and:
    ✓ Close position when profit target hit?
    ✓ Exit if SL breached (-2%)?
    ✓ Exit Friday EOD?
    
If YES: Build into Kurma EOD analyzer
If NO: Need manual monitoring (NOT POSSIBLE if you can't access)
```

---

## What We Need to Build/Verify

### MUST HAVE (Before Monday)
- [ ] **1. Verify broker SL/TP support**
  - Does your broker accept automated stop loss + take profit orders?
  - Can you set them when placing entry order?
  - Will they execute without human intervention?
  
- [ ] **2. Auto-exit mechanism for Strategy B**
  - Place market order with SL @ -2% and TP @ +1%
  - Both filled automatically when price hits
  - EOD backup: Market close order at 3:50 PM
  
- [ ] **3. Auto-exit mechanism for Strategy A**
  - Kurma monitors spread P&L every minute
  - Closes when profit = 50% max (₹70-100)
  - Closes at -2% loss (safety)
  - Closes Friday EOD

- [ ] **4. Failure recovery in Kubera**
  - If Kurma crashes: Alert you via Telegram
  - If order doesn't fill: Alert and retry
  - If daily limit hit: Alert and stop trading
  - All via Telegram (only interface available)

### NICE TO HAVE (After Week 1)
- [ ] Real-time position monitoring dashboard (Telegram bot)
- [ ] Manual override capability via Kubera (if you need to close manually)
- [ ] Automated daily reports to Telegram
- [ ] Historical P&L tracking in Kubera

---

## Current Automation Status

| Component | Status | Notes |
|-----------|--------|-------|
| Daily scorer | ✅ Ready | Cron 9:15 AM |
| Entry decisions | ✅ Ready | Kurma bot reads scores |
| Entry execution | ⚠️ Partial | Need broker SL/TP setup |
| Exit execution | ❌ NOT READY | Need auto-close mechanism |
| Monitoring | ⚠️ Partial | Telegram notifications exist |
| Error handling | ⚠️ Partial | Basic Kubera alerts |
| Recovery | ❌ NOT READY | No auto-recovery mechanism |

---

## Questions for You (Before Monday)

### Question 1: Broker Capabilities
Which broker do you use?
- [ ] Zerodha (Kite)
- [ ] Shoonya
- [ ] FlatTrade
- [ ] Other: _____

Can your broker API set Stop Loss + Take Profit together with entry?

### Question 2: Exit Strategy B Preference
How should stock futures exit?
- [ ] Option A: Broker stops + TP orders (fully automated)
- [ ] Option B: Kurma monitors P&L and closes (needs continuous monitoring)
- [ ] Option C: Manual close via Telegram command (requires your action)
- [ ] Option D: Combination (SL automatic, TP manual via Telegram)

### Question 3: Exit Strategy A Preference
How should index spreads exit?
- [ ] Option A: Kurma bot monitors and closes at 50% profit (fully automated)
- [ ] Option B: Manual close when you see Telegram alert (requires your action)
- [ ] Option C: Auto-close at specific time (e.g., noon) if profit hit
- [ ] Option D: Always hold until Friday EOD, then close

### Question 4: Fallback Plan
If Kurma crashes on trade day:
- [ ] Option A: Don't care, Kurma very reliable (trust it)
- [ ] Option B: Send alert, I'll manually intervene (but you said no manual!)
- [ ] Option C: Automatic broker stops protect position (safest)
- [ ] Option D: Close all positions, end trading day (safest but loses profit)

---

## Action Items Before Monday

### CRITICAL (Must complete)
1. **Identify your broker** (Zerodha/Shoonya/FlatTrade?)
2. **Verify SL/TP capabilities** (can you set both on entry?)
3. **Decide exit automation** (broker stops or Kurma monitoring?)
4. **Test one trade** (entry + automated exit before real capital)

### IMPORTANT (Highly recommended)
5. **Build Kurma exit mechanism** (if broker stops not available)
6. **Build error alerts in Kubera** (notifications for all failures)
7. **Create manual override via Telegram** (in case you need emergency close)

### OPTIONAL (After launch)
8. Configure daily P&L reports to Telegram
9. Build trading journal in Kubera
10. Create performance dashboard

---

## Monday Launch: Autonomous vs. Manual

### IF all automated (Broker SL/TP support):
```
9:15 AM  → Scores generate (automated)
9:30 AM  → Kurma reads scores (automated)
9:35 AM  → Orders placed with SL/TP (automated)
9:35-15:50 → SL/TP manage exits (automated)
3:50 PM  → EOD close (automated or SL/TP hit)
6:00 PM  → P&L summary to Telegram (automated)

YOUR ROLE: Just receive Telegram alerts, monitor P&L (no action needed)
RISK: Medium (broker SL/TP can have slippage)
CONFIDENCE: HIGH (fully autonomous)
```

### IF partial automation (Kurma monitors):
```
9:15 AM  → Scores generate (automated)
9:30 AM  → Kurma reads scores (automated)
9:35 AM  → Orders placed (automated)
9:35-15:50 → Kurma monitors, closes at TP/SL (automated)
Alerts to Telegram → You watch but don't act
3:50 PM  → EOD close (automated)
6:00 PM  → P&L summary to Telegram (automated)

YOUR ROLE: Receive alerts, approve/veto if emergency
RISK: Low (Kurma can adjust for slippage)
CONFIDENCE: MEDIUM (Kurma crashes = positions stuck)
```

### IF manual exits (NOT VIABLE):
```
9:35 AM  → Orders placed (automated)
9:35-15:50 → YOU must close manually (BUT YOU CAN'T VIA KUBERA!)
❌ IMPOSSIBLE: You can't access broker platform

This approach WILL NOT WORK given your constraint
```

---

## Recommendation

**BEFORE MONDAY**: 
1. Tell me which broker you use
2. Verify they support automated SL/TP orders
3. If YES: We use broker SL/TP (safest)
4. If NO: We build Kurma exit monitoring (requires trust in automation)

**EITHER WAY**: System must be 100% autonomous. No manual exits possible via Kubera.

**SAFEST PATH**: Broker SL/TP + Kurma monitoring (belt & suspenders)

---

**Status**: Blocked on broker clarification  
**Next Step**: Answer the 4 questions above  
**Timeline**: Clarify ASAP, implement by Sunday 6 PM (test Monday morning before 9:15 AM)
