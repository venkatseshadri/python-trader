# 🐗 Varaha Command-Line Options

## Strategy A: varaha_main.py

**Iron Butterfly options trading (NIFTY or SENSEX)**

### Usage
```bash
python3 varaha_main.py [OPTIONS]
```

### Options

#### Execution Mode (Choose One)
```bash
--dry-run                         # Dry-run mode (default, fully mocked)
--live-execution                  # Real order execution to broker
```

#### Position Sizing
```bash
--lots N                          # Number of lots (default: 4)
                                  # Example: --lots 2
                                  # Each lot = 75 contracts
```

#### Broker Configuration
```bash
--data-broker BROKER              # Data source: shoonya, flattrade, yfinance
                                  # Default: shoonya,flattrade,yfinance

--exec-broker BROKER              # Execution broker: shoonya or flattrade
                                  # Default: shoonya
```

### Examples

**Dry-run with default 4 lots**:
```bash
python3 varaha_main.py --dry-run
```

**Dry-run with 2 lots**:
```bash
python3 varaha_main.py --dry-run --lots 2
```

**Live trading with 3 lots** (REQUIRES confirmation):
```bash
python3 varaha_main.py --live-execution --confirm-live-execution=yes --lots 3
```

**Live trading with 1 lot** (Conservative):
```bash
python3 varaha_main.py --live-execution --confirm-live-execution=yes --lots 1
```

---

## Strategy B: varaha_stock_entry.py

**MIS orders for top 10 stock futures (intraday)**

### Usage
```bash
python3 varaha_stock_entry.py [OPTIONS]
```

### Options

#### Execution Mode
```bash
--dry-run                         # Dry-run mode (default, no real orders)
--live                            # Place real MIS orders
```

#### Position Sizing
```bash
--qty N                           # Quantity per stock (default: 1)
                                  # Example: --qty 1
                                  # If qty=1: One contract per stock
                                  # If qty=2: Two contracts per stock
```

#### Risk Management
```bash
--max-daily-loss AMOUNT           # Max daily loss in rupees
                                  # Default: 5000 (₹5,000)
                                  # Example: --max-daily-loss 3000
```

#### Stock Selection
```bash
--stocks STOCK1,STOCK2,...        # Override scored stocks with manual list
                                  # Example: --stocks DLF-EQ,IOC-EQ,BANKBARODA-EQ
                                  # If not provided, uses varaha_daily_scorer output
```

### Examples

**Dry-run with default settings** (1 qty per stock, ₹5k daily limit):
```bash
python3 varaha_stock_entry.py --dry-run
```

**Dry-run with 2 contracts per stock**:
```bash
python3 varaha_stock_entry.py --dry-run --qty 2
```

**Dry-run with specific stocks only**:
```bash
python3 varaha_stock_entry.py --dry-run --stocks DLF-EQ,IOC-EQ,BANKBARODA-EQ
```

**Live trading with 1 contract, ₹3k daily limit**:
```bash
python3 varaha_stock_entry.py --live --qty 1 --max-daily-loss 3000
```

**Live trading with 2 contracts, aggressive ₹5k limit**:
```bash
python3 varaha_stock_entry.py --live --qty 2 --max-daily-loss 5000
```

---

## Dual-Strategy Orchestrator: varaha_dual_strategy_orchestrator.py

**Coordinates both Strategy A and Strategy B**

### Usage
```bash
python3 varaha_dual_strategy_orchestrator.py [OPTIONS]
```

### Options
```bash
--dry-run                         # Dry-run mode (default)
--live                            # Live mode (place real orders)
```

### Notes
- Automatically passes `--dry-run` or `--live` to child scripts (varaha_main.py, varaha_stock_entry.py)
- Does NOT accept position sizing parameters directly
- Position sizing must be configured in:
  - `Config.LOTS` in varaha_main.py (default: 4)
  - `Config.QUANTITY_PER_STOCK` in varaha_stock_entry.py (default: 1)

### Examples

**Dry-run (recommended for testing)**:
```bash
python3 varaha_dual_strategy_orchestrator.py --dry-run
```

**Live trading**:
```bash
python3 varaha_dual_strategy_orchestrator.py --live
```

---

## Position Sizing Reference

### Capital Requirements

**Strategy A (Iron Butterfly) - NIFTY**:
| Lots | Est. Margin | Capital | Risk |
|------|------------|---------|------|
| 1 | ₹50,000-60,000 | ₹100k | ₹1,250 |
| 2 | ₹100k-120k | ₹150k | ₹2,500 |
| 3 | ₹150k-180k | ₹200k | ₹3,750 |
| 4 | ₹200k-240k | ₹250k+ | ₹5,000 |

**Strategy A (Iron Butterfly) - SENSEX**:
| Lots | Est. Margin | Capital | Risk |
|------|------------|---------|------|
| 1 | ₹80,000-100k | ₹150k | ₹1,250 |
| 2 | ₹160k-200k | ₹250k | ₹2,500 |

*Note: SENSEX uses NRML product type (full margin), NIFTY uses MIS (lower margin)*

**Strategy B (Stock Futures) - MIS Orders**:
| Qty/Stock | Est. Margin | 10 Stocks | Risk per Trade |
|-----------|------------|-----------|----------------|
| 1 | ₹20,000-30k | ₹200k-300k | ₹2,000 |
| 2 | ₹40k-60k | ₹400k-600k | ₹4,000 |
| 3 | ₹60k-90k | ₹600k-900k | ₹6,000 |

*Note: Margin multiplied by potential number of concurrent open positions (max 5 per day)*

---

## Safety Recommendations

### Conservative Setup (Recommended for Testing)
```bash
# Strategy A: 2 lots (₹3k risk per trade)
python3 varaha_main.py --dry-run --lots 2

# Strategy B: 1 qty (₹2k risk per trade)
python3 varaha_stock_entry.py --dry-run --qty 1

# Daily aggregate: ₹5k hard stop
```

### Standard Production Setup
```bash
# Strategy A: 4 lots (₹5k risk per trade)
python3 varaha_main.py --live-execution --confirm-live-execution=yes --lots 4

# Strategy B: 1 qty (₹2k risk per trade)
python3 varaha_stock_entry.py --live --qty 1

# Daily aggregate: ₹5k hard stop
```

### Aggressive Setup (High Risk)
```bash
# Strategy A: 6 lots (₹7.5k risk per trade)
# WARNING: Exceeds daily limit on first loss!
python3 varaha_main.py --live-execution --confirm-live-execution=yes --lots 6

# Strategy B: 2 qty (₹4k risk per trade)
python3 varaha_stock_entry.py --live --qty 2

# Daily aggregate: ₹5k hard stop (will stop after first trade)
```

**NOT RECOMMENDED** - Use standard setup instead

---

## Automated Execution (Cron)

### Monday 9:15 AM Execution

The cron job automatically uses default values:

```bash
15 9 * * 1-5 bash /home/trading_ceo/python-trader/varaha_dual_with_market_check.sh >> /tmp/varaha.log 2>&1
```

Which runs:
```bash
python3 varaha_dual_strategy_orchestrator.py --dry-run
```

To change position sizes for automated execution, edit:
- `Config.LOTS` in varaha_main.py (line 56)
- `Config.QUANTITY_PER_STOCK` in varaha_stock_entry.py (line 42)

Then restart the cron job (no code changes needed in bash wrapper).

---

## Debugging Commands

### Run Strategy A only (skip Strategy B)
```bash
python3 varaha_main.py --dry-run --lots 4
```

### Run Strategy B only (skip Strategy A)
```bash
python3 varaha_stock_entry.py --dry-run --qty 1
```

### Test specific stocks only (Strategy B)
```bash
python3 varaha_stock_entry.py --dry-run --qty 1 --stocks DLF-EQ,IOC-EQ
```

### Check logs
```bash
# Strategy A logs
tail -50 varaha_system.log

# Strategy B logs
tail -50 varaha_stock_entry.log

# Orchestrator logs
tail -50 varaha_orchestrator.log

# Combined execution
tail -100 /tmp/varaha.log
```

---

## Troubleshooting

### "Daily limits exceeded"
- Check `--max-daily-loss` value in Strategy B
- Reduce `--qty` or `--lots` if hitting daily limit too quickly

### "Not in entry window"
- Strategy B only runs 9:30 AM - 3:00 PM (can enter)
- Stops new entries at 3:00 PM, forces close at 3:15 PM
- Check system time: `date`

### "Insufficient margin"
- Reduce `--lots` for Strategy A
- Reduce `--qty` for Strategy B
- Check account balance: `python3 check_balance.py`

### "Orders rejected"
- Verify market hours (9:15 AM - 3:50 PM IST)
- Check OAuth token validity: `python3 check_auth.py`
- Verify funds available

---

**Last Updated**: May 1, 2026  
**Status**: Ready for Monday 9:15 AM Launch
