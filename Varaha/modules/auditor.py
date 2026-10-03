"""
Varaha Module: auditor.py
Flight Recorder - Post-Mortem & Strategy Tuning
Captures complete trade data for analysis
"""

import json
import logging
from pathlib import Path
from typing import Dict, Optional, List
from datetime import datetime
from dataclasses import dataclass, asdict, field

logger = logging.getLogger(__name__)


@dataclass
class TradeRecord:
    """Complete trade record for post-mortem"""
    # Timestamps
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # Trade identification
    trade_id: str = ""
    strategy: str = "VAR"  # Varaha
    exchange: str = "NFO"
    
    # Symbol details
    base_symbol: str = ""
    expiry: str = ""
    
    # Entry details
    entry_time: str = ""
    entry_type: str = ""  # IRON_BUTTERFLY
    
    # Legs details
    leg1_symbol: str = ""  # Buy Call (wing)
    leg1_planned_price: float = 0
    leg1_fill_price: float = 0
    
    leg2_symbol: str = ""  # Sell Call (body)
    leg2_planned_price: float = 0
    leg2_fill_price: float = 0
    
    leg3_symbol: str = ""  # Sell Put (body)
    leg3_planned_price: float = 0
    leg3_fill_price: float = 0
    
    leg4_symbol: str = ""  # Buy Put (wing)
    leg4_planned_price: float = 0
    leg4_fill_price: float = 0
    
    # Lots traded
    lots: int = 0
    
    # Market conditions
    india_vix: float = 0
    index_spot: float = 0
    
    # Exit details
    exit_time: str = ""
    exit_reason: str = ""  # TARGET / SL / TIME / MANUAL
    
    exit_leg1_price: float = 0
    exit_leg2_price: float = 0
    exit_leg3_price: float = 0
    exit_leg4_price: float = 0
    
    # P&L
    gross_pnl: float = 0
    net_pnl: float = 0
    buffer: float = 400
    
    # Metadata
    data_feed: str = ""  # Which feed used
    error: str = ""


class VarahaAuditor:
    """
    Flight Recorder for Trade Audit
    
    Data captured:
    - Planned vs Fill prices (slippage analysis)
    - India VIX & Index Spot
    - Exit reason
    - Complete P&L breakdown
    """
    
    def __init__(self, audit_dir: str = None):
        if audit_dir is None:
            audit_dir = "/home/trading_ceo/projects/python-trader/Varaha/data/logs/audits"
        
        self.audit_dir = Path(audit_dir)
        self.audit_dir.mkdir(parents=True, exist_ok=True)
        
        self.current_trade: Optional[TradeRecord] = None
    
    def start_trade(self, base: str, exchange: str = "NFO",
                   lots: int = 4) -> TradeRecord:
        """
        Start new trade record
        
        Args:
            base: Base symbol (NIFTY, etc.)
            exchange: Exchange (NFO, MCX)
            lots: Number of lots
        
        Returns:
            TradeRecord object
        """
        trade_id = f"{base}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        self.current_trade = TradeRecord(
            trade_id=trade_id,
            strategy="VAR",
            exchange=exchange,
            base_symbol=base,
            lots=lots,
            entry_time=datetime.now().isoformat(),
            entry_type="IRON_BUTTERFLY"
        )
        
        logger.info(f"📝 Trade started: {trade_id}")
        return self.current_trade
    
    def record_leg(self, leg_num: int, symbol: str, 
                  planned_price: float, fill_price: float):
        """
        Record leg fill price
        
        Args:
            leg_num: 1-4
            symbol: Trading symbol
            planned_price: Limit price intended
            fill_price: Actual fill price
        """
        if self.current_trade is None:
            logger.warning("No active trade to record leg")
            return
        
        if leg_num == 1:
            self.current_trade.leg1_symbol = symbol
            self.current_trade.leg1_planned_price = planned_price
            self.current_trade.leg1_fill_price = fill_price
        elif leg_num == 2:
            self.current_trade.leg2_symbol = symbol
            self.current_trade.leg2_planned_price = planned_price
            self.current_trade.leg2_fill_price = fill_price
        elif leg_num == 3:
            self.current_trade.leg3_symbol = symbol
            self.current_trade.leg3_planned_price = planned_price
            self.current_trade.leg3_fill_price = fill_price
        elif leg_num == 4:
            self.current_trade.leg4_symbol = symbol
            self.current_trade.leg4_planned_price = planned_price
            self.current_trade.leg4_fill_price = fill_price
    
    def record_market_conditions(self, india_vix: float, index_spot: float):
        """Record market conditions at entry"""
        if self.current_trade:
            self.current_trade.india_vix = india_vix
            self.current_trade.index_spot = index_spot
    
    def record_exit(self, exit_reason: str, 
                   exit_prices: Dict = None):
        """
        Record trade exit
        
        Args:
            exit_reason: TARGET, SL, TIME, MANUAL
            exit_prices: Dict of leg_num -> exit price
        """
        if self.current_trade is None:
            logger.warning("No active trade to record exit")
            return
        
        self.current_trade.exit_time = datetime.now().isoformat()
        self.current_trade.exit_reason = exit_reason
        
        if exit_prices:
            self.current_trade.exit_leg1_price = exit_prices.get(1, 0)
            self.current_trade.exit_leg2_price = exit_prices.get(2, 0)
            self.current_trade.exit_leg3_price = exit_prices.get(3, 0)
            self.current_trade.exit_leg4_price = exit_prices.get(4, 0)
        
        # Calculate P&L
        self._calculate_pnl()
        
        logger.info(f"📝 Trade ended: {self.current_trade.trade_id} | " +
                  f"Reason: {exit_reason} | Net: ₹{self.current_trade.net_pnl:.0f}")
    
    def _calculate_pnl(self):
        """Calculate gross and net P&L"""
        if self.current_trade is None:
            return
        
        # Entry premiums received (sold legs)
        entry_credit = (
            self.current_trade.leg2_fill_price +  # Sold Call
            self.current_trade.leg3_fill_price   # Sold Put
        ) * self.current_trade.lots * 50
        
        # Exit premiums paid (bought legs)
        exit_debit = (
            self.current_trade.exit_leg2_price +  # Bought Call
            self.current_trade.exit_leg3_price    # Bought Put
        ) * self.current_trade.lots * 50
        
        # Hedge costs (bought wings at entry, sold at exit)
        hedge_entry = (
            self.current_trade.leg1_fill_price +  # Bought Call wing
            self.current_trade.leg4_fill_price    # Bought Put wing
        ) * self.current_trade.lots * 50
        
        hedge_exit = (
            self.current_trade.exit_leg1_price +  # Sold Call wing
            self.current_trade.exit_leg4_price     # Sold Put wing
        ) * self.current_trade.lots * 50
        
        # Gross P&L = Entry credit - Exit debit - Hedge entry + Hedge exit
        self.current_trade.gross_pnl = (
            entry_credit - exit_debit - hedge_entry + hedge_exit
        )
        
        # Net P&L = Gross - Buffer
        self.current_trade.net_pnl = (
            self.current_trade.gross_pnl - self.current_trade.buffer
        )
    
    def save(self):
        """Save trade record to JSON"""
        if self.current_trade is None:
            return
        
        # Convert to dict
        record = asdict(self.current_trade)
        
        # Save to file
        filename = f"{self.current_trade.trade_id}.json"
        filepath = self.audit_dir / filename
        
        with open(filepath, 'w') as f:
            json.dump(record, f, indent=2)
        
        logger.info(f"💾 Trade saved: {filepath}")
        
        # Also append to daily summary
        self._append_to_daily_summary(record)
        
        return filepath
    
    def _append_to_daily_summary(self, record: Dict):
        """Append to daily summary file"""
        date = datetime.now().strftime('%Y%m%d')
        summary_file = self.audit_dir / f"daily_{date}.json"
        
        # Load existing or create new
        if summary_file.exists():
            with open(summary_file, 'r') as f:
                summary = json.load(f)
        else:
            summary = {'date': date, 'trades': []}
        
        summary['trades'].append(record)
        
        # Update stats
        summary['total_trades'] = len(summary['trades'])
        
        net_pnls = [t.get('net_pnl', 0) for t in summary['trades']]
        summary['total_pnl'] = sum(net_pnls)
        
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)
    
    def get_daily_stats(self, date: str = None) -> Dict:
        """
        Get daily statistics
        
        Args:
            date: Date string (YYYYMMDD), defaults to today
        
        Returns:
            Dict with stats
        """
        if date is None:
            date = datetime.now().strftime('%Y%m%d')
        
        summary_file = self.audit_dir / f"daily_{date}.json"
        
        if summary_file.exists():
            with open(summary_file, 'r') as f:
                return json.load(f)
        
        return {'date': date, 'trades': [], 'total_trades': 0, 'total_pnl': 0}
    
    def load_trade(self, trade_id: str) -> Optional[TradeRecord]:
        """Load trade record by ID"""
        filepath = self.audit_dir / f"{trade_id}.json"
        
        if filepath.exists():
            with open(filepath, 'r') as f:
                data = json.load(f)
                return TradeRecord(**data)
        
        return None


# Quick access
def create_auditor(audit_dir: str = None) -> VarahaAuditor:
    """Create VarahaAuditor instance"""
    return VarahaAuditor(audit_dir)


def get_today_stats() -> Dict:
    """Get today's trading statistics"""
    auditor = VarahaAuditor()
    return auditor.get_daily_stats()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    print("📊 Testing VarahaAuditor...")
    
    auditor = VarahaAuditor()
    
    # Simulate trade
    trade = auditor.start_trade("NIFTY", "NFO", lots=4)
    print(f"   Trade ID: {trade.trade_id}")
    
    # Record legs
    auditor.record_leg(1, "NIFTY30APR202622600CE", 45.5, 46.0)
    auditor.record_leg(2, "NIFTY30APR202622500CE", 85.0, 84.5)
    auditor.record_leg(3, "NIFTY30APR202622500PE", 80.0, 81.0)
    auditor.record_leg(4, "NIFTY30APR202622400PE", 40.0, 39.5)
    
    # Record market conditions
    auditor.record_market_conditions(15.5, 22500)
    
    # Record exit
    auditor.record_exit("TARGET", {
        1: 50.0, 2: 70.0, 3: 75.0, 4: 35.0
    })
    
    # Save
    auditor.save()
    
    # Get stats
    stats = auditor.get_daily_stats()
    print(f"   Daily Stats: {stats}")