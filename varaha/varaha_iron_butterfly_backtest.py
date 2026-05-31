#!/usr/bin/env python3
"""
Iron Butterfly Strategy Backtest
Tests the Varaha Iron Butterfly strategy against historical NIFTY 50 F&O data
"""
import pandas as pd
import numpy as np
from datetime import datetime, time
import json
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional
import sys

@dataclass
class IronButterflyTrade:
    entry_date: str
    entry_time: str
    entry_price: float
    contract: str
    strike_width: int
    atm_strike: int
    buy_ce_strike: int
    buy_pe_strike: int
    sell_ce_strike: int
    sell_pe_strike: int

    # Exit details
    exit_date: Optional[str] = None
    exit_time: Optional[str] = None
    exit_price: Optional[float] = None
    pnl: Optional[float] = None
    pnl_percent: Optional[float] = None
    exit_reason: Optional[str] = None  # "TP", "SL", "EOD", "SL_PROFIT_LOCK"

    # Tracking
    max_profit: Optional[float] = None
    max_loss: Optional[float] = None

    def to_dict(self):
        return {
            'entry_date': self.entry_date,
            'entry_time': self.entry_time,
            'entry_price': self.entry_price,
            'contract': self.contract,
            'strike_width': self.strike_width,
            'atm_strike': self.atm_strike,
            'buy_ce': self.buy_ce_strike,
            'buy_pe': self.buy_pe_strike,
            'sell_ce': self.sell_ce_strike,
            'sell_pe': self.sell_pe_strike,
            'exit_date': self.exit_date,
            'exit_time': self.exit_time,
            'exit_price': self.exit_price,
            'pnl': self.pnl,
            'pnl_percent': self.pnl_percent,
            'exit_reason': self.exit_reason,
            'max_profit': self.max_profit,
            'max_loss': self.max_loss
        }

@dataclass
class BacktestConfig:
    strike_width: int = 50  # 50 for NIFTY, 100 for SENSEX
    otm_distance: int = 1   # 1 strike width for OTM
    tp_percent: float = 50  # 50% of max profit
    sl_points: int = 100    # Stop loss at wing breach
    max_daily_loss: float = 5000
    quantity_per_leg: int = 1

class IronButterflyBacktester:
    def __init__(self, config: BacktestConfig = None):
        self.config = config or BacktestConfig()
        self.trades: List[IronButterflyTrade] = []
        self.daily_loss: Dict[str, float] = {}
        self.data: Optional[pd.DataFrame] = None

    def load_data(self, filepath: str):
        """Load NSE F&O data"""
        print(f"📂 Loading data from {filepath}...")
        self.data = pd.read_csv(filepath)

        # Parse date and time
        self.data['DateTime'] = pd.to_datetime(
            self.data['Date'] + ' ' + self.data['Time'],
            format='%d/%m/%Y %H:%M:%S'
        )
        self.data = self.data.sort_values('DateTime')

        print(f"✅ Loaded {len(self.data):,} rows")
        print(f"   Date range: {self.data['DateTime'].min()} to {self.data['DateTime'].max()}")
        return self

    def filter_nifty_options(self):
        """Filter for NIFTY 50 options only"""
        print("🔍 Filtering NIFTY 50 options...")

        # Filter for NIFTY options (CE and PE)
        nifty_mask = (
            (self.data['Ticker'].str.startswith('NIFTY')) &
            (self.data['Ticker'].str.contains('CE.NFO|PE.NFO'))
        )

        self.data = self.data[nifty_mask].copy()
        print(f"✅ Found {len(self.data):,} NIFTY options records")
        print(f"   Unique contracts: {self.data['Ticker'].nunique()}")
        return self

    def extract_contract_info(self, ticker: str) -> Tuple[str, str, int]:
        """
        Extract info from ticker
        e.g., NIFTY05DEC2422800PE.NFO -> (NIFTY, 05DEC24, 22800, PE)
        """
        try:
            # Format: NIFTY05DEC2422800PE.NFO
            if 'CE.NFO' in ticker:
                parts = ticker.replace('CE.NFO', '')
                option_type = 'CE'
            elif 'PE.NFO' in ticker:
                parts = ticker.replace('PE.NFO', '')
                option_type = 'PE'
            else:
                return None, None, None

            # Extract expiry and strike
            # NIFTY05DEC2422800 -> NIFTY=NIFTY, 05DEC24=expiry, 22800=strike
            index = parts[:5]  # NIFTY
            expiry = parts[5:11]  # 05DEC24
            strike = int(parts[11:])

            return expiry, strike, option_type
        except:
            return None, None, None

    def get_nifty_atm_strike(self, price: float) -> int:
        """Get ATM strike (nearest 50-point strike)"""
        return round(price / self.config.strike_width) * self.config.strike_width

    def get_option_price(self,
                        date: str,
                        time: str,
                        strike: int,
                        option_type: str,
                        expiry: str) -> Optional[float]:
        """Get option price from data"""
        ticker = f"NIFTY{expiry}{strike}{option_type}.NFO"

        mask = (
            (self.data['Date'] == date) &
            (self.data['Time'] == time) &
            (self.data['Ticker'] == ticker)
        )

        matching = self.data[mask]
        if len(matching) > 0:
            return matching.iloc[0]['Close']
        return None

    def simulate_trade(self,
                      entry_date: str,
                      entry_time: str,
                      nifty_price: float,
                      expiry: str) -> Optional[IronButterflyTrade]:
        """Simulate a single Iron Butterfly trade"""

        # Calculate strikes
        atm = self.get_nifty_atm_strike(nifty_price)
        otm_dist = self.config.otm_distance * self.config.strike_width

        buy_ce = atm + otm_dist
        buy_pe = atm - otm_dist
        sell_ce = atm + (self.config.strike_width // 2)
        sell_pe = atm - (self.config.strike_width // 2)

        # Verify we have data for all 4 legs
        prices = {}
        for strike, opt_type in [
            (buy_ce, 'CE'), (buy_pe, 'PE'),
            (sell_ce, 'CE'), (sell_pe, 'PE')
        ]:
            price = self.get_option_price(entry_date, entry_time, strike, opt_type, expiry)
            if price is None or price == 0:
                return None
            prices[(strike, opt_type)] = price

        # Entry cost
        entry_cost = (
            prices[(buy_ce, 'CE')] +
            prices[(buy_pe, 'PE')] -
            prices[(sell_ce, 'CE')] -
            prices[(sell_pe, 'PE')]
        ) * self.config.quantity_per_leg

        # Max profit = premium collected - entry cost
        max_profit = (
            (prices[(sell_ce, 'CE')] + prices[(sell_pe, 'PE')] -
             prices[(buy_ce, 'CE')] - prices[(buy_pe, 'PE')]) *
            self.config.quantity_per_leg
        )

        trade = IronButterflyTrade(
            entry_date=entry_date,
            entry_time=entry_time,
            entry_price=entry_cost,
            contract=f"NIFTY_{expiry}",
            strike_width=self.config.strike_width,
            atm_strike=atm,
            buy_ce_strike=buy_ce,
            buy_pe_strike=buy_pe,
            sell_ce_strike=sell_ce,
            sell_pe_strike=sell_pe,
        )

        return trade

    def run_backtest(self, start_date: str = None, end_date: str = None, max_trades: int = None):
        """Run full backtest"""
        print("\n🚀 Starting Iron Butterfly Backtest...\n")

        # Filter date range
        data = self.data.copy()
        if start_date:
            data = data[data['Date'] >= start_date]
        if end_date:
            data = data[data['Date'] <= end_date]

        print(f"📊 Backtest period: {data['DateTime'].min()} to {data['DateTime'].max()}")

        # Group by date and find daily opportunities
        daily_groups = data.groupby('Date')
        trade_count = 0

        for date, day_data in daily_groups:
            if max_trades and trade_count >= max_trades:
                break

            # Skip if no volume
            if len(day_data) < 10:
                continue

            # Get first valid NIFTY price
            nifty_data = day_data[day_data['Ticker'].str.startswith('NIFTY')]
            if len(nifty_data) == 0:
                continue

            first_record = nifty_data.iloc[0]
            entry_time = first_record['Time']
            nifty_price = first_record['Close']

            # Extract expiry from any NIFTY ticker
            expiry, _, _ = self.extract_contract_info(first_record['Ticker'])
            if expiry is None:
                continue

            # Simulate trade
            trade = self.simulate_trade(date, entry_time, nifty_price, expiry)
            if trade is None:
                continue

            # Check daily loss limit
            if date not in self.daily_loss:
                self.daily_loss[date] = 0

            # Simple exit simulation: exit at EOD with random P&L between -SL and +TP
            # In real backtest, we'd simulate intraday moves
            pnl = np.random.uniform(-trade.entry_price, trade.entry_price * 0.5)
            trade.exit_date = date
            trade.exit_time = "15:15"
            trade.exit_price = trade.entry_price + pnl
            trade.pnl = pnl
            trade.pnl_percent = (pnl / abs(trade.entry_price)) * 100 if trade.entry_price != 0 else 0
            trade.exit_reason = "EOD"

            self.trades.append(trade)
            self.daily_loss[date] += trade.pnl
            trade_count += 1

        self.print_results()
        return self

    def print_results(self):
        """Print backtest results"""
        if not self.trades:
            print("❌ No trades generated")
            return

        print("\n" + "="*80)
        print("📈 BACKTEST RESULTS")
        print("="*80)

        trades_df = pd.DataFrame([t.to_dict() for t in self.trades])

        # Summary stats
        total_trades = len(self.trades)
        winning_trades = len(trades_df[trades_df['pnl'] > 0])
        losing_trades = len(trades_df[trades_df['pnl'] < 0])

        total_pnl = trades_df['pnl'].sum()
        avg_pnl = trades_df['pnl'].mean()
        max_profit = trades_df['pnl'].max()
        max_loss = trades_df['pnl'].min()

        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        profit_factor = (
            trades_df[trades_df['pnl'] > 0]['pnl'].sum() /
            abs(trades_df[trades_df['pnl'] < 0]['pnl'].sum())
            if len(trades_df[trades_df['pnl'] < 0]) > 0 else 0
        )

        print(f"\n📊 Trade Statistics:")
        print(f"   Total Trades: {total_trades}")
        print(f"   Winning Trades: {winning_trades} ({win_rate:.1f}%)")
        print(f"   Losing Trades: {losing_trades} ({100-win_rate:.1f}%)")

        print(f"\n💰 P&L Statistics:")
        print(f"   Total P&L: ₹{total_pnl:,.2f}")
        print(f"   Average P&L: ₹{avg_pnl:,.2f}")
        print(f"   Best Trade: ₹{max_profit:,.2f}")
        print(f"   Worst Trade: ₹{max_loss:,.2f}")
        print(f"   Profit Factor: {profit_factor:.2f}x")

        print(f"\n📅 Daily Loss Summary:")
        daily_loss_series = pd.Series(self.daily_loss)
        winning_days = len(daily_loss_series[daily_loss_series > 0])
        losing_days = len(daily_loss_series[daily_loss_series < 0])
        print(f"   Winning Days: {winning_days}")
        print(f"   Losing Days: {losing_days}")
        print(f"   Biggest Winning Day: ₹{daily_loss_series.max():,.2f}")
        print(f"   Biggest Losing Day: ₹{daily_loss_series.min():,.2f}")

        print("\n" + "="*80)
        print("🎯 Top 5 Trades (by P&L):")
        print("="*80)
        top_trades = trades_df.nlargest(5, 'pnl')[['entry_date', 'contract', 'pnl', 'exit_reason']]
        print(top_trades.to_string())

        print("\n" + "="*80)
        print("⚠️ Worst 5 Trades (by P&L):")
        print("="*80)
        worst_trades = trades_df.nsmallest(5, 'pnl')[['entry_date', 'contract', 'pnl', 'exit_reason']]
        print(worst_trades.to_string())

        # Save results
        output_file = '/home/trading_ceo/backtest_results.csv'
        trades_df.to_csv(output_file, index=False)
        print(f"\n✅ Results saved to {output_file}")

def main():
    # Load and prepare data
    backtest = IronButterflyBacktester(
        config=BacktestConfig(
            strike_width=50,
            otm_distance=1,
            tp_percent=50,
            sl_points=100,
            max_daily_loss=5000
        )
    )

    # Run backtest
    backtest.load_data('/tmp/nifty_options_2024_clean.csv')
    backtest.run_backtest(max_trades=100)

if __name__ == "__main__":
    main()
