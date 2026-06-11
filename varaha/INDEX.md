# Varaha Documentation Index

Complete guide to getting Varaha running from scratch.

---

## 📚 Documentation Structure

```
varaha/
├── INDEX.md                 ← You are here
├── README.md                ← Start here (overview & quick start)
├── SETUP.md                 ← Installation & configuration
├── ARCHITECTURE.md          ← System design & components
├── OPERATIONS.md            ← How to run, execution modes
├── CLI_REFERENCE.md         ← All command-line parameters
├── SAFETY.md                ← Safety mechanisms & rules
└── TROUBLESHOOTING.md       ← Common issues & fixes
```

---

## 🚀 Getting Started (5 Minutes)

### New to Varaha?

1. **Read:** [README.md](./README.md) (2 min)
   - What is Varaha?
   - Iron Butterfly overview
   - Quick start commands

2. **Setup:** [SETUP.md](./SETUP.md) (2 min)
   - Install dependencies
   - Configure credentials
   - Verify installation

3. **Run:** [OPERATIONS.md](./OPERATIONS.md) (1 min)
   - Choose execution mode
   - Copy appropriate command
   - Start trading

**Total time:** ~5 minutes to first test run

---

## 📖 Full Documentation Map

### For Understanding the System

| Document | Purpose | Read Time |
|----------|---------|-----------|
| [README.md](./README.md) | Overview, quick start, key features | 5 min |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | System design, components, data flow | 15 min |
| [SAFETY.md](./SAFETY.md) | Safety mechanisms, risk prevention | 10 min |

### For Operating Varaha

| Document | Purpose | Read Time |
|----------|---------|-----------|
| [SETUP.md](./SETUP.md) | Installation, configuration, verification | 10 min |
| [OPERATIONS.md](./OPERATIONS.md) | How to run, execution modes, cron setup | 10 min |
| [CLI_REFERENCE.md](./CLI_REFERENCE.md) | Detailed parameter reference | 5 min |

### For Problem Solving

| Document | Purpose | Read Time |
|----------|---------|-----------|
| [TROUBLESHOOTING.md](./TROUBLESHOOTING.md) | Common issues & fixes | Variable |

---

## 🎯 Learning Path by Role

### Role: First-Time User

**Goal:** Get Varaha running without breaking anything

1. [README.md](./README.md) — Understand what Varaha is
2. [SETUP.md](./SETUP.md) — Install & configure
3. [OPERATIONS.md](./OPERATIONS.md) — Run in dry-run mode
4. [SAFETY.md](./SAFETY.md) — Understand safety features
5. [OPERATIONS.md](./OPERATIONS.md#scenario-2-daily-monitoring-paper-mode) — Switch to paper mode
6. [CLI_REFERENCE.md](./CLI_REFERENCE.md) — Reference for commands

**Checkpoint:** You can run `python3 varaha_main.py --dry-run` successfully

---

### Role: System Administrator

**Goal:** Set up Varaha to run automatically via cron

1. [README.md](./README.md) — Overview
2. [SETUP.md](./SETUP.md) — Complete installation
3. [OPERATIONS.md](./OPERATIONS.md#scheduling-with-cron) — Setup cron
4. [SAFETY.md](./SAFETY.md) — Understand safety rules
5. [TROUBLESHOOTING.md](./TROUBLESHOOTING.md) — Monitor & debug

**Checkpoint:** Cron runs at 3:50 AM and logs are generated

---

### Role: Trader (Operating Daily)

**Goal:** Monitor & trade with Varaha

1. [OPERATIONS.md](./OPERATIONS.md#scenario-2-daily-monitoring-paper-mode) — Run in paper/live mode
2. [OPERATIONS.md](./OPERATIONS.md#-real-time-monitoring-dashboard) — Monitor during trading
3. [SAFETY.md](./SAFETY.md) — Understand risk rules
4. [TROUBLESHOOTING.md](./TROUBLESHOOTING.md) — Quick fixes

**Daily routine:**
- 3:50 AM: Bot runs (auto via cron)
- 9:15 AM: Monitor logs if manual run
- 3:05 PM: Positions auto-closed by bot
- 3:30 PM: Review P&L in logs

---

### Role: Developer / Contributor

**Goal:** Understand and modify Varaha code

1. [README.md](./README.md) — Overview
2. [ARCHITECTURE.md](./ARCHITECTURE.md) — System design (detailed)
3. [SETUP.md](./SETUP.md) — Dev environment
4. [SAFETY.md](./SAFETY.md) — Safety constraints to maintain
5. Code: `varaha_*.py` files (with architecture knowledge)

**Key files:**
- `varaha_main.py` — Orchestrator
- `varaha_auth.py` — Authentication
- `varaha_executor.py` — Order placement
- `varaha_monitor.py` — P&L tracking

---

## ❓ Find Answers Quickly

### "How do I...?"

| Question | Answer |
|----------|--------|
| Get started? | [README.md](./README.md#-quick-start) |
| Install Varaha? | [SETUP.md](./SETUP.md) |
| Run it safely? | [OPERATIONS.md](./OPERATIONS.md#-safety-rules) |
| Set up cron? | [OPERATIONS.md](./OPERATIONS.md#-scheduling-with-cron) |
| Go live? | [OPERATIONS.md](./OPERATIONS.md#scenario-3-go-live) |
| Find a CLI param? | [CLI_REFERENCE.md](./CLI_REFERENCE.md) |
| Understand the system? | [ARCHITECTURE.md](./ARCHITECTURE.md) |
| Fix a problem? | [TROUBLESHOOTING.md](./TROUBLESHOOTING.md) |
| Prevent accidents? | [SAFETY.md](./SAFETY.md) |

---

## 🔐 Safety First

**Important:** Read these before going live:

1. [SAFETY.md](./SAFETY.md) — All safety mechanisms
2. [OPERATIONS.md](./OPERATIONS.md#-safety-rules) — Mode rules
3. [CLI_REFERENCE.md](./CLI_REFERENCE.md#validation-rules) — Parameter validation

**Minimum checklist before live trading:**
- [ ] Understand 3 execution modes (dry-run, paper, live)
- [ ] Know the mutual exclusion rules
- [ ] Know how to prevent duplicate orders
- [ ] Know how to safely enable live mode
- [ ] Have tested in paper mode

---

## 📞 Quick Reference Commands

### Most Common Commands

**Test (safe):**
```bash
python3 varaha_main.py --dry-run
```

**Monitor (real data, no orders):**
```bash
python3 varaha_main.py --data-broker shoonya,flattrade,yfinance --exec-broker shoonya
```

**Go Live (real data, real orders):**
```bash
python3 varaha_main.py \
  --data-broker shoonya,flattrade,yfinance \
  --exec-broker shoonya \
  --live-execution \
  --confirm-live-execution=yes
```

**Check status:**
```bash
tail -50 /home/trading_ceo/python-trader/varaha_system.log
```

**Check cron logs:**
```bash
tail -50 /home/trading_ceo/python-trader/varaha_cron.log
```

---

## 📋 Document Sizes & Read Times

| Document | Size | Read Time | Difficulty |
|----------|------|-----------|-----------|
| README.md | 3 KB | 5 min | Beginner |
| SETUP.md | 4 KB | 10 min | Beginner |
| ARCHITECTURE.md | 12 KB | 15 min | Intermediate |
| OPERATIONS.md | 10 KB | 10 min | Intermediate |
| CLI_REFERENCE.md | 8 KB | 5 min | Beginner |
| SAFETY.md | 9 KB | 10 min | Intermediate |
| TROUBLESHOOTING.md | 11 KB | Variable | All levels |

**Total documentation:** ~57 KB (comprehensive coverage)

---

## ✅ Verification Checklist

After reading docs, you should be able to:

- [ ] Explain what Iron Butterfly is
- [ ] Understand dry-run vs paper vs live modes
- [ ] Install Varaha from scratch
- [ ] Run in dry-run mode successfully
- [ ] Run in paper mode with real data
- [ ] Understand the 3-layer safety system
- [ ] Know why `--live-execution` requires `--confirm-live-execution=yes`
- [ ] Set up and verify cron scheduling
- [ ] Monitor logs and understand key messages
- [ ] Troubleshoot common problems
- [ ] Prevent accidental live trading
- [ ] Know emergency stop procedures

---

## 🔗 External References

### Varaha Trading Strategy
See: `/home/trading_ceo/python-trader/orbiter/strategies/varaha/strategy.md`

### Broker APIs
- Shoonya: https://finvasia.com/
- Flattrade: https://flattrade.in/
- Yahoo Finance: https://finance.yahoo.com/

### Python References
- PyOTP: TOTP authentication
- PyYAML: Configuration parsing
- Requests: HTTP client

---

## 📝 Document Versions

| Document | Last Updated | Status |
|----------|--------------|--------|
| INDEX.md | April 30, 2026 | Current |
| README.md | April 30, 2026 | Current |
| SETUP.md | April 30, 2026 | Current |
| ARCHITECTURE.md | April 30, 2026 | Current |
| OPERATIONS.md | April 30, 2026 | Current |
| CLI_REFERENCE.md | April 30, 2026 | Current |
| SAFETY.md | April 30, 2026 | Current |
| TROUBLESHOOTING.md | April 30, 2026 | Current |

---

## 🎓 Training Recommendation

**For first-time users:**
1. Read [README.md](./README.md) (5 min)
2. Follow [SETUP.md](./SETUP.md) (10 min)
3. Try dry-run: `python3 varaha_main.py --dry-run` (2 min)
4. Read [OPERATIONS.md](./OPERATIONS.md) (10 min)
5. Try paper mode (10 min)
6. Read [SAFETY.md](./SAFETY.md) before going live (10 min)

**Total time:** ~45 minutes to safe paper-mode execution

---

*Last Updated: April 30, 2026*  
*Status: Complete & Ready for Production*
