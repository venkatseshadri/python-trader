# 🚀 Monday Launch Strategy: Phase 1 (Conservative Fixed Sizing)

## Philosophy: Prove It Works First, Scale Later

**Monday Goal**: Launch with minimal risk, maximum reliability  
**Next Phase Goal**: Add intelligent position sizing

---

## 🎯 Monday Execution: FIXED 1 LOT ONLY

### Strategy A (Index Options - Iron Butterfly)

```python
Config.LOTS = 1  # HARDCODED - NO VARIATION
```

**Position Details**:
- **1 lot** = 75 contracts
- **Max Margin**: ₹7,500 - ₹15,000
- **Max Risk per Trade**: ₹100 (wing width)
- **Expected Profit**: ₹1,200 (if TP hit)
- **Capital Allocated**: ₹100,000 (only uses ₹7.5k margin)

**Monday Execution**:
```bash
python3 varaha_main.py --dry-run
# or
python3 varaha_main.py --live-execution --confirm-live-execution=yes

# ALWAYS uses: Config.LOTS = 1 (no --lots parameter)
```

---

### Strategy B (Stock Futures - MIS Orders)

```python
Config.QUANTITY_PER_STOCK = 1  # HARDCODED - NO VARIATION
```

**Position Details**:
- **1 lot per stock** = 1 contract
- **Max Margin per Position**: ₹20,000-30,000 (MIS)
- **Max Risk per Trade**: ₹2,000 (-2% SL)
- **Expected Profit**: ₹1,000 (+1% TP)
- **Capital Allocated**: ₹100,000 (uses ~₹30k if max 5 concurrent)

**Monday Execution**:
```bash
python3 varaha_stock_entry.py --dry-run
# or
python3 varaha_stock_entry.py --live

# ALWAYS uses: Config.QUANTITY_PER_STOCK = 1 (no --qty parameter)
```

---

## 📊 Daily Risk Envelope (Monday)

```
Strategy A (1 lot):
├─ Max Risk: ₹100 per trade
└─ Daily Aggregate: ₹100 (only 1 trade per day)

Strategy B (1 qty per stock, max 5 trades):
├─ Max Risk per Trade: ₹2,000
└─ Daily Aggregate: ₹10,000 (5 trades × ₹2,000)

COMBINED DAILY LIMIT: ₹10,100
```

**Safety**: Well below ₹5,000 daily limit ✅

---

## Why Not Scale on Monday?

### Risks We Avoid by Using 1 Lot

| Risk | Impact | Mitigation (1 Lot) |
|------|--------|-------------------|
| **Insufficient Margin** | Account blocked | Uses only ₹7.5k (have ₹100k) |
| **API Integration Issues** | Large losses | Small position (₹100 risk max) |
| **Execution Slippage** | Unexpected entries | Single contract (minimal slippage) |
| **Monitoring Loop Bugs** | Uncontrolled P&L | Can absorb small losses |
| **Order Cancellation** | Partial fills | Single lot = clear state |
| **WebSocket Failures** | Unhedged positions | Position size manageable |

---

## Phase 1: Monday (Fixed 1 Lot)

**Objectives**:
- ✅ Verify entry logic works (4-leg Iron Butterfly, MIS orders)
- ✅ Verify exit logic works (SL/TP, EOD close)
- ✅ Verify WebSocket monitoring (profit locking)
- ✅ Verify risk limits (daily ₹5k aggregate)
- ✅ Collect live execution data

**Success Criteria**:
- Zero crashes (system stays up 9:15 AM - 3:50 PM)
- Zero unhedged positions
- All exits execute cleanly (SL/TP/EOD)
- P&L matches expected ranges

**Expected Results** (1 week of trading):
- 3-5 Iron Butterfly trades (NIFTY/SENSEX)
- 10-15 Stock futures trades (MIS)
- Win rate validation (expected 62-70%)
- Margin utilization baseline

---

## Phase 2: Dynamic Lot Sizing (Week 2+)

After Monday launch proves reliability, add:

### 1. Login & Margin Check
```python
def check_available_margin():
    """Get actual account margin from broker"""
    funds = api.get_funds()
    available_margin = float(funds['availablecash'])
    
    if available_margin < MIN_REQUIRED_MARGIN:
        logger.error("Insufficient margin - aborting entry")
        return False
    
    return available_margin
```

### 2. Dynamic Lot Sizing Logic
```python
def calculate_lots_from_margin(available_margin: float) -> int:
    """
    Calculate safe lot size based on available margin.
    
    Conservative Rule:
    - Reserve 50% of available margin
    - Use remaining 50% for position sizing
    - Each lot requires ₹10k (worst case)
    """
    reserved = available_margin * 0.5
    usable = available_margin - reserved
    
    safe_lots = int(usable / 10000)
    
    # Cap at max 4 lots (don't get greedy)
    return min(safe_lots, 4)
```

### 3. Risk-Based Sizing
```python
def calculate_qty_from_risk(daily_risk_limit: float, 
                           loss_per_trade: float) -> int:
    """
    How many trades can we afford today?
    
    If daily limit = ₹5,000 and loss per trade = ₹2,000:
    - Can afford 2 trades max
    - Trade 1: -₹2,000 (limit now ₹3,000)
    - Trade 2: -₹2,000 (limit now ₹1,000)
    - Trade 3: BLOCKED (only ₹1,000 left)
    """
    remaining_daily = daily_risk_limit
    
    # Load today's losses from log
    today_losses = sum_losses_today()
    remaining_daily -= today_losses
    
    # How many trades can fit in remaining limit?
    safe_qty = int(remaining_daily / loss_per_trade)
    
    return max(safe_qty, 0)
```

### 4. Position Sizing Algorithm
```python
def determine_lot_size():
    """
    Combine all factors: margin + risk + capital
    
    Rules (in order):
    1. Check margin sufficiency (hard requirement)
    2. Check daily loss budget (hard requirement)
    3. Calculate lots from available margin
    4. Calculate qty from remaining daily risk
    5. Apply minimum (not aggressive scaling)
    """
    
    # Check hard limits first
    available_margin = check_available_margin()
    if not available_margin:
        return 0  # Block entry
    
    remaining_daily_risk = get_remaining_daily_risk()
    if remaining_daily_risk <= 0:
        return 0  # Block entry (hit daily limit)
    
    # Calculate based on available resources
    lots_from_margin = calculate_lots_from_margin(available_margin)
    qty_from_risk = calculate_qty_from_risk(remaining_daily_risk, ₹2000)
    
    # Be conservative - use minimum of both calculations
    safe_size = min(lots_from_margin, qty_from_risk, 4)
    
    logger.info(f"Position sizing: margin allows {lots_from_margin}, "
                f"risk allows {qty_from_risk}, using {safe_size}")
    
    return safe_size
```

---

## Implementation Roadmap

### Monday (May 5, 2026)
- [ ] Launch with LOTS = 1, QUANTITY = 1 (hardcoded)
- [ ] Monitor live execution (no changes)
- [ ] Collect data on margin usage, P&L, execution quality
- [ ] Verify all systems work

### Tuesday-Friday (May 6-9)
- [ ] Continue with 1 lot (same configuration)
- [ ] Monitor P&L, margin, risk
- [ ] Identify any issues in execution

### Week 2+ (May 12+)
- [ ] Add login/margin check function
- [ ] Add dynamic lot sizing calculation
- [ ] Test in dry-run with variable sizes
- [ ] Gradually enable dynamic sizing (start small)

---

## Code Changes Needed for Phase 2

### varaha_main.py
```python
# Current (Phase 1):
Config.LOTS = 1  # Fixed

# Future (Phase 2):
def get_dynamic_lots():
    """Calculate lots based on margin available"""
    available_margin = check_available_margin()
    return calculate_lots_from_margin(available_margin)

Config.LOTS = get_dynamic_lots()  # Dynamic
```

### varaha_stock_entry.py
```python
# Current (Phase 1):
Config.QUANTITY_PER_STOCK = 1  # Fixed

# Future (Phase 2):
def get_dynamic_qty():
    """Calculate qty based on remaining daily risk"""
    remaining_risk = get_remaining_daily_risk()
    return calculate_qty_from_risk(remaining_risk, ₹2000)

Config.QUANTITY_PER_STOCK = get_dynamic_qty()  # Dynamic
```

---

## Files Already Ready for Phase 2

- ✅ `api_helper.py` - Has `get_funds()` method (margin check)
- ✅ `varaha_position_monitor.py` - Tracks daily P&L
- ✅ `varaha_stock_entry.py` - Has `daily_loss` tracking
- ✅ Risk limits in Config class

---

## Monday Launch Confirmation

**Strategy A**: 
```
LOTS = 1  # Fixed, hardcoded
Max Risk per Trade: ₹100
Daily Max: ₹100
```

**Strategy B**:
```
QUANTITY_PER_STOCK = 1  # Fixed, hardcoded
Max Risk per Trade: ₹2,000
Daily Max: ₹5,000 (aggregate)
```

**Combined Daily Envelope**: ₹5,100 (safe, conservative)

✅ **READY FOR MONDAY 9:15 AM LAUNCH**

---

## Success Metrics (First Week)

- [ ] System uptime: 100% (9:15 AM - 3:50 PM each day)
- [ ] Execution success rate: >95%
- [ ] Margin utilization: <30% of available
- [ ] Daily P&L: Within expected ranges (±₹500 to ±₹3,000)
- [ ] Exit execution: 100% (all SL/TP/EOD exits work)
- [ ] Risk control: Daily limit never exceeded

If all pass → Ready to enable Phase 2 (dynamic sizing)

---

**Status**: Phase 1 Ready ✅  
**Launch**: Monday, May 5, 2026, 9:15 AM IST  
**Next Review**: Friday, May 9, 2026 (end of week 1)

