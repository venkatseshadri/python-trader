# Varaha CLI Reference

Complete command-line parameter documentation.

---

## Basic Usage

```bash
python3 varaha_main.py [OPTIONS]
```

---

## Parameters

### `--dry-run`

**Type:** Flag (boolean, default=true)

**Description:** Run in fully mocked mode (no broker connection)

**Behavior:**
- Mock market data
- Mock orders (fake IDs: SI0001, SI0002, ...)
- No broker login
- All other broker parameters **ignored**

**Examples:**
```bash
# Default (dry-run is default)
python3 varaha_main.py

# Explicit dry-run
python3 varaha_main.py --dry-run

# These are equivalent (dry-run ignores broker params)
python3 varaha_main.py --dry-run --data-broker shoonya
python3 varaha_main.py --dry-run --live-execution
```

**Use when:**
- Testing bot logic
- Debugging strike selection
- Verifying execution flow
- Developing new features

---

### `--data-broker`

**Type:** String (comma-separated list)

**Valid Values:**
- `shoonya` — Shoonya API (best performance)
- `flattrade` — Flattrade API (fallback)
- `yfinance` — Yahoo Finance (last resort, spot price only)
- `shoonya,flattrade,yfinance` — Chain with fallback (recommended)

**Default:** Ignored in dry-run; `flattrade` in paper/live

**Description:** Data source(s) for market quotes and spot prices

**Behavior:**
- Tries first broker in list
- Falls back to next if first fails
- Works only in paper or live mode
- Ignored if `--dry-run` is set

**Examples:**
```bash
# Single broker
python3 varaha_main.py --data-broker shoonya --exec-broker shoonya

# Fallback chain (recommended for resilience)
python3 varaha_main.py --data-broker shoonya,flattrade,yfinance --exec-broker shoonya

# Only use Flattrade
python3 varaha_main.py --data-broker flattrade --exec-broker shoonya

# Only use Yahoo (spot price only, limited)
python3 varaha_main.py --data-broker yfinance --exec-broker shoonya
```

**Use when:**
- Need real market data
- Broker API is unstable (use chain for resilience)
- Want to test fallback chains

---

### `--exec-broker`

**Type:** String

**Valid Values:**
- `shoonya` — Shoonya API (default)
- `flattrade` — Flattrade API

**Default:** Ignored in dry-run; `shoonya` in paper/live

**Description:** Broker to use for order execution

**Behavior:**
- Only matters in paper/live mode
- Ignored if `--dry-run` is set
- In paper mode: pretends to execute via this broker
- In live mode: actually executes via this broker

**Examples:**
```bash
# Trade via Shoonya
python3 varaha_main.py --exec-broker shoonya

# Trade via Flattrade
python3 varaha_main.py --exec-broker flattrade

# Data from Shoonya, trades via Flattrade
python3 varaha_main.py --data-broker shoonya --exec-broker flattrade
```

**Use when:**
- Have accounts at multiple brokers
- Want to load-balance data/execution
- Testing broker-specific issues

---

### `--live-execution`

**Type:** Flag (boolean)

**Default:** false

**Description:** Enable real order placement to broker

**Behavior:**
- Cannot be used with `--dry-run`
- **Requires** `--confirm-live-execution=yes`
- Places actual orders that execute immediately
- Charges real commissions
- Real profit/loss

**Examples:**
```bash
# ✅ Correct way to enable live trading
python3 varaha_main.py \
  --data-broker shoonya,flattrade \
  --exec-broker shoonya \
  --live-execution \
  --confirm-live-execution=yes

# ❌ Missing confirmation (will fail)
python3 varaha_main.py --live-execution

# ❌ Contradictory (will fail)
python3 varaha_main.py --dry-run --live-execution
```

**Use when:**
- ⚠️ Production trading (after paper mode validation)
- Want real orders on actual broker

**Safety:** Cannot use alone; must pair with `--confirm-live-execution=yes`

---

### `--confirm-live-execution`

**Type:** String

**Valid Values:**
- `yes` — Confirm intent to trade real money
- (anything else = not confirmed)

**Default:** Not required in paper/dry-run mode

**Description:** Confirms intent to enable real order execution

**Behavior:**
- Required when `--live-execution` is set
- Must be exactly `yes` (case-insensitive)
- Prevents accidental live trading via copy-paste

**Examples:**
```bash
# ✅ Correct
python3 varaha_main.py --live-execution --confirm-live-execution=yes

# ❌ Missing (will fail)
python3 varaha_main.py --live-execution

# ❌ Wrong value (will fail)
python3 varaha_main.py --live-execution --confirm-live-execution=true
python3 varaha_main.py --live-execution --confirm-live-execution=y
```

**Use when:**
- Enabling live trading
- You've thoroughly tested in paper mode
- You understand the risks

---

## Mode Selection Matrix

| Command | Data | Orders | Mode |
|---------|------|--------|------|
| (default) | 🔴 Mock | 🔴 Mock | Dry-Run |
| `--dry-run` | 🔴 Mock | 🔴 Mock | Dry-Run |
| `--data-broker shoonya` | 🟢 Real | 🔴 Mock | Paper |
| `--live-execution --confirm-live-execution=yes` | 🟢 Real | 🟢 Real | Live |

---

## Common Command Patterns

### Pattern 1: Development / Testing
```bash
python3 varaha_main.py --dry-run
```
- ✅ No broker connection needed
- ✅ Fast (2 seconds)
- ✅ Safe (zero risk)

### Pattern 2: Monitor with Real Data
```bash
python3 varaha_main.py \
  --data-broker shoonya,flattrade,yfinance \
  --exec-broker shoonya
```
- ✅ Real market data
- ✅ No actual orders
- ✅ See real strikes & entry signals
- ✅ Safe (paper trading)

### Pattern 3: Production Live Trading
```bash
python3 varaha_main.py \
  --data-broker shoonya,flattrade,yfinance \
  --exec-broker shoonya \
  --live-execution \
  --confirm-live-execution=yes
```
- ✅ Real data + real execution
- ⚠️ Real money at risk
- 🔴 Requires confidence in paper mode validation

### Pattern 4: Fallback Chain (Resilience)
```bash
python3 varaha_main.py \
  --data-broker shoonya,flattrade,yfinance
```
- ✅ If Shoonya is down, uses Flattrade
- ✅ If both down, uses Yahoo Finance
- ✅ Highly reliable

---

## Validation Rules

### Rule 1: Dry-Run Overrides Everything
```bash
# These all run in dry-run (broker params ignored):
python3 varaha_main.py --dry-run --data-broker shoonya
python3 varaha_main.py --dry-run --live-execution
```

### Rule 2: Live-Execution Requires Both Flags
```bash
# ❌ Will fail (missing confirmation)
python3 varaha_main.py --live-execution

# ✅ Will succeed
python3 varaha_main.py --live-execution --confirm-live-execution=yes
```

### Rule 3: Cannot Mix Dry-Run + Live-Execution
```bash
# ❌ Will fail
python3 varaha_main.py --dry-run --live-execution --confirm-live-execution=yes
# Error: Cannot use --dry-run with --live-execution
```

### Rule 4: Broker Params Ignored in Dry-Run
```bash
# These broker params are IGNORED:
python3 varaha_main.py --dry-run \
  --data-broker shoonya \
  --exec-broker flattrade \
  --live-execution
# → Runs fully mocked (all params ignored)
```

---

## Exit Codes

| Code | Meaning | Action |
|------|---------|--------|
| 0 | Success | Bot ran and completed |
| 1 | General error | Check logs |
| 2 | Invalid arguments | Check CLI params |
| 3 | Auth failed | Check credentials |
| 4 | Market closed | Wrong time of day |
| 5 | Config error | Check YAML |

---

## Environment Variables (Optional)

Can also set via environment instead of CLI:

```bash
# Set broker via env
export VARAHA_DATA_BROKER=shoonya,flattrade
export VARAHA_EXEC_BROKER=shoonya
python3 varaha_main.py

# CLI params override env
python3 varaha_main.py --data-broker flattrade
# Uses flattrade (CLI overrides VARAHA_DATA_BROKER)
```

---

## Full Examples

### Example 1: First-Time Test
```bash
cd /home/trading_ceo/python-trader
python3 varaha_main.py --dry-run
# Expected: Full flow with mock data, 2 seconds
```

### Example 2: Paper Mode (Real Data, No Orders)
```bash
python3 varaha_main.py \
  --data-broker shoonya,flattrade,yfinance \
  --exec-broker shoonya
# Expected: Real market data, fake order IDs
```

### Example 3: Go Live
```bash
python3 varaha_main.py \
  --data-broker shoonya,flattrade,yfinance \
  --exec-broker shoonya \
  --live-execution \
  --confirm-live-execution=yes
# ⚠️ Expected: Real orders placed
```

### Example 4: Use Flattrade Instead
```bash
python3 varaha_main.py \
  --data-broker flattrade,yfinance \
  --exec-broker flattrade \
  --live-execution \
  --confirm-live-execution=yes
# Uses Flattrade for both data and execution
```

### Example 5: Mixed Brokers
```bash
python3 varaha_main.py \
  --data-broker shoonya,flattrade,yfinance \
  --exec-broker flattrade
# Data from Shoonya (fallback to Flattrade/Yahoo)
# Orders via Flattrade
```

---

## Debugging CLI Issues

### Check Parsed Arguments
```bash
python3 varaha_main.py --help
# Shows all available parameters
```

### Validate Your Command
```bash
# This will show you the parsed mode
python3 varaha_main.py --data-broker shoonya --exec-broker shoonya
# Output will show: Mode: PAPER TRADING
```

### Common Mistakes

**Mistake 1:** Missing confirmation
```bash
# ❌ Wrong
python3 varaha_main.py --live-execution

# ✅ Correct
python3 varaha_main.py --live-execution --confirm-live-execution=yes
```

**Mistake 2:** Mixing dry-run with live
```bash
# ❌ Wrong
python3 varaha_main.py --dry-run --live-execution --confirm-live-execution=yes

# ✅ Correct (one or the other)
python3 varaha_main.py --dry-run
# OR
python3 varaha_main.py --live-execution --confirm-live-execution=yes
```

**Mistake 3:** Case sensitivity in confirmation
```bash
# ❌ Wrong
python3 varaha_main.py --live-execution --confirm-live-execution=YES
python3 varaha_main.py --live-execution --confirm-live-execution=y

# ✅ Correct
python3 varaha_main.py --live-execution --confirm-live-execution=yes
```

---

*Last Updated: April 30, 2026*
