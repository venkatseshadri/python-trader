# Varaha Troubleshooting Guide

Common issues and how to fix them.

---

## 🔍 Diagnosis Workflow

1. **Check the mode**
   ```bash
   tail -30 /home/trading_ceo/python-trader/varaha_system.log | grep "MODE"
   ```

2. **Check for errors**
   ```bash
   tail -50 /home/trading_ceo/python-trader/varaha_system.log | grep -i "error\|failed\|exception"
   ```

3. **Check logs in real-time**
   ```bash
   tail -f /home/trading_ceo/python-trader/varaha_system.log
   ```

4. **Check cron logs (if scheduled)**
   ```bash
   tail -50 /home/trading_ceo/python-trader/varaha_cron.log
   ```

---

## Common Issues & Fixes

### Issue 1: Bot Runs But No Orders Placed

**Symptoms:**
- Bot completes successfully
- Log shows market open
- But no "PHASE 3: STRIKE SELECTION" or orders

**Possible Causes:**

#### Cause 1a: Market Closed
**Check:**
```bash
grep "Market not open" /home/trading_ceo/python-trader/varaha_system.log
```

**Fix:** Run during market hours (9:20 AM - 3:05 PM IST)

#### Cause 1b: Weekend/Holiday
**Check:**
```bash
grep "WEEKEND\|Holiday" /home/trading_ceo/python-trader/varaha_system.log
```

**Fix:** Run on weekdays (Monday-Thursday)

#### Cause 1c: Strike Selection Failed
**Check:**
```bash
tail -100 /home/trading_ceo/python-trader/varaha_system.log | grep -i "strike\|error"
```

**Example error:**
```
❌ Strike selection failed - No matching contracts
```

**Fix:**
1. Check if master contracts downloaded
2. Verify broker connection (in paper mode)
3. Try with `--dry-run` first

#### Cause 1d: Dry-Run Mode (No Real Orders)
**Check:**
```bash
grep "DRY-RUN" /home/trading_ceo/python-trader/varaha_system.log
```

**Fix:** Switch to paper mode:
```bash
python3 varaha_main.py --data-broker shoonya --exec-broker shoonya
```

---

### Issue 2: Authentication Failed

**Symptoms:**
- Logs show "Authentication failed"
- "Shoonya session error"
- Cannot connect to broker

**Possible Causes:**

#### Cause 2a: OAuth Token Expired
**Check:**
```bash
grep -i "oauth\|token" /home/trading_ceo/python-trader/varaha_system.log | tail -10
```

**Example error:**
```
Shoonya login failed
🐗 Shoonya session error: Invalid token
```

**Fix:**
1. Log into Shoonya dashboard
2. Navigate to API Settings → OAuth
3. Check token expiry date
4. If expired, regenerate new token
5. Update `cred.yml`:
   ```yaml
   Access_token: "NEW_TOKEN_HERE"
   UID: "YOUR_UID"
   Account_ID: "YOUR_ACCOUNT"
   ```
6. Set permissions: `chmod 600 cred.yml`
7. Try again: `python3 varaha_main.py`

#### Cause 2b: Wrong Credentials
**Check:**
```bash
ls -la /home/trading_ceo/python-trader/Shoonya_oAuthAPI-py/cred.yml
cat /home/trading_ceo/python-trader/Shoonya_oAuthAPI-py/cred.yml
```

**Fix:**
1. Verify UID and Account ID in Shoonya dashboard
2. Copy correct values to `cred.yml`
3. Verify OAuth token is active (not expired)

#### Cause 2c: Shoonya API Down
**Check:**
```bash
curl -s https://shoonya.finvasia.com/api 2>&1 | head -5
```

**Fix:**
1. If Shoonya is down, use fallback broker
2. Try Flattrade:
   ```bash
   python3 varaha_main.py --data-broker flattrade --exec-broker flattrade
   ```
3. Or use fallback chain:
   ```bash
   python3 varaha_main.py --data-broker shoonya,flattrade,yfinance --exec-broker shoonya
   ```

#### Cause 2d: Network Connectivity
**Check:**
```bash
ping 8.8.8.8  # Google DNS
curl -s https://shoonya.finvasia.com/api | head -c 100
```

**Fix:**
1. Check internet connection
2. If behind proxy, configure it
3. Check firewall rules
4. Try YahooFinance (fallback):
   ```bash
   python3 varaha_main.py --data-broker yfinance
   ```

---

### Issue 3: "Permission Denied" on Shell Script

**Symptoms:**
- Cron logs show: `/bin/sh: 1: /home/trading_ceo/python-trader/run_varaha.sh: Permission denied`
- Script doesn't execute

**Possible Causes:**

#### Cause 3a: Script Not Executable
**Check:**
```bash
ls -la /home/trading_ceo/python-trader/run_varaha.sh
# Should show: -rwx------
```

**Fix:**
```bash
chmod +x /home/trading_ceo/python-trader/run_varaha.sh
```

#### Cause 3b: Wrong Shebang
**Check:**
```bash
head -1 /home/trading_ceo/python-trader/run_varaha.sh
# Should show: #!/bin/bash
```

**Fix:** If not bash, add correct shebang:
```bash
# Add this as first line:
#!/bin/bash
```

---

### Issue 4: "Module not found" Errors

**Symptoms:**
```
ModuleNotFoundError: No module named 'varaha_auth'
ModuleNotFoundError: No module named 'ShoonyaApi'
```

**Possible Causes:**

#### Cause 4a: Wrong Working Directory
**Check:**
```bash
pwd
# Should show: /home/trading_ceo/python-trader
```

**Fix:**
```bash
cd /home/trading_ceo/python-trader
python3 varaha_main.py --dry-run
```

#### Cause 4b: Missing Dependencies
**Check:**
```bash
python3 -c "import pyyaml; import pyotp"
# Should not error
```

**Fix:**
```bash
pip install -r requirements.txt
# Or individually:
pip install pyyaml pyotp requests
```

#### Cause 4c: Virtual Environment Not Activated
**Check:**
```bash
which python3
# If it shows system python (not venv), env not active
```

**Fix:**
```bash
source venv/bin/activate
python3 varaha_main.py --dry-run
```

---

### Issue 5: Duplicate Orders / Position Already Open

**Symptoms:**
```
🛡️ DUPLICATE BLOCKED: 12345 BUY already in orderbook
Error: Iron Butterfly position already exists
```

**Possible Causes:**

#### Cause 5a: Previous Position Still Open
**Check:**
```bash
# Check positions in broker dashboard
# Or in logs:
tail -100 /home/trading_ceo/python-trader/varaha_system.log | grep "SESSION RECOVERY"
```

**Fix:**
1. Check broker dashboard for open positions
2. Close the position manually
3. Wait for confirmation
4. Run bot again

#### Cause 5b: Script Crashed and Restarted
**Check:**
```bash
grep "DUPLICATE\|SESSION RECOVERY" /home/trading_ceo/python-trader/varaha_system.log | tail -5
```

**Expected behavior:**
```
🛡️ SESSION RECOVERY: Checking for existing positions...
   Found 4 positions in book
   Resuming monitoring of existing IB...
```

This is NORMAL - bot should resume monitoring, not open new position.

**Fix:** If not resuming, check:
1. Positions are fully opened (4 legs)
2. No partial positions
3. Check logs for errors

---

### Issue 6: Cron Job Not Running

**Symptoms:**
- Cron job is scheduled
- But no logs at 3:50 AM
- Bot never executes

**Possible Causes:**

#### Cause 6a: Cron Not Scheduled
**Check:**
```bash
crontab -l | grep varaha
# Should show the scheduled job
```

**Fix:**
```bash
crontab -e
# Add this line:
50 3 * * 1,2,3,4,5 /home/trading_ceo/python-trader/run_varaha.sh NFO >> /home/trading_ceo/python-trader/varaha_cron.log 2>&1
```

#### Cause 6b: Cron Service Not Running
**Check:**
```bash
service cron status
# Or:
systemctl status cron
```

**Fix:**
```bash
sudo service cron start
# Or:
sudo systemctl start cron
```

#### Cause 6c: Shell Script Not Executable
**Check:**
```bash
ls -la /home/trading_ceo/python-trader/run_varaha.sh
```

**Fix:**
```bash
chmod +x /home/trading_ceo/python-trader/run_varaha.sh
```

#### Cause 6d: Wrong Timezone
**Check:**
```bash
date
# Check if IST (Indian Standard Time)
```

**Example:** If cron runs at 3:50 AM UTC instead of IST, times won't match.

**Fix:** Adjust cron time for your timezone:
```bash
# For UTC, if you want IST 3:50 AM:
# IST is UTC+5:30, so 3:50 AM IST = 10:20 PM UTC (previous day)
20 22 * * 0,1,2,3,4 /home/trading_ceo/python-trader/run_varaha.sh NFO
```

#### Cause 6e: Holiday Check Skipping
**Check:**
```bash
tail -20 /home/trading_ceo/python-trader/varaha_cron.log | grep -i holiday
```

**Example:**
```
Fri Apr 25 03:50:01 IST 2026: Project Varaha - NIFTY Holiday detected. Skipping.
```

**Fix:** If this is a false positive:
1. Check `/home/trading_ceo/python-trader/varaha_holidays/nfo_holidays.json`
2. Remove the date if not actually a holiday
3. Re-run cron

---

### Issue 7: Incorrect Strike Selection

**Symptoms:**
```
Spot NIFTY: 22550.25
ATM Strike: 22560  ← Seems off by 10
```

**Possible Causes:**

#### Cause 7a: Rounding Error
**Check:**
```bash
# NIFTY rounds to nearest 50
# SENSEX rounds to nearest 100
tail -50 /home/trading_ceo/python-trader/varaha_system.log | grep "Spot\|ATM"
```

**Expected:**
- Spot: 22550.25
- ATM: 22550 (rounded down to 50)

**Fix:** This is usually correct. Verify:
1. Spot price looks right (compare with broker dashboard)
2. Rounding is to nearest 50 for NIFTY
3. If still wrong, check `varaha_master.py` logic

#### Cause 7b: Master File Outdated
**Check:**
```bash
ls -la /home/trading_ceo/python-trader/NFO_symbols.txt
# Check modification time
```

**Fix:**
1. Delete old master file
2. Rerun bot (will download fresh master)
3. Verify strike selection

---

### Issue 8: "Market not open yet" Message

**Symptoms:**
```
⏰ Market not open yet (opens 9:15 AM)
[Waiting... or skipping]
```

**Possible Causes:**

#### Cause 8a: Running Outside Market Hours
**Check:**
```bash
date
# Shows current time
```

**Fix:** Run during market hours (9:20 AM - 3:05 PM IST)

#### Cause 8b: System Time Wrong
**Check:**
```bash
date
timedatectl
```

**Fix:** If time is wrong:
```bash
sudo ntpdate -s time.nist.gov
# Or use NTP:
sudo timedatectl set-ntp true
```

---

### Issue 9: Logs Growing Too Large

**Symptoms:**
```
ls -lh varaha_system.log
# Shows: 5.2 GB  ← Too large
```

**Possible Causes:**

#### Cause 9a: Log Not Being Rotated
**Fix:**
```bash
# Manual rotation
tail -n 1000 /home/trading_ceo/python-trader/varaha_system.log > /home/trading_ceo/python-trader/varaha_system.log.tmp
mv /home/trading_ceo/python-trader/varaha_system.log.tmp /home/trading_ceo/python-trader/varaha_system.log

# Check size
ls -lh /home/trading_ceo/python-trader/varaha_system.log
```

#### Cause 9b: Debug Logging Enabled
**Fix:** Check if debug mode is enabled:
```bash
grep -c "DEBUG" /home/trading_ceo/python-trader/varaha_system.log
# If high, turn off debug mode
```

---

## 🧪 Testing Procedures

### Test 1: Verify Setup
```bash
# Should complete in ~2 seconds
python3 varaha_main.py --dry-run

# Expected output:
# 🐗 VARAHA MODE SUMMARY
# Mode: DRY-RUN
# ✅ PHASE 1: DOWNLOAD MASTER CONTRACTS
# ✅ PHASE 2: AUTHENTICATION
# ✅ PHASE 3: STRIKE SELECTION
# ✅ PHASE 4: EXECUTE IRON BUTTERFLY
```

### Test 2: Verify Authentication
```bash
# Should connect to broker
python3 varaha_main.py --data-broker shoonya --exec-broker shoonya

# Expected output:
# ✅ Shoonya session established
# Spot NIFTY: XXXX.XX
```

### Test 3: Verify Paper Mode
```bash
# Run during market hours (9:20 AM - 3:05 PM)
python3 varaha_main.py --data-broker shoonya --exec-broker shoonya

# Expected: Real quotes, simulated orders
# 🔒 [SIM] 09:21:45.123 | BUY NIFTY...
```

---

## 📞 Getting More Help

If issue persists:

1. **Check logs** — Most detailed info
   ```bash
   tail -200 /home/trading_ceo/python-trader/varaha_system.log
   ```

2. **Check documentation** — [README.md](./README.md), [ARCHITECTURE.md](./ARCHITECTURE.md)

3. **Review safety mechanisms** — [SAFETY.md](./SAFETY.md)

4. **Check CLI usage** — [CLI_REFERENCE.md](./CLI_REFERENCE.md)

5. **Collect debug info**:
   ```bash
   echo "=== System Info ===" && uname -a
   echo "=== Python ===" && python3 --version
   echo "=== Working Dir ===" && pwd
   echo "=== File Perms ===" && ls -la run_varaha.sh cred.yml 2>/dev/null
   echo "=== Last 50 Logs ===" && tail -50 varaha_system.log
   echo "=== Cron Status ===" && crontab -l | grep varaha
   ```

---

*Last Updated: April 30, 2026*
