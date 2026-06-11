# Indicator Testing Checklist — May 6, 2026

## 🔵 Before Market Opens (9:00 AM)

### Unit Tests
```bash
python3 varaha/test_indicator_functions.py
```

- [ ] Output: `RESULTS: 18/18 passed`
- [ ] Exit code: `0`
- [ ] If ❌: Fix and rerun before proceeding

### Integration Tests
```bash
python3 varaha/test_integration.py
```

- [ ] Output: `RESULTS: 5/5 passed`
- [ ] Exit code: `0`
- [ ] If ❌: Investigate schema before proceeding

### Pre-Capture Status
- [ ] Both unit + integration tests passing
- [ ] Logs clean (no errors in previous sessions)
- [ ] Database readable: `duckdb varaha/data/varaha_data.duckdb`

**Decision**: ✅ OK to start capture at 9:14 AM

---

## 🟢 Market Opens (9:15 AM)

### Capture Running
- [ ] Check cron: `ps aux | grep data_capture`
  - Expected: 2 processes (NIFTY + SENSEX)
  - If missing: Check `/tmp/varaha_watchdog.log`

- [ ] Check logs: `tail -20 /tmp/varaha_data_capture.log`
  - Expected: "Inserted row..." messages every minute
  - Red flags: "ERROR", "exception", "timeout"

### Optional: Early Coverage Check (9:25 AM)
```bash
duckdb varaha/data/varaha_data.duckdb
> SELECT COUNT(*) FROM market_data WHERE date=CURRENT_DATE;
```
- Expected: ~10 rows (after 10 min trading)
- If 0: Capture not running, check logs

---

## 🔴 Market Closes (3:35 PM)

### Coverage Test
```bash
python3 varaha/test_indicators.py --date 2026-05-06
```

**Save output**:
```bash
python3 varaha/test_indicators.py --date 2026-05-06 | tee /tmp/test_coverage_2026_05_06.txt
```

### Interpret Results

#### ✅ Exit code 0 (All Pass)
```
SUMMARY: 12 pass, 0 warn, 0 fail
🟢 SUCCESS: All indicators at target coverage.
```

- [ ] All 104 columns accounted for
- [ ] No column below 80% coverage
- [ ] VWAP: 90%+ ✅ (not 0% like May 4)
- [ ] SMC: 85%+ ✅
- [ ] Pivots: 90%+ ✅
- [ ] Multi-timeframe ST: 85%+ ✅
- [ ] Decision: **OK to proceed with analysis**

#### ⚠️ Exit code 1 (Warnings)
```
SUMMARY: 11 pass, 1 warn, 0 fail
🟡 WARNING: Some indicators below threshold.
```

- [ ] Review which indicators are weak
- [ ] Common causes:
  - SMC < 85%: Buffer warmup delayed (acceptable if > 80%)
  - Pivots < 90%: prev_day_data not loaded (needs fix)
  - Greeks < 80%: Options data flow issue
  - IV < 80%: Options data incomplete

**Decision**: Document warnings, proceed with caution

#### 🔴 Exit code 2 (Critical)
```
SUMMARY: 10 pass, 0 warn, 2 fail
🔴 CRITICAL: Some indicators at 0% coverage.
```

- [ ] DO NOT analyze
- [ ] Identify which indicator(s) at 0%
- [ ] Debug:
  ```bash
  # Example: VWAP at 0%
  duckdb varaha/data/varaha_data.duckdb
  > SELECT COUNT(*) FROM market_data WHERE vwap IS NOT NULL;
  → Should show > 300 (not 0)
  
  # Check logs
  tail -100 /tmp/varaha_data_capture.log | grep -i "vwap\|error"
  ```
- [ ] Fix the issue
- [ ] Rerun test
- [ ] Only proceed when exit code 0 or 1

### Sample Output to Expect ✅

```
================================================================================
INDICATOR VALIDATION TEST — 2026-05-06
================================================================================

✅ OHLCV
    ✅ open: 100.0%
    ✅ high: 100.0%
    ✅ low: 100.0%
    ✅ close: 100.0%

✅ Base Data
    ✅ spot_price: 98.5%
    ✅ futures_price: 98.0%
    ✅ india_vix: 100.0%
    ✅ open_price: 100.0%

✅ Technical Indicators (EMA/RSI/ADX)
    ✅ ema_5: 99.0%
    ✅ ema_20: 99.0%
    ✅ ema_50: 98.0%
    ✅ rsi: 95.5%
    ✅ adx: 93.0%
    ✅ atr: 93.0%

✅ Bollinger Bands
    ✅ bb_pct_b: 94.0%
    ✅ bb_width: 94.0%

✅ Pivot Points (7 levels)
    ✅ pivot_pp: 96.0%
    ✅ pivot_r1: 96.0%
    ✅ pivot_r2: 96.0%
    ✅ pivot_r3: 96.0%
    ✅ pivot_s1: 96.0%
    ✅ pivot_s2: 96.0%
    ✅ pivot_s3: 96.0%

✅ Fibonacci (7 levels)
    ✅ fib_0: 96.0%
    ✅ fib_236: 96.0%
    ✅ fib_382: 96.0%
    ✅ fib_50: 96.0%
    ✅ fib_618: 96.0%
    ✅ fib_786: 96.0%
    ✅ fib_100: 96.0%

✅ Opening Range
    ✅ open_range_high: 98.5%
    ✅ open_range_low: 98.5%

✅ SMC Indicators (13 columns)
    ✅ ob_zone_high: 91.0%
    ✅ ob_zone_low: 91.0%
    ✅ ob_strength: 91.0%
    ✅ fvg_high: 89.0%
    ✅ fvg_low: 89.0%
    ✅ fvg_mitigated: 89.0%
    ✅ swing_high: 90.5%
    ✅ swing_low: 90.5%
    ✅ liquidity_swept: 88.0%
    ✅ structure_type: 90.0%
    ✅ structure_confirmed: 90.0%
    ✅ structure_next_target: 88.0%
    ✅ smc_strength: 92.0%

✅ Advanced Indicators — IV & Greeks
    ✅ iv_rank: 87.0%
    ✅ iv_term_structure: 87.0%
    ✅ historical_vol_20: 88.0%
    ✅ historical_vol_60: 86.0%
    ✅ agg_delta: 85.0%
    ✅ agg_gamma: 85.0%
    ✅ agg_vega: 85.0%
    ✅ agg_theta: 85.0%

✅ Advanced Indicators — Options & Sentiment
    ✅ pcr_ratio: 83.0%
    ✅ pcr_sentiment: 83.0%
    ✅ max_pain: 82.0%
    ✅ oi_concentration: 81.0%
    ✅ iv_skew: 80.0%
    ✅ session_phase: 98.0%
    ✅ session_pct: 98.0%

✅ Multi-Timeframe SuperTrend
    ✅ st_1min_direction: 94.5%
    ✅ st_1min_value: 94.5%
    ✅ st_5min_direction: 92.0%
    ✅ st_5min_value: 92.0%
    ✅ st_15min_direction: 91.0%
    ✅ st_15min_value: 91.0%
    ✅ st_consensus: 90.5%

✅ VWAP & Price
    ✅ vwap: 95.5%  ← THIS WAS 0% BEFORE FIX!
    ✅ ema20_slope: 94.0%

================================================================================
SUMMARY: 12 pass, 0 warn, 0 fail
================================================================================

🟢 SUCCESS: All indicators at target coverage.
```

---

## 📊 Next Steps

### If ✅ Exit Code 0:
1. Document coverage percentages
2. Note any columns just barely meeting threshold (80-82%)
3. Prepare briefing for Deepseek:
   ```
   May 6 data quality validated:
   - All 104 indicators captured
   - Coverage: 80-100% across all groups
   - VWAP now calculating correctly (95.5%)
   - SMC working (92% coverage)
   - Options data flowing (Greeks 85%)
   ```
4. Ask Deepseek to analyze May 6 vs May 4

### If ⚠️ Exit Code 1:
1. Save the coverage report
2. Create brief summary of warnings
3. Proceed with analysis BUT note caveats:
   ```
   May 6 data quality:
   - All critical indicators present
   - Greeks at 80% (acceptable for options analysis)
   - SMC at 92% (buffer warmup successful)
   ⚠️ Note: Some indicators below ideal, see test output
   ```
4. Ask Deepseek to note limitations in analysis

### If 🔴 Exit Code 2:
1. **STOP** — do not analyze
2. Save the coverage report
3. Identify the broken indicator(s)
4. Debug according to common causes in TESTING_GUIDE.md
5. Fix the issue
6. Re-run test
7. Only proceed once exit code is 0 or 1

---

## 🛠️ Quick Debug Commands

If coverage test shows issue with specific indicator:

```bash
# Connect to database
duckdb varaha/data/varaha_data.duckdb

# Check specific column
SELECT COUNT(*) as total, 
       SUM(CASE WHEN vwap IS NOT NULL THEN 1 ELSE 0 END) as non_null
FROM market_data
WHERE date='2026-05-06';

# Check for errors in logs
tail -100 /tmp/varaha_data_capture.log | grep -i "error\|exception\|critical"

# Check row count
SELECT COUNT(*) FROM market_data WHERE date='2026-05-06';

# Sample values
SELECT timestamp, vwap, smc_strength, st_consensus 
FROM market_data 
WHERE date='2026-05-06' 
LIMIT 5;
```

---

## 📝 Completion Checklist

- [ ] Unit tests: ✅ PASS
- [ ] Integration tests: ✅ PASS
- [ ] Coverage test: ✅ PASS (exit code 0-1)
- [ ] All 104 columns accounted for
- [ ] No critical failures (exit code 2)
- [ ] Coverage report saved: `/tmp/test_coverage_2026_05_06.txt`
- [ ] Ready to brief Deepseek

**Status**: 🟢 READY FOR ANALYSIS

---

**Time to complete all tests**: ~15 minutes total
- Before open: 7 minutes (unit + integration)
- After close: <10 seconds (coverage test)
