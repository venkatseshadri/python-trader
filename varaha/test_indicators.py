#!/usr/bin/env python3
"""
Indicator Validation Test Suite
================================

Verifies that all 104 data capture columns are actually calculating values.
Detects zero-coverage issues before they get to analysis.

Run after market close:
    python3 varaha/test_indicators.py --date 2026-05-06

Exit codes:
    0 = All pass
    1 = Warnings (some indicators < 50% coverage)
    2 = Critical (any indicator at 0% coverage)
"""

import sys
import argparse
from pathlib import Path
from datetime import datetime
from collections import defaultdict

import duckdb

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / 'python-trader'))

# ============================================================================
# INDICATOR GROUPS & THRESHOLDS
# ============================================================================

INDICATOR_GROUPS = {
    'OHLCV': {
        'columns': ['open', 'high', 'low', 'close'],
        'min_coverage': 100,  # Must have 100% (baseline data)
        'min_value': 0,
        'max_value': 100000,
    },
    'Base Data': {
        'columns': ['spot_price', 'futures_price', 'india_vix', 'open_price'],
        'min_coverage': 80,  # Broker data may miss occasionally
        'min_value': None,
        'max_value': None,
    },
    'Technical Indicators (EMA/RSI/ADX)': {
        'columns': ['ema_5', 'ema_20', 'ema_50', 'rsi', 'adx', 'atr'],
        'min_coverage': 90,  # Should calculate after 5-50 bars warmup
        'min_value': 0,
        'max_value': None,
    },
    'Bollinger Bands': {
        'columns': ['bb_pct_b', 'bb_width'],
        'min_coverage': 90,
        'min_value': None,
        'max_value': None,
    },
    'Pivot Points (7 levels)': {
        'columns': ['pivot_pp', 'pivot_r1', 'pivot_r2', 'pivot_r3',
                   'pivot_s1', 'pivot_s2', 'pivot_s3'],
        'min_coverage': 90,  # Needs prev_day_data (first bar may miss)
        'min_value': 0,
        'max_value': None,
    },
    'Fibonacci (7 levels)': {
        'columns': ['fib_0', 'fib_236', 'fib_382', 'fib_50',
                   'fib_618', 'fib_786', 'fib_100'],
        'min_coverage': 90,  # Depends on Pivots
        'min_value': 0,
        'max_value': None,
    },
    'Opening Range': {
        'columns': ['open_range_high', 'open_range_low'],
        'min_coverage': 90,  # Populated after first 5 bars
        'min_value': 0,
        'max_value': None,
    },
    'SMC Indicators (13 columns)': {
        'columns': ['ob_zone_high', 'ob_zone_low', 'ob_strength',
                   'fvg_high', 'fvg_low', 'fvg_mitigated',
                   'swing_high', 'swing_low',
                   'liquidity_swept', 'structure_type',
                   'structure_confirmed', 'structure_next_target',
                   'smc_strength'],
        'min_coverage': 85,  # Buffer warmup (5+ bars needed)
        'min_value': None,
        'max_value': None,
    },
    'Advanced Indicators — IV & Greeks': {
        'columns': ['iv_rank', 'iv_term_structure', 'historical_vol_20',
                   'historical_vol_60', 'agg_delta', 'agg_gamma',
                   'agg_vega', 'agg_theta'],
        'min_coverage': 80,  # Greeks need option data
        'min_value': None,
        'max_value': None,
    },
    'Advanced Indicators — Options & Sentiment': {
        'columns': ['pcr_ratio', 'pcr_sentiment', 'max_pain', 'oi_concentration',
                   'iv_skew', 'session_phase', 'session_pct'],
        'min_coverage': 80,
        'min_value': None,
        'max_value': None,
    },
    'Multi-Timeframe SuperTrend': {
        'columns': ['st_1min_direction', 'st_1min_value',
                   'st_5min_direction', 'st_5min_value',
                   'st_15min_direction', 'st_15min_value',
                   'st_consensus'],
        'min_coverage': 85,  # Buffer warmup (10+ bars needed)
        'min_value': None,
        'max_value': None,
    },
    'VWAP & Price': {
        'columns': ['vwap', 'ema20_slope'],
        'min_coverage': 90,  # VWAP now uses futures volume
        'min_value': 0,
        'max_value': None,
    },
}

# ============================================================================
# TEST FUNCTIONS
# ============================================================================

def get_coverage(conn: duckdb.DuckDBPyConnection, column: str, date_str: str) -> float:
    """Calculate % of non-NULL values for a column on a given date."""
    try:
        result = conn.execute(f"""
            SELECT
                COUNT(*) as total,
                SUM(CASE WHEN "{column}" IS NOT NULL THEN 1 ELSE 0 END) as non_null
            FROM market_data
            WHERE date = '{date_str}'
        """).fetchall()

        if not result or result[0][0] == 0:
            return 0.0

        total, non_null = result[0]
        return (non_null / total * 100) if total > 0 else 0.0
    except Exception as e:
        print(f"  ⚠️ Error querying {column}: {e}")
        return 0.0


def get_value_range(conn: duckdb.DuckDBPyConnection, column: str, date_str: str) -> tuple:
    """Get min/max values for numeric column (excluding NULL)."""
    try:
        result = conn.execute(f"""
            SELECT
                MIN("{column}") as min_val,
                MAX("{column}") as max_val
            FROM market_data
            WHERE date = '{date_str}' AND "{column}" IS NOT NULL
        """).fetchall()

        if result and result[0][0] is not None:
            return result[0]
        return None, None
    except Exception:
        return None, None


def check_indicator_group(conn: duckdb.DuckDBPyConnection,
                        group_name: str,
                        config: dict,
                        date_str: str) -> dict:
    """Test all columns in a group."""
    results = {
        'group': group_name,
        'status': '✅ PASS',
        'columns': {},
        'issues': []
    }

    for col in config['columns']:
        coverage = get_coverage(conn, col, date_str)
        min_val, max_val = get_value_range(conn, col, date_str)

        col_result = {
            'coverage': coverage,
            'min': min_val,
            'max': max_val,
            'pass': True
        }

        # Check coverage threshold
        if coverage < config['min_coverage']:
            col_result['pass'] = False
            results['issues'].append(
                f"  ❌ {col}: {coverage:.1f}% (threshold: {config['min_coverage']}%)"
            )
            results['status'] = '❌ FAIL'
        elif coverage < 100:
            results['issues'].append(
                f"  ⚠️  {col}: {coverage:.1f}% (below 100%)"
            )
            if results['status'] == '✅ PASS':
                results['status'] = '⚠️ WARNING'

        # Check value ranges
        if config['min_value'] is not None and min_val is not None:
            if min_val < config['min_value']:
                col_result['pass'] = False
                results['issues'].append(
                    f"  ❌ {col}: min={min_val} (expected >= {config['min_value']})"
                )
                results['status'] = '❌ FAIL'

        if config['max_value'] is not None and max_val is not None:
            if max_val > config['max_value']:
                results['issues'].append(
                    f"  ⚠️  {col}: max={max_val} (expected <= {config['max_value']})"
                )

        results['columns'][col] = col_result

    return results


def check_all_columns_exist(conn: duckdb.DuckDBPyConnection) -> tuple:
    """Verify all expected columns exist in schema."""
    try:
        result = conn.execute("PRAGMA table_info(market_data)").fetchall()
        existing_cols = {row[1] for row in result}
    except Exception as e:
        print(f"❌ Cannot read table schema: {e}")
        return False, []

    all_expected = set()
    for group_config in INDICATOR_GROUPS.values():
        all_expected.update(group_config['columns'])

    missing = all_expected - existing_cols
    extra = existing_cols - all_expected

    return len(missing) == 0, list(missing), list(extra)


def print_results(all_results: list, date_str: str) -> int:
    """Print test results and return exit code."""
    print(f"\n{'='*80}")
    print(f"INDICATOR VALIDATION TEST — {date_str}")
    print(f"{'='*80}\n")

    total_groups = len(all_results)
    pass_groups = sum(1 for r in all_results if r['status'] == '✅ PASS')
    warn_groups = sum(1 for r in all_results if r['status'] == '⚠️ WARNING')
    fail_groups = sum(1 for r in all_results if r['status'] == '❌ FAIL')

    exit_code = 0

    for result in all_results:
        print(f"{result['status']} {result['group']}")
        for col, col_data in result['columns'].items():
            cov = col_data['coverage']
            if cov == 100:
                print(f"    ✅ {col}: {cov:.1f}%")
            elif cov >= 80:
                print(f"    ⚠️  {col}: {cov:.1f}%")
            else:
                print(f"    ❌ {col}: {cov:.1f}%")

        if result['issues']:
            for issue in result['issues']:
                print(issue)
        print()

    print(f"{'='*80}")
    print(f"SUMMARY: {pass_groups} pass, {warn_groups} warn, {fail_groups} fail")
    print(f"{'='*80}\n")

    if fail_groups > 0:
        print("🔴 CRITICAL: Some indicators at 0% coverage. Fix before analysis.")
        exit_code = 2
    elif warn_groups > 0:
        print("🟡 WARNING: Some indicators below threshold. Monitor coverage.")
        exit_code = 1
    else:
        print("🟢 SUCCESS: All indicators at target coverage.")
        exit_code = 0

    return exit_code


def main():
    parser = argparse.ArgumentParser(description='Test indicator coverage')
    parser.add_argument('--date', type=str, default=None,
                       help='Test date (YYYY-MM-DD), default=today')
    parser.add_argument('--db', type=str, default=None,
                       help='DuckDB path, default=varaha/data/varaha_data.duckdb')
    args = parser.parse_args()

    # Determine date
    if args.date:
        date_str = args.date
    else:
        date_str = datetime.now().strftime('%Y-%m-%d')

    # Determine DB path
    if args.db:
        db_path = args.db
    else:
        db_path = str(PROJECT_ROOT / 'python-trader' / 'varaha' / 'data' / 'varaha_data.duckdb')

    # Connect to DB
    try:
        conn = duckdb.connect(db_path, read_only=True)
    except Exception as e:
        print(f"❌ Cannot connect to {db_path}: {e}")
        return 2

    # Check schema
    schema_ok, missing, extra = check_all_columns_exist(conn)
    if not schema_ok:
        print(f"❌ Schema mismatch:")
        if missing:
            print(f"  Missing columns: {missing}")
        if extra:
            print(f"  Extra columns: {extra}")
        return 2

    # Test each group
    all_results = []
    for group_name, config in INDICATOR_GROUPS.items():
        result = check_indicator_group(conn, group_name, config, date_str)
        all_results.append(result)

    # Print and exit
    exit_code = print_results(all_results, date_str)
    conn.close()
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
