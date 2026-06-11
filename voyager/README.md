# Voyager

> Orbiter's successor — built on Single Responsibility Principle (SRP)

## Philosophy

Each module is a black box:
- **Input:** JSON file
- **Output:** JSON file
- **Output becomes next module's input**

No internal imports between modules. External data coupling only.

## Pipeline

```
fetch_market_data.py → data/market.json
           ↓
calculate_indicators.py → data/indicators.json
           ↓
generate_signals.py → data/signals.json
           ↓
execute_trades.py → broker API
```

## Status

Project structuring in progress.