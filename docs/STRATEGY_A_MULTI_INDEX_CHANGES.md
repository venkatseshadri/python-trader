# Strategy A: Multi-Index Configuration (NIFTY + SENSEX)

## Requirement Summary

**Current**: Only NIFTY 50 weekly options (Mon-Fri)  
**Required**: 
- **Mon/Tue/Fri**: NIFTY 50 weekly options (Iron Butterfly, product_type='MIS')
- **Wed/Thu**: SENSEX weekly options (Iron Butterfly, product_type='NRML')

---

## Changes Required

### 1. Config Class (varaha_main.py) ✅ DONE

Added `INDEX_SCHEDULE` to dynamically select index by day:

```python
INDEX_SCHEDULE = {
    0: {'index': 'NIFTY', 'product_type': 'MIS'},     # Monday
    1: {'index': 'NIFTY', 'product_type': 'MIS'},     # Tuesday
    2: {'index': 'SENSEX', 'product_type': 'NRML'},   # Wednesday
    3: {'index': 'SENSEX', 'product_type': 'NRML'},   # Thursday
    4: {'index': 'NIFTY', 'product_type': 'MIS'},     # Friday
}

@classmethod
def get_today_index(cls):
    """Get index and product type for today"""
    today_weekday = datetime.now().weekday()
    if today_weekday in cls.INDEX_SCHEDULE:
        return cls.INDEX_SCHEDULE[today_weekday]
    return {'index': 'NIFTY', 'product_type': 'MIS'}
```

### 2. Product Type Update (varaha_executor.py) ⏳ PENDING

Need to change from hardcoded `'M'` to dynamic `product_type`:

**Current** (line 118):
```python
'product_type': 'M',  # M for Margin/Intraday
```

**Required**:
```python
'product_type': product_type,  # Dynamic: 'MIS' (NIFTY) or 'NRML' (SENSEX)
```

Methods to update:
- `place_varaha_order()` - Add product_type parameter
- `execute_iron_butterfly()` - Pass product_type to place_varaha_order

### 3. Strike Selection Logic (varaha_main.py) ⏳ PENDING

Current logic (lines 273-370) is hardcoded for NIFTY:

**Current**:
```python
quote = engine.get_quotes('NSE', 'NIFTY 50')  # Hardcoded NIFTY
...
'tsym': f'NIFTY{expiry}{buy_ce_strike}CE',  # NIFTY symbol format
'tsym': f'NIFTY{expiry}{sell_ce_strike}CE',
...
```

**Required**:
```python
# Get today's index
index_config = Config.get_today_index()
index = index_config['index']

# Fetch appropriate quote
if index == 'NIFTY':
    quote = engine.get_quotes('NSE', 'NIFTY 50')
    symbol_prefix = 'NIFTY'
else:  # SENSEX
    quote = engine.get_quotes('BSE', 'SENSEX')
    symbol_prefix = 'SENSEX'

# Build option symbols dynamically
'tsym': f'{symbol_prefix}{expiry}{buy_ce_strike}CE',
'tsym': f'{symbol_prefix}{expiry}{sell_ce_strike}CE',
...
```

### 4. Strike Point Mapping ⏳ PENDING

**NIFTY Strike Points**:
- Strike width: 50 points
- ATM = Nearest 50 to current price
- ITM/OTM: ±100, ±200, ±300 points

**SENSEX Strike Points**:
- Strike width: 100 points (SENSEX uses 100-point strikes)
- ATM = Nearest 100 to current price
- ITM/OTM: May need ±200, ±300, ±400 points

**Implementation**:
```python
if index == 'NIFTY':
    strike_width = 50
    otm_distance = [100, 200]  # OTM by 100-200 points
else:  # SENSEX
    strike_width = 100
    otm_distance = [200, 300]  # OTM by 200-300 points

# Calculate nearest ATM strike
atm_strike = round(current_price / strike_width) * strike_width
buy_ce_strike = atm_strike + otm_distance[0]  # ITM or OTM CE
sell_ce_strike = atm_strike + otm_distance[1]  # Further OTM CE
...
```

### 5. Exchange Updates ⏳ PENDING

**Current**: All orders on 'NSE'

**Required**:
- NIFTY options: Exchange = 'NFO' (NSE derivatives)
- SENSEX options: Exchange = 'BSE' (BSE derivatives)

```python
if index == 'NIFTY':
    exchange = 'NFO'
else:  # SENSEX
    exchange = 'BSE'
```

---

## Implementation Plan

### Phase 1: Config Skeleton ✅ DONE
- [x] Add INDEX_SCHEDULE to Config
- [x] Add get_today_index() method

### Phase 2: Executor Updates ⏳ PENDING
- [ ] Update VarahaExecutor.place_varaha_order() to accept product_type
- [ ] Update VarahaExecutor.execute_iron_butterfly() to pass product_type
- [ ] Update all order placement calls with product_type

### Phase 3: Strike Selection ⏳ PENDING
- [ ] Make strike selection dynamic by index
- [ ] Implement strike width logic (50 vs 100)
- [ ] Update OTM distance calculation

### Phase 4: Exchange & Symbol Handling ⏳ PENDING
- [ ] Dynamic exchange selection (NFO vs BSE)
- [ ] Dynamic symbol prefix (NIFTY vs SENSEX)
- [ ] Test data flow for both indices

### Phase 5: Testing ⏳ PENDING
- [ ] Dry-run test on Monday (NIFTY/MIS)
- [ ] Dry-run test on Wednesday (SENSEX/NRML)
- [ ] Verify strike selection for both

---

## Files to Modify

1. **varaha_main.py** (already updated Config class)
   - Lines 273-370: Strike selection logic
   - Line 816: Pass index info to execute_position

2. **varaha_executor.py**
   - Line 118: Make product_type dynamic
   - Method signatures to accept product_type
   - Lines 180+: execute_iron_butterfly logic

---

## Testing Strategy

### Monday Test (Existing NIFTY logic)
```bash
# Should still work as before
python3 varaha_main.py --dry-run
# Verify: NIFTY options, product_type='MIS'
```

### Wednesday Test (New SENSEX logic)
```bash
# Should use SENSEX options
# (Wait until Wednesday to test, or manually override date)
python3 varaha_main.py --dry-run
# Verify: SENSEX options, product_type='NRML', 100-point strikes
```

---

## SENSEX Options Details

**Symbol Format**: SENSEX[EXPIRY][STRIKE]CE/PE
- Example: SENSEX24250CE (SENSEX, 2024, 25, 0=May expiry?, 250 strike)

**Strike Points**: 100-point intervals
- Common: 50000, 50100, 50200, 50300, etc.

**Exchanges**: BSE (Bombay Stock Exchange)

**Product Types**: 
- NRML (Normal) - Requires full margin, no auto-square-off
- CNC (Cash & Carry) - Delivery based
- MIS - **NOT AVAILABLE** for SENSEX options

---

## Status

**Config**: ✅ Ready  
**Executor**: ⏳ Pending implementation  
**Strike Logic**: ⏳ Pending implementation  
**Testing**: ⏳ Pending until implementation complete

---

**Complexity**: Medium - requires careful changes to strike selection & exchange handling

**Risk**: Low if tested thoroughly - changes are localized to varaha_main.py and varaha_executor.py

**Timeline**: ~1-2 hours for full implementation + testing
