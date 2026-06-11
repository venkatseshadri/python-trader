# Broker Assignment Guide

**Last Updated:** Apr 20, 2026

## Architecture: Triple Broker Support

```
VARaha System
├── Order Placement:  Shoonya + Flattrade ⚡ (dual)
├── Data Feed:      Flattrade (primary) 📊
└── Data Backup:   Yahoo Finance (YF)  📊 backup
```

## Active Trading Strategies

| Strategy | Order Broker | Data Broker | Status |
|----------|-------------|-------------|--------|
| **Varaha** 🐗 | Shoonya + Flattrade (dual) | Flattrade + YF backup | ✅ Active |
| **Matsaya** 🐗 | Shoonya + Flattrade (dual) | Flattrade + YF backup | ✅ Active |
| **Orbiter** | - | - | ⏸ Paused |

## Broker Details

### Shoonya (Order + Data)

- **User ID:** FA333160
- **Status:** ✅ Working
- **Purpose:** Order placement + Data feed
- **Library:** `Shoonya_oAuthAPI-py/`

### Flattrade (Order + Data)

- **User ID:** FT055702
- **API Key:** 37d30474def84eb1a0666f1dc2bc0e4f
- **Status:** ✅ Working (orders + data)
- **Purpose:** Order placement + Data feed
- **Library:** `FlattradeApi-py/`

### Yahoo Finance (Data Backup Only)

- **Library:** `yfinance` (pip)
- **Purpose:** Data feed fallback if Flattrade fails

## Order Flow

```
Varaha Execution:
1. Fetch data from Flattrade (primary)
2. If Flattrade fails → use YF (backup)
3. Generate signals
4. Place orders via Shoonya OR Flattrade (both working)
```

---

*Updated: Dual broker (Shoonya + Flattrade) for both orders and data. YF as data backup only.*