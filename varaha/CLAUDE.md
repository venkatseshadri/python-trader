# Varaha — Iron Butterfly Bot

Automated Iron Butterfly bot on NIFTY/SENSEX weekly options. Theta-decay income; targets ₹1,000–₹1,200/day.

**Entry:** `varaha_main.py:run_orchestrator()`
**Cron:** 3:50 AM IST weekdays (default)

## Architecture

```
varaha_main.py              Master orchestrator
├── varaha_master.py        Phase 1+3 — contract DB; ATM = round(spot/50)*50 for NIFTY
├── varaha_auth.py          Phase 2 — multi-broker auth (Shoonya OAuth → TOTP → Flattrade)
├── varaha_executor.py      Phase 4 — 4-leg order placement: WINGS (OTM buys) → STRADDLE (ATM sells)
├── varaha_monitor.py       Phase 5 — 1-sec MTM loop. Exits on TP ≥₹1,200, SL ≤−₹2,500, or 3:05 PM
└── varaha_sentinel.py      Roll adjustments (one per session if leg imbalance < 15%)
```

Phases run sequentially — do not parallelize or reorder.

## Execution modes

| Mode | Command | Data | Orders | Auth |
|---|---|---|---|---|
| Dry-Run | `python3 varaha/varaha_main.py --dry-run` | Mock | Mock (SI0001) | No |
| Paper | `python3 varaha/varaha_main.py --data-broker shoonya,flattrade,yfinance --exec-broker shoonya` | Real | Mock (SI0001) | Yes |
| Live | Above + `--live-execution --confirm-live-execution=yes` | Real | Real | Yes |

**Safety:**
- Live mode requires BOTH flags. Confirmation must be exactly `yes` (not `y`, `YES`, `true`).
- Cannot combine `--dry-run` with `--live-execution`.
- Dry-run overrides all broker params — safe for testing regardless of other flags.

## Common commands

```bash
# Logs
tail -f /home/trading_ceo/python-trader/varaha_system.log
tail -50 /home/trading_ceo/python-trader/varaha_cron.log

# Emergency stop
kill $(cat /home/trading_ceo/python-trader/varaha_NFO.pid)
```

## Safety gates (3-layer)

1. **Orderbook validator** (`is_already_traded()` in executor) — prevents duplicate orders after crash/restart by checking live orderbook for token+side before placing.
2. **Mode validation** (varaha_main) — enforces mutex between dry-run and live; double-confirm flag for live.
3. **Session recovery** (`check_existing_positions()`) — on restart, detects existing IB position and resumes monitoring instead of re-entering.

## Critical rules

1. **Strike calc is deterministic.** Never hard-code; always `round(spot / 50) * 50` for NIFTY.
2. **Leg order matters.** Wings first (OTM buys for hedge), then straddle (ATM sells). Reversing exposes naked short.
3. **Phase 5 is blocking.** ~5+ hour runtime is expected.
4. **Restart-safe.** Crash mid-session → restart will detect open IB and resume monitoring (won't re-enter). Intentional.
5. **Credentials external.** `cred.yml` lives at `Shoonya_oAuthAPI-py/cred.yml`. `chmod 600` always. Config: `varaha/config.yaml`.

## Configuration precedence

CLI args > env vars (`VARAHA_DATA_BROKER`, `VARAHA_EXEC_BROKER`) > `config.yaml` > code defaults.

## Reference docs

`OPERATIONS_REFERENCE.md` (this dir) — execution timeline, broker fallback chain, safety-gate internals, configuration hierarchy, credentials layout, key class map, operator notes.

Also: `README.md`, `SETUP.md`, `ARCHITECTURE.md`, `OPERATIONS.md`, `SAFETY.md`, `TROUBLESHOOTING.md` in this dir.
