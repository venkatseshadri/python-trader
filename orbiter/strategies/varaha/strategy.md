# Varaha Strategy (VAR) - Low-Volatility Hunter

**Mission:** Net ₹1,000-₹1,200 daily from theta decay using defensive straddles on Nifty 50 weekly options.

**Code:** VAR
**Type:** Theta / Short Volatility
**Schedule:** Monday-Thursday (avoid Friday — low decay)

---

## 📊 Core Parameters

| Parameter | Value |
|-----------|-------|
| **Instrument** | Nifty 50 Weekly Options |
| **Entry Time** | 09:20 AM IST |
| **Capital** | ₹4 lakh margin + ₹2 lakh buffer |
| **Target MTM** | ₹1,200 (₹1,000 net + ₹200 slippage/brokerage) |
| **Max Loss** | ₹2,500 |
| **Exit Time** | 15:05 PM IST (no overnight) |
| **Order Type** | LIMIT (not market) |

---

## 🎯 Execution Flow

### Phase A: Entry (09:20 AM)

1. **Fetch Spot** — Get current Nifty spot price
2. **Select Strike** — Round spot to nearest 50 (ATM)
3. **Sell Straddle** — Sell ATM Call + ATM Put simultaneously
4. **Set Initial SL** — 30% per leg

### Phase B: Monitoring Loop (Every 1 sec)

```
while market_open:
    mtm = calculate_total_mtm()
    
    # Profit Target
    if mtm >= 1200:
        liquidate_all()
        log("TARGET HIT")
        break
        
    # Max Loss Protection
    if mtm <= -2500:
        liquidate_all()
        log("MAX LOSS HIT")
        send_alert("Max Loss Hit")
        break
        
    # Time Out
    if current_time >= 15:05:
        liquidate_all()
        log("TIME OUT")
        break
        
    sleep(1)
```

### Phase C: Adjustment (One-Time Roll)

**Trigger:** One leg premium < 15% of other leg

**Action:**
1. Close winning leg (e.g., CE @ ₹10)
2. Move losing leg SL to break-even
3. Sell new strike at 50% of losing leg premium

---

## 🛡️ Risk Rules

| Rule | Value |
|------|-------|
| Max Daily Loss | ₹2,500 |
| Profit Lock | If MTM >= ₹1,200 → exit all |
| Initial SL per Leg | 30% |
| Roll Trigger | 15% of other leg |
| Max Adjustments | 1/day |
| Black Swan | Optional: Buy deep OTM hedge |
| No Trade Friday | Low theta decay |

---

## 📈 Credit Spread Logic

| Scenario | Action |
|----------|--------|
| **Target Hit** | Exit both legs |
| **Max Loss** | Exit both legs |
| **One Leg Bleeding** | Roll once (close winner, move SL to BE) |
| **Time 15:05** | Exit both legs |

---

## 📁 File Structure

```
orbiter/strategies/varaha/
├── strategy.json      # Strategy metadata
├── rules.json        # Trading rules
├── instruments.json  # Instrument config
├── filters.json     # Entry/exit filters
└── tests/
    └── test_varaha.py
```

---

## 🔧 Implementation Notes

- Use LIMIT orders (LTP + 0.10) to avoid slippage
- Track both legs separately for roll logic
- One roll per day max — prevents brokerage bleeding
- Log every adjustment with timestamp

---

*Created: Apr 20, 2026*  
*Source: Strategy post (Low-Volatility Hunter)*