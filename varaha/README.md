# 🐗 Project Varaha - Iron Butterfly Options Trading Bot

**Varaha** is an automated Iron Butterfly options trading bot for Indian stock market indices (NIFTY 50, SENSEX) via the Shoonya broker API.

**Mission:** Generate ₹1,000-₹1,200 daily income from theta decay using defensive Iron Butterfly strategies on weekly index options.

---

## 🚀 Quick Start

### 1. Prerequisites
- Python 3.8+
- Shoonya broker account with OAuth token
- ₹4,00,000 trading capital
- Linux/macOS or Docker

### 2. Installation
```bash
cd /home/trading_ceo/python-trader
pip install -r requirements.txt
```

See [SETUP.md](./SETUP.md) for detailed instructions.

### 3. Run Varaha

**Safe Mode (Paper Trading with Real Data)**
```bash
python3 varaha_main.py --data-broker shoonya,flattrade --exec-broker shoonya
```

**Live Trading (⚠️ Real Orders)**
```bash
python3 varaha_main.py \
  --data-broker shoonya,flattrade \
  --exec-broker shoonya \
  --live-execution \
  --confirm-live-execution=yes
```

See [OPERATIONS.md](./OPERATIONS.md) for all modes and examples.

---

## 📋 What is Iron Butterfly?

A defensive options strategy with **defined risk**:

```
SELL ATM Call (CE)    ← Premium income
SELL ATM Put (PE)     ← Premium income
|
BUY OTM Call (CE+300) ← Downside hedge
BUY OTM Put (PE-300)  ← Upside hedge
```

**Profit:** When underlying stays near ATM (theta decay works in your favor)  
**Loss:** Defined at wings (maximum loss = wing width - premium)  
**Exit:** Target ₹1,200 profit OR ₹2,500 max loss OR 3:05 PM IST

---

## 🛡️ Safety First

Varaha has **3 layers of protection** to prevent accidental real trades:

1. **Dry-Run Mode (Default)** — Fully mocked, zero broker connection
2. **Paper Trading Mode** — Real data, simulated orders
3. **Live Execution** — Requires explicit `--live-execution --confirm-live-execution=yes`

See [SAFETY.md](./SAFETY.md) for details.

---

## 📚 Documentation

- **[SETUP.md](./SETUP.md)** — Installation & configuration
- **[ARCHITECTURE.md](./ARCHITECTURE.md)** — System design & components
- **[OPERATIONS.md](./OPERATIONS.md)** — How to run, execution modes
- **[CLI_REFERENCE.md](./CLI_REFERENCE.md)** — All command-line parameters
- **[SAFETY.md](./SAFETY.md)** — Safety mechanisms & rules
- **[TROUBLESHOOTING.md](./TROUBLESHOOTING.md)** — Common issues & fixes

---

## 📊 Trading Parameters

| Parameter | Value |
|-----------|-------|
| **Index** | NIFTY 50 Weekly Options |
| **Entry Time** | 09:20 AM IST |
| **Capital Required** | ₹4,00,000 margin |
| **Daily Target** | ₹1,200 (net) |
| **Max Loss** | ₹2,500 |
| **Exit Time** | 3:05 PM IST (no overnight) |
| **Trading Days** | Monday-Thursday only |

---

## 🔧 Project Structure

```
varaha/
├── README.md                    ← You are here
├── SETUP.md                     ← Installation guide
├── ARCHITECTURE.md              ← System design
├── OPERATIONS.md                ← How to run
├── CLI_REFERENCE.md             ← Parameter reference
├── SAFETY.md                    ← Safety mechanisms
├── TROUBLESHOOTING.md           ← Fixes & debugging
└── docs/
    └── strategy.md              ← Trading logic details
```

---

## 🚦 Execution Modes

| Mode | Data | Execution | Use Case |
|------|------|-----------|----------|
| **Dry-Run** | Mock | Mock | Development, testing |
| **Paper** | Real | Mock | Monitor with real data |
| **Live** | Real | Real | ⚠️ Production trading |

See [OPERATIONS.md](./OPERATIONS.md) for detailed examples.

---

## ⚡ Key Features

✅ **Multi-Broker Support** — Shoonya, Flattrade, YahooFinance (fallback)  
✅ **Real-Time Monitoring** — 1-second monitoring loop  
✅ **Automatic Adjustments** — One roll per day when legs diverge  
✅ **Safety Gates** — Duplicate order prevention, session recovery  
✅ **Granular Control** — Independent data-source & execution broker selection  
✅ **Cron Integration** — Scheduled execution with holiday checks  

---

## 🔐 Credentials

Store credentials in `cred.yml`:

```yaml
Access_token: "your_oauth_token"
UID: "user_id"
Account_ID: "account_id"
```

Location: `/home/trading_ceo/python-trader/Shoonya_oAuthAPI-py/cred.yml`

---

## 📞 Support

For issues, check:
1. [TROUBLESHOOTING.md](./TROUBLESHOOTING.md) — Common fixes
2. [SAFETY.md](./SAFETY.md) — Safety rule violations
3. [OPERATIONS.md](./OPERATIONS.md) — Mode selection help

---

## 📅 Cron Scheduling

Varaha runs automatically at **3:50 AM IST on weekdays**:

```bash
50 3 * * 1,2,3,4,5 /home/trading_ceo/python-trader/run_varaha.sh NFO >> /home/trading_ceo/python-trader/varaha_cron.log 2>&1
```

See [OPERATIONS.md](./OPERATIONS.md#scheduling) for details.

---

*Last Updated: April 30, 2026*  
*Status: Active (Paper Trading Ready)*
