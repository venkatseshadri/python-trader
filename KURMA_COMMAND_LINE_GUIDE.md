# 🐢 Kurma Command-Line Parameters Guide

## Command Structure

```bash
python3 kurma/kurma_main.py [MODE] [DATA_BROKER] [EXEC_BROKER] [CONFIRMATION]
```

---

## Mode Parameters

### Execution Modes (Mutually Exclusive)

| Parameter | Purpose | Requires Confirmation | Executes Real Orders |
|-----------|---------|----------------------|----------------------|
| `--dry-run` | Fully mocked mode | ❌ No | ❌ No |
| (none) | Paper trading mode | ❌ No | ❌ No |
| `--live-execution` | Real trading mode | ✅ **YES** | ✅ **YES** |

---

## Broker Parameters

### Data Broker (`--data-broker`)

**Purpose:** Specifies where to fetch market quotes/data

**Required for:**
- ✅ Paper mode
- ✅ Live execution

**Optional for:**
- ❌ Dry-run mode (ignored)

**Format:**
```bash
--data-broker BROKER_NAME
```

**Valid values:**
- `flattrade` — Zero brokerage (recommended)
- `shoonya` — Shoonya API
- `yfinance` — Yahoo Finance (fallback)
- Comma-separated fallback chain: `flattrade,shoonya,yfinance`

**Examples:**
```bash
--data-broker flattrade
--data-broker shoonya,flattrade,yfinance
```

---

### Execution Broker (`--exec-broker`)

**Purpose:** Specifies broker for order execution

**Required for:**
- ✅ `--live-execution` mode ONLY

**Optional for:**
- ⚠️ Paper mode (defaults to `--data-broker` value if not specified)

**Ignored for:**
- ❌ Dry-run mode

**Format:**
```bash
--exec-broker BROKER_NAME
```

**Valid values:**
- `flattrade` — Zero brokerage (recommended)
- `shoonya` — Shoonya API

**Examples:**
```bash
--exec-broker flattrade
--exec-broker shoonya
```

---

## Confirmation Parameters

### Live Execution Confirmation (`--confirm-live-execution`)

**Purpose:** Safety mechanism to prevent accidental live trading

**Required for:**
- ✅ `--live-execution` mode ONLY

**Format:**
```bash
--confirm-live-execution VALUE
```

**Valid values:**
- `yes` — **ONLY THIS WORKS** (case-sensitive, exact match)
- `no` — Default, will block live execution
- `y`, `YES`, `true`, `1` — ❌ **WON'T WORK**

**Examples:**
```bash
--confirm-live-execution=yes    # ✅ CORRECT
--confirm-live-execution yes    # ✅ Also works
--confirm-live-execution=YES    # ❌ FAILS (case-sensitive)
--confirm-live-execution=y      # ❌ FAILS (must be "yes")
```

---

## Optional Parameters

### Instrument Override (`--instrument`)

Force trading a specific commodity instead of using dynamic selection

**Format:**
```bash
--instrument COMMODITY_CODE
```

**Valid values:**
- `CRUDEOIL` — Crude Oil
- `GOLDM` — Gold Mini
- `SILVERM` — Silver Mini
- `NATGASM` — Natural Gas Mini

**Example:**
```bash
python3 kurma_main.py --dry-run --instrument CRUDEOIL
```

### Debug Logging (`--debug`)

Enable verbose/debug output

**Format:**
```bash
--debug
```

**Example:**
```bash
python3 kurma_main.py --dry-run --debug
```

---

## Complete Usage Examples

### Example 1: Dry-Run Mode (Default - Safest)

```bash
# Fully mocked, no broker connection
python3 kurma/kurma_main.py --dry-run

# With specific instrument
python3 kurma/kurma_main.py --dry-run --instrument CRUDEOIL

# With debug output
python3 kurma/kurma_main.py --dry-run --debug
```

**Output:** Mocked trades, mock margin (₹4,00,000), no broker connection

---

### Example 2: Paper Trading Mode (Recommended for Testing)

```bash
# Using Flattrade for data only (exec-broker defaults to flattrade)
python3 kurma/kurma_main.py --data-broker flattrade

# Explicit with both brokers
python3 kurma/kurma_main.py --data-broker flattrade --exec-broker flattrade

# Fallback chain for data resilience
python3 kurma/kurma_main.py --data-broker flattrade,shoonya,yfinance

# Paper mode with debug
python3 kurma/kurma_main.py --data-broker flattrade --debug
```

**Output:** Real market data, simulated orders (fake order IDs), actual broker connection

---

### Example 3: Live Trading Mode (⚠️ Real Orders)

```bash
# Single broker
python3 kurma/kurma_main.py \
  --data-broker flattrade \
  --exec-broker flattrade \
  --live-execution \
  --confirm-live-execution=yes

# With fallback data sources
python3 kurma/kurma_main.py \
  --data-broker flattrade,shoonya,yfinance \
  --exec-broker flattrade \
  --live-execution \
  --confirm-live-execution=yes

# Different data vs execution brokers
python3 kurma/kurma_main.py \
  --data-broker shoonya,flattrade \
  --exec-broker flattrade \
  --live-execution \
  --confirm-live-execution=yes
```

**Output:** Real market data, REAL orders placed, actual margin deducted

---

## Parameter Priority & Defaults

| Parameter | Default Value | Required? | Mode |
|-----------|---------------|-----------|------|
| `--dry-run` | false | ❌ Optional | If set, forces dry-run |
| `--data-broker` | `flattrade` | ✅ For paper/live | Paper, Live |
| `--exec-broker` | (empty) | ✅ For live only | Paper: defaults to data-broker, Live: required |
| `--live-execution` | false | ✅ For live mode | Live only |
| `--confirm-live-execution` | `no` | ✅ For live mode | Live only |
| `--instrument` | (dynamic select) | ❌ Optional | All modes |
| `--debug` | false | ❌ Optional | All modes |

---

## Safety Rules

### Rule 1: Cannot mix dry-run + live execution
```bash
❌ INVALID:
python3 kurma_main.py --dry-run --live-execution

✅ CORRECT:
python3 kurma_main.py --dry-run              # OR
python3 kurma_main.py --live-execution --confirm-live-execution=yes
```

### Rule 2: Live execution requires double confirmation
```bash
❌ INVALID (missing confirmation):
python3 kurma_main.py --live-execution

❌ INVALID (wrong confirmation):
python3 kurma_main.py --live-execution --confirm-live-execution=no
python3 kurma_main.py --live-execution --confirm-live-execution=YES

✅ CORRECT:
python3 kurma_main.py --live-execution --confirm-live-execution=yes
```

### Rule 3: Paper mode doesn't require exec-broker
```bash
✅ VALID (exec-broker optional):
python3 kurma_main.py --data-broker flattrade

✅ ALSO VALID (explicit):
python3 kurma_main.py --data-broker flattrade --exec-broker flattrade

❌ INVALID (no data-broker for paper):
python3 kurma_main.py --exec-broker flattrade
```

### Rule 4: Live execution requires exec-broker
```bash
✅ VALID:
python3 kurma_main.py \
  --data-broker flattrade \
  --exec-broker flattrade \
  --live-execution \
  --confirm-live-execution=yes

❌ INVALID (missing exec-broker):
python3 kurma_main.py \
  --data-broker flattrade \
  --live-execution \
  --confirm-live-execution=yes
```

---

## Decision Tree

```
START
  │
  ├─ Want to test safely (mocked)?
  │  └─ YES → Use: --dry-run
  │
  ├─ Want to trade with real data but no real orders?
  │  └─ YES → Use: --data-broker flattrade
  │
  └─ Want to execute REAL ORDERS?
     └─ YES → Use: --data-broker flattrade --exec-broker flattrade \
                    --live-execution --confirm-live-execution=yes
```

---

## Troubleshooting

### Error: "Cannot use --dry-run with --live-execution"
**Cause:** Both flags specified together  
**Fix:** Remove either `--dry-run` OR `--live-execution`

### Error: "Live execution requires --confirm-live-execution=yes"
**Cause:** Using `--live-execution` without confirmation or wrong confirmation  
**Fix:** Add `--confirm-live-execution=yes` (case-sensitive, exact match)

### Error: "exec-broker not specified, using data-broker"
**Status:** ⚠️ Warning (not an error)  
**Cause:** Paper mode without `--exec-broker`  
**Action:** System defaults exec-broker to data-broker (OK for paper)

### Error: "Live execution requires --exec-broker"
**Cause:** Using `--live-execution` without `--exec-broker`  
**Fix:** Add `--exec-broker flattrade` (or `shoonya`)

---

## Comparison: Varaha vs Kurma Parameters

Both systems use identical parameter structures:

```bash
# Varaha (Morning: NIFTY/SENSEX Iron Butterfly)
python3 varaha_main.py --dry-run
python3 varaha_main.py --data-broker shoonya,flattrade --exec-broker shoonya
python3 varaha_main.py --data-broker shoonya --exec-broker shoonya \
  --live-execution --confirm-live-execution=yes

# Kurma (Evening: MCX Commodities Momentum)
python3 kurma/kurma_main.py --dry-run
python3 kurma/kurma_main.py --data-broker flattrade
python3 kurma/kurma_main.py --data-broker flattrade --exec-broker flattrade \
  --live-execution --confirm-live-execution=yes
```

---

## Margin Check

When Kurma runs, it automatically:

1. **Validates mode** (dry-run, paper, or live)
2. **Authenticates with broker** (using `--exec-broker` in live mode)
3. **Checks available margin:**
   - **Dry-run:** Mock ₹4,00,000
   - **Paper:** Mock ₹4,00,000 (real auth but simulated margin)
   - **Live:** Real margin from broker (once API integrated)

Example output:
```
✅ Authenticated & margin verified:
   Available: ₹400,000.00
   Used: ₹0.00
   Equity: ₹400,000.00
```

---

*Last Updated: April 30, 2026*  
*Kurma Version: 1.0*  
*Status: Production Ready ✅*
