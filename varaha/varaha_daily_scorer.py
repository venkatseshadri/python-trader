#!/usr/bin/env python3
"""
🐗 Varaha Daily Score Calculator
Real-time Varaha score calculation for trading signal generation.

Purpose: Transform historical backtest insights into TODAY'S trading decisions.
- Calculates 3-component Varaha score (Trend 50% + Liquidity 30% + Bias 20%)
- Generates entry signals for 10 liquid stocks + NIFTY index
- Outputs JSON feed for Kurma bot + Telegram alerts

Score Interpretation:
  5.5-6.0:  STRONG_BUY (69.5% historical win rate)
  5.0-5.5:  WEAK_BUY (61% historical win rate)
  6.0-6.5:  WEAK_BUY (65%, overshooting reduces alpha)
  <5.0:     HOLD (no reliable signal)

Usage:
  python varaha_daily_scorer.py --date 2026-05-05
  python varaha_daily_scorer.py --live  # Use today's data
"""

import json
import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple

# Configuration
NIFTY_DATA_DIR = Path("/home/trading_ceo/python-trader/nifty_data")
PRIMARY_STOCKS = ["DLF", "IOC", "BANKBARODA", "RECLTD", "HINDALCO"]
SECONDARY_STOCKS = ["GAIL", "BEL", "HAL", "BPCL", "PFC"]
ALL_STOCKS = PRIMARY_STOCKS + SECONDARY_STOCKS

# Varaha thresholds (from backtest optimization)
OPTIMAL_SCORE_MIN = 5.5
OPTIMAL_SCORE_MAX = 6.0
VOLATILITY_THRESHOLD = 3.2  # ATR% > 3.2% = highest win rate
SCORE_RANGE_HIGH = 6.5

class VarahaScorer:
    """Calculate Varaha scores for stocks and index."""

    def __init__(self, data_dir: Path = NIFTY_DATA_DIR):
        self.data_dir = data_dir
        self.today = datetime.now().date()
        self.scores = {}
        self.metadata = {}

    def load_stock_data(self, stock: str, days_back: int = 60) -> pd.DataFrame:
        """Load OHLCV data for a stock (1-min bars)."""
        file_path = self.data_dir / f"{stock}_minute.csv"
        if not file_path.exists():
            print(f"⚠️  Data file not found: {file_path}")
            return pd.DataFrame()

        try:
            df = pd.read_csv(file_path)
            if df.empty:
                return df

            # Ensure datetime column
            if 'date' in df.columns:
                df['datetime'] = pd.to_datetime(df['date'])
            elif 'datetime' in df.columns:
                df['datetime'] = pd.to_datetime(df['datetime'])
            elif 'timestamp' in df.columns:
                df['datetime'] = pd.to_datetime(df['timestamp'])
            else:
                print(f"⚠️  No datetime column found in {stock}")
                return pd.DataFrame()

            # Filter to last N days, but fall back to all data if current data unavailable
            cutoff_date = self.today - timedelta(days=days_back)
            recent_df = df[df['datetime'].dt.date >= cutoff_date]

            if recent_df.empty:
                # Use latest available data (for backtesting/simulation)
                recent_df = df.tail(days_back * 390)  # ~390 1-min bars per trading day

            return recent_df.sort_values('datetime').reset_index(drop=True)
        except Exception as e:
            print(f"❌ Error loading {stock}: {e}")
            return pd.DataFrame()

    def calculate_trend_score(self, df: pd.DataFrame, stock: str) -> float:
        """
        Trend Score (50% weight): Is stock in uptrend?

        Logic:
        - Compare price to 50-day moving average
        - Uptrend: price > 50-day MA → score +2.0 to +3.5
        - Downtrend: price < 50-day MA → score -2.0 to 0
        - Strength determined by distance from MA
        """
        if df.empty or len(df) < 50:
            return 2.0  # Default neutral if insufficient data

        try:
            # Use close prices
            if 'close' not in df.columns:
                return 2.0

            closes = df['close'].values

            # Calculate 50-day MA (from full dataset, not just last 50 bars)
            # For 1-min data: ~6.5 hrs/day × 50 days = 3250 bars
            if len(closes) < 3250:
                # Use available data
                ma_period = min(len(closes), 3250)
            else:
                ma_period = 3250

            ma_50day = closes[-ma_period:].mean()
            current_price = closes[-1]

            # Calculate trend strength (% distance from MA)
            if ma_50day == 0:
                return 2.0

            distance_pct = (current_price - ma_50day) / ma_50day * 100

            # Score logic
            if distance_pct > 0:  # Uptrend
                # Scale: 0% = +2.0, 5% = +2.5, 10% = +3.5
                trend_score = 2.0 + min(distance_pct / 4, 1.5)
            else:  # Downtrend
                # Scale: 0% = +2.0, -5% = +1.0, -10% = 0
                trend_score = 2.0 + (distance_pct / 5)

            return max(-2.0, min(trend_score, 3.5))  # Clamp to [-2.0, 3.5]

        except Exception as e:
            print(f"⚠️  Trend calc error for {stock}: {e}")
            return 2.0

    def calculate_liquidity_score(self, df: pd.DataFrame, stock: str) -> float:
        """
        Liquidity Score (30% weight): Can we trade without slippage?

        Logic:
        - Daily volume vs 30-day average
        - Bid-ask spread (estimated from high-low intraday)
        - Score: +0.5 to +2.0
        """
        if df.empty:
            return 1.0  # Default neutral

        try:
            # Filter to today's data only
            df_today = df[df['datetime'].dt.date == self.today]

            if df_today.empty or 'volume' not in df.columns:
                # Use full dataset estimate
                df_analysis = df.tail(int(len(df) * 0.1))  # Last 10% of bars
            else:
                df_analysis = df_today

            if df_analysis.empty:
                return 1.0

            # Volume analysis
            today_volume = df_analysis['volume'].sum() if 'volume' in df.columns else 1000000
            hist_volume = df[df['datetime'].dt.date < self.today]['volume'].mean() if 'volume' in df.columns else 1000000

            volume_ratio = today_volume / hist_volume if hist_volume > 0 else 1.0
            volume_score = min(2.0, 0.5 + (volume_ratio - 1.0) * 2)  # Scales volume boost

            # Spread analysis (high-low as proxy for bid-ask)
            if 'high' in df_analysis.columns and 'low' in df_analysis.columns:
                avg_spread = (df_analysis['high'] - df_analysis['low']).mean()
                avg_price = df_analysis['close'].mean()
                spread_pct = (avg_spread / avg_price * 100) if avg_price > 0 else 0.5
                # Better spread = higher score
                spread_score = max(0, 2.0 - spread_pct)  # 0.2% spread = 1.8 score
            else:
                spread_score = 1.0

            # Combined liquidity (weighted avg)
            liquidity = (volume_score * 0.6 + spread_score * 0.4)
            return max(0.5, min(2.0, liquidity))

        except Exception as e:
            print(f"⚠️  Liquidity calc error for {stock}: {e}")
            return 1.0

    def calculate_bias_score(self, stock: str, sentiment: str = "neutral") -> float:
        """
        Bias Score (20% weight): Does macro sentiment align with trend?

        Logic:
        - Sentiment from morning research (global_sentiment_latest.md)
        - Sector momentum (oil up → energy stocks up)
        - If sentiment matches trend → +1.5 to +2.0
        - If contradicts → -0.5 to 0
        """
        # Sector mapping for thematic alignment
        sector_map = {
            "DLF": "realty",           # Real estate
            "IOC": "energy",           # Oil/Gas
            "BANKBARODA": "finance",   # Banking
            "RECLTD": "finance",       # Finance (REC)
            "HINDALCO": "metals",      # Metals/Mining
            "GAIL": "energy",          # Gas
            "BEL": "defense",          # Defense
            "HAL": "defense",          # Defense
            "BPCL": "energy",          # Oil/Gas
            "PFC": "finance",          # Finance (Power Finance)
        }

        # Read global sentiment from latest research
        sentiment_file = Path("/root/.picoclaw/workspace/reports/global_sentiment_latest.md")
        sector_sentiment = self._parse_sentiment_file(sentiment_file)

        stock_sector = sector_map.get(stock, "neutral")
        sector_bias = sector_sentiment.get(stock_sector, "neutral")

        # Score mapping
        if sentiment == "positive" or sector_bias == "positive":
            bias_score = 1.8
        elif sentiment == "neutral" and sector_bias == "neutral":
            bias_score = 1.0
        elif sentiment == "negative" or sector_bias == "negative":
            bias_score = 0.2
        else:
            bias_score = 1.0

        return max(-0.5, min(2.0, bias_score))

    def _parse_sentiment_file(self, filepath: Path) -> Dict[str, str]:
        """Parse global sentiment markdown for sector biases."""
        sentiment = {"positive": 0, "neutral": 0, "negative": 0}
        sector_map = {
            "energy": "neutral",
            "finance": "neutral",
            "metals": "neutral",
            "defense": "neutral",
            "realty": "neutral",
        }

        if not filepath.exists():
            return sector_map

        try:
            with open(filepath, 'r') as f:
                content = f.read().lower()

            # Simple keyword matching
            for sector in sector_map.keys():
                if sector in content:
                    if "strong" in content or "positive" in content:
                        sector_map[sector] = "positive"
                    elif "weak" in content or "negative" in content:
                        sector_map[sector] = "negative"
        except:
            pass

        return sector_map

    def calculate_volatility(self, df: pd.DataFrame) -> float:
        """
        Calculate ATR% (Average True Range as % of price).

        Backtest finding: ATR% 3-4% gives 71.4% win rate (optimal).
        """
        if df.empty or len(df) < 14:
            return 3.0  # Default estimate

        try:
            # For 1-min data, use last 14 bars (~15 min window)
            recent = df.tail(14)

            if 'high' not in recent.columns or 'low' not in recent.columns:
                return 3.0

            atr = (recent['high'] - recent['low']).mean()
            price = recent['close'].mean()
            atr_pct = (atr / price * 100) if price > 0 else 3.0

            return atr_pct
        except:
            return 3.0

    def calculate_score(self, stock: str, df: pd.DataFrame, sentiment: str = "neutral") -> Dict:
        """
        Calculate comprehensive Varaha score.

        Formula: Score = (Trend × 0.50) + (Liquidity × 0.30) + (Bias × 0.20)
        Range: 0-7.0
        Optimal: 5.5-6.0 (69.5% backtest win rate)
        """
        if df.empty:
            return {
                "score": 0,
                "trend": 0,
                "liquidity": 0,
                "bias": 0,
                "volatility": 0,
                "signal": "NO_DATA"
            }

        trend = self.calculate_trend_score(df, stock)
        liquidity = self.calculate_liquidity_score(df, stock)
        bias = self.calculate_bias_score(stock, sentiment)
        volatility = self.calculate_volatility(df)

        # Varaha formula (components scaled to 1.0-3.5 range)
        # Normalize to comparable ranges
        trend_normalized = (trend + 2.0) / 5.5 * 3.5  # Convert from [-2, 3.5] to [0, 3.5]
        liquidity_normalized = liquidity  # Already [0.5, 2.0]
        bias_normalized = (bias + 0.5) / 2.5 * 2.0  # Convert from [-0.5, 2.0] to [0, 2.0]

        score = (
            trend_normalized * 0.50 +
            liquidity_normalized * 0.30 +
            bias_normalized * 0.20
        )

        # Clamp to [0, 7.0]
        score = max(0, min(7.0, score))

        # TIER 1 FILTER: Reject downtrending stocks for intraday
        # (50-day trend being negative = harder intraday moves)
        if trend_normalized < 1.5:  # Significant downtrend
            signal = "HOLD"
            confidence = "Low (Downtrend blocks entry)"
            reason = f"Downtrend {trend:.1f} blocks intraday entry (Tier-1 filter)"
        # TIER 2: Score-based signal
        elif OPTIMAL_SCORE_MIN <= score <= OPTIMAL_SCORE_MAX and volatility > VOLATILITY_THRESHOLD:
            signal = "STRONG_BUY"
            confidence = "High (69.5% win rate, uptrend confirmed)"
        elif OPTIMAL_SCORE_MIN <= score <= OPTIMAL_SCORE_MAX:
            signal = "WEAK_BUY"
            confidence = "Medium (Low volatility, uptrend confirmed)"
        elif OPTIMAL_SCORE_MIN - 0.5 <= score < OPTIMAL_SCORE_MIN:
            signal = "WEAK_BUY"
            confidence = "Medium (61% win rate, uptrend bias)"
        elif OPTIMAL_SCORE_MAX < score <= SCORE_RANGE_HIGH:
            signal = "WEAK_BUY"
            confidence = "Medium (Overshooting, 65% win rate, uptrend bias)"
        else:
            signal = "HOLD"
            confidence = "Low (Insufficient score)"

        return {
            "stock": stock,
            "score": round(score, 2),
            "trend": round(trend, 2),
            "liquidity": round(liquidity, 2),
            "bias": round(bias, 2),
            "volatility_atr_pct": round(volatility, 2),
            "signal": signal,
            "confidence": confidence,
            "reason": f"Trend {trend:+.1f}, Liq {liquidity:.1f}, Bias {bias:+.1f}, Vol {volatility:.1f}%"
        }

    def score_all_stocks(self, sentiment: str = "neutral") -> Dict:
        """Score all 10 primary stocks."""
        results = {}
        qualified = []

        print(f"📊 Scoring all stocks... (cutoff: {self.today})")

        for stock in ALL_STOCKS:
            df = self.load_stock_data(stock)
            result = self.calculate_score(stock, df, sentiment)
            results[stock] = result

            # Track qualified entries (STRONG_BUY + sufficient liquidity)
            if result["signal"] == "STRONG_BUY" and result["liquidity"] > 1.5:
                qualified.append(stock)

            status = "✅" if result["signal"] == "STRONG_BUY" else "⚠️ " if result["signal"] == "WEAK_BUY" else "⏸️ "
            print(f"  {status} {stock:12} Score {result['score']:.2f} ({result['signal']})")

        return {
            "all_scores": results,
            "qualified_for_entry": qualified
        }

    def generate_output(self, scores: Dict, index_score: float = 5.5, index_signal: str = "HOLD") -> Dict:
        """Generate final output for Kurma + Telegram."""
        output = {
            "timestamp": datetime.now().isoformat(),
            "date": str(self.today),
            "scores": scores["all_scores"],
            "summary": {
                "qualified_for_entry": scores["qualified_for_entry"],
                "total_tradeable_today": len(scores["qualified_for_entry"]),
                "index_score": index_score,
                "index_signal": index_signal,
                "volatility_regime": "optimal" if any(
                    s.get("volatility_atr_pct", 0) > 3.2
                    for s in scores["all_scores"].values()
                ) else "suboptimal",
            },
            "next_actions": [
                f"Monitor {stock} for entry"
                for stock in scores["qualified_for_entry"]
            ]
        }
        return output

    def run(self, sentiment: str = "neutral"):
        """Main execution."""
        print(f"\n🐗 VARAHA DAILY SCORER\n{'='*50}")
        print(f"Date: {self.today}")
        print(f"Stocks: {', '.join(ALL_STOCKS)}")
        print(f"{'='*50}\n")

        scores = self.score_all_stocks(sentiment)
        output = self.generate_output(scores)

        return output


def save_output(output: Dict, output_path: Path = Path("/tmp/varaha_scores_today.json")):
    """Save scores to JSON file for Kurma integration."""
    with open(output_path, 'w') as f:
        json.dump(output, f, indent=2)
    print(f"\n✅ Scores saved to {output_path}")
    return output_path


def print_summary(output: Dict):
    """Print human-readable summary."""
    print(f"\n{'='*60}")
    print(f"🎯 VARAHA TRADING SIGNAL SUMMARY ({output['date']})")
    print(f"{'='*60}\n")

    # Qualified entries
    qualified = output["summary"]["qualified_for_entry"]
    if qualified:
        print(f"✅ STRONG_BUY ({len(qualified)} stocks):")
        for stock in qualified:
            s = output["scores"][stock]
            print(f"   • {stock:12} Score {s['score']:.2f}  {s['reason']}")
    else:
        print(f"⏸️  No STRONG_BUY signals today")

    # Index status
    print(f"\n📈 Index: {output['summary']['index_signal']} (Score {output['summary']['index_score']})")
    print(f"⚡ Volatility Regime: {output['summary']['volatility_regime']}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Varaha Daily Score Calculator")
    parser.add_argument("--sentiment", default="neutral", help="Global sentiment (positive/neutral/negative)")
    parser.add_argument("--output", default="/tmp/varaha_scores_today.json", help="Output JSON path")
    args = parser.parse_args()

    scorer = VarahaScorer()
    output = scorer.run(sentiment=args.sentiment)
    save_output(output, Path(args.output))
    print_summary(output)
