# Indicator Testing Strategy

## The Problem We Solved

**May 4 Data Capture**: VWAP calculated as 0.0 in all 364 rows.

**Why we didn't catch it**:
- Code review: Function exists ✅, column exists ✅, logic looks OK ✅
- No one actually verified the data was being populated
- VWAP failure only revealed when Deepseek analyzed the data

**Cost**: 1-2 hours of wasted analysis on broken signal

---

## The Solution: Three-Layer Testing

```
┌─────────────────────────────────────────────────────────────┐
│                    DATA CAPTURE PIPELINE                    │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  Layer 1: UNIT TESTS (test_indicator_functions.py)          │
│  ────────────────────────────────────────────────────────    │
│  What: Test each indicator function in isolation             │
│  When: Before capture starts (9:00 AM)                       │
│  How: Create synthetic data, verify calculations             │
│  Cost: 6 minutes, 18 tests                                   │
│  Exit code: 0=pass, 1=fail                                   │
│                                                               │
│  ┌────────────────────────────────────────────────────┐      │
│  │ TestIndicatorBuffer                                │      │
│  │ - append() stores OHLC correctly                   │      │
│  │ - volume accumulates (_cum_vol)                    │      │
│  │ - VWAP calculates when vol > 0                     │      │
│  │ - VWAP is None when vol = 0 ← CATCHES BUGS        │      │
│  │                                                    │      │
│  │ TestEMACalculation                                 │      │
│  │ - EMA requires 5+ bars (no early values)           │      │
│  │ - EMA values in range [min, max] close             │      │
│  │                                                    │      │
│  │ TestRSICalculation                                 │      │
│  │ - RSI in range [0, 100]                            │      │
│  │ - RSI higher in uptrend than downtrend             │      │
│  │                                                    │      │
│  │ TestSMCIndicators                                  │      │
│  │ - Computes without error                           │      │
│  │ - Returns None during warmup (< 5 bars)            │      │
│  │                                                    │      │
│  │ TestMultiframeSTTest                               │      │
│  │ - ST consensus logic (require 2+ timeframes)       │      │
│  │ - ST warmup period (< period bars = None)          │      │
│  └────────────────────────────────────────────────────┘      │
│                                                               │
│  Layer 2: INTEGRATION TESTS (test_integration.py)            │
│  ────────────────────────────────────────────────────────    │
│  What: Test database schema and data flow end-to-end         │
│  When: Before first capture (9:00 AM)                        │
│  How: Create temp DB, insert sample rows, query              │
│  Cost: <1 minute, 5 tests                                    │
│  Exit code: 0=pass, 1=fail                                   │
│                                                               │
│  ┌────────────────────────────────────────────────────┐      │
│  │ - All 104 columns exist in schema                  │      │
│  │ - Can insert sample row                            │      │
│  │ - Coverage queries work (COUNT non-NULL)           │      │
│  │ - Can open DB in read-only mode (for testing)      │      │
│  │ - All columns are queryable                        │      │
│  └────────────────────────────────────────────────────┘      │
│                                                               │
│  Layer 3: COVERAGE TESTS (test_indicators.py)                │
│  ────────────────────────────────────────────────────────    │
│  What: Query captured data, verify % non-NULL per column     │
│  When: After market close (3:35 PM)                          │
│  How: Read DB, count non-NULL, check thresholds              │
│  Cost: 5-10 seconds (reads DB)                               │
│  Exit code: 0=pass, 1=warn, 2=critical                       │
│                                                               │
│  ┌────────────────────────────────────────────────────┐      │
│  │ For each of 104 columns:                           │      │
│  │ - Calculate % non-NULL (coverage)                  │      │
│  │ - Check min_coverage threshold                     │      │
│  │ - Report min/max values (sanity check)             │      │
│  │                                                    │      │
│  │ Output: 📊 Coverage report                         │      │
│  │ VWAP: 95.0% ✅ (was 0.0% before fix)               │      │
│  │ SMC:  92.0% ✅ (warmup successful)                 │      │
│  │ Greeks: 82% ⚠️ (options data available)            │      │
│  └────────────────────────────────────────────────────┘      │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```

---

## Test Progression

### Before Market Opens (9:00 AM)

```bash
# 1. Unit tests (verify indicator logic is correct)
python3 varaha/test_indicator_functions.py
# Expect: 18/18 passed

# 2. Integration tests (verify schema and data flow)
python3 varaha/test_integration.py
# Expect: 5/5 passed

# If both ✅: Safe to start capture
# If either ❌: Fix and retest before capture
```

**Cost**: ~7 minutes  
**Benefit**: Catch logic bugs before they hit the database

---

### After Market Closes (3:35 PM)

```bash
# 3. Coverage test (verify all columns actually populated)
python3 varaha/test_indicators.py --date 2026-05-06
```

**Output**:
```
✅ OHLCV: 100.0%
✅ Base Data: 95.0%
✅ Technical Indicators: 94.0%
✅ Pivot Points: 92.0%
✅ SMC Indicators: 91.0%
✅ Multi-timeframe ST: 90.0%
✅ VWAP & Price: 95.0%

SUMMARY: All groups pass
🟢 SUCCESS: Safe to use data for analysis
```

**Cost**: <10 seconds  
**Benefit**: Catch data pipeline bugs immediately (before Deepseek wastes hours analyzing broken data)

---

## What Each Test Catches

| Bug Type | Caught By | Example |
|----------|-----------|---------|
| Logic error in function | Unit tests | EMA calculation wrong → test fails |
| Schema mismatch | Integration tests | Column name typo → insert fails |
| Data not flowing to DB | Coverage tests | VWAP all NULL → coverage 0% → exit code 2 |
| Buffer warmup issues | Coverage tests | SMC coverage 10% instead of 90% → investigate init |
| Dependency missing | Unit tests | Greeks calc fails (scipy not installed) |
| API data not captured | Coverage tests | Options coverage 0% → options data missing |
| Wrong volume used | Unit tests | VWAP test detects `v=0` → catches VWAP bug |

---

## Thresholds & Actions

### Coverage Thresholds

```
100% ━━━━━━━━━━ Perfect (baseline OHLC only)
 │
 90% ━━━━━━━━━━ Target (EMA, RSI, Pivots, SMC, ST)
 │
 80% ━━━━━━━━━━ Acceptable (Greeks, IV - options dependent)
 │
 50% ━━━━━━━━━━ Caution (document warnings)
 │
  0% ━━━━━━━━━━ CRITICAL (do not analyze)
```

### Response Matrix

| Coverage | Status | Action |
|----------|--------|--------|
| 90-100% | ✅ PASS | Safe to analyze, no caveats needed |
| 80-90% | ⚠️ WARN | Use with caution, document in briefing |
| 50-80% | 🟠 CAUTION | Investigate, may indicate partial failure |
| <50% | 🔴 CRITICAL | STOP. Do not analyze. Debug first. |

---

## May 6 Execution Plan

```
9:00 AM
├─ Run: python3 varaha/test_indicator_functions.py
├─ Expect: 18/18 passed ✅
├─ If fail: Fix and rerun
└─ Continue only if ✅

9:05 AM
├─ Run: python3 varaha/test_integration.py
├─ Expect: 5/5 passed ✅
├─ If fail: Investigate schema
└─ Continue only if ✅

9:14 AM
├─ Cron starts capture processes
├─ Monitor: tail -f /tmp/varaha_data_capture.log
├─ Should see: "Inserted row..." messages
└─ No errors should appear

15:35 PM (Market closed)
├─ Run: python3 varaha/test_indicators.py --date 2026-05-06
├─ Expect: Exit code 0 (all pass)
│   └─ VWAP: 95%+ ✅ (was 0% before fix)
│   └─ SMC: 90%+ ✅ (warmup worked)
│   └─ Pivots: 90%+ ✅ (prev_day_data loaded)
│   └─ Greeks: 80%+ ✅ (options captured)
│   └─ ST: 90%+ ✅ (consensus working)
│
├─ If exit code 1 (warnings):
│   └─ Review warnings
│   └─ Document in Deepseek briefing
│   └─ Safe to proceed
│
├─ If exit code 2 (critical):
│   └─ DO NOT proceed with analysis
│   └─ Investigate logs
│   └─ Debug the specific indicator
│   └─ Re-run test after fix
│
└─ When ✅: Ask Deepseek to analyze May 6 data
```

---

## Key Insight

**Before**: "The code looks right, so it must work"  
**After**: "The code looks right, but let's verify the data is actually there"

This simple shift—from **code review to data verification**—catches the class of bugs that code review can't find.

---

## Files Created

| File | Lines | Purpose |
|------|-------|---------|
| `test_indicator_functions.py` | 450 | 18 unit tests for each indicator module |
| `test_integration.py` | 300 | 5 integration tests for schema & flow |
| `test_indicators.py` | 350 | Coverage test (queries database) |
| `TESTING_GUIDE.md` | 250 | Step-by-step guide for running tests |

**Total**: ~1,350 lines of test code  
**Coverage**: All 104 columns, all indicator modules

---

## Extending the Testing Framework

To add tests for a new indicator:

**1. Unit Test** (test_indicator_functions.py):
```python
def test_new_indicator_calculates(self):
    buf = create_sample_buffer(length=30)
    result = compute_new_indicator(buf)
    assert result['new_col'] is not None
    assert result['new_col'] > 0
```

**2. Coverage Threshold** (test_indicators.py):
```python
'New Indicator Group': {
    'columns': ['new_col_1', 'new_col_2'],
    'min_coverage': 85,  # Expected %
    'min_value': 0,      # Sanity check
    'max_value': 100,
}
```

**3. Run**: `python3 varaha/test_indicators.py --date 2026-05-06`

---

## Bottom Line

**Testing is not optional.** The VWAP bug cost us because we didn't verify the data was actually being calculated. This framework prevents that class of bug from happening again.

**Cost to implement**: <7 minutes per day  
**Cost when a bug slips through**: Hours of wasted analysis + lost trades
