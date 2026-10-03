# Codebase Structure

**Analysis Date:** 2026-10-03

## Directory Layout

```
/home/trading_ceo/projects/python-trader/
├── backtest_lab/       # Research testing and simulations
├── config/             # YAML configurations
├── docs/               # System documentation and manuals
├── FlattradeApi*/      # Flattrade Broker integration wrappers
├── kurma/              # Evening MCX standalone agent
├── logs/               # Output execution logs
├── orbiter/            # The Core trading Orchestrator and logic modules
│   ├── bot/            # Specific sub-bot functionalities (Google Sheets linking)
│   ├── config/         # Trading configurations per strategy
│   ├── core/           # Execution logic, order managers, singletons
│   ├── data/           # Stored datasets and csvs
│   ├── strategies/     # Strategy implementations (e.g. trend followers, short straddles)
│   ├── tools/          # Miscellaneous internal toolkit (reporters, predictors)
│   └── utils/          # Auxiliary logic (logging, Telegram API, Google GenAI)
├── Shoonya*/           # Shoonya broker interaction codebase
└── Varaha/             # Specialized NFO Iron Butterfly trading system
```

## Directory Purposes

**`orbiter/strategies/`:**
- Purpose: Implementing distinct automated trading plans and logics.
- Contains: Strategy class files (`mcx_trend_follower/`, `nifty_fno_topn_trend/`, etc.).
- Key files: `*strategy*.py`

**`orbiter/core/broker/`:**
- Purpose: All trading requests traverse through here to ensure unified formatting prior to hitting external broker APIs.
- Contains: Broker Client integrations, resolution scripts for scrips.
- Key files: `__init__.py`, `master.py`

**`backtest_lab/tools/`:**
- Purpose: Off-market data mining, performance simulations, and pattern hunting analytics.
- Contains: Python scripts using pandas and ML to build statistics (e.g., `realtime_hindsight_audit.py`, `pattern_discovery.py`).
- Key files: `yfinance_downloader.py`, `generate_comprehensive_report.py`

**`config/` / `orbiter/config/`:**
- Purpose: Define global constraints, exchange specifics (MCX/NFO/BFO), and API parameters.
- Contains: YAML/JSON configuration files.

## Key File Locations

**Entry Points:**
- `orbiter/main.py`: Bootstraps the primary multi-strategy executor.
- `kurma/kurma_main.py`: Entry for Kurma MCX execution.
- `Varaha/varaha_main.py`: Entry for Iron Butterfly operations.

**Configuration:**
- `config/*.yaml`: Global runtime credentials / properties.

**Core Logic:**
- `orbiter/core/engine/`: Trading execution safety nets and dynamic trailing limit implementations.

**Testing:**
- `orbiter/tests/`: Integration and unit tests testing API connectivity and module independence.

## Naming Conventions

**Files:**
- Snake Case: `varaha_main.py`, `oauth_test.py`

**Directories:**
- Combinations: Often lower case (`orbiter`, `kurma`), some PascalCase APIs (`FlattradeApi`, `Varaha`, `ShoonyaApi-py`).

## Where to Add New Code

**New Feature (Strategy):**
- Primary code: `orbiter/strategies/[new_strategy_name]/`
- Tests: `orbiter/tests/integration/` (if it interacts with orders)

**New Broker/Integration:**
- Implementation: `[Name]Api-py/` at root, and an adapter inside `orbiter/core/broker/`

**Utilities:**
- Shared helpers: `orbiter/utils/` (for notification, formatting, external non-broker service hooks)

## Special Directories

**`docs/`:**
- Purpose: Massive repository of run books, architectural decisons (ADRs), launch schemas, and component requirements.
- Generated: No
- Committed: Yes

**`logs/`:**
- Purpose: Transient text-based log persistence over operations.
- Generated: Yes
- Committed: No (generally gitignored, check contents to ignore committing)

---

*Structure analysis: 2026-10-03*
