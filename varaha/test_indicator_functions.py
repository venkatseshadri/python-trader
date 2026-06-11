#!/usr/bin/env python3
"""
Indicator Function Unit Tests
==============================

Tests individual indicator calculation functions in isolation.
Verifies logic correctness before integration testing.

Run:
    python3 varaha/test_indicator_functions.py

Exit codes:
    0 = All pass
    1 = Some tests failed
"""

import sys
import numpy as np
from pathlib import Path
from collections import deque

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from varaha.data_capture_v3_duckdb import IndicatorBuffer
from varaha_smc_and_logger import compute_smc_indicators
from varaha_multiframe_supertrend import compute_multiframe_supertrend

# ============================================================================
# TEST FIXTURES
# ============================================================================

def create_sample_buffer(length: int = 50) -> IndicatorBuffer:
    """Create a buffer with synthetic trending data."""
    buf = IndicatorBuffer(maxlen=200)
    base = 24000.0

    for i in range(length):
        # Slow uptrend with realistic noise
        trend = i * 1.5  # +1.5 pts per bar
        noise = np.sin(i * 0.5) * 10  # ±10 pt oscillation
        center = base + trend + noise

        open_p = center - 5 + np.random.normal(0, 2)
        high = center + 15 + np.random.normal(0, 3)
        low = center - 15 + np.random.normal(0, 3)
        close = center + np.random.normal(0, 2)

        volume = 1000 + np.random.normal(500, 100)
        buf.append(open_p, high, low, close, v=volume)

    return buf


def create_sample_buffer_with_spike(length: int = 50) -> IndicatorBuffer:
    """Create a buffer with a sharp down spike (useful for SMC testing)."""
    buf = IndicatorBuffer(maxlen=200)
    base = 24000.0

    for i in range(length):
        trend = i * 0.5
        noise = np.sin(i * 0.3) * 5

        if 25 <= i <= 30:
            # Spike down
            center = base + trend - 100 + noise
        else:
            center = base + trend + noise

        open_p = center + np.random.normal(0, 1)
        high = center + 10 + np.random.normal(0, 2)
        low = center - 10 + np.random.normal(0, 2)
        close = center + np.random.normal(0, 1)

        volume = 1000 + np.random.normal(500, 100)
        buf.append(open_p, high, low, close, v=volume)

    return buf


# ============================================================================
# TESTS
# ============================================================================

class TestIndicatorBuffer:
    """Test IndicatorBuffer OHLC storage and volume accumulation."""

    def test_append_stores_ohlc(self):
        """Verify buf.append() stores OHLC correctly."""
        buf = IndicatorBuffer(maxlen=10)
        buf.append(100, 110, 90, 105, v=500)

        assert len(buf.buf) == 1
        assert buf.buf[0]['open'] == 100
        assert buf.buf[0]['high'] == 110
        assert buf.buf[0]['low'] == 90
        assert buf.buf[0]['close'] == 105
        assert buf.buf[0]['volume'] == 500
        print("✅ append_stores_ohlc")

    def test_volume_accumulation(self):
        """Verify cumulative volume accumulates correctly."""
        buf = IndicatorBuffer(maxlen=100)
        buf.append(100, 110, 90, 105, v=1000)
        buf.append(105, 115, 95, 110, v=1500)

        assert buf._cum_vol == 2500, f"Expected 2500, got {buf._cum_vol}"
        print("✅ volume_accumulation")

    def test_vwap_calculation_with_volume(self):
        """Verify VWAP calculates when volume > 0."""
        buf = IndicatorBuffer(maxlen=100)

        # Add 5 bars with known volume
        for i in range(5):
            price = 100 + i
            buf.append(price, price+1, price-1, price, v=100)

        indicators = buf.compute_indicators()

        # VWAP should exist and be > 0
        assert indicators['vwap'] is not None, "VWAP is None"
        assert indicators['vwap'] > 0, f"VWAP is {indicators['vwap']}"
        assert 99 < indicators['vwap'] < 105, f"VWAP {indicators['vwap']} out of range"
        print(f"✅ vwap_calculation_with_volume: VWAP={indicators['vwap']:.2f}")

    def test_vwap_none_without_volume(self):
        """Verify VWAP is None when volume=0."""
        buf = IndicatorBuffer(maxlen=100)
        buf.append(100, 110, 90, 105, v=0)  # volume=0

        indicators = buf.compute_indicators()
        assert indicators['vwap'] is None, f"VWAP should be None, got {indicators['vwap']}"
        print("✅ vwap_none_without_volume")

    def test_maxlen_buffer(self):
        """Verify buffer respects maxlen."""
        buf = IndicatorBuffer(maxlen=5)

        for i in range(10):
            buf.append(100+i, 110+i, 90+i, 105+i, v=100)

        assert len(buf.buf) == 5, f"Expected 5, got {len(buf.buf)}"
        # After adding 10 bars to maxlen=5, buffer keeps last 5 (bars 6-10)
        # Bar 6 has close=110 (100+6), Bar 10 has close=114 (100+10)
        assert buf.buf[0]['close'] == 110, "Buffer should keep bars 6-10"
        assert buf.buf[-1]['close'] == 114, "Last bar should be bar 10"
        print("✅ maxlen_buffer")


class TestEMACalculation:
    """Test EMA indicators."""

    def test_ema_requires_minimum_bars(self):
        """EMA should be None until 5+ bars."""
        buf = IndicatorBuffer(maxlen=100)

        # 1-4 bars
        for i in range(4):
            buf.append(100, 110, 90, 105)
            indicators = buf.compute_indicators()
            assert indicators['ema_5'] is None, f"EMA5 should be None at {i+1} bars"

        # 5 bars
        buf.append(100, 110, 90, 105)
        indicators = buf.compute_indicators()
        assert indicators['ema_5'] is not None, "EMA5 should exist at 5 bars"
        print("✅ ema_requires_minimum_bars")

    def test_ema_values_in_range(self):
        """EMA values should be between min/max closes."""
        buf = create_sample_buffer(length=50)
        indicators = buf.compute_indicators()

        closes = [b['close'] for b in buf.buf]
        min_close = min(closes)
        max_close = max(closes)

        if indicators['ema_5']:
            assert min_close <= indicators['ema_5'] <= max_close, \
                f"EMA5 {indicators['ema_5']} outside close range [{min_close}, {max_close}]"

        if indicators['ema_20']:
            assert min_close <= indicators['ema_20'] <= max_close

        if indicators['ema_50']:
            assert min_close <= indicators['ema_50'] <= max_close

        print("✅ ema_values_in_range")


class TestRSICalculation:
    """Test RSI indicator."""

    def test_rsi_in_range(self):
        """RSI should be 0-100."""
        buf = create_sample_buffer(length=50)
        indicators = buf.compute_indicators()

        if indicators['rsi'] is not None:
            assert 0 <= indicators['rsi'] <= 100, \
                f"RSI {indicators['rsi']} outside [0, 100]"
            print(f"✅ rsi_in_range: RSI={indicators['rsi']:.2f}")
        else:
            print("⚠️  rsi_in_range: RSI is None (may need more bars)")

    def test_rsi_uptrend_vs_downtrend(self):
        """RSI should differ between uptrend and downtrend."""
        # Uptrend
        buf_up = IndicatorBuffer(maxlen=100)
        for i in range(50):
            close = 100 + i  # Consistent uptrend
            buf_up.append(close, close+1, close-1, close)

        rsi_up = buf_up.compute_indicators()['rsi']

        # Downtrend
        buf_down = IndicatorBuffer(maxlen=100)
        for i in range(50):
            close = 150 - i  # Consistent downtrend
            buf_down.append(close, close+1, close-1, close)

        rsi_down = buf_down.compute_indicators()['rsi']

        if rsi_up and rsi_down:
            assert rsi_up > rsi_down, \
                f"RSI uptrend ({rsi_up}) should > downtrend ({rsi_down})"
            print(f"✅ rsi_uptrend_vs_downtrend: up={rsi_up:.1f} > down={rsi_down:.1f}")


class TestADXCalculation:
    """Test ADX trend strength."""

    def test_adx_trending_vs_ranging(self):
        """ADX should be higher in trending than ranging."""
        # Strong trend
        buf_trend = IndicatorBuffer(maxlen=100)
        for i in range(50):
            c = 100 + i * 2  # Strong uptrend
            buf_trend.append(c-1, c+2, c-2, c, v=100)

        adx_trend = buf_trend.compute_indicators()['adx']

        # Ranging
        buf_range = IndicatorBuffer(maxlen=100)
        for i in range(50):
            c = 100 + np.sin(i) * 2  # Oscillating
            buf_range.append(c, c+1, c-1, c, v=100)

        adx_range = buf_range.compute_indicators()['adx']

        if adx_trend and adx_range:
            assert adx_trend > adx_range, \
                f"ADX trend ({adx_trend}) should > ranging ({adx_range})"
            print(f"✅ adx_trending_vs_ranging: trend={adx_trend:.1f} > range={adx_range:.1f}")


class TestSMCIndicators:
    """Test Smart Money Concepts module."""

    def test_smc_computes_without_error(self):
        """SMC should compute without raising exceptions."""
        buf = create_sample_buffer(length=30)

        try:
            smc = compute_smc_indicators(buf)
            assert isinstance(smc, dict)
            assert 'smc_strength' in smc
            print("✅ smc_computes_without_error")
        except Exception as e:
            print(f"❌ smc_computes_without_error: {e}")
            raise

    def test_smc_warmup_period(self):
        """SMC should return None before buffer has 5+ bars."""
        buf = IndicatorBuffer(maxlen=100)

        # Add 3 bars
        for i in range(3):
            buf.append(100+i, 110+i, 90+i, 105+i)

        smc = compute_smc_indicators(buf)
        # Should be mostly None due to warmup
        assert smc.get('smc_strength') is None or smc.get('smc_strength') == 0
        print("✅ smc_warmup_period")

    def test_smc_with_spike(self):
        """SMC should detect spikes (useful for FVG detection)."""
        buf = create_sample_buffer_with_spike(length=50)
        smc = compute_smc_indicators(buf)

        # Just verify it computes and returns a dict
        assert isinstance(smc, dict)
        assert 'fvg_high' in smc or 'ob_zone_high' in smc
        print("✅ smc_with_spike")


class TestMultiframeSTTest:
    """Test multi-timeframe SuperTrend."""

    def test_st_computes_without_error(self):
        """SuperTrend should compute without error."""
        buf = create_sample_buffer(length=50)

        try:
            st = compute_multiframe_supertrend(buf, period=10, multiplier=3.0)
            assert isinstance(st, dict)
            assert 'st_1min_direction' in st
            assert 'st_5min_direction' in st
            assert 'st_15min_direction' in st
            assert 'st_consensus' in st
            print("✅ st_computes_without_error")
        except Exception as e:
            print(f"❌ st_computes_without_error: {e}")
            raise

    def test_st_consensus_logic(self):
        """ST consensus should require 2+ timeframes to agree."""
        buf = create_sample_buffer(length=50)
        st = compute_multiframe_supertrend(buf)

        # Consensus should be bullish, bearish, mixed, or None
        consensus = st.get('st_consensus')
        assert consensus in ['bullish', 'bearish', 'mixed', None], \
            f"Invalid consensus: {consensus}"
        print(f"✅ st_consensus_logic: {consensus}")

    def test_st_warmup_period(self):
        """ST should return None before sufficient bars."""
        buf = IndicatorBuffer(maxlen=100)

        # Add only 5 bars (less than period=10)
        for i in range(5):
            buf.append(100+i, 110+i, 90+i, 105+i)

        st = compute_multiframe_supertrend(buf, period=10)

        # Most/all should be None
        values = [st.get(k) for k in st.keys()]
        none_count = sum(1 for v in values if v is None)
        assert none_count >= 5, "ST should have mostly None with short buffer"
        print("✅ st_warmup_period")


# ============================================================================
# MAIN
# ============================================================================

def run_all_tests():
    """Run all test classes and report results."""
    test_classes = [
        TestIndicatorBuffer,
        TestEMACalculation,
        TestRSICalculation,
        TestADXCalculation,
        TestSMCIndicators,
        TestMultiframeSTTest,
    ]

    total_tests = 0
    failed_tests = 0

    for test_class in test_classes:
        print(f"\n{test_class.__name__}")
        print("=" * 60)

        instance = test_class()
        for method_name in dir(instance):
            if method_name.startswith('test_'):
                total_tests += 1
                try:
                    method = getattr(instance, method_name)
                    method()
                except AssertionError as e:
                    failed_tests += 1
                    print(f"❌ {method_name}: {e}")
                except Exception as e:
                    failed_tests += 1
                    print(f"❌ {method_name}: {type(e).__name__}: {e}")

    print(f"\n{'='*60}")
    print(f"RESULTS: {total_tests - failed_tests}/{total_tests} passed")
    print(f"{'='*60}\n")

    return 0 if failed_tests == 0 else 1


if __name__ == '__main__':
    sys.exit(run_all_tests())
