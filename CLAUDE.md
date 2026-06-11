# Varaha Trading System

Dual-strategy systematic trading framework for Indian markets, combining index options theta decay with stock futures momentum.

## Subsystems

| Component | Location | Role |
|---|---|---|
| **Varaha bot** | `varaha/` | Iron Butterfly on NIFTY/SENSEX weekly options. Daily 9 AM–3:05 PM. See `varaha/CLAUDE.md`. |
| **Kurma bot** | `kurma/` | MCX evening session (5 PM–11:20 PM) momentum trading on commodities. Reuses Varaha's released margin. See `kurma/CLAUDE.md`. |
| **Daily scorer** | `varaha_daily_scorer.py` | 9:15 AM cron — picks tradable stocks from top-10 universe based on Varaha score (Trend 50% + Liquidity 30% + Bias 20%). Output: `/tmp/varaha_scores_today.json`. |
| **Research generators** | `/root/.picoclaw/workspace/scripts/` | Sentiment (8:25 AM), intraday catalysts (hourly), commodity momentum (4:35 PM). |

## Dual-strategy at-a-glance

| Strategy | Capital | Daily max loss | Win rate target |
|---|---|---|---|
| A — NIFTY index options (Iron Condor) | ₹100k | ₹5,000 | 70% |
| B — Top-10 stock futures (intraday momentum) | ₹100k | ₹2,000 | ~63% |
| Combined daily envelope | ₹200k | ₹7,000 (3.5%) | — |

Stock universe filter: 50-day uptrend only (downtrending stocks have 34% win rate vs 63% in uptrends). ATR% sweet spot 3–4%. Score range 5.5–6.0.

## Key data & config locations

- OHLCV data: `nifty_data/` (105 stocks, 1-min bars, 2018–2026, 4.8 GB)
- Market holidays: `/root/.picoclaw/workspace/config/market_holidays.json`
- Market open check: `/root/.picoclaw/workspace/scripts/check_market_open.sh`
- Process lock: `/root/.picoclaw/workspace/scripts/process_lock.sh`
- Research outputs: `/root/.picoclaw/workspace/reports/`

## Detailed reference

`STRATEGY_REFERENCE.md` (this dir) — full dual-strategy spec, stock-selection methodology, backtest insights, daily checklist, risk-management framework, system architecture, pending tasks.

## Conventions

- **Cash-secured only.** No margin/leverage.
- **EOD close.** No overnight stock-futures positions.
- **Seasonal scaling.** Reduce position sizes 30–50% during Jan–May (historically weakest).
- **Score thresholds are floors, not targets.** Don't lower them to force trades.

## Trading addendum

**Mission: make money. Everything below serves this.**

- **Capital first, opportunity second.** Missed trades can be taken later; blown accounts can't compound. Skipping a risky setup is always cheaper than absorbing a tail loss.
- **Consistency earns the right to scale.** Small, repeatable gains build the runway. ₹500/day for months beats ₹5,000 once and a blowup.
- **Scale keeps the playbook intact.** When size grows, the strategy doesn't change — and the capital must still be there at that moment. Don't erode the runway proving you're consistent.
- **Every paisa counts.** No legitimate edge is too small. Reliable small wins compound.
- **Never bypass safety gates.** Live-execution flags, orderbook duplicate checks, mode-mutex validation are load-bearing. Backtest is reversible; live is not — ask before acting if risk is unclear.
