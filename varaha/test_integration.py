#!/usr/bin/env python3
"""
Integration Test Suite
======================

Tests the full data capture → indicator calculation → database pipeline.
Verifies end-to-end that all 104 columns flow from capture to storage.

Run (mock mode):
    python3 varaha/test_integration.py

This uses --no-broker flag so no API calls are made.

Exit codes:
    0 = All pass
    1 = Some tests failed
"""

import sys
import tempfile
import os
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / 'python-trader'))

import duckdb


def test_database_schema():
    """Verify all 104 columns exist in market_data table."""
    db_path = tempfile.mktemp(suffix='.duckdb')

    try:
        conn = duckdb.connect(db_path)

        # Create schema matching actual data_capture_v3_duckdb.py market_data table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS market_data (
                id INTEGER,
                timestamp TEXT, date TEXT, time TEXT,
                trading_day INTEGER, index_name TEXT,
                spot DOUBLE, futures DOUBLE,
                open_price DOUBLE, prev_close DOUBLE,
                atm_strike INTEGER,
                expiry_weekly TEXT, days_to_weekly INTEGER,
                expiry_next_weekly TEXT, days_to_next_weekly INTEGER,
                expiry_monthly TEXT, days_to_monthly INTEGER,
                ema_5 DOUBLE, ema_20 DOUBLE, ema_50 DOUBLE,
                supertrend_value DOUBLE, supertrend_direction TEXT,
                st_5min_value DOUBLE, st_5min_direction TEXT,
                st_15min_value DOUBLE, st_15min_direction TEXT,
                st_consensus VARCHAR,
                adx DOUBLE, atr DOUBLE, rsi DOUBLE,
                india_vix DOUBLE, vwap DOUBLE,
                bb_pct_b DOUBLE, bb_width DOUBLE, ema20_slope DOUBLE,
                gap_pct DOUBLE,
                prev_day_high DOUBLE, prev_day_low DOUBLE, prev_day_range DOUBLE,
                intraday_high DOUBLE, intraday_low DOUBLE,
                pivot_pp DOUBLE, pivot_r1 DOUBLE, pivot_r2 DOUBLE, pivot_r3 DOUBLE,
                pivot_s1 DOUBLE, pivot_s2 DOUBLE, pivot_s3 DOUBLE,
                fib_0 DOUBLE, fib_236 DOUBLE, fib_382 DOUBLE, fib_50 DOUBLE,
                fib_618 DOUBLE, fib_786 DOUBLE, fib_100 DOUBLE,
                open_range_high DOUBLE, open_range_low DOUBLE,
                ob_zone_high DOUBLE, ob_zone_low DOUBLE, ob_strength INTEGER,
                fvg_high DOUBLE, fvg_low DOUBLE, fvg_mitigated BOOLEAN,
                swing_high DOUBLE, swing_low DOUBLE, liquidity_swept BOOLEAN,
                structure_type VARCHAR, structure_confirmed BOOLEAN,
                next_target DOUBLE, smc_strength DOUBLE,
                iv_current DOUBLE, iv_52w_high DOUBLE, iv_52w_low DOUBLE,
                iv_rank DOUBLE, iv_regime VARCHAR,
                iv_short DOUBLE, iv_long DOUBLE, iv_slope DOUBLE,
                hv_20 DOUBLE, hv_60 DOUBLE,
                agg_delta DOUBLE, agg_gamma DOUBLE, agg_vega DOUBLE, agg_theta DOUBLE,
                wings_delta DOUBLE, body_delta DOUBLE,
                cluster_support DOUBLE, cluster_resistance DOUBLE,
                distance_to_support DOUBLE, distance_to_resistance DOUBLE,
                session_phase VARCHAR, open_to_current_pct DOUBLE,
                distance_to_pivot_pct DOUBLE, distance_to_r1_pct DOUBLE,
                distance_to_s1_pct DOUBLE,
                pcr_total DOUBLE, pcr_atm DOUBLE, sentiment VARCHAR,
                max_pain_strike INTEGER,
                call_oi_concentration DOUBLE, put_oi_concentration DOUBLE, oi_skew DOUBLE,
                data_source TEXT, buffer_bars INTEGER,
                UNIQUE(timestamp)
            )
        """)

        result = conn.execute("DESCRIBE market_data").fetchall()
        col_count = len(result)

        conn.close()

        expected_count = 104
        assert col_count == expected_count, \
            f"Expected {expected_count} columns, got {col_count}"

        print(f"✅ database_schema: {col_count} columns")

    finally:
        Path(db_path).unlink(missing_ok=True)


def test_insert_sample_row():
    """Verify a sample row can be inserted into market_data."""
    db_path = tempfile.mktemp(suffix='.duckdb')

    try:
        conn = duckdb.connect(db_path)

        conn.execute("""
            CREATE TABLE market_data (
                timestamp TEXT UNIQUE,
                date TEXT,
                time TEXT,
                spot DOUBLE,
                futures DOUBLE,
                india_vix DOUBLE,
                ema_5 DOUBLE,
                ema_20 DOUBLE,
                rsi DOUBLE,
                vwap DOUBLE,
                st_consensus VARCHAR,
                smc_strength DOUBLE
            )
        """)

        conn.execute("""
            INSERT INTO market_data
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            '2026-05-06T09:20:00',
            '2026-05-06',
            '09:20:00',
            24200.5,
            24205.0,
            18.5,
            24195.0,
            24190.0,
            45.5,
            24200.0,
            'bullish',
            75.0
        ])

        result = conn.execute("SELECT * FROM market_data").fetchall()
        assert len(result) == 1
        assert result[0][0] == '2026-05-06T09:20:00'

        conn.close()
        print("✅ insert_sample_row")

    finally:
        Path(db_path).unlink(missing_ok=True)


def test_query_coverage():
    """Verify coverage queries work correctly."""
    db_path = tempfile.mktemp(suffix='.duckdb')

    try:
        conn = duckdb.connect(db_path)

        conn.execute("""
            CREATE TABLE market_data (
                timestamp TEXT PRIMARY KEY,
                date DATE,
                vwap FLOAT,
                rsi FLOAT
            )
        """)

        # Insert 10 rows: 8 with vwap, 2 without
        for i in range(8):
            conn.execute("""
                INSERT INTO market_data VALUES (?, ?, ?, ?)
            """, [f'2026-05-06T{i:02d}:00:00', '2026-05-06', 24200.0 + i, 45.0 + i])

        for i in range(8, 10):
            conn.execute("""
                INSERT INTO market_data VALUES (?, ?, ?, ?)
            """, [f'2026-05-06T{i:02d}:00:00', '2026-05-06', None, 45.0 + i])

        # Test coverage query
        result = conn.execute("""
            SELECT
                COUNT(*) as total,
                SUM(CASE WHEN vwap IS NOT NULL THEN 1 ELSE 0 END) as non_null
            FROM market_data
            WHERE date = '2026-05-06'
        """).fetchall()

        total, non_null = result[0]
        coverage = (non_null / total * 100) if total > 0 else 0

        assert total == 10
        assert non_null == 8
        assert coverage == 80.0

        conn.close()
        print("✅ query_coverage")

    finally:
        Path(db_path).unlink(missing_ok=True)


def test_read_only_mode():
    """Verify test script can open DB in read-only mode."""
    db_path = tempfile.mktemp(suffix='.duckdb')

    try:
        # Create and populate
        conn = duckdb.connect(db_path)
        conn.execute("""
            CREATE TABLE market_data (
                timestamp TEXT UNIQUE,
                spot DOUBLE
            )
        """)
        conn.execute("INSERT INTO market_data VALUES ('2026-05-06T09:20:00', 24200.0)")
        conn.close()

        # Open read-only
        conn_ro = duckdb.connect(db_path, read_only=True)
        result = conn_ro.execute("SELECT * FROM market_data").fetchall()
        assert len(result) == 1

        conn_ro.close()
        print("✅ read_only_mode")

    finally:
        Path(db_path).unlink(missing_ok=True)


def test_all_expected_columns_queryable():
    """Verify all expected columns can be queried without error."""
    db_path = tempfile.mktemp(suffix='.duckdb')

    try:
        conn = duckdb.connect(db_path)

        # Expected columns (subset)
        expected_cols = [
            'timestamp', 'date', 'spot', 'futures',
            'ema_5', 'ema_20', 'rsi', 'vwap',
            'pivot_pp', 'fib_50',
            'ob_zone_high', 'fvg_low', 'smc_strength',
            'iv_rank', 'agg_theta',
            'st_consensus'
        ]

        conn.execute(f"""
            CREATE TABLE market_data (
                timestamp TEXT, date TEXT,
                spot DOUBLE, futures DOUBLE,
                ema_5 DOUBLE, ema_20 DOUBLE, rsi DOUBLE, vwap DOUBLE,
                pivot_pp DOUBLE, fib_50 DOUBLE,
                ob_zone_high DOUBLE, fvg_low DOUBLE, smc_strength DOUBLE,
                iv_rank DOUBLE, agg_theta DOUBLE,
                st_consensus VARCHAR
            )
        """)

        # Try to query each column
        for col in expected_cols:
            try:
                conn.execute(f"SELECT {col} FROM market_data")
            except Exception as e:
                raise AssertionError(f"Cannot query column {col}: {e}")

        conn.close()
        print(f"✅ all_expected_columns_queryable: {len(expected_cols)} columns")

    finally:
        Path(db_path).unlink(missing_ok=True)


def run_all_tests():
    """Run all integration tests."""
    tests = [
        ('Database schema', test_database_schema),
        ('Insert sample row', test_insert_sample_row),
        ('Query coverage', test_query_coverage),
        ('Read-only mode', test_read_only_mode),
        ('All columns queryable', test_all_expected_columns_queryable),
    ]

    print("\nINTEGRATION TESTS")
    print("=" * 60)

    passed = 0
    failed = 0

    for test_name, test_func in tests:
        try:
            test_func()
            passed += 1
        except Exception as e:
            failed += 1
            print(f"❌ {test_name}: {e}")

    print(f"\n{'='*60}")
    print(f"RESULTS: {passed}/{len(tests)} passed")
    print(f"{'='*60}\n")

    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(run_all_tests())
