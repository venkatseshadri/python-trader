# 🔌 WebSocket Test Guide

## Quick Start

```bash
cd /home/trading_ceo/projects/python-trader
python3 test_websocket_simple.py
```

This will:
1. ✅ Connect to Shoonya
2. ✅ Open WebSocket
3. ✅ Subscribe to BANKBARODA-EQ
4. ✅ Print live price updates for 10 minutes
5. ✅ Show summary statistics

---

## What You'll See

```
✅ WebSocket connected!
📡 Subscribing to BANKBARODA-EQ...
✅ Subscribed! Waiting for price updates...

════════════════════════════════════════════════════════════════════════════════
📊 PRICE UPDATES
════════════════════════════════════════════════════════════════════════════════

[09:35:45.123] NSE|2885 | LTP: ₹315.75 | Vol: 125000 | Chg: +0.25%
[09:35:46.456] NSE|2885 | LTP: ₹315.80 | Vol: 125500 | Chg: +0.30%
[09:35:47.789] NSE|2885 | LTP: ₹315.78 | Vol: 125800 | Chg: +0.28%
...
```

---

## Prerequisites

### 1. Shoonya Credentials File

The test looks for `ShoonyaApi-py/cred.yml`. Check if it exists:

```bash
cat /home/trading_ceo/projects/python-trader/ShoonyaApi-py/cred.yml
```

**If it doesn't exist**, create it:

```bash
cat > /home/trading_ceo/projects/python-trader/ShoonyaApi-py/cred.yml << 'EOF'
user: YOUR_SHOONYA_UID
pwd: YOUR_SHOONYA_PASSWORD
factor2: YOUR_OTP_OR_TOTP
vc: shoonya
apikey: shoonya
imei: web
EOF
```

Or for OAuth authentication:
```bash
cat > /home/trading_ceo/projects/python-trader/ShoonyaApi-py/cred.yml << 'EOF'
Access_token: YOUR_OAUTH_TOKEN_HERE
UID: YOUR_USER_ID
Account_ID: YOUR_ACCOUNT_ID
Secret_Code: YOUR_SECRET_CODE
EOF
```

### 2. Shoonya Account Requirements

- ✅ NSE equity trading enabled
- ✅ API access enabled
- ✅ Account has funds (not required for WebSocket test, but good to verify)

---

## Running the Test

### Option 1: Run for 10 minutes (default)

```bash
python3 test_websocket_simple.py
```

The test will run for 10 minutes, then print a summary.

### Option 2: Stop early with Ctrl+C

```bash
python3 test_websocket_simple.py
# ... watch price updates ...
# Press Ctrl+C to stop anytime
```

### Option 3: Modify the stock symbol

Edit the test file to change the subscribed stock:

```python
# Line ~200: Change from BANKBARODA-EQ (token 2885)
api.subscribe('NSE|2885')  # BANKBARODA-EQ

# To another stock:
api.subscribe('NSE|7329')  # IOC-EQ
api.subscribe('NSE|11630')  # DLF-EQ
api.subscribe('NSE|22')  # RELIANCE-EQ (NIFTY)
```

---

## What to Verify

### ✅ Success: You see price updates

```
[09:35:45.123] NSE|2885 | LTP: ₹315.75 | Vol: 125000 | Chg: +0.25%
[09:35:46.456] NSE|2885 | LTP: ₹315.80 | Vol: 125500 | Chg: +0.30%
```

**Means**:
- ✅ WebSocket is working
- ✅ Credentials are valid
- ✅ Market is open
- ✅ Price updates are flowing

### ❌ Problem: No price updates

```
✅ WebSocket connected!
📡 Subscribing to BANKBARODA-EQ...
✅ Subscribed! Waiting for price updates...
(long silence...)
```

**Debug**:
1. Check if market is open (9:15 AM - 3:30 PM IST, Mon-Fri)
2. Verify credentials: `cat ShoonyaApi-py/cred.yml`
3. Check internet connection: `ping api.shoonya.com`
4. Verify stock token is correct (2885 = BANKBARODA-EQ)

### ❌ Problem: Login failed

```
❌ Login failed: {'status': 'Not_Ok', 'emsg': 'Invalid user'}
```

**Debug**:
1. Verify username/password in cred.yml
2. Check Shoonya account status (not suspended?)
3. If using OAuth, token may have expired (regenerate with GetAuthcode.py)

### ❌ Problem: WebSocket did not open

```
⏳ Waiting for WebSocket to open...
❌ WebSocket did not open within 10 seconds
```

**Debug**:
1. Check firewall/proxy blocking WebSocket
2. Test connectivity: `curl -I https://api.shoonya.com/`
3. Check if another WebSocket connection is already open (only 1 allowed per account)

---

## What Happens Next

Once this test confirms WebSocket works, we'll:

1. **Build the monitoring loop** - Track multiple positions simultaneously
2. **Add SL modification logic** - Adjust stop-loss as profits accumulate
3. **Integrate with Varaha entry** - Auto-launch monitor when positions open
4. **Test with real trades** - Paper trading first, then live

---

## Token Reference

Common stock tokens on Shoonya:

| Stock | Token | Symbol |
|-------|-------|--------|
| RELIANCE | 22 | RELIANCE-EQ |
| TCS | 11536 | TCS-EQ |
| BANKBARODA | 2885 | BANKBARODA-EQ |
| IOC | 7329 | IOC-EQ |
| DLF | 11630 | DLF-EQ |
| HINDALCO | 12031 | HINDALCO-EQ |
| GAIL | 3045 | GAIL-EQ |

Find more tokens: `grep -r "token.*2885" /home/trading_ceo/projects/python-trader/nifty_data/`

---

## Files

- **Test script**: `/home/trading_ceo/projects/python-trader/test_websocket_simple.py`
- **Credentials**: `/home/trading_ceo/projects/python-trader/ShoonyaApi-py/cred.yml`
- **API helper**: `/home/trading_ceo/projects/python-trader/ShoonyaApi-py/api_helper.py`

---

## Success Criteria

- [ ] WebSocket connects without error
- [ ] Price updates appear every 0.1-1 second during market hours
- [ ] Updates show realistic prices (match current market)
- [ ] Test runs for 10 minutes without crashing
- [ ] Summary shows 1000+ price updates in 10 minutes

If all pass ✅: WebSocket is ready for monitoring loop implementation!

---

**Time to run**: 10 minutes  
**When**: During market hours (9:15 AM - 3:30 PM IST, Mon-Fri)  
**Next step**: Check result and confirm before building monitoring loop
