<!-- refreshed: 2026-10-03 -->
# Architecture

**Analysis Date:** 2026-10-03

## System Overview

```text
┌─────────────────────────────────────────────────────────────┐
│                      Universal Orchestrator                  │
├──────────────────┬──────────────────┬───────────────────────┤
│   Orbiter (Core) │   Varaha (NFO)   │    Kurma (MCX)        │
│  `orbiter/main.py`│ `Varaha/varaha_main.py`│ `kurma/kurma_main.py`│
└────────┬─────────┴────────┬─────────┴──────────┬────────────┘
         │                  │                     │
         ▼                  ▼                     ▼
┌─────────────────────────────────────────────────────────────┐
│                    Shared Broker Subsystems                  │
│  `ShoonyaApi-py/`, `FlattradeApi-py/`, `orbiter/core/broker/` │
└─────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│  Local Logs, Csvs & Third-Party APIs (Telegram, G-Sheets)    │
│  `logs/`, `api.telegram.org`                                 │
└─────────────────────────────────────────────────────────────┘
```

## Component Responsibilities

| Component | Responsibility | File |
|-----------|----------------|------|
| Orbiter | System controller / Primary trading loop evaluation and execution | `orbiter/main.py` |
| Varaha | Orchestrator for Iron Butterfly options strategies | `Varaha/varaha_main.py` |
| Kurma | Evening session MCX Intraday momentum bot | `kurma/kurma_main.py` |
| ShoonyaApi-py | Shoonya (Finvasia) specific broker API integration layer | `ShoonyaApi-py/api_helper.py` |
| Auth/OAuth | Headless generation of OAuth tokens and connection management using Selenium & PyOTP | `oauth_selenium.py`, `flattrade_oauth.py` |
| Backtest Lab | Pure research modules (non-critical execution) for statistical modeling and analysis | `backtest_lab/tools/` |

## Pattern Overview

**Overall:** Event-Driven and Polled execution loops per strategy

**Key Characteristics:**
- Strict separation between Trade Execution (Orbiter Core) and Research (Backtest lab)
- Fully automated headless login using Selenium and TOTP
- Stateful bot modules running independent event loops

## Layers

**Orchestration / Strategy Layer:**
- Purpose: Execute trade triggers, state protection (e.g. trailing stop loss, direction guards), logic routing.
- Location: `orbiter/core/engine/`, `orbiter/strategies/`
- Contains: Strategy evaluation and global TSL logic.
- Depends on: Broker subsystems and config.
- Used by: Trading entrypoints.

**Broker Abstraction Layer:**
- Purpose: Provide unified API (e.g. Scrip Master resolution, order placement) isolating the core logic from external API oddities.
- Location: `orbiter/core/broker/`
- Contains: Client classes holding websockets and API REST endpoints.
- Depends on: Raw HTTP / Websocket clients.
- Used by: Strategies, Core controllers.

## Data Flow

### Primary Request Path

1. Evaluator triggered in the event loop (`orbiter/main.py`)
2. Conditions evaluated against live data via websocket streams (`orbiter/core/engine/`)
3. Trades placed via Broker API (`orbiter/core/broker/`) and Sentinel informed

### Strategy Execution Flow

1. Initialization & Auth routines run, creating session token
2. Wait for market session to open or reach target timeframe
3. Trigger logic/evaluate indicators (using `pandas`/`talib` datasets)
4. Execute via `BrokerClient` -> `ShoonyaApiPy`

**State Management:**
- Application state is mostly kept in memory or dumped to local `.yaml` or logs. Strategies utilize independent managers (`SummaryManager` and `ScripMaster` classes) running as singletons to limit memory spikes.

## Key Abstractions

**ScripMaster:**
- Purpose: Loads resolution mappings for trading symbols (resolves Futures and Options chains intelligently).
- Examples: `orbiter/core/broker/master/`
- Pattern: Singleton Memory Cache.

**Sentinel / C2 System:**
- Purpose: The Command & Control (C2) notifier handling bidirectional communication with Telegram.
- Examples: `Varaha/modules/sentinel.py`, `orbiter/utils/telegram_notifier.py`
- Pattern: Observer / Asynchronous Polling.

## Entry Points

**Orbiter Main Engine:**
- Location: `orbiter/main.py`
- Triggers: Starts via cron, shell script, or manual run.
- Responsibilities: Main application running the logic.

**Kurma Module:**
- Location: `kurma/kurma_main.py`
- Triggers: Scheduled evening triggers (MCX session starting 5:00 PM).
- Responsibilities: Specialized momentum trading.

**Varaha Module:**
- Location: `Varaha/varaha_main.py`
- Triggers: CLI script execution (`python3 varaha_main.py ...`).
- Responsibilities: Handles complex options strategies (Iron Butterfly mechanics).

## Architectural Constraints

- **Threading:** Async background threads are used for Command polling (`utils/telegram_notifier.py`) to intercept operations immediately.
- **Global state:** Singleton implementations like `ScripMaster` dictate state across the instances to bypass slow instantiation times on low-end hardware.
- **Environment:** Runs seamlessly on both powerful servers and Raspberry Pi (RPI) due to light memory footprints in polling logic.

## Anti-Patterns

### Unchecked C2 Input Parse Error

**What happens:** Using markdown in telegram bot parsing leading to bot crashes when returning symbol names (like NIFTY_50).
**Why it's wrong:** Silent fail loops.
**Do this instead:** Use HTML formats (`<b>`, `<code>`) in all Telegram output formatting. (Seen in `orbiter/utils/telegram_notifier.py`)

## Error Handling

**Strategy:** Segmented & Fallback. If a connection breaks on one exchange API, only that particular connection pool is dropped and rebuilt (as documented for MCX masters).

**Patterns:**
- Try/Except wrappers heavily placed around external web requests.
- C2 notification failure fallbacks (printing to local logs if network dead).

## Cross-Cutting Concerns

**Logging:** Aggressive logging using standard python `logging` package, piping `DEBUG` stream to HTTP calls if manually enabled, otherwise appending to module-specific log destinations.
**Validation:** Using strict internal validation rules configured by `.yaml`.
**Authentication:** PyOTP automated fallback instead of manual entry is globally utilized across brokers.

---

*Architecture analysis: 2026-10-03*
