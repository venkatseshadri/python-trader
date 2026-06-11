"""
Varaha Module: executor.py
Hedge-First Execution - Buy Wings First, then Sell ATM Straddle
"""

import time
import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class Order:
    """Represents a single order"""
    symbol: str
    token: str
    action: str  # BUY or SELL
    quantity: int
    price: float
    order_type: str = "LIMIT"
    product: str = "I"  # Intraday
    status: str = "PENDING"


@dataclass
class Position:
    """Represents an iron butterfly position"""
    leg1: Order  # Buy Call (wing)
    leg2: Order  # Sell Call (body)
    leg3: Order  # Sell Put (body)
    leg4: Order  # Buy Put (wing)
    entry_time: datetime = None
    status: str = "OPEN"
    avg_fill_prices: Dict = None
    
    def __post_init__(self):
        if self.avg_fill_prices is None:
            self.avg_fill_prices = {}
        if self.entry_time is None:
            self.entry_time = datetime.now()


class VarahaExecutor:
    """
    Hedge-First Executor for Iron Butterfly strategy
    
    Entry Sequence:
    1. Buy OTM Wings (both sides)
    2. time.sleep(1.5)
    3. Sell ATM Straddle (both sides)
    
    Exit Sequence:
    1. Buy ATM Straddle
    2. time.sleep(1.5)
    3. Sell OTM Wings
    """
    
    def __init__(self, api, config: Dict = None):
        self.api = api
        self.config = config or {}
        self.positions: List[Position] = []
        self.pending_orders: List[Order] = []
        
        # Config defaults
        self.order_delay = self.config.get('order_delay_seconds', 1.5)
        self.limit_offset = self.config.get('marketable_limit_offset', 0.50)
    
    def place_order(self, order: Order, timeout: int = 10) -> Dict:
        """
        Place a single order
        
        Args:
            order: Order dataclass
            timeout: Timeout in seconds
        
        Returns:
            Order result with order_id, status, etc.
        """
        try:
            # Calculate marketable limit price
            limit_price = order.price
            if order.order_type == "LIMIT":
                if order.action == "BUY":
                    limit_price = order.price + self.limit_offset
                else:
                    limit_price = order.price - self.limit_offset
            
            # Place order via API
            result = self.api.place_order(
                ordersymbol=order.symbol,
                ordertype=order.order_type,
                tradingsymbol=order.symbol,
                transactiontype=order.action,
                quantity=order.quantity,
                price=limit_price,
                product=order.product,
                exchange="NSE" if order.symbol.startswith("NIFTY") else "BSE"
            )
            
            logger.info(f"Order placed: {order.action} {order.symbol} @ {limit_price}")
            return result
            
        except Exception as e:
            logger.error(f"Order failed: {e}")
            return {'status': 'ERROR', 'message': str(e)}
    
    def wait_for_fill(self, order_id: str, timeout: int = 10) -> Tuple[bool, float]:
        """
        Wait for order to be filled
        
        Args:
            order_id: Order ID
            timeout: Timeout in seconds
        
        Returns:
            (filled, avg_price)
        """
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                # Check order status
                orders = self.api.get_order_history(order_id)
                
                if orders and len(orders) > 0:
                    order = orders[0]
                    if order.get('status') == 'FIL':
                        avg_price = float(order.get('avgprc', 0))
                        logger.info(f"Order filled: {order_id} @ {avg_price}")
                        return True, avg_price
                    elif order.get('status') in ['REJ', 'CAN']:
                        logger.warning(f"Order {order_id} {order.get('status')}")
                        return False, 0
                
                time.sleep(0.5)
                
            except Exception as e:
                logger.error(f"Error checking order: {e}")
                time.sleep(0.5)
        
        logger.warning(f"Order timeout: {order_id}")
        return False, 0
    
    def open_iron_butterfly(self, base: str, spot: float, 
                          lots: int = 4, step: int = 50) -> Position:
        """
        Open Iron Butterfly position (Hedge-First)
        
        Args:
            base: Base symbol (NIFTY, BANKNIFTY)
            spot: Current spot price
            lots: Number of lots
            step: Strike step
        
        Returns:
            Position object
        """
        from .master import StrikeCalculator, InstrumentResolver
        
        resolver = InstrumentResolver("NFO")
        calc = StrikeCalculator()
        
        # Calculate strikes
        atm = calc.get_atm_strike(spot, step)
        otm_call = atm + (2 * step)  # 2 steps OTM
        otm_put = atm - (2 * step)   # 2 steps OTM
        
        # Get tokens
        call_otm = resolver.resolve(base, strike=otm_call, is_call=True)
        call_atm = resolver.resolve(base, strike=atm, is_call=True)
        put_atm = resolver.resolve(base, strike=atm, is_call=False)
        put_otm = resolver.resolve(base, strike=otm_put, is_call=False)
        
        if not all([call_otm, call_atm, put_atm, put_otm]):
            raise ValueError("Failed to resolve instruments")
        
        lot_size = 50  # Nifty lot size
        qty = lots * lot_size
        
        # === ENTRY SEQUENCE ===
        
        # Step 1: Buy OTM Wings first
        logger.info("Step 1: Buying OTM Wings...")
        
        order1 = Order(
            symbol=call_otm['symbol'],
            token=call_otm['token'],
            action="BUY",
            quantity=qty,
            price=0,  # Will be filled by LTP
            product="I"
        )
        
        order4 = Order(
            symbol=put_otm['symbol'],
            token=put_otm['token'],
            action="BUY",
            quantity=qty,
            price=0,
            product="I"
        )
        
        # Step 2: Wait for wings to fill
        time.sleep(self.order_delay)
        
        # Step 3: Sell ATM Straddle
        logger.info("Step 2: Selling ATM Straddle...")
        
        order2 = Order(
            symbol=call_atm['symbol'],
            token=call_atm['token'],
            action="SELL",
            quantity=qty,
            price=0,
            product="I"
        )
        
        order3 = Order(
            symbol=put_atm['symbol'],
            token=put_atm['token'],
            action="SELL",
            quantity=qty,
            price=0,
            product="I"
        )
        
        # Create position
        position = Position(
            leg1=order1,  # Buy Call (wing)
            leg2=order2,  # Sell Call (body)
            leg3=order3,  # Sell Put (body)
            leg4=order4   # Buy Put (wing)
        )
        
        self.positions.append(position)
        
        logger.info(f"🎯 Iron Butterfly opened: {lots} lots")
        logger.info(f"   Buy Call  {call_otm['symbol']}")
        logger.info(f"   Sell Call {call_atm['symbol']}")
        logger.info(f"   Sell Put  {put_atm['symbol']}")
        logger.info(f"   Buy Put   {put_otm['symbol']}")
        
        return position
    
    def close_iron_butterfly(self, position: Position) -> Dict:
        """
        Close Iron Butterfly position
        
        Exit Sequence:
        1. Buy ATM Straddle (close sell legs)
        2. time.sleep(1.5)
        3. Sell OTM Wings (close buy legs)
        """
        # Reverse legs for exit
        results = {}
        
        # Step 1: Buy back ATM straddle
        logger.info("Step 1: Buying ATM Straddle to close...")
        
        # Create closing orders
        sell_calls = position.leg2
        sell_puts = position.leg3
        
        close_call = Order(
            symbol=sell_calls.symbol,
            token=sell_calls.token,
            action="BUY",  # Reverse
            quantity=sell_calls.quantity,
            price=sell_calls.price,
            product=sell_calls.product
        )
        
        close_put = Order(
            symbol=sell_puts.symbol,
            token=sell_puts.token,
            action="BUY",  # Reverse
            quantity=sell_puts.quantity,
            price=sell_puts.price,
            product=sell_puts.product
        )
        
        # Place orders
        results['call'] = self.place_order(close_call)
        results['put'] = self.place_order(close_put)
        
        # Step 2: Wait
        time.sleep(self.order_delay)
        
        # Step 3: Sell wings
        logger.info("Step 2: Selling wings to close...")
        
        buy_calls = position.leg1
        buy_puts = position.leg4
        
        close_wing_call = Order(
            symbol=buy_calls.symbol,
            token=buy_calls.token,
            action="SELL",  # Reverse
            quantity=buy_calls.quantity,
            price=buy_calls.price,
            product=buy_calls.product
        )
        
        close_wing_put = Order(
            symbol=buy_puts.symbol,
            token=buy_puts.token,
            action="SELL",  # Reverse
            quantity=buy_puts.quantity,
            price=buy_puts.price,
            product=buy_puts.product
        )
        
        results['wing_call'] = self.place_order(close_wing_call)
        results['wing_put'] = self.place_order(close_wing_put)
        
        position.status = "CLOSED"
        
        return results
    
    def get_open_positions(self) -> List[Position]:
        """Get all open positions"""
        return [p for p in self.positions if p.status == "OPEN"]
    
    def calculate_gross_pnl(self, position: Position, 
                           current_prices: Dict) -> float:
        """
        Calculate gross P&L for position
        
        Args:
            position: Position object
            current_prices: Dict of symbol -> price
        
        Returns:
            Gross P&L
        """
        total = 0
        
        # Call wing (buy)
        if position.leg1.symbol in current_prices:
            premium = position.leg1.price
            current = current_prices[position.leg1.symbol]
            # Long call: profit when price goes up
            total += (current - premium) * position.leg1.quantity
        
        # Call body (sell)
        if position.leg2.symbol in current_prices:
            premium = position.leg2.price
            current = current_prices[position.leg2.symbol]
            # Short call: profit when price goes down
            total += (premium - current) * position.leg2.quantity
        
        # Put body (sell)
        if position.leg3.symbol in current_prices:
            premium = position.leg3.price
            current = current_prices[position.leg3.symbol]
            # Short put: profit when price goes up
            total += (premium - current) * position.leg3.quantity
        
        # Put wing (buy)
        if position.leg4.symbol in current_prices:
            premium = position.leg4.price
            current = current_prices[position.leg4.symbol]
            # Long put: profit when price goes down
            total += (current - premium) * position.leg4.quantity
        
        return total


# Quick access
def create_executor(api, config: Dict = None) -> VarahaExecutor:
    """Create VarahaExecutor instance"""
    return VarahaExecutor(api, config)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("⚡ VarahaExecutor loaded")