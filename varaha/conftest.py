"""
pytest configuration and fixtures for Varaha test suite.
"""

import pytest
import duckdb
import tempfile
from pathlib import Path


@pytest.fixture(scope="session")
def db():
    """Provide an in-memory DuckDB connection for tests."""
    return duckdb.connect(':memory:')


@pytest.fixture(scope="session")
def conn():
    """Alias for db fixture (for backward compatibility)."""
    return duckdb.connect(':memory:')


@pytest.fixture
def temp_db():
    """Provide a temporary DuckDB database file."""
    db_path = tempfile.mktemp(suffix='.duckdb')
    connection = duckdb.connect(db_path)
    yield connection
    connection.close()
    Path(db_path).unlink(missing_ok=True)


@pytest.fixture
def sample_buffer():
    """Provide a sample IndicatorBuffer with test data."""
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))

    from varaha.data_capture_v3_duckdb import IndicatorBuffer

    buf = IndicatorBuffer(maxlen=200)
    for i in range(50):
        buf.append(24000 + i, 24010 + i, 23990 + i, 24005 + i, v=100)

    return buf


@pytest.fixture
def market_data_schema():
    """Provide the market_data schema for testing."""
    return """
        CREATE TABLE market_data (
            timestamp TEXT PRIMARY KEY,
            date DATE,
            spot_price FLOAT,
            futures_price FLOAT,
            open_price FLOAT,
            prev_close FLOAT,
            india_vix FLOAT,
            ema_5 FLOAT,
            ema_20 FLOAT,
            ema_50 FLOAT,
            rsi FLOAT,
            adx FLOAT,
            atr FLOAT,
            vwap FLOAT,
            pivot_pp FLOAT,
            fib_50 FLOAT,
            smc_strength FLOAT,
            st_consensus VARCHAR
        )
    """


@pytest.fixture
def api():
    """Provide a mock or real Shoonya API connection for broker tests."""
    try:
        # Try to import and connect to real Shoonya API
        from varaha_auth import VarahaConnect
        vc = VarahaConnect(use_broker=True)
        if vc.connected:
            return vc.api
    except Exception:
        pass

    # Return None if connection fails (tests should handle gracefully)
    return None
