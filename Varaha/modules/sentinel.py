"""
Varaha Module: sentinel.py
Triple-Feed Monitor & Telegram Alerts
Zero Downtime: Resilient to broker failures
Human Safety: Telegram alerts before emergency actions
"""

import time
import json
import logging
import threading
import requests
from typing import Dict, Optional, Callable
from datetime import datetime, time as dt_time
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

# Import yfinance for emergency fallback
try:
    import yfinance as yf
    YF_AVAILABLE = True
except ImportError:
    YF_AVAILABLE = False
    logger.warning("yfinance not available")


@dataclass
class SentinelConfig:
    """Sentinel configuration"""
    profit_target: float = 1500
    stop_loss: float = -2200
    buffer: int = 400
    refresh_seconds: int = 1
    nfo_exit_time: str = "15:05"
    mcx_exit_time: str = "23:40"


class TelegramAlert:
    """Telegram alerting handler"""
    
    def __init__(self, bot_token: str, chat_id: str):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.api_url = f"https://api.telegram.org/bot{bot_token}"
    
    def send(self, message: str, parse_mode: str = "Markdown") -> bool:
        """
        Send Telegram message
        
        Args:
            message: Message text
            parse_mode: Markdown or HTML
        
        Returns:
            True if sent successfully
        """
        try:
            url = f"{self.api_url}/sendMessage"
            data = {
                'chat_id': self.chat_id,
                'text': message,
                'parse_mode': parse_mode
            }
            
            response = requests.post(url, data=data, timeout=10)
            result = response.json()
            
            if result.get('ok'):
                logger.info(f"Telegram alert sent: {message[:50]}...")
                return True
            else:
                logger.error(f"Telegram error: {result}")
                return False
                
        except Exception as e:
            logger.error(f"Telegram send failed: {e}")
            return False
    
    def send_alert(self, alert_type: str, message: str):
        """Send formatted alert"""
        emojis = {
            'broker_failover': '🔄',
            'emergency_kill': '🚨',
            'target_hit': '🎯',
            'stop_loss': '🛑',
            'time_out': '⏰',
            'info': 'ℹ️'
        }
        
        emoji = emojis.get(alert_type, 'ℹ️')
        formatted = f"{emoji} *VARAHA* \\{alert_type.upper()}\\n\n{message}"
        
        return self.send(formatted)


class VarahaSentinel:
    """
    Triple-Layer Failover Monitor
    
    Layer 1: Primary data broker (Flattrade)
    Layer 2: Secondary broker (Shoonya)
    Layer 3: Yahoo Finance (^NSEI / ^BSESN)
    
    Logic:
    - Fetch LTP from Layer 1
    - If Layer 1 fails, try Layer 2
    - If both brokers fail, alert Telegram + fallback to YFinance
    - Trigger exit at +1500 (net) or -2200 (net)
    """
    
    def __init__(self, primary_api, secondary_api=None,
                 config: SentinelConfig = None,
                 telegram: TelegramAlert = None):
        
        self.primary_api = primary_api
        self.secondary_api = secondary_api
        self.config = config or SentinelConfig()
        self.telegram = telegram
        
        # State
        self.positions: list = []
        self.is_running = False
        self.current_prices: Dict = {}
        self.active_feed = "primary"
        self.total_blindness = False
        
        # Monitoring thread
        self.monitor_thread: Optional[threading.Thread] = None
    
    def add_position(self, position):
        """Add position to monitor"""
        self.positions.append(position)
        logger.info(f"Position added to sentinel: {len(self.positions)} tracked")
    
    def get_ltp(self, symbol: str) -> Optional[float]:
        """
        Get LTP with triple-layer failover
        
        Returns:
            Last traded price or None if all fail
        """
        # === Layer 1: Primary broker ===
        try:
            if self.primary_api:
                quote = self.primary_api.get_quotes([symbol])
                if quote and len(quote) > 0:
                    ltp = float(quote[0].get('ltp', 0))
                    if ltp > 0:
                        self.active_feed = "primary"
                        return ltp
        except Exception as e:
            logger.warning(f"Primary feed failed: {e}")
        
        # === Layer 2: Secondary broker ===
        try:
            if self.secondary_api:
                quote = self.secondary_api.get_quotes([symbol])
                if quote and len(quote) > 0:
                    ltp = float(quote[0].get('ltp', 0))
                    if ltp > 0:
                        self.active_feed = "secondary"
                        self._alert('broker_failover', f"Layer 1 failed, using {self.secondary_api}")
                        return ltp
        except Exception as e:
            logger.warning(f"Secondary feed failed: {e}")
        
        # === Layer 3: Yahoo Finance fallback ===
        if YF_AVAILABLE:
            try:
                # Map symbol to Yahoo Finance ticker
                yf_ticker = self._symbol_to_yf(symbol)
                if yf_ticker:
                    data = yf.Ticker(yf_ticker).history(period="1m", interval="1m")
                    if not data.empty:
                        ltp = data['Close'].iloc[-1]
                        self.active_feed = "yfinance"
                        self._alert('broker_failover', 
                                  f"Both brokers down! Using YF: {yf_ticker} @ {ltp:.2f}")
                        return float(ltp)
            except Exception as e:
                logger.error(f"YFinance fallback failed: {e}")
        
        # === TOTAL BLINDNESS ===
        if not self.total_blindness:
            self.total_blindness = True
            self._alert('emergency_kill', 
                     "TOTAL BLINDNESS! All feeds failed.\nUsing emergency exit.")
        
        return None
    
    def _symbol_to_yf(self, symbol: str) -> Optional[str]:
        """Map broker symbol to Yahoo Finance ticker"""
        # NIFTY 50
        if 'NIFTY' in symbol:
            return "^NSEI"
        # SENSEX
        elif 'SENSEX' in symbol or 'BSESN' in symbol:
            return "^BSESN"
        # BANKNIFTY
        elif 'BANKNIFTY' in symbol:
            return "^NSEBANK"
        # Default
        return None
    
    def _alert(self, alert_type: str, message: str):
        """Send Telegram alert if configured"""
        if self.telegram:
            self.telegram.send_alert(alert_type, message)
    
    def calculate_net_pnl(self, current_prices: Dict) -> float:
        """
        Calculate Net P&L = Gross - Buffer
        
        Args:
            current_prices: Dict of symbol -> price
        
        Returns:
            Net P&L (Gross - 400 buffer)
        """
        from .executor import VarahaExecutor
        
        gross = 0
        for position in self.positions:
            if hasattr(position, 'calculate_gross_pnl'):
                gross += position.calculate_gross_pnl(current_prices)
        
        net = gross - self.config.buffer
        return net
    
    def check_exit_conditions(self, current_prices: Dict) -> str:
        """
        Check exit conditions
        
        Returns:
            'target' - Profit target hit
            'stop_loss' - Stop loss hit
            'time_out' - Market close
            'none' - Continue monitoring
        """
        net_pnl = self.calculate_net_pnl(current_prices)
        
        # Check profit target
        if net_pnl >= self.config.profit_target:
            self._alert('target_hit', f"✅ Target hit! Net P&L: ₹{net_pnl:.0f}")
            return 'target'
        
        # Check stop loss
        if net_pnl <= self.config.stop_loss:
            self._alert('stop_loss', f"🛑 Stop loss! Net P&L: ₹{net_pnl:.0f}")
            return 'stop_loss'
        
        # Check time-out
        now = datetime.now().time()
        nfo_close = dt_time(15, 5)
        mcx_close = dt_time(23, 40)
        
        if now >= nfo_close:
            self._alert('time_out', f"⏰ NFO close reached. Net P&L: ₹{net_pnl:.0f}")
            return 'time_out'
        
        return 'none'
    
    def emergency_kill_all(self) -> bool:
        """
        Emergency Kill Switch - LAST RESORT
        
        Executed when:
        - Both brokers fail
        - Total blindness
        - Telegram alert sent first
        
        Returns:
            True if executed
        """
        logger.critical("🚨 EMERGENCY KILL ALL triggered!")
        
        self._alert('emergency_kill', 
                 "🚨 EMERGENCY KILL\\nClosing all positions at market price!")
        
        # Close all positions via executor
        for position in self.positions:
            if hasattr(position, 'status') and position.status == "OPEN":
                try:
                    if self.secondary_api:
                        # Use secondary to close
                        executor = VarahaExecutor(self.secondary_api)
                        executor.close_iron_butterfly(position)
                except Exception as e:
                    logger.error(f"Emergency close failed: {e}")
        
        self.is_running = False
        return True
    
    def start_patrol(self, callback: Callable = None):
        """
        Start monitoring loop
        
        Args:
            callback: Optional callback when exit conditions met
        """
        self.is_running = True
        
        def patrol_loop():
            logger.info("🛡️ Sentinel patrol started")
            
            while self.is_running:
                try:
                    # Collect all symbols from positions
                    symbols = []
                    for position in self.positions:
                        if hasattr(position, 'leg1'):
                            symbols.extend([
                                position.leg1.symbol,
                                position.leg2.symbol,
                                position.leg3.symbol,
                                position.leg4.symbol
                            ])
                    
                    if not symbols:
                        time.sleep(self.config.refresh_seconds)
                        continue
                    
                    # Fetch current prices
                    current_prices = {}
                    for symbol in set(symbols):
                        ltp = self.get_ltp(symbol)
                        if ltp:
                            current_prices[symbol] = ltp
                    
                    # Check exit conditions
                    exit_reason = self.check_exit_conditions(current_prices)
                    
                    if exit_reason != 'none':
                        logger.info(f"Exit condition met: {exit_reason}")
                        if callback:
                            callback(exit_reason, current_prices)
                        break
                    
                    # Check for total blindness
                    if self.total_blindness:
                        self.emergency_kill_all()
                        break
                    
                    time.sleep(self.config.refresh_seconds)
                    
                except Exception as e:
                    logger.error(f"Sentinel error: {e}")
                    time.sleep(self.config.refresh_seconds)
            
            logger.info("🛡️ Sentinel patrol stopped")
        
        self.monitor_thread = threading.Thread(target=patrol_loop, daemon=True)
        self.monitor_thread.start()
    
    def stop_patrol(self):
        """Stop monitoring"""
        self.is_running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)


# Quick access
def create_sentinel(primary_api, secondary_api=None, 
                   telegram_config: Dict = None):
    """Create VarahaSentinel instance"""
    telegram = None
    
    if telegram_config:
        telegram = TelegramAlert(
            telegram_config['bot_token'],
            telegram_config['chat_id']
        )
    
    return VarahaSentinel(
        primary_api=primary_api,
        secondary_api=secondary_api,
        telegram=telegram
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("🛡️ VarahaSentinel loaded")