# External Integrations

**Analysis Date:** 2026-10-03

## APIs & External Services

**Brokers:**
- Shoonya (Finvasia) - API for market data and order execution
  - SDK/Client: Custom wrappers `ShoonyaApi-py/` and `api_helper.py`
  - Endpoints: `https://api.shoonya.com/`
- Flattrade - API for data and alternative execution
  - SDK/Client: Custom wrappers `FlattradeApi-py/`
  - Endpoints: `https://authapi.flattrade.in/trade/apitoken`
- YFinance - Historical market data fallback for backtesting and setup
  - SDK/Client: `yfinance` python library

**Google Services:**
- Google Sheets - For tracking, bot statuses, logging performance (`orbiter/bot/sheets.py`)
  - SDK/Client: `gspread`
- Google GenAI - For AI assisted analysis and reporting (`orbiter/utils/ai_handler.py`)
  - SDK/Client: `google-genai`

## Data Storage

**Databases:**
- Local filesystem only (`data/`, `logs/`, `.csv` output from backtest labs)

**File Storage:**
- Local filesystem only

**Caching:**
- None detected (in-memory caching across singletons implemented in code)

## Authentication & Identity

**Auth Provider:**
- Custom Broker OAuth implementations (Flattrade & Shoonya)
  - Implementation: Automated TOTP via `pyotp` combined with Selenium-based headless scraping/login (`oauth_login.py`, `flattrade_oauth.py`, `get_flattrade_token_auto.py`)

## Monitoring & Observability

**Error Tracking:**
- Custom logging via Python `logging` module to file handlers (e.g. `kurma_system.log`, `varaha.log`)

**Logs:**
- Directed to `logs/` folders standard log files per module.

## CI/CD & Deployment

**Hosting:**
- Linux (on-premises or cloud VMs; documentation mentions RPI / MBC)

**CI Pipeline:**
- None (Update scripts via `cronjobs` / manual restarts mentioned in architecture documentation)

## Environment Configuration

**Required env vars:**
- Broker credentials (user ID, totp secrets, api keys)
- `TELEGRAM_BOT_TOKEN`
- Google Service Account credentials for `gspread`

**Secrets location:**
- YAML configurations in `config/` (or strictly isolated and untracked)

## Webhooks & Callbacks

**Incoming:**
- Telegram Bot Webhooks / Polling (`orbiter/utils/telegram_notifier.py` and C2 implementations handling `/scan`, `/pnl`, `/freeze` commands)

**Outgoing:**
- Telegram Notifications (Sending HTML formatted text payloads to `https://api.telegram.org/bot<TOKEN>/sendMessage`)

---

*Integration audit: 2026-10-03*
