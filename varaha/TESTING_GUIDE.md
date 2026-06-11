# Indicator Testing Guide

## Problem Statement

VWAP was calculated as 0.0 in all 364 rows on May 4 because:
- `buf.append(spot, spot, spot, spot)` was called with `v=0` (default volume)
- VWAP calculation: `_cum_vol` stayed 0 → condition `if self._cum_vol > 0:` never triggered
- **Result**: None of us caught it until Deepseek analyzed the data

**Solution**: Add automated tests at three levels:
1. **Unit tests** — verify indicator functions compute correctly
2. **Integration tests** — verify database schema and data flow
3. **Coverage tests** — verify captured data has acceptable % of non-NULL values

---

## Test Suite Overview

| Test File | Purpose | When to Run | Exit Code |
|-----------|---------|-----------|-----------|
| `test_indicator_functions.py` | Unit test each indicator module | Before capture / After code changes | 0=pass, 1=fail |
| `test_integration.py` | Test schema and end-to-end flow | Before first capture / After schema changes | 0=pass, 1=fail |
| `test_indicators.py` | **Post-capture validation** — Query database and verify all 104 columns have data | **After market close** (3:35 PM) | 0=pass, 1=warn, 2=critical |

---

## Running Tests

### Before Market Open (9:00 AM)

#### 1. Unit Tests — Verify indicator logic

```bash
python3 varaha/test_indicator_functions.py
```

Expected output:
```
TestIndicatorBuffer
============================================================
✅ append_stores_ohlc
✅ volume_accumulation
✅ vwap_calculation_with_volume
✅ vwap_none_without_volume
✅ maxlen_buffer

TestEMACalculation
============================================================
✅ ema_requires_minimum_bars
✅ ema_values_in_range
...

============================================================
RESULTS: 18/18 passed
============================================================
```

**Exit code 0** = Safe to capture  
**Exit code 1** = Fix unit test failures before capturing

---

#### 2. Integration Tests — Verify database flow

```bash
python3 varaha/test_integration.py
```

Expected output:
```
INTEGRATION TESTS
============================================================
✅ database_schema: 104 columns
✅ insert_sample_row
✅ query_coverage
✅ read_only_mode
✅ all_expected_columns_queryable: 15 columns

============================================================
RESULTS: 5/5 passed
============================================================
```

**Exit code 0** = Safe to capture  
**Exit code 1** = Schema error, do not proceed

---

### After Market Close (3:35 PM) — Post-Capture Validation

#### Coverage Test — Verify all 104 columns populated

```bash
python3 varaha/test_indicators.py --date 2026-05-06
```

This queries the database and checks coverage for each of 104 columns:

```
================================================================================
INDICATOR VALIDATION TEST — 2026-05-06
================================================================================

✅ PASS OHLCV
    ✅ open: 100.0%
    ✅ high: 100.0%
    ✅ low: 100.0%
    ✅ close: 100.0%

✅ PASS Base Data
    ✅ spot_price: 95.0%
    ✅ futures_price: 95.0%
    ✅ india_vix: 100.0%
    ✅ open_price: 100.0%

⚠️ WARNING Technical Indicators (EMA/RSI/ADX)
    ✅ ema_5: 100.0%
    ✅ ema_20: 100.0%
    ✅ ema_50: 100.0%
    ✅ rsi: 95.0%
    ⚠️  adx: 88.0% (below 100%)
    ⚠️  atr: 88.0% (below 100%)

✅ PASS Pivot Points (7 levels)
    ✅ pivot_pp: 98.0%
    ✅ pivot_r1: 98.0%
    ...

✅ PASS SMC Indicators (13 columns)
    ✅ smc_strength: 95.0%
    ✅ ob_zone_high: 92.0%
    ...

✅ PASS Multi-Timeframe SuperTrend
    ✅ st_1min_direction: 94.0%
    ✅ st_5min_direction: 92.0%
    ✅ st_15min_direction: 91.0%
    ✅ st_consensus: 90.0%

✅ PASS VWAP & Price
    ✅ vwap: 95.0%  ← This would have been 0% before fix
    ✅ ema20_slope: 94.0%

================================================================================
SUMMARY: 12 pass, 0 warn, 0 fail
================================================================================

🟢 SUCCESS: All indicators at target coverage.
```

---

## Exit Codes & Actions

### Exit Code 0 — All Pass ✅
- All indicators at target coverage (>80-90%)
- Safe to use data for analysis
- **Action**: OK to ask Deepseek to analyze

### Exit Code 1 — Warnings 🟡
- Some indicators 50-80% coverage (below target)
- Still usable but with caveats
- **Action**: Document which indicators are weak, adjust analysis accordingly
- **Common causes**:
  - SMC needs 5+ bars warmup (expect 90% if warmup worked)
  - Pivots depend on prev_day_data (expect 90% after bar 1)
  - Greeks need options data (expect 80-85%)

### Exit Code 2 — Critical 🔴
- Any indicator at 0% coverage (completely broken)
- **Action**: Do NOT use data for trading. Investigate immediately.
- **Debugging steps**:
  1. Check logs for errors: `tail -50 /tmp/varaha_data_capture.log`
  2. Query the indicator: `duckdb varaha/data/varaha_data.duckdb` → `SELECT COUNT(*) FROM market_data WHERE vwap IS NOT NULL;`
  3. Check if function is being called in capture_once()
  4. Run unit tests to isolate the problem

---

## Coverage Thresholds

| Indicator Group | Min Coverage | Why |
|-----------------|--------------|-----|
| OHLCV (baseline) | 100% | Raw market data, must have 100% |
| Base data (spot/futures/VIX) | 80% | Broker may miss 20% occasionally |
| EMA/RSI/ADX | 90% | Needs 5-50 bar warmup, expect ~90% |
| Pivots/Fibonacci | 90% | Needs prev_day_data (1 bar miss) |
| SMC | 85% | Needs 5+ bar warmup (buffer init) |
| Greeks/IV | 80% | Depends on options data availability |
| Multi-timeframe ST | 85% | Needs 10+ bar warmup |
| VWAP | 90% | Now uses futures volume |

---

## Common Test Failures & Fixes

### ❌ VWAP Coverage 0%
```
❌ VWAP & Price: vwap: 0.0%
```

**Cause**: No volume being passed to `buf.append()`  
**Fix**: Use futures volume (done in VWAP fix on May 5)  
**Verify**: `buf.append(spot, spot, spot, spot, v=futures_vol)`

---

### ❌ SMC Coverage 0%
```
❌ SMC Indicators (13 columns): smc_strength: 0.0%
```

**Cause**: Buffer hasn't warmed up (< 5 bars)  
**Expected**: First 5 bars will be NULL, rest ~90%  
**Verify**: Run test at 9:25 AM (after 10 min trading)

---

### ❌ Pivots/Fibonacci Coverage 0%
```
❌ Pivot Points (7 levels): pivot_pp: 0.0%
```

**Cause**: `prev_day_data` not loaded at start of day  
**Fix**: Add to capture_once():
```python
if prev_day_data is None and not daily_done:
    prev_day_data = get_prev_day_summary(db, date_str, ds.index)
```

---

### ⚠️ Greeks Coverage 40%
```
⚠️ Advanced Indicators — IV & Greeks: agg_theta: 40.0%
```

**Cause**: Options data not captured (symbol bug, broker unreachable)  
**Expected**: 80%+ once options data flows  
**Debug**: Check option_snapshots table: `SELECT COUNT(*) FROM option_snapshots WHERE date='2026-05-06';`

---

## Recommended Testing Flow for May 6

```
9:00 AM   → Run unit + integration tests
9:14 AM   → Capture processes start (cron)
9:15 AM   → Market opens
9:25 AM   → Check first coverage test (optional)
           SELECT COUNT(*) FROM market_data;  
           → Should see ~10 rows (warmup period)

15:35 PM  → Market closed, run full coverage test
           python3 varaha/test_indicators.py --date 2026-05-06

           ✅ = Safe for Deepseek analysis
           ⚠️  = Note warnings in analysis briefing
           🔴 = Debug first, do not analyze
```

---

## Adding New Indicators

When you add a new column to the schema:

1. **Add to test_indicators.py** — Add column to appropriate INDICATOR_GROUPS dict
2. **Set min_coverage** — Based on whether it needs warmup
3. **Run test after capture** — Verify it's calculating

Example: If you add `volatility_regime` column:
```python
'Volatility Analysis': {
    'columns': ['volatility_regime', 'vol_percentile'],
    'min_coverage': 90,
    'min_value': None,
    'max_value': None,
}
```

---

## Key Metrics from Tests

After running coverage test, document:

```
Date: 2026-05-06
Status: ✅ All pass

Coverage Summary:
- 104/104 columns exist
- 98 columns at 90%+ coverage
- 4 columns at 80-90% (expected: Greeks, IV)
- 2 columns at 50-80% (acceptable: Pivots may need prev_day fix)
- 0 columns at 0% (no critical failures)

Recommendations:
- Safe to proceed with analysis
- Consider Greeks results with 20% null rate
- Pivots may be weak first 1-2 hours (check after 9:25 AM)
```

---

## Files

- `test_indicator_functions.py` — 18 unit tests, ~5 min runtime
- `test_integration.py` — 5 integration tests, <1 min runtime
- `test_indicators.py` — Coverage test (queries database), ~5-10 sec runtime

**Total pre-capture runtime**: ~6 min  
**Post-capture runtime**: ~5 sec
