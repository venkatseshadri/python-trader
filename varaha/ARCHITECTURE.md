# Varaha System Architecture

Technical overview of Varaha's design, components, and data flow.

---

## 🏗️ System Components

Varaha consists of 5 orchestrated modules:

```
┌─────────────────────────────────────────────────────────────┐
│         VARAHA MASTER ORCHESTRATOR (varaha_main.py)         │
│  Coordinates phases, timing, and execution flow              │
└──────────────────┬──────────────────────────────────────────┘
                   │
        ┌──────────┼──────────┬──────────┬──────────┐
        │          │          │          │          │
        ▼          ▼          ▼          ▼          ▼
    ┌────────┬──────────┬──────────┬──────────┬──────────┐
    │ PHASE  │ PHASE    │ PHASE    │ PHASE    │ PHASE    │
    │  1:    │  2:      │  3:      │  4:      │  5:      │
    │DOWNLOAD│AUTH      │STRIKE    │EXECUTE   │MONITOR   │
    │MASTER  │         │SELECTION │ORDERS    │POSITION  │
    └────────┴──────────┴──────────┴──────────┴──────────┘
        │          │          │          │          │
        │          ▼          │          │          │
        │    ┌──────────────┐ │          │          │
        │    │ varaha_auth  │ │          │          │
        │    │ (Login)      │ │          │          │
        │    └──────────────┘ │          │          │
        │                     │          │          │
        │                     ▼          │          │
        │                ┌──────────────┐│          │
        │                │varaha_master ││          │
        │                │(Strike Pick) ││          │
        │                └──────────────┘│          │
        │                                │          │
        │                                ▼          │
        │                        ┌──────────────────┐
        │                        │varaha_executor   │
        │                        │(Order Placement) │
        │                        └──────────────────┘
        │                                            │
        │                                            ▼
        │                                    ┌──────────────┐
        │                                    │varaha_monitor│
        │                                    │(P&L Tracking)│
        │                                    └──────────────┘
        │                                            │
        │                                            ▼
        │                                    ┌──────────────┐
        │                                    │varaha_sentinel
        │                                    │(Alerts)      │
        │                                    └──────────────┘
        │
        ▼ (Downloads at 9:00 AM)
    ┌──────────────────┐
    │ Master Files     │
    │ NFO_symbols.txt  │
    │ BFO_symbols.txt  │
    └──────────────────┘
```

---

## 📦 Module Details

### 1. **varaha_main.py** — Master Orchestrator

**Purpose:** Coordinates all phases and timing

**Responsibilities:**
- Parse command-line arguments
- Set execution mode (dry-run, paper, live)
- Load configuration
- Call phases in sequence
- Handle market timing
- Manage session lifecycle

**Key Classes:**
- `Config` — Global trading parameters
- `run_orchestrator()` — Main execution loop

---

### 2. **varaha_auth.py** — Authentication Module

**Purpose:** Broker login and data access

**Responsibilities:**
- OAuth/TOTP authentication to Shoonya
- Fallback to Flattrade if needed
- Yahoo Finance as last resort
- Fetch current spot price
- Fetch live option quotes

**Key Classes:**
- `VarahaConnect` — Multi-broker auth wrapper
  - `start_session()` — Login to broker
  - `get_index_spot()` — Get current index price
  - `get_quotes()` — Fetch option quotes with fallback

**Authentication Chain:**
```
Trade Broker Priority:      Data Broker Priority:
1. Shoonya (default)        1. Shoonya (default)
2. Flattrade (fallback)     2. Flattrade
                            3. YahooFinance
```

---

### 3. **varaha_master.py** — Master Contracts Manager

**Purpose:** Maintain option contract database and strike selection

**Responsibilities:**
- Download option master contracts (9:00 AM)
- Maintain local CSV cache: `NFO_symbols.txt`, `BFO_symbols.txt`
- Calculate ATM (at-the-money) strike
- Round to nearest 50 (NIFTY) or 100 (SENSEX)
- Look up token for each strike

**Key Classes:**
- `VarahaMaster` — Contract database
  - `download_master()` — Fetch from broker
  - `find_strike()` — Token lookup by symbol

**Master File Format:**
```
exchange,token,symbol,tsym,isin,ltp,expiry,...
NSE,12345,NIFTY23APR2022500CE,NIFTY23APR2022500CE,IN...,120.5,2022-04-23,...
```

---

### 4. **varaha_executor.py** — Order Execution Engine

**Purpose:** Place 4 Iron Butterfly legs in correct sequence

**Responsibilities:**
- Sequential order placement (wings first, then straddle)
- Duplicate order prevention (safety gate)
- Calculate limit prices with buffer
- Log all orders
- Return execution summary

**Key Classes:**
- `VarahaExecutor` — Order executor
  - `place_varaha_order()` — Place single order
  - `execute_iron_butterfly()` — Execute 4-leg sequence
  - `is_already_traded()` — Duplicate check

**Order Sequence:**
```
PHASE 1 (Margin Unlock):
  1. BUY OTM Call (CE+300)
  2. BUY OTM Put (PE-300)
     [1.5 second buffer]

PHASE 2 (Income Generation):
  3. SELL ATM Call (CE)
  4. SELL ATM Put (PE)
```

**Execution Modes:**
- **Dry-Run:** No API call, mocked order ID
- **Paper:** No API call, mocked order ID (still does auth)
- **Live:** Real API call, real order ID from broker

---

### 5. **varaha_monitor.py** — Position Monitor

**Purpose:** Real-time P&L tracking and exit management

**Responsibilities:**
- Fetch live quotes every 1 second
- Calculate Mark-to-Market (MTM) profit/loss
- Check for target hit (₹1,200)
- Check for max loss (₹2,500)
- Check for EOD time (3:05 PM)
- Execute exit orders if needed

**Key Classes:**
- `VarahaMonitor` — Live monitoring
  - `monitor_position()` — Main monitoring loop
  - `calculate_mtm()` — P&L calculation
  - `should_exit()` — Exit condition check

**Exit Triggers:**
1. **Target Hit:** MTM ≥ ₹1,200 → Exit both legs
2. **Max Loss:** MTM ≤ ₹2,500 → Exit both legs
3. **Time Out:** Current time ≥ 3:05 PM → Force exit

---

### 6. **varaha_sentinel.py** — Alerts & Adjustments

**Purpose:** Detect anomalies and execute one roll per day

**Responsibilities:**
- Monitor leg imbalance (one leg premium < 15% of other)
- Execute one roll adjustment
  - Close winning leg
  - Move losing leg SL to break-even
  - Sell new strike at 50% premium

**Key Classes:**
- `VarahaSentinel` — Adjustment executor
  - `check_roll_trigger()` — Detect leg imbalance
  - `execute_roll()` — Close + reopen

---

## 🔄 Execution Flow

### Timeline (IST)

```
09:00 AM  → PHASE 1: Download master contracts
09:15 AM  → PHASE 2: Authentication + Margin check
09:20 AM  → PHASE 3: Strike selection + Position entry
09:21 AM  → PHASE 4: Order execution
09:22 AM  ┐
   to     ├─ PHASE 5: Active monitoring (every 1 sec)
15:04 PM  ┤
          ├─ Adjustments: One roll if needed
          ┤
15:05 PM  ┴─ Force exit (EOD)
15:06 PM  → Final logging & shutdown
```

---

## 🔐 Safety Gates (3-Layer Protection)

### Layer 1: Orderbook Validator
**Location:** `varaha_executor.is_already_traded()`
- Checks live orderbook before placing order
- Prevents duplicate orders after crashes
- Returns true if token+side already exists

### Layer 2: Pre-Placement Check
**Location:** `varaha_executor.place_varaha_order()`
- Calls Layer 1 before every order
- Skips with "DUPLICATE_SKIPPED" status if found

### Layer 3: Session Recovery
**Location:** `varaha_main.check_existing_positions()`
- On startup, checks if IB positions already exist
- Skips opening new positions if found
- Resumes monitoring instead

---

## 🌐 Data Flow

### Market Data Path
```
Shoonya API
    ↓ (if available)
    → get_quotes() returns quote
    ↓ (if failed)
Flattrade API
    ↓ (if available)
    → get_quotes() returns quote
    ↓ (if failed)
Yahoo Finance
    ↓ (if available)
    → get_quotes() returns quote
    ↓ (if all failed)
    → Exception + skip trading
```

### Order Execution Path (Dry-Run/Paper)
```
place_varaha_order()
    ↓
Duplicate check (is_already_traded)
    ↓
Calculate limit price
    ↓
Build order payload
    ↓
[DRY-RUN/PAPER]: Generate fake order ID (SI0001)
[LIVE]: Call api.place_order()
    ↓
Log order + return result
```

---

## 📊 Configuration Hierarchy

```
1. Command-line parameters (highest priority)
   --data-broker shoonya --exec-broker shoonya --live-execution

2. Environment variables (optional)
   VARAHA_DATA_BROKER=shoonya
   VARAHA_EXEC_BROKER=shoonya

3. config.yaml (file-based defaults)
   brokers:
     data_default: "shoonya,flattrade"
     trade_default: "shoonya"

4. Code defaults (lowest priority)
   DEFAULT_DATA_BROKER = "flattrade"
   DEFAULT_EXEC_BROKER = "shoonya"
```

---

## 🎯 Execution Modes

### Dry-Run Mode
**Data:** Mocked (random values)  
**Orders:** Mocked (fake order IDs: SI0001)  
**Login:** Skipped  
**Use:** Testing, development

### Paper Mode
**Data:** Real (from broker)  
**Orders:** Mocked (fake order IDs: SI0001)  
**Login:** Real (connects to broker)  
**Use:** Monitor with real data, no trades

### Live Mode
**Data:** Real (from broker)  
**Orders:** Real (actual broker order IDs)  
**Login:** Real (connects to broker)  
**Use:** Production trading ⚠️

---

## 🔌 Broker APIs

### Shoonya (Primary)
- OAuth login
- searchscrip() — Symbol lookup
- get_quotes() — Live quotes
- place_order() — Order placement
- get_order_book() — Open orders
- get_positions() — Current positions

### Flattrade (Fallback)
- Token-based login
- Same API interface as Shoonya
- Used for data fallback or alternative execution

### YahooFinance (Last Resort)
- No authentication needed
- Web scraping for spot prices only
- Limited data availability

---

## 🧪 Testing Strategy

### Unit Tests
- Authentication (mock API responses)
- Strike selection (known inputs)
- P&L calculation (fixed quotes)

### Integration Tests
- Full paper-mode run (real data, fake orders)
- Cron execution (scheduler test)
- Market timing (entry/exit windows)

### Smoke Tests (Daily)
- Dry-run execution
- Authentication success
- Master download
- Log generation

---

## 📈 Performance Considerations

| Operation | Target Time |
|-----------|------------|
| Master download | < 5s |
| Authentication | < 2s |
| Strike selection | < 1s |
| Order placement (1 leg) | < 1s |
| Quote fetch | < 500ms |
| Position monitoring | Every 1s |

---

## 🔧 Debugging

### Enable Verbose Logging
```bash
python3 varaha_main.py --dry-run --debug
```

### Check System Log
```bash
tail -200 /home/trading_ceo/python-trader/varaha_system.log
```

### Check Cron Log
```bash
tail -100 /home/trading_ceo/python-trader/varaha_cron.log
```

---

*Last Updated: April 30, 2026*
