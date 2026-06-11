# Varaha — Detailed Operations Reference

Long-form execution timeline, broker fallback chain, safety-gate internals, configuration hierarchy, credentials layout, key class map, and the full operator notes. The trimmed `CLAUDE.md` keeps only what an AI assistant must always have in context; everything below was moved here to preserve the full operational record.

---

## Execution Timeline (IST)

```
09:00 AM  PHASE 1: Download master contracts (varaha_master.download_master)
09:15 AM  PHASE 2: Authentication + margin check (varaha_auth.start_session)
09:20 AM  PHASE 3: Strike selection (varaha_master.find_strike)
09:21 AM  PHASE 4: Order execution (varaha_executor.execute_iron_butterfly)
09:22 AM
  to      PHASE 5: Active monitoring (varaha_monitor.monitor_position)
15:04 PM           - 1-second refresh loop
          PHASE 6: Adjustments (varaha_sentinel.check_roll_trigger)
15:05 PM Force EOD exit (varaha_monitor.monitor_position)
15:06 PM Shutdown & logging
```

---

## Data Flow & Broker Fallback Chain

### Market Data Path
```
--data-broker shoonya,flattrade,yfinance
    ↓
Shoonya API (try first)
    ↓ if fails
Flattrade API (fallback)
    ↓ if fails
Yahoo Finance web scraping (last resort)
    ↓ if all fail
Exception → skip trading for session
```

### Order Execution Path (Paper/Live)
```
place_varaha_order()
    ↓
is_already_traded() check (duplicate prevention)
    ↓
Calculate limit price + buffer
    ↓
Build order payload
    ↓
[Paper]: Return fake order ID (SI0001)
[Live]:  Call api.place_order() → real broker ID
    ↓
Log order + return result
```

---

## Safety Gates (3-Layer Protection)

### Layer 1: Orderbook Validator (`varaha_executor.is_already_traded()`)
Before placing ANY order, check live orderbook for token+side. If found with status COMPLETE/OPEN/PENDING, skip with DUPLICATE_SKIPPED status. Prevents duplicate orders after crashes or session restarts.

### Layer 2: Mode Validation (`varaha_main.py`)
Enforces mutual exclusion: dry-run cannot coexist with live execution. Live mode requires double confirmation flag with exact spelling.

### Layer 3: Session Recovery (`varaha_main.check_existing_positions()`)
On startup, queries broker for existing Iron Butterfly positions. If found, skips opening new position and resumes monitoring instead.

---

## Configuration Hierarchy

1. **Command-line arguments** (highest priority)
   ```bash
   --data-broker shoonya --exec-broker shoonya --live-execution
   ```

2. **Environment variables** (optional)
   ```bash
   VARAHA_DATA_BROKER=shoonya
   VARAHA_EXEC_BROKER=shoonya
   ```

3. **config.yaml** (file-based defaults)
   ```yaml
   brokers:
     data_default: "shoonya,flattrade"
     trade_default: "shoonya"
   ```

4. **Code defaults** (lowest priority)
   ```python
   DEFAULT_DATA_BROKER = "flattrade"
   DEFAULT_EXEC_BROKER = "shoonya"
   ```

---

## Credentials & Configuration

- **OAuth token:** `/home/trading_ceo/python-trader/Shoonya_oAuthAPI-py/cred.yml` (loaded by varaha_auth.py)
  ```yaml
  Access_token: "your_oauth_token"
  UID: "user_id"
  Account_ID: "account_id"
  ```

- **Varaha config:** `/home/trading_ceo/python-trader/varaha/config.yaml` (trading parameters, broker settings)

- **File permissions:** Always `chmod 600 cred.yml` to prevent credential leakage

---

## Key Classes & Entry Points

| Class | Module | Purpose |
|-------|--------|---------|
| `VarahaMaster` | varaha_master.py | Contract DB, strike lookup |
| `VarahaConnect` | varaha_auth.py | Multi-broker auth wrapper |
| `VarahaExecutor` | varaha_executor.py | 4-leg order sequencing |
| `VarahaMonitor` | varaha_monitor.py | Real-time P&L, exit logic |
| `VarahaSentinel` | varaha_sentinel.py | Roll adjustments |

**Main entry point:** `varaha_main.py:run_orchestrator()` — parses args, sets mode, calls phases sequentially.

---

## Important Notes for Operators

1. **Execution order matters:** Phases must run sequentially (1→2→3→4→5). Do not parallelize or reorder.

2. **Strike selection is deterministic:** ATM = round(spot_price / 50) × 50 for NIFTY. Never hard-code strikes; always calculate from spot.

3. **Order placement is 4-leg specific:** Wings (OTM) → straddle (ATM). Do not reverse order or place only some legs.

4. **Monitoring loop is blocking:** Phase 5 runs until exit condition hit (target/loss/EOD). Expect 5+ hours runtime.

5. **Dry-run overrides all broker params:** Even if you pass broker flags, dry-run mode disables all API calls. Use for safe testing.

6. **Credentials are external:** Both `cred.yml` and `config.yaml` are outside varaha/ folder. Handle missing/invalid credentials gracefully.

7. **Logs are critical:** `/home/trading_ceo/python-trader/varaha_system.log` contains execution trace, order details, errors. Check this before debugging.

8. **Session recovery on restart:** If process crashes mid-session, restarting will detect existing positions and resume monitoring (won't re-enter). This is intentional.

---

## When in Doubt

1. Check logs: `tail -100 /home/trading_ceo/python-trader/varaha_system.log`
2. Review ARCHITECTURE.md for system design
3. Review SAFETY.md for safety rule violations
4. Run in dry-run mode first: `python3 varaha_main.py --dry-run`
5. Test in paper mode before any live trading: `python3 varaha_main.py --data-broker shoonya --exec-broker shoonya`

---

## Documentation Index

- **README.md** — Project overview, quick start
- **SETUP.md** — Installation, credential setup, dependencies
- **ARCHITECTURE.md** — Detailed component design, data flow diagrams
- **OPERATIONS.md** — All execution modes with examples
- **CLI_REFERENCE.md** — Complete parameter reference
- **SAFETY.md** — Safety mechanisms, gate details
- **TROUBLESHOOTING.md** — Common issues & fixes
- **00_START_HERE.txt** — Navigation guide for humans
