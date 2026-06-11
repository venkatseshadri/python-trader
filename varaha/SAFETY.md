# Varaha Safety Mechanisms

Comprehensive documentation of Varaha's safety features, rules, and prevention systems.

---

## 🛡️ Three-Layer Safety Architecture

Varaha prevents accidental real trades through three independent layers:

### Layer 1: Dry-Run Mode (Safest)

**Purpose:** Default safe mode for all testing

**Features:**
- ❌ No broker connection
- ❌ No real market data
- ❌ Mock orders (fake IDs: SI0001)
- ✅ Full trading logic
- ✅ Can test without credentials

**When active:**
- Overrides all broker parameters
- Cannot be disabled by accident
- Most foolproof mode

**Enabled by:**
- Default (if no other params)
- Explicit `--dry-run` flag
- Any error in broker param parsing

---

### Layer 2: Mode Validation

**Purpose:** Prevent mode contradictions

**Rules:**
1. **Cannot mix dry-run + live execution**
   ```bash
   # ❌ Will fail with error
   python3 varaha_main.py --dry-run --live-execution
   # Error: Cannot use --dry-run with --live-execution
   ```

2. **Live execution requires double confirmation**
   ```bash
   # ❌ Will fail (missing confirmation)
   python3 varaha_main.py --live-execution

   # ✅ Requires both flags
   python3 varaha_main.py --live-execution --confirm-live-execution=yes
   ```

3. **Confirmation must be exact**
   ```bash
   # ❌ These will all fail
   python3 varaha_main.py --live-execution --confirm-live-execution=y
   python3 varaha_main.py --live-execution --confirm-live-execution=YES
   python3 varaha_main.py --live-execution --confirm-live-execution=true
   
   # ✅ Only this works
   python3 varaha_main.py --live-execution --confirm-live-execution=yes
   ```

---

### Layer 3: Runtime Safeguards

**Purpose:** Prevent order execution errors

#### 3a. Duplicate Order Prevention (Orderbook Validator)

**Location:** `varaha_executor.is_already_traded()`

**How it works:**
1. Before placing ANY order, check live orderbook
2. Search for: token + side combination
3. If found with status COMPLETE/OPEN/PENDING → skip order
4. If not found → proceed with order

**Prevents:**
- Duplicate orders after crashes
- Orders from previous session
- Accidental double-orders

**Example:**
```
Order attempt: BUY NIFTY23APR2022250CE
  ↓
Check orderbook...
  ↓
Found: NIFTY23APR2022250CE BUY (status: OPEN)
  ↓
❌ DUPLICATE BLOCKED - Skip order
```

**Logs:**
```
🛡️ DUPLICATE BLOCKED: 12345 BUY already in orderbook (status: OPEN)
```

#### 3b. Session Recovery

**Location:** `varaha_main.check_existing_positions()`

**How it works:**
1. On startup, fetch live positions
2. Look for Iron Butterfly pattern (4 legs)
3. If found → resume monitoring (don't open new position)
4. If not found → proceed with normal entry

**Prevents:**
- Opening second IB position if first still exists
- Re-entering after script crash
- Position doubling

**Example:**
```
Startup check...
  ↓
Found existing positions: 4 legs (IB pattern detected)
  ↓
Resuming monitoring instead of opening new position
```

**Logs:**
```
🛡️ SESSION RECOVERY: Checking for existing positions...
   Found 4 positions in book
   Resuming monitoring of existing IB...
```

#### 3c. Order Sequence Verification

**Location:** `varaha_executor.execute_iron_butterfly()`

**How it works:**
1. Execute orders in exact sequence:
   - BUY OTM Call
   - BUY OTM Put
   - [1.5 second buffer]
   - SELL ATM Call
   - SELL ATM Put

2. After all 4 orders, verify sequence:
   - Check all 4 legs placed
   - Check 2 BUY + 2 SELL
   - Check correct strikes

3. If verification fails → alert and skip trading

**Prevents:**
- Partial positions
- Wrong strike orders
- Incorrect IB structure

**Logs:**
```
✅ IRON BUTTERFLY POSITION OPENED
   Lots: 4
   Qty per leg: 200
   Sequence Verified: True
```

---

## 📋 Safety Rules & Constraints

### Rule 1: Dry-Run is Foolproof

**Statement:** If `--dry-run` is set, no broker parameter matters.

**Rationale:** Prevents accidental live trading from copy-paste errors.

**Example:**
```bash
# All of these run fully mocked:
python3 varaha_main.py --dry-run
python3 varaha_main.py --dry-run --data-broker shoonya
python3 varaha_main.py --dry-run --live-execution
python3 varaha_main.py --dry-run --data-broker shoonya --live-execution
```

### Rule 2: Live Execution Requires Intent

**Statement:** Cannot enable `--live-execution` without explicit `--confirm-live-execution=yes`

**Rationale:** Prevents accidental real trading from automation scripts.

**Example:**
```bash
# ❌ These all fail:
python3 varaha_main.py --live-execution
python3 varaha_main.py --live-execution --confirm-live-execution=no

# ✅ Only this succeeds:
python3 varaha_main.py --live-execution --confirm-live-execution=yes
```

### Rule 3: No Silent Downgrades

**Statement:** If live-execution is requested but fails, never silently fall back to paper mode.

**Rationale:** Prevents hidden mode changes that could cause unintended orders.

**Implementation:** Bot will exit with error if live mode cannot be set.

### Rule 4: Broker Parameters Only in Paper/Live

**Statement:** `--data-broker` and `--exec-broker` are ignored in dry-run mode.

**Rationale:** Prevents confusion about which mode you're in.

**Example:**
```bash
# Broker params are IGNORED:
python3 varaha_main.py --dry-run --data-broker shoonya

# These are USED:
python3 varaha_main.py --data-broker shoonya
```

---

## 🚨 Dangerous Operations & Safeguards

### Operation 1: Real Order Placement

**Danger:** Orders execute immediately, charges real commissions

**Safeguards:**
1. ✅ Requires `--live-execution` flag
2. ✅ Requires `--confirm-live-execution=yes`
3. ✅ Cannot use with `--dry-run`
4. ✅ Session recovery prevents doubles

**Safe way:**
```bash
python3 varaha_main.py \
  --data-broker shoonya,flattrade,yfinance \
  --exec-broker shoonya \
  --live-execution \
  --confirm-live-execution=yes
```

### Operation 2: Connecting to Live Broker

**Danger:** Authenticates with real credentials, could leak if compromised

**Safeguards:**
1. ✅ Credentials in protected file (600 permissions)
2. ✅ Token expiry checks
3. ✅ Only loads credentials in paper/live mode
4. ✅ Logs credential errors (without printing token)

**Safe way:**
```bash
# Set file permissions
chmod 600 cred.yml

# Use only in secure environment
python3 varaha_main.py --data-broker shoonya
```

### Operation 3: Running via Cron

**Danger:** Cron runs automatically, could place unwanted orders

**Safeguards:**
1. ✅ Script has `--dry-run` by default
2. ✅ Holiday checks prevent market-closed execution
3. ✅ PID cleanup prevents duplicate runs
4. ✅ Session recovery prevents double orders
5. ✅ Log rotation for audit trail

**Safe way:**
```bash
# Keep script in paper mode by default:
50 3 * * 1,2,3,4,5 /home/trading_ceo/python-trader/run_varaha.sh NFO

# To enable live, explicitly modify script:
# Change: $CMD --dry-run
# To: $CMD --live-execution --confirm-live-execution=yes
```

---

## 🔐 Credential Security

### Best Practices

1. **File Permissions**
   ```bash
   chmod 600 cred.yml
   # Result: -rw------- (only owner can read)
   ```

2. **Never Commit to Git**
   ```bash
   # Add to .gitignore
   echo "cred.yml" >> .gitignore
   ```

3. **Rotate Tokens Regularly**
   - Every 90 days minimum
   - After any suspected leak
   - Before major deployments

4. **Store Backup Securely**
   - Encrypted password manager
   - Separate from main file
   - Not in project directory

### Credential File Format

```yaml
# cred.yml (chmod 600)
Access_token: "XXXXXXXXXXXXXXXXXXX"
UID: "FA333160"
Account_ID: "123456"
```

**Never include in:**
- Git commits (add to .gitignore)
- Docker images (use secrets)
- Slack/Email logs
- Public code samples

---

## ⚠️ Common Mistakes & How to Avoid

### Mistake 1: Forgetting Confirmation Flag

**Wrong:**
```bash
python3 varaha_main.py --live-execution
# ❌ Error: Missing --confirm-live-execution
```

**Right:**
```bash
python3 varaha_main.py --live-execution --confirm-live-execution=yes
# ✅ Succeeds
```

**Prevention:** Copy-paste correct command from [OPERATIONS.md](./OPERATIONS.md)

---

### Mistake 2: Dry-Run Doesn't Disable Execution

**Misunderstanding:**
"If I use `--dry-run`, can I copy-paste a live command?"

**Answer:** YES! If `--dry-run` is set, all broker params are ignored.

**Safe:**
```bash
python3 varaha_main.py --dry-run --live-execution
# ✅ Still runs mocked (--live-execution is ignored)
```

---

### Mistake 3: Cron Runs Live Orders by Accident

**Scenario:** Cron job runs every morning, accidentally has live mode enabled

**Prevention:**
1. Keep `run_varaha.sh` in paper/dry-run mode
2. Require manual edit to enable live
3. Add confirmation before each cron edit
4. Monitor `varaha_cron.log` daily

**Safe way:**
```bash
# Default in script (safe):
$CMD --dry-run

# To enable live (requires deliberate edit + confirmation):
# Edit run_varaha.sh
# Change: $CMD --dry-run
# To: $CMD --live-execution --confirm-live-execution=yes
# Verify change is correct
# Save
```

---

### Mistake 4: Wrong Broker Configuration

**Scenario:** Orders go to wrong broker or wrong data source

**Prevention:**
1. Always test in paper mode first
2. Check logs for `Data Source:` and `Trade Broker:`
3. Verify in Varaha's startup output
4. Only go live after confirmation

**Safe way:**
```bash
# 1. Test in paper mode
python3 varaha_main.py --data-broker shoonya --exec-broker shoonya
# Check logs: "Data Source: Shoonya" "Trade Execution: SIMULATED"

# 2. Verify everything looks right
# 3. Then enable live
python3 varaha_main.py \
  --data-broker shoonya --exec-broker shoonya \
  --live-execution --confirm-live-execution=yes
```

---

## 📊 Safety Checklist

Before going live, verify:

- [ ] Dry-run test passes (no errors)
- [ ] Paper mode test shows correct strikes
- [ ] Strike selection matches expectations
- [ ] Broker credentials are current (not expired)
- [ ] Broker account has ₹4,00,000+ margin
- [ ] `cred.yml` has 600 permissions (`chmod 600`)
- [ ] `cred.yml` is in `.gitignore`
- [ ] Market timing is correct (IST)
- [ ] Log files are writable
- [ ] Cron job (if using) is in safe mode
- [ ] Tested `--live-execution --confirm-live-execution=yes` syntax
- [ ] Understand max loss limit (₹2,500)
- [ ] Have monitoring plan during trading hours
- [ ] Can manually kill bot if needed (`kill $(cat varaha_NFO.pid)`)

---

## 🆘 Emergency Procedures

### Situation: Need to Stop Bot Immediately

```bash
# Kill the running process
kill $(cat /home/trading_ceo/python-trader/varaha_NFO.pid)

# Or force kill
pkill -9 -f varaha_main.py

# Verify killed
ps aux | grep varaha_main
```

### Situation: Accidental Order Placed

1. **Don't panic** — You have time
2. Check live order in broker dashboard
3. If order not filled → Cancel immediately
4. If order filled → Check position, adjust if needed
5. Review what went wrong
6. Update safety procedures

### Situation: Cron Keeps Running Live Orders

1. Remove from crontab:
   ```bash
   crontab -e
   # Delete the varaha line
   ```

2. Check if any bot instances still running:
   ```bash
   ps aux | grep varaha_main
   kill -9 <PID>
   ```

3. Review `run_varaha.sh` and fix parameters

4. Re-add to crontab only in safe mode

---

## 📚 Related Documentation

- [OPERATIONS.md](./OPERATIONS.md) — How to run safely
- [CLI_REFERENCE.md](./CLI_REFERENCE.md) — Parameter details
- [TROUBLESHOOTING.md](./TROUBLESHOOTING.md) — Common issues

---

*Last Updated: April 30, 2026*  
*Safety is paramount. If in doubt, use dry-run.*
