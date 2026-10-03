# Technology Stack

**Analysis Date:** 2026-10-03

## Languages

**Primary:**
- Python 3 - `main.py`, bots (`kurma`, `Varaha`, `orbiter`)

**Secondary:**
- Shell/Bash - `scripts/`, daemon update scripts

## Runtime

**Environment:**
- Python 3.x
- Supported environments include Raspberry Pi (RPI) and MBC (as per documentation)

**Package Manager:**
- Pip
- Lockfile: missing (relies on `requirements.txt` and `orbiter/requirements.txt`)

## Frameworks

**Core:**
- Websocket (`websocket-client`) - real-time tick streaming (`simple_collector.py`, `mcx_tick_collector.py`)
- Requests (`requests`) - HTTP API calls
- Selenium (`selenium`) - OAuth flow automation (`oauth_selenium.py`, `flattrade_oauth.py`)

**Testing:**
- Pytest (inferred from `.pytest_cache`)

**Build/Dev:**
- PyInstaller (used for binary compilation in `orbiter/utils/system.py`)

## Key Dependencies

**Critical:**
- `pandas` & `numpy` - Vectorized data processing and time series logic (used heavily in `backtest_lab/` and `orbiter/`)
- `TA-Lib` - Technical analysis and indicators (`orbiter/tools/`, `backtest_lab/`)
- `pyotp` - Time-based OTP generation for automated broker logins
- `pytz` - Timezone handling for localized (IST) market hours

**Infrastructure:**
- `google-genai` & `gspread` - AI insights and Google Sheets synchronization
- `yfinance` - End-of-day / historical market data downloading

## Configuration

**Environment:**
- YAML and JSON config files (`config/*.yaml`, `orbiter/config/`, `Varaha/config/`)
- Hardcoded constants and credential structures. Secrets are expected externally or in uncommitted directories.

**Build:**
- Ad-hoc scripts (no standard `pyproject.toml` or `setup.py` detected)

## Platform Requirements

**Development:**
- Desktop / standard linux environment with necessary drivers for Selenium if OAuth flows are executed locally.

**Production:**
- Daemonized background execution, often running under Linux (e.g. Raspberry Pi)

---

*Stack analysis: 2026-10-03*
