# Varaha Setup & Installation Guide

Complete guide to set up Varaha from scratch.

---

## Prerequisites

### System Requirements
- **OS:** Linux (Ubuntu 20.04+) or macOS
- **Python:** 3.8 or higher
- **Memory:** 512 MB minimum
- **Network:** Stable internet connection

### Broker Requirements
- **Shoonya Account** with OAuth token
  - Account ID and UID
  - Trading approved for options
  - Minimum ₹4,00,000 margin balance

### Optional (for fallback data)
- **Flattrade Account** (for redundancy)
- **Yahoo Finance API** (free, no account needed)

---

## Step 1: Install Dependencies

### 1.1 Clone or enter project directory
```bash
cd /home/trading_ceo/python-trader
```

### 1.2 Create virtual environment (optional but recommended)
```bash
python3 -m venv venv
source venv/bin/activate  # On macOS/Linux
# or on Windows: venv\Scripts\activate
```

### 1.3 Install required packages
```bash
pip install -r requirements.txt
```

**Required packages:**
- `pyyaml` — Configuration file parsing
- `pyotp` — TOTP (Two-Factor Authentication)
- `requests` — HTTP client
- `pandas` — Data handling (optional)

---

## Step 2: Configure Credentials

### 2.1 Get Shoonya OAuth Token

1. Log in to Shoonya account
2. Navigate to API Settings → OAuth
3. Generate new OAuth token
4. Copy: Access Token, UID, Account ID

### 2.2 Create credential file

Create `/home/trading_ceo/python-trader/Shoonya_oAuthAPI-py/cred.yml`:

```yaml
# Shoonya OAuth Credentials
Access_token: "YOUR_OAUTH_TOKEN_HERE"
UID: "YOUR_USER_ID"
Account_ID: "YOUR_ACCOUNT_ID"

# Optional: TOTP secret (for backup)
TOTP_SECRET: "YOUR_TOTP_SECRET"  # If using TOTP fallback
```

**⚠️ WARNING:** Never commit this file to git. Add to `.gitignore`:
```bash
cred.yml
*.yml
!example_cred.yml
```

### 2.3 Set file permissions (security)
```bash
chmod 600 cred.yml
```

---

## Step 3: Configure Varaha

### 3.1 Create config.yaml

Create `/home/trading_ceo/python-trader/varaha/config.yaml`:

```yaml
# Varaha Configuration

# Trading Parameters
trading:
  index: "NIFTY"              # NIFTY or SENSEX
  expiry: "WEEKLY"            # Only weekly expiry
  lots: 4                      # Number of lots (4 lots = ₹4L margin)
  capital: 400000             # Available capital in rupees

# Risk Management
risk:
  daily_target: 1200          # Target profit per day (₹)
  max_loss: -2500             # Maximum loss per day (₹)
  initial_sl_percent: 30      # Initial stop loss as % per leg
  roll_trigger_percent: 15    # Roll when one leg < 15% of other

# Timing (IST)
timing:
  entry_start: "09:20"        # Entry window opens
  entry_end: "15:00"          # Entry window closes
  eod_exit: "15:05"           # Force exit at EOD
  monitoring_interval: 1      # Check positions every N seconds

# Brokers (see OPERATIONS.md for parameter meanings)
brokers:
  trade_default: "shoonya"    # Primary trading broker
  data_default: "shoonya,flattrade,yfinance"  # Data source fallback chain
```

### 3.2 Set permissions
```bash
chmod 600 config.yaml
```

---

## Step 4: Verify Installation

### 4.1 Test authentication (dry-run)
```bash
cd /home/trading_ceo/python-trader
python3 varaha_main.py --dry-run
```

**Expected output:**
```
🐗 VARAHA MODE SUMMARY
Mode: DRY-RUN
  Data Source: (mocked)
  Trade Execution: (mocked)
```

### 4.2 Test with real data (paper trading)
```bash
python3 varaha_main.py --data-broker shoonya --exec-broker shoonya
```

**Expected output:**
```
🐗 VARAHA MODE SUMMARY
Mode: PAPER TRADING
  Data Source: Shoonya
  Trade Execution: SIMULATED (no real orders)
  Real login: YES
```

### 4.3 Check logs
```bash
tail -50 /home/trading_ceo/python-trader/varaha_system.log
```

---

## Step 5: Schedule with Cron (Optional)

### 5.1 Make shell script executable
```bash
chmod +x /home/trading_ceo/python-trader/run_varaha.sh
```

### 5.2 Add to crontab (runs at 3:50 AM on weekdays)
```bash
crontab -e
```

Add this line:
```bash
50 3 * * 1,2,3,4,5 /home/trading_ceo/python-trader/run_varaha.sh NFO >> /home/trading_ceo/python-trader/varaha_cron.log 2>&1
```

### 5.3 Verify cron is scheduled
```bash
crontab -l | grep varaha
```

---

## Troubleshooting

### Issue: "Module not found: varaha_auth"
**Solution:** Ensure you're running from `/home/trading_ceo/python-trader/` directory:
```bash
cd /home/trading_ceo/python-trader
python3 varaha_main.py --dry-run
```

### Issue: "Permission denied: cred.yml"
**Solution:** Check file permissions:
```bash
ls -la Shoonya_oAuthAPI-py/cred.yml
# Should show: -rw------- (600)
```

### Issue: "Authentication failed"
**Solution:** Verify OAuth token:
1. Check expiry in Shoonya dashboard
2. Regenerate if expired
3. Update `cred.yml`

See [TROUBLESHOOTING.md](./TROUBLESHOOTING.md) for more issues.

---

## Next Steps

1. **Read [OPERATIONS.md](./OPERATIONS.md)** — Learn execution modes
2. **Understand [ARCHITECTURE.md](./ARCHITECTURE.md)** — System design
3. **Review [SAFETY.md](./SAFETY.md)** — Safety mechanisms
4. **Test in Paper Mode** — Before live trading

---

## File Checklist

Verify these files exist:

```
✓ /home/trading_ceo/python-trader/varaha_main.py
✓ /home/trading_ceo/python-trader/varaha_auth.py
✓ /home/trading_ceo/python-trader/varaha_executor.py
✓ /home/trading_ceo/python-trader/varaha_monitor.py
✓ /home/trading_ceo/python-trader/varaha_sentinel.py
✓ /home/trading_ceo/python-trader/Shoonya_oAuthAPI-py/cred.yml
✓ /home/trading_ceo/python-trader/varaha/config.yaml
✓ /home/trading_ceo/python-trader/run_varaha.sh
```

---

*Last Updated: April 30, 2026*
