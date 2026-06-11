# Varaha Operations Guide

How to run Varaha, understand execution modes, and manage scheduling.

---

## 🚦 Execution Modes

Varaha has **3 distinct execution modes** for safety and flexibility:

### Mode Comparison

| Feature | Dry-Run | Paper | Live |
|---------|---------|-------|------|
| **Data Source** | 🔴 Mock | 🟢 Real | 🟢 Real |
| **Orders** | 🔴 Mock | 🟡 Simulated | 🟢 Real |
| **Broker Login** | ❌ No | ✅ Yes | ✅ Yes |
| **Real Market Data** | ❌ No | ✅ Yes | ✅ Yes |
| **Broker Commission** | ❌ No | ❌ No | ✅ Yes |
| **Use Case** | Dev/Test | Monitor | Trade |
| **Risk** | 🟢 None | 🟢 None | 🔴 Real ⚠️ |

---

## 🎯 Mode Selection

### 1. Dry-Run Mode (DEFAULT - Safest)

**When to use:**
- First time setup & testing
- Development & debugging
- Understanding the bot behavior

**Command:**
```bash
python3 varaha_main.py --dry-run
```

**What happens:**
- ❌ No broker connection
- ❌ No real market data
- ❌ Mock spot prices & quotes
- ❌ Simulated orders (fake IDs: SI0001, SI0002, etc)
- ✅ Full trading logic flow

**Example output:**
```
🐗 VARAHA MODE SUMMARY
========================================================
Mode: DRY-RUN
  Data Source: (mocked)
  Trade Execution: (mocked - no real orders)
  Real login: NO
========================================================

⏰ Market not open yet (opens 9:15 AM)
[Waiting until market opens...]
```

---

### 2. Paper Mode (RECOMMENDED for Monitoring)

**When to use:**
- Monitor with **real market data**
- Test strategies **without real trades**
- Validate strike selection & entry conditions
- Debug P&L calculations

**Commands:**

**Single data broker:**
```bash
python3 varaha_main.py --data-broker shoonya --exec-broker shoonya
```

**Fallback chain (recommended):**
```bash
python3 varaha_main.py \
  --data-broker shoonya,flattrade,yfinance \
  --exec-broker shoonya
```

**What happens:**
- ✅ Real broker login
- ✅ Real market data (Shoonya → Flattrade → Yahoo fallback)
- ✅ Real options quotes
- ❌ Simulated orders (fake IDs: SI0001)
- ✅ All trading logic with real data
- ✅ Can see actual strike selection, entry signals, P&L

**Example output:**
```
🐗 VARAHA MODE SUMMARY
========================================================
Mode: PAPER TRADING
  Data Source: Shoonya (fallback: Flattrade → YahooFinance)
  Trade Execution: SIMULATED (no real orders placed)
  Real login: YES
========================================================

🔐 PHASE 1: AUTHENTICATION
🐗 Varaha: Connecting to Shoonya...
✅ Shoonya session established

🛡️ SESSION RECOVERY: Checking for existing positions...

📍 PHASE 2: MASTER CONTRACTS
🐗 Downloading NIFTY contracts...
✅ Master updated: 450 contracts loaded

📍 PHASE 3: STRIKE SELECTION
Spot NIFTY: 22550.25
ATM Strike: 22550
...
🔒 [SIM] 09:21:45.123 | BUY NIFTY23-APR-2022250CE Qty:200 @ ₹45.5
🔒 [SIM] 09:21:46.234 | SELL NIFTY23-APR-2022500CE Qty:200 @ ₹119.5
```

---

### 3. Live Trading Mode (⚠️ REAL ORDERS)

**When to use:**
- ⚠️ **Only in production** after thorough testing
- After paper mode validation
- After confirming strike selection & P&L logic

**Requirements:**
- Must explicitly enable with `--live-execution`
- Must confirm with `--confirm-live-execution=yes`
- Cannot be used with `--dry-run`

**Command:**
```bash
python3 varaha_main.py \
  --data-broker shoonya,flattrade,yfinance \
  --exec-broker shoonya \
  --live-execution \
  --confirm-live-execution=yes
```

**What happens:**
- ✅ Real broker login
- ✅ Real market data
- 🔴 **REAL orders placed** to broker
- 🔴 **Real commissions charged**
- 🔴 **Real P&L** (profit or loss)
- ⚠️ **Cannot be reversed during market hours**

**Example output:**
```
🐗 VARAHA MODE SUMMARY
========================================================
Mode: LIVE TRADING
  Data Source: Shoonya (fallback: Flattrade → YahooFinance)
  Trade Execution: REAL ORDERS (actual broker execution)
  Real login: YES
  ⚠️ WARNING: REAL MONEY AT RISK
========================================================

[Same flow as paper, but with real orders]
🔒 [LIVE] 09:21:45.123 | BUY NIFTY23-APR-2022250CE Qty:200 @ ₹45.5
   Order ID: 230420001234 (✅ PLACED ON BROKER)
```

---

## 🔐 Safety Rules

### Rule 1: Dry-Run Overrides Everything
If `--dry-run` is specified, **all broker parameters are ignored**:
```bash
# These are all treated as --dry-run (broker params ignored)
python3 varaha_main.py --dry-run --data-broker shoonya
python3 varaha_main.py --dry-run --live-execution
```

### Rule 2: Cannot Mix Live + Dry-Run
**Invalid:**
```bash
# ❌ This will fail
python3 varaha_main.py --dry-run --live-execution --confirm-live-execution=yes
# Error: Cannot use --dry-run with --live-execution
```

### Rule 3: Live Execution Requires Confirmation
```bash
# ✅ Both flags required
python3 varaha_main.py --live-execution --confirm-live-execution=yes

# ❌ Missing confirmation
python3 varaha_main.py --live-execution
# Error: --live-execution requires --confirm-live-execution=yes
```

### Rule 4: Broker Parameters Ignored in Dry-Run
```bash
# These broker params are IGNORED:
python3 varaha_main.py --dry-run \
  --data-broker shoonya \
  --exec-broker flattrade
# → Still runs fully mocked
```

---

## 📋 CLI Parameters Reference

See [CLI_REFERENCE.md](./CLI_REFERENCE.md) for full parameter list.

Quick reference:

```bash
python3 varaha_main.py [OPTIONS]

OPTIONS:
  --dry-run                      Run with mock data & mock orders (default)
  --data-broker BROKER           Data source: shoonya, flattrade, yfinance, or chain
  --exec-broker BROKER           Execution broker: shoonya, flattrade
  --live-execution               Enable real order placement (requires --confirm)
  --confirm-live-execution=yes   Confirm intent to trade real money
```

---

## 🎬 Common Scenarios

### Scenario 1: First Time Setup

```bash
# 1. Test without any broker connection
python3 varaha_main.py --dry-run

# Expected: Full flow with mock data & fake orders
# Time: ~2 seconds (no network calls)

# 2. Test with real data (no orders)
python3 varaha_main.py --data-broker shoonya

# Expected: Connects to Shoonya, fetches real quotes, but doesn't trade
# Time: ~5 seconds (network calls included)

# 3. Test with fallback chain (resilience)
python3 varaha_main.py --data-broker shoonya,flattrade,yfinance

# Expected: Uses Shoonya if available, falls back to Flattrade, then Yahoo
# Time: 5-10 seconds depending on broker availability
```

### Scenario 2: Daily Monitoring (Paper Mode)

Run in paper mode during market hours to see real trading:

```bash
# During market hours (9:15 AM - 3:05 PM)
python3 varaha_main.py --data-broker shoonya,flattrade --exec-broker shoonya

# This gives you:
# ✅ Real NIFTY spot prices
# ✅ Real option quotes
# ✅ Real strike selection
# ✅ Real entry signals
# ❌ But no actual orders placed
```

### Scenario 3: Go Live

After paper mode validation:

```bash
# ⚠️ Make sure credentials are correct
python3 varaha_main.py \
  --data-broker shoonya,flattrade,yfinance \
  --exec-broker shoonya \
  --live-execution \
  --confirm-live-execution=yes

# Output will show:
# 🐗 VARAHA MODE SUMMARY
# Mode: LIVE TRADING
# ⚠️ WARNING: REAL MONEY AT RISK
#
# Then proceed with actual trading...
```

---

## 📅 Scheduling with Cron

### Setup (One-time)

Make script executable:
```bash
chmod +x /home/trading_ceo/python-trader/run_varaha.sh
```

Add to crontab:
```bash
crontab -e
```

Add this line to run at **3:50 AM on weekdays**:
```bash
50 3 * * 1,2,3,4,5 /home/trading_ceo/python-trader/run_varaha.sh NFO >> /home/trading_ceo/python-trader/varaha_cron.log 2>&1
```

### How Cron Script Works

`run_varaha.sh` does:
1. ✅ Holiday check (skip if market closed)
2. ✅ PID cleanup (kill zombie processes)
3. ✅ Log rotation (keep logs manageable)
4. ✅ Execute varaha_main.py with specified parameters
5. ✅ Log all output to varaha_cron.log

### Shell Script Parameters

Run manually with custom parameters:
```bash
# Paper mode (default in run_varaha.sh)
/home/trading_ceo/python-trader/run_varaha.sh NFO --data-broker shoonya

# With custom brokers
/home/trading_ceo/python-trader/run_varaha.sh NFO \
  --data-broker shoonya,flattrade \
  --exec-broker shoonya
```

### Monitor Cron Execution

Check if it ran:
```bash
tail -30 /home/trading_ceo/python-trader/varaha_cron.log
```

Expected output at 3:50 AM:
```
Fri Apr 24 03:50:01 IST 2026: Varaha configured | Exec: Shoonya (s) | Data: Flattrade (f)
Fri Apr 24 03:50:02 IST 2026: Starting Project Varaha for NFO (Exec: Shoonya, Data: Flattrade)
Fri Apr 24 03:50:02 IST 2026: Running: /usr/bin/python3 /home/trading_ceo/python-trader/varaha_main.py --trade s --datafeed f --dry-run
🐗 RUNNING IN DRY-RUN MODE - No real orders will be placed
```

---

## 🔍 Monitoring During Trading

### Real-Time Logs

Watch logs while trading:
```bash
tail -f /home/trading_ceo/python-trader/varaha_system.log
```

Key log entries to watch:
```
✅ Shoonya session established        → Authentication OK
🐗 Strike selection successful        → Entry point identified
📍 BUYING WINGS                       → Position opening
📍 SELLING ATM STRADDLE              → Position complete
🎯 TARGET HIT! Exiting               → Profit target reached
🛡️ MAX LOSS HIT! Exiting             → Stop loss triggered
⏰ TIME OUT - EOD Exit                → Market close exit
```

### Check Current Mode

```bash
# Show last 20 lines (includes mode summary)
head -20 /home/trading_ceo/python-trader/varaha_system.log | grep "MODE SUMMARY" -A 5
```

---

## 🛠️ Troubleshooting

### Bot Runs but No Orders

**Possible causes:**
1. Market not open (check time)
2. Weekend/Holiday (check calendar)
3. Dry-run mode (check logs for "DRY-RUN")
4. Strike selection failed (check logs)

**Fix:**
```bash
# Check mode
tail -30 /home/trading_ceo/python-trader/varaha_system.log | grep "MODE"

# If dry-run, switch to paper mode
python3 varaha_main.py --data-broker shoonya
```

### Authentication Failed

**Possible causes:**
1. OAuth token expired
2. Wrong credentials in cred.yml
3. Shoonya API down

**Fix:**
```bash
# Check logs
tail -50 /home/trading_ceo/python-trader/varaha_system.log | grep -i "auth\|error"

# Regenerate token in Shoonya dashboard
# Update cred.yml with new token
```

See [TROUBLESHOOTING.md](./TROUBLESHOOTING.md) for more.

---

## 📊 Real-Time Monitoring Dashboard

Optional: Monitor varaha via logs in another terminal:

```bash
# Terminal 1: Run Varaha
python3 varaha_main.py --data-broker shoonya --exec-broker shoonya

# Terminal 2: Watch logs
watch -n 1 "tail -30 /home/trading_ceo/python-trader/varaha_system.log"
```

---

## ✅ Pre-Trade Checklist

Before going live, verify:

- [ ] Dry-run test passes
- [ ] Paper mode test shows correct strikes
- [ ] Credentials in cred.yml are current (not expired)
- [ ] Broker account has ₹4,00,000+ margin
- [ ] Market timing is correct (IST)
- [ ] cron job is scheduled and tested (if using automation)
- [ ] Log files have write permissions
- [ ] Backup credentials stored securely

---

*Last Updated: April 30, 2026*
