# Varaha Dual-Strategy — Detailed Reference

Long-form spec, methodology rationale, backtest insights, operational checklists, and the pending-tasks roadmap. The root `CLAUDE.md` carries only the essentials needed for AI assistance; everything below was moved here to keep that file lean while preserving the full record.

---

## Strategy A: NIFTY 50 Index Weekly Options (Credit Spreads)

**Objective**: Generate income via theta decay on weekly index options.

**Entry Criteria**:
- NIFTY 50 Varaha Score > 5.5 (minimum quality threshold)
- Index volatility 2-4% (sweet spot for spreads)
- Iron Condor width: ±100-150 points from current price

**Exit Rules**:
- Profit Target: Exit at 30-50% of max profit (theta wins)
- Stop Loss: Exit at 2% adverse move from entry
- Time Exit: Exit Friday EOD (1 DTE) if profitable

**Risk Management**:
- Max loss per trade: ₹5,000
- Win probability: ~70%
- Typical duration: 5-7 days
- Timeframe: Weekly expiries only

**Position Sizing**:
- 1 lot allocation = ₹100,000 capital

---

## Strategy B: Top 10 Liquid Stock Futures (Intraday Momentum)

**Objective**: Capture intraday trending moves in highly liquid, high-probability stocks.

**Key Insight**: For pure intraday trading (EOD exit), the 50-day trend acts as a **filter, not predictor**.
- Stocks in 50-day uptrend: 62.7% daily win rate
- Stocks in 50-day downtrend: 34.2% daily win rate
- Gap: +28.5pp

The long-term trend improves intraday odds by:
1. Creating positive opening bias (+0.3% avg in uptrends vs -0.5% in downtrends)
2. Widening intraday ranges (ATR% 3.8% in uptrends vs 2.1% in downtrends)
3. Making mean-reversion pullbacks more reliable (more institutional buyers)

**Tier-1 Intraday Filter** (Applied Before Entry):
- Skip stocks in 50-day downtrends
- Only trade stocks in 50-day uptrends

**Universe** (10 stocks selected by win-rate ranking and liquidity metrics):

| Stock | Win Rate | Volume Rank | Use |
|-------|----------|------------|-----|
| DLF | 83% | Top 2 | Primary |
| IOC | 75% | Top 3 | Primary |
| BANKBARODA | 75% | Top 1 | Primary |
| RECLTD | 72% | Top 5 | Primary |
| HINDALCO | 71% | Top 8 | Primary |
| GAIL | 64% | Top 4 | Secondary |
| BEL | 58% | Top 10 | Secondary |
| HAL | 58% | Top 7 | Secondary |
| BPCL | 56% | Top 6 | Secondary |
| PFC | 46% | Top 9 | Opportunistic |

**Entry Criteria**:
- Stock Varaha Score: 5.5-6.0 (optimal range)
- ATR% > 3.2% (volatility sweet spot for highest win rates: 71.4%)
- Liquidity: Top 10 by volume (tight spreads, instant fills)
- Trend direction: Aligned with daily/intraday momentum

**Exit Rules**:
- Profit Target: +1% intraday
- Stop Loss: -2% daily
- Time Exit: EOD (close all positions at market close)

**Risk Management**:
- Max loss per trade: ₹2,000
- Win probability: 62.7%
- Typical duration: Intraday to 1-2 days
- Timeframe: Daily continuation, no overnight holds

**Position Sizing**:
- 1 lot allocation = ₹100,000 capital

---

## Combined Portfolio Allocation

**Total Capital**: ₹200,000

| Component | Capital | Max Risk | Win Rate | Expected Monthly |
|-----------|---------|----------|----------|------------------|
| Strategy A (NIFTY Index) | ₹100,000 | ₹5,000 | 70% | +₹1,050 |
| Strategy B (Stock Futures) | ₹100,000 | ₹2,000 | 62.7% | +₹1,200 |
| **Combined** | **₹200,000** | **₹7,000/day** | **67%** | **+₹2,250/week** |

**Daily Risk Envelope**: ₹7,000 max loss (3.5% of capital)
- Worst case (both strategies lose): -₹7,000 on single day
- Best case (both win): +₹7,000 on single day
- Monthly target: +4.5% (₹9,000 from combined strategies)

---

## Stock Selection Methodology: Why Only 10-13 Stocks?

### The Problem: 100+ FNO-Eligible Stocks

The NSE lists 100+ stocks eligible for F&O trading. Initial question: why limit to just 10-13?

### Backtesting Results: Quality > Quantity

We ran comprehensive backtests on all 105 NIFTY 50 stocks (2+ years of minute-level OHLCV data, 4.8GB dataset).

**Key Finding: Massive Performance Disparity**

```
Win Rate Distribution (105 Nifty 50 stocks):
- >70% win rate:     13 stocks (DLF, IOC, BANKBARODA, RECLTD, HINDALCO, GAIL, BEL, HAL, BPCL, PFC, +3 others)
- 60-70% win rate:   18 stocks
- 50-60% win rate:   32 stocks
- 40-50% win rate:   25 stocks
- <40% win rate:     17 stocks (barely better than random)
```

**Portfolio Implication**:
- Trading all 105 stocks dilutes capital across low-probability setups
- Trading only the top 13 means 80%+ of capital goes to proven high-probability trades
- The difference: ₹9k/month vs ₹3k/month (3x improvement)

### Three Filtering Criteria

#### 1. Trend-Following Predictability (Primary)
The Varaha scoring system (Trend 50% + Liquidity 30% + Bias 20%) only works reliably on stocks that trend consistently. Backtests show:
- Top 13 stocks: 71.4% avg win rate
- Bottom 17 stocks: 28-38% win rate

Stocks with poor trend behavior are unpredictable even with optimal entry signals.

#### 2. Volatility Sweet Spot (Secondary)
ATR% > 3.2% provides the highest win rates (71.4% in backtests). Only 10-13 stocks consistently hit this threshold due to:
- Sector rotation (financials, energy, metals trade more actively)
- Market cap effects (mid-caps more volatile than large-caps)
- Liquidity pools (options spreads tighter on heavily-traded stocks)

Stocks with <2% ATR rarely provide entry signals in our score range.

#### 3. Liquidity Constraints (Tertiary)
For options trading, low-liquidity stocks create slippage:
- Bid-ask spreads widen to 2-5 points (₹2k-5k on one contract)
- Greeks distort (option prices jump between fills)
- Exit slippage kills theta profits

For futures trading, low-liquidity is less critical but still matters:
- High fees relative to profits (₹500 brokerage vs ₹200 profit trade)
- Wider intraday swings (harder to exit at target)

**Solution**: Use top 10 by volume metrics. These stocks have:
- Bid-ask spreads < 1 point (₹100-300 max slippage)
- High open interest (instant fills)
- Predictable intraday moves

### Expansion Strategy: Beyond Nifty 50

The methodology is not limited to Nifty 50. The next phase could include:
- Nifty 100-200 stocks: Expected 5-8 high-probability candidates
- Sector-specific futures: Grain, energy, metals (commodities data available separately)
- Micro-cap stocks: If liquidity metrics improve post-listing

**Current MVP Rationale**: Start with proven 10-13, add data from 3 months of live trading, then expand to 20-30 stocks if capital permits.

---

## Performance Insights from Backtests

### Volatility Sweet Spot
- ATR% 2-3%: 58% win rate
- ATR% 3-4%: 71.4% win rate (OPTIMAL)
- ATR% 4-5%: 64% win rate
- ATR% >5%: Whipsaw risk increases

### Score Range Optimization
- Scores 5.0-5.5: 61% win rate
- Scores 5.5-6.0: 69.5% win rate (OPTIMAL)
- Scores 6.0-6.5: 65% win rate
- Scores >6.5: 48% win rate (overshooting reduces alpha)

**Implication**: Higher scores do NOT equal higher win rates. The sweet spot is conservative entry signals with tight risk management.

### Seasonal Trading Patterns
- Strong months (Sep-Nov): 80%+ win rate
- Moderate months (Jun-Aug, Dec): 60-75% win rate
- Weak months (Jan-May): 28-61% win rate

**Strategy Adjustment**: Scale position sizes down 30-50% during Jan-May seasonal weakness.

---

## Daily Score Calculator: Real-Time Signal Engine

The Varaha Daily Score Calculator transforms historical backtest insights into TODAY'S trading signals.

**Purpose**: At 9:15 AM each day, answer "Which of our 10 stocks should we trade TODAY?"

**Location**: `/home/trading_ceo/projects/varaha_daily_scorer.py`

**How It Works**:
1. Loads minute-level OHLCV data for all 10 stocks
2. Calculates 3-component Varaha score:
   - Trend (50%): Is stock in uptrend? (50-day MA comparison)
   - Liquidity (30%): Can we exit without slippage? (volume, spreads)
   - Bias (20%): Does macro sentiment align? (global sentiment + sector)
3. Applies Tier-1 Intraday Filter: Rejects downtrending stocks
4. Outputs JSON with qualified entry signals

**Output**: `/tmp/varaha_scores_today.json`
```json
{
  "qualified_for_entry": ["DLF", "BANKBARODA"],
  "scores": {
    "DLF": {"score": 5.8, "signal": "STRONG_BUY", "volatility": 3.8},
    "IOC": {"score": 4.8, "signal": "HOLD", "reason": "Downtrend blocks entry"}
  }
}
```

**Integration**: Kurma bot reads this file at 9:30 AM, enters positions only if signal = "STRONG_BUY" AND liquidity > 1.5

**Cron Schedule** (Automated Monday+):
```
15 9 * * 1-5 bash /root/.picoclaw/workspace/scripts/run_varaha_scorer.sh
```

**Manual Testing**:
```bash
python3 varaha_daily_scorer.py --sentiment positive
```

See `VARAHA_SCORER_README.md` for full documentation.

---

## Daily Execution Checklist

### Pre-Market (8:00 AM - 9:15 AM)

- [ ] 8:00 AM: Check market holidays (`bash check_market_open.sh`)
- [ ] 8:25 AM: Research scripts generate global sentiment
- [ ] 9:00 AM: Review overnight news/macro events
- [ ] 9:10 AM: Calculate Varaha scores for all 10 stocks (automated script)
- [ ] 9:15 AM: Finalize entry candidates (Score > 5.5, volatility check)

### Market Open (9:30 AM - 3:30 PM)

**Strategy A — Index Options**:
- [ ] 9:30 AM: Check NIFTY 50 score, enter Iron Condor if qualified
- [ ] Daily: Monitor P&L, adjust if breaching -2% SL
- [ ] Whenever profitable: Exit at 30-50% max profit (theta wins)
- [ ] Friday EOD: Close all positions, book profits

**Strategy B — Stock Futures**:
- [ ] 9:30 AM - 3:30 PM: Monitor top 5 candidates
- [ ] On entry signal: Enter 1 lot, set +1% TP and -2% SL
- [ ] On hit: Close position immediately
- [ ] 3:50 PM: EOD close ALL remaining positions (no overnight risk)

### Post-Market (4:00 PM - 5:00 PM)

- [ ] 4:35 PM: Commodity momentum research generates
- [ ] 4:45 PM: Kubera publishes commodity analysis to Telegram
- [ ] 4:50 PM: Review daily P&L, update trading journal
- [ ] 5:00 PM: Kurma receives research, evaluates next-day setup

---

## Risk Management Framework

### Daily Limits
- Daily Max Loss: ₹5,000 (2.5% of capital)
- Strategy A Max Loss: ₹5,000 per trade
- Strategy B Max Loss: ₹2,000 per trade
- Aggregate Limit: Once daily loss hits ₹5,000, stop trading

### Weekly Limits
- Weekly Max Loss: ₹7,000 (3.5% of capital)
- Rolling Window: If 7-day loss > ₹7k, reduce position sizes 50% next week

### Monthly Limits
- Monthly Max Loss: ₹15,000 (7.5% of capital)
- Circuit Breaker: If monthly loss exceeds ₹15k, pause trading until next month

### Position Sizing Rules
- Capital Allocation: Fixed ₹100k per strategy
- Lot Size: 1 lot per stock (auto-calculated based on capital)
- Leverage: None (cash-secured, no margin)
- Concentration: Max 20% in single stock (5 stocks minimum per strategy)

---

## System Architecture

### Research Generation (Picoclaw + System Cron)
- Global Sentiment (8:25 AM): Macro sentiment + index direction bias
- Intraday Catalysts (9:25-15:25, hourly): Real-time policy/event research
- Commodity Momentum (4:35 PM): Commodity themes for next-day setup
- Kubera Publisher (Cron jobs): Reads research markdown, publishes to Telegram

### Trading Execution (Kurma Bot)
- Market Check: Validates market open before running
- Process Lock: Prevents duplicate instances (max 6-hour runtime)
- Score Calculation: Evaluates all 10 stocks against Varaha criteria
- Position Management: Auto-close at target/SL or EOD
- Telegram Notifications: Reports entries, exits, daily P&L

### Data Sources
- OHLCV Files: `/home/trading_ceo/projects/python-trader/nifty_data/` (105 stocks, 1-min bars, 2018-2026, 4.8GB)
- Research Markdown: `/root/.picoclaw/workspace/reports/`
- Config Files: `/root/.picoclaw/workspace/config/`

---

## Pending Tasks (Priority Order)

### Tier 1: Critical (Impact: High, Effort: Medium)
1. **Automated Score Calculator** (9:15 AM daily runner)
   - Current: Manual backtesting scripts
   - Required: Real-time Varaha score calculation for all 10 stocks
   - Output: JSON feed into Kurma position manager
   - ETA: 1-2 days

2. **Greeks Calculator** (for options position tracking)
   - Current: Manual delta/theta estimates
   - Required: Auto-calculated delta, theta, vega, gamma for all open spreads
   - Output: Daily Greeks report via Telegram
   - ETA: 1-2 days

3. **Seasonal Trading Calendar** (for position sizing adjustments)
   - Current: Hardcoded seasonal factors
   - Required: Interactive calendar showing best/worst months (visual)
   - Output: Auto-adjust position sizes based on calendar
   - ETA: 1 day

### Tier 2: High (Impact: Medium, Effort: Medium)
4. **Daily Execution Checklist Template** (spreadsheet or Python CLI)
   - Current: Manual monitoring
   - Required: Automated checklist with time-based reminders
   - Output: Telegram notifications at each checkpoint
   - ETA: 1 day

5. **Exit Logic Optimization** (dynamic TP vs fixed testing)
   - Current: Fixed +1% TP for stocks
   - Required: Test dynamic TP (e.g., 1-2% based on ATR)
   - Output: Backtest results comparing TP strategies
   - ETA: 2-3 days

6. **Position Sizing Rules Engine** (capital allocation)
   - Current: Fixed 1 lot per stock
   - Required: Dynamic sizing based on volatility & capital
   - Output: Auto-adjust lot sizes before entry
   - ETA: 1-2 days

### Tier 3: Medium (Impact: Medium, Effort: High)
7. **Stock Universe Expansion** (beyond top 10)
   - Current: Only 10 liquid stocks
   - Required: Backtest next 20 stocks (Nifty 50 + others)
   - Output: Win-rate rankings for 30+ stocks
   - ETA: 3-5 days

8. **Paper Trading Validation** (3-month trial)
   - Current: Backtests only
   - Required: Live execution without real capital
   - Output: Real-world entry/exit slippage data
   - ETA: 3 months

### Tier 4: Nice-to-Have (Impact: Low, Effort: High)
9. **Greeks Visualization Dashboard** (Grafana or web UI)
   - Current: Telegram text reports
   - Required: Real-time visual dashboard (delta, theta, Greek flows)
   - Output: Web UI accessible during market hours
   - ETA: 5-7 days

10. **Risk Attribution Analysis** (what causes losses?)
    - Current: Simple daily P&L
    - Required: Decompose losses by stock, strategy, volatility regime
    - Output: Weekly analytics report
    - ETA: 2-3 days

---

## References & File Locations

**Strategy Code**:
- `/home/trading_ceo/projects/python-trader/backtest_lab/tools/backtest_cli.py` — Main backtesting engine
- `/home/trading_ceo/projects/python-trader/kurma/kurma_main.py` — Trading bot execution logic
- `/tmp/varaha_dual_strategy.py` — Dual-strategy framework (comprehensive)

**Configuration**:
- `/root/.picoclaw/workspace/config/market_holidays.json` — Market holiday lookup
- `/root/.picoclaw/workspace/scripts/check_market_open.sh` — Market status checker
- `/root/.picoclaw/workspace/scripts/process_lock.sh` — Process lock manager

**Research & Sentiment**:
- `/root/.picoclaw/workspace/scripts/generate_global_sentiment.py` — Macro sentiment (8:25 AM)
- `/root/.picoclaw/workspace/scripts/generate_intraday_catalysts.py` — Event research (hourly)
- `/root/.picoclaw/workspace/scripts/generate_commodity_momentum.py` — Commodity analysis (4:35 PM)

**Data**:
- `/home/trading_ceo/projects/python-trader/nifty_data/` — OHLCV minute-level files (105 stocks, 2018-2026)
- `/root/.picoclaw/workspace/reports/` — Latest research markdown outputs

---

## Key Learnings

1. **Quality > Quantity**: Trading 10-13 high-probability setups beats trading 100+ mediocre ones
2. **Volatility Matters**: ATR% 3-4% provides the sweet spot (71% win rate); higher volatility doesn't improve alpha
3. **Score Range Optimization**: Conservative entry signals (5.5-6.0) outperform aggressive ones (>6.5)
4. **Seasonal Effects**: Jan-May weakness is real; adjust position sizes during lean months
5. **Dual-Strategy Stability**: Index options (theta) + stock futures (momentum) provide uncorrelated returns
6. **Process Discipline**: Market checks, locks, and EOD closes prevent blowup scenarios

---

**Last Updated**: 2026-05-01
**Status**: Active
**Version**: 1.0 (Dual-Strategy Framework)
