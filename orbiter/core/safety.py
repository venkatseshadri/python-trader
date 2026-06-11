# orbiter/core/safety.py
"""
Safety Layer for Orbiter Trading System

Provides:
- Circuit Breaker: Auto-lock after threshold errors
- State Management: UNITTEST/PAPER/LIVE modes
- Rate Limiter: Token bucket throttling
- Order Validation: Pre-submit validation
- Request/Response Logging: JSON logging for debugging
- Mock Broker: For testing rejection handling
- Exponential Backoff: Retry with backoff
"""

import os
import sys
import json
import logging
import time
import threading
import hashlib
from typing import Dict, Optional, Any, List, Callable
from dataclasses import dataclass, field
from enum import Enum
from functools import wraps
from datetime import datetime

# === Configuration ===

ENV = os.environ.get('ORBITER_ENV', 'LIVE').upper()  # UNITTEST | PAPER | LIVE

CIRCUIT_BREAKER_CONFIG = {
    'error_threshold': 5,           # Lock after 5 consecutive errors
    'rejection_threshold': 3,         # Lock after 3 order rejections
    'reset_timeout': 300,          # Reset after 5 minutes
    'auto_unlock': False,           # Require manual unlock (set to True for auto)
}

RATE_LIMIT_CONFIG = {
    'orders_per_minute': 10,         # Max 10 orders per minute
    'orders_per_day': 50,           # Max 50 orders per day
    'cooldown_seconds': 6,          # Cooldown between orders
}

LOGGING_CONFIG = {
    'log_requests': True,          # Log all API requests
    'log_responses': True,         # Log all API responses
    'log_file': '/tmp/orbiter_safety.log',
    'max_bytes': 10_000_000,       # 10MB max
    'backup_count': 3,
}

# === Enums ===

class ExecutionMode(Enum):
    UNITTEST = "UNITTEST"
    PAPER = "PAPER"
    LIVE = "LIVE"

class CircuitState(Enum):
    CLOSED = "CLOSED"      # Normal operation
    OPEN = "OPEN"          # Blocked due to errors
    HALF_OPEN = "HALF_OPEN"  # Testing if recovery possible

# === Dataclasses ===

@dataclass
class ApiCall:
    """Record of an API call for logging."""
    timestamp: str
    method: str
    params: Dict
    response: Optional[Dict] = None
    success: bool = False
    error: Optional[str] = None
    retry_count: int = 0


@dataclass
class SafetyMetrics:
    """Track safety metrics."""
    total_orders: int = 0
    successful_orders: int = 0
    failed_orders: int = 0
    rejected_orders: int = 0
    consecutive_errors: int = 0
    last_error_time: Optional[float] = None
    last_error_type: Optional[str] = None
    call_history: List[ApiCall] = field(default_factory=list)


# === Logging Setup ===

def setup_safety_logging() -> logging.Logger:
    """Initialize safety layer logger."""
    log_file = LOGGING_CONFIG['log_file']
    
    # Ensure log directory exists
    os.makedirs(os.path.dirname(log_file), exist_ok=True)
    
    logger = logging.getLogger('SafetyLayer')
    logger.setLevel(logging.DEBUG)
    
    # File handler with rotation
    try:
        from logging.handlers import RotatingFileHandler
        handler = RotatingFileHandler(
            log_file,
            maxBytes=LOGGING_CONFIG['max_bytes'],
            backupCount=LOGGING_CONFIG['backup_count']
        )
    except Exception:
        handler = logging.FileHandler(log_file)
    
    # Format with timestamp
    formatter = logging.Formatter(
        '%(asctime)s | %(levelname)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    
    # Console handler
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)
    
    return logger


# === Singleton Safety Manager ===

class SafetyManager:
    """
    Central safety controller.
    
    Manages:
    - Circuit breaker state
    - Rate limiting
    - Execution mode
    - Metrics tracking
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self.logger = setup_safety_logging()
        self.metrics = SafetyMetrics()
        self.circuit_state = CircuitState.CLOSED
        self.circuit_open_time: Optional[float] = None
        # Read ENV fresh (don't use cached module-level value)
        env_value = os.environ.get('ORBITER_ENV', 'LIVE').upper()
        self.execution_mode = ExecutionMode[env_value]
        
        # Rate limiting
        self.order_timestamps: List[float] = []
        self.daily_order_count = 0
        self.daily_reset_time = self._get_day_start()
        
        # Mock broker for testing
        self.mock_broker: Optional['MockBroker'] = None
        
        self._initialized = True
        self.logger.info(f"🛡️ Safety Manager initialized | Mode: {self.execution_mode.value}")
    
    def _get_day_start(self) -> float:
        """Get timestamp for start of today."""
        now = datetime.now()
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return start.timestamp()
    
    # === Circuit Breaker ===
    
    def record_success(self):
        """Record a successful operation."""
        self.metrics.consecutive_errors = 0
        self.logger.debug("✅ Success recorded")
    
    def record_error(self, error_type: str, error_msg: str = ""):
        """Record an error for circuit breaker."""
        self.metrics.consecutive_errors += 1
        self.metrics.last_error_time = time.time()
        self.metrics.last_error_type = error_type
        
        threshold = CIRCUIT_BREAKER_CONFIG['error_threshold']
        
        if self.metrics.consecutive_errors >= threshold:
            self._open_circuit(error_type)
        
        self.logger.warning(f"❌ Error #{self.metrics.consecutive_errors}/{threshold}: {error_type} - {error_msg}")
    
    def record_rejection(self, order_details: Dict):
        """Record an order rejection."""
        self.metrics.rejected_orders += 1
        self.metrics.last_error_time = time.time()
        self.metrics.last_error_type = "ORDER_REJECTION"
        
        threshold = CIRCUIT_BREAKER_CONFIG['rejection_threshold']
        
        if self.metrics.rejected_orders >= threshold:
            self._open_circuit("ORDER_REJECTION")
        
        self.logger.warning(f"🚫 Order rejected: {order_details.get('tsym', 'unknown')} - {order_details.get('reason', 'unknown')}")
    
    def _open_circuit(self, reason: str):
        """Open the circuit breaker."""
        if self.circuit_state == CircuitState.OPEN:
            return
        
        self.circuit_state = CircuitState.OPEN
        self.circuit_open_time = time.time()
        
        self.logger.critical(f"🛑 CIRCUIT OPEN: {reason} | Errors: {self.metrics.consecutive_errors}")
        
        # Notify user (via telegram if available)
        try:
            from orbiter.core.broker.telegram_notify import notify_circuit_open
            notify_circuit_open(reason)
        except ImportError:
            pass
    
    def check_circuit(self) -> bool:
        """
        Check if circuit allows operations.
        Returns True if operations are allowed.
        """
        # Check if should reset
        if self.circuit_state == CircuitState.OPEN:
            reset_timeout = CIRCUIT_BREAKER_CONFIG['reset_timeout']
            
            if self.circuit_open_time and (time.time() - self.circuit_open_time) > reset_timeout:
                if CIRCUIT_BREAKER_CONFIG.get('auto_unlock', False):
                    self._close_circuit()
                else:
                    # Move to HALF_OPEN - requires manual check
                    self.circuit_state = CircuitState.HALF_OPEN
                    self.logger.warning("⚠️ Circuit HALF_OPEN - requires manual confirmation")
                    return False
            
            return False
        
        return True
    
    def _close_circuit(self):
        """Close the circuit breaker."""
        self.circuit_state = CircuitState.CLOSED
        self.circuit_open_time = None
        self.metrics.consecutive_errors = 0
        self.logger.info("✅ CIRCUIT CLOSED - Normal operation resumed")
    
    def reset_circuit(self):
        """Manually reset the circuit breaker."""
        self._close_circuit()
        self.metrics.consecutive_errors = 0
        self.metrics.rejected_orders = 0
        self.logger.info("🔄 Circuit manually reset")
    
    # === Rate Limiting ===
    
    def check_rate_limit(self) -> bool:
        """
        Check if rate limits allow a new order.
        Returns True if order can be placed.
        """
        now = time.time()
        
        # Reset daily counter if new day
        if now >= self.daily_reset_time + 86400:  # Next day
            self.daily_order_count = 0
            self.daily_reset_time = self._get_day_start()
        
        # Check daily limit
        if self.daily_order_count >= RATE_LIMIT_CONFIG['orders_per_day']:
            self.logger.warning(f"⛔ Daily order limit reached: {RATE_LIMIT_CONFIG['orders_per_day']}")
            return False
        
        # Check minute limit (last 60 seconds)
        cutoff = now - 60
        self.order_timestamps = [ts for ts in self.order_timestamps if ts > cutoff]
        
        if len(self.order_timestamps) >= RATE_LIMIT_CONFIG['orders_per_minute']:
            self.logger.warning(f"⛔ Minute order limit reached: {RATE_LIMIT_CONFIG['orders_per_minute']}")
            return False
        
        # Check cooldown
        if self.order_timestamps:
            last_order = max(self.order_timestamps)
            cooldown = RATE_LIMIT_CONFIG['cooldown_seconds']
            if now - last_order < cooldown:
                wait_time = cooldown - (now - last_order)
                self.logger.warning(f"⏳ Cooldown: {wait_time:.1f}s remaining")
                return False
        
        return True
    
    def record_order(self):
        """Record that an order was placed."""
        now = time.time()
        self.order_timestamps.append(now)
        self.daily_order_count += 1
        self.metrics.total_orders += 1
        self.logger.debug(f"📝 Order recorded: {self.daily_order_count}/{RATE_LIMIT_CONFIG['orders_per_day']} today")
    
    # === Order Validation ===
    
    def validate_order(self, order_params: Dict) -> tuple[bool, str]:
        """
        Validate order parameters before submission.
        
        Returns:
            (is_valid, error_message)
        """
        # Check circuit
        if not self.check_circuit():
            return False, "Circuit breaker OPEN"
        
        # Check rate limit
        if not self.check_rate_limit():
            return False, "Rate limit exceeded"
        
        # Check required fields
        required = ['tsym', 'quantity', 'buy_or_sell', 'exchange']
        for field in required:
            if field not in order_params or not order_params.get(field):
                return False, f"Missing required field: {field}"
        
        # Validate quantity
        qty = order_params.get('quantity', 0)
        try:
            qty = int(qty)
            if qty <= 0:
                return False, f"Invalid quantity: {qty}"
        except (ValueError, TypeError):
            return False, f"Quantity must be integer: {qty}"
        
        # Validate side
        side = order_params.get('buy_or_sell', '').upper()
        if side not in ['B', 'BUY', 'S', 'SELL']:
            return False, f"Invalid side: {side}"
        
        # Validate exchange
        exch = order_params.get('exchange', '').upper()
        if exch not in ['NSE', 'NFO', 'MCX', 'BSE', 'BFO']:
            return False, f"Invalid exchange: {exch}"
        
        # Validate price if limit order
        price_type = order_params.get('price_type', '').upper()
        if price_type == 'LMT':
            price = order_params.get('price', 0)
            try:
                price = float(price)
                if price <= 0:
                    return False, f"Invalid limit price: {price}"
            except (ValueError, TypeError):
                return False, f"Price must be float: {price}"
        
        self.logger.debug(f"✅ Order validated: {order_params.get('tsym')}")
        return True, ""
    
    # === Logging ===
    
    def log_api_call(self, call: ApiCall):
        """Log an API call to history."""
        self.metrics.call_history.append(call)
        
        # Keep last 1000 calls
        if len(self.metrics.call_history) > 1000:
            self.metrics.call_history = self.metrics.call_history[-1000:]
        
        # Log to file
        if LOGGING_CONFIG['log_requests']:
            req_json = json.dumps(call.params, indent=None, default=str)
        
        if LOGGING_CONFIG['log_responses']:
            if call.response:
                resp_json = json.dumps(call.response, indent=None, default=str)
                self.logger.info(f"API {call.method} -> {resp_json[:500]}")
        
        if not call.success and call.error:
            self.logger.error(f"API {call.method} FAILED: {call.error}")
    
    # === Execution Mode ===
    
    def get_execution_mode(self) -> ExecutionMode:
        """Get current execution mode."""
        return self.execution_mode
    
    def set_execution_mode(self, mode: str):
        """Set execution mode (UNITTEST/PAPER/LIVE)."""
        try:
            self.execution_mode = ExecutionMode[mode.upper()]
            self.logger.info(f"⚡ Execution mode: {self.execution_mode.value}")
        except KeyError:
            self.logger.error(f"Invalid mode: {mode}")
    
    def is_live_mode(self) -> bool:
        """Check if running in LIVE mode."""
        return self.execution_mode == ExecutionMode.LIVE
    
    def is_paper_mode(self) -> bool:
        """Check if running in PAPER mode."""
        return self.execution_mode == ExecutionMode.PAPER
    
    def is_unittest_mode(self) -> bool:
        """Check if running in UNITTEST mode."""
        return self.execution_mode == ExecutionMode.UNITTEST
    
    # === Manual Confirmation ===
    
    def request_confirmation(self, message: str) -> bool:
        """
        Request manual confirmation from user.
        Returns True if confirmed.
        
        In UNITTEST/PAPER modes, always returns True.
        In LIVE mode, requires telegram confirmation.
        """
        if self.execution_mode != ExecutionMode.LIVE:
            return True
        
        # TODO: Implement telegram confirmation
        # For now, log and require confirmation
        self.logger.warning(f"📋 CONFIRMATION REQUIRED: {message}")
        
        # Check for confirmation file
        confirm_file = '/tmp/orbiter_confirm.txt'
        if os.path.exists(confirm_file):
            with open(confirm_file) as f:
                content = f.read().strip()
            if content == 'CONFIRMED':
                os.remove(confirm_file)
                return True
        
        return False
    
    # === Metrics ===
    
    def get_metrics(self) -> Dict:
        """Get current safety metrics."""
        return {
            'execution_mode': self.execution_mode.value,
            'circuit_state': self.circuit_state.value,
            'total_orders': self.metrics.total_orders,
            'successful_orders': self.metrics.successful_orders,
            'failed_orders': self.metrics.failed_orders,
            'rejected_orders': self.metrics.rejected_orders,
            'consecutive_errors': self.metrics.consecutive_errors,
            'daily_orders': self.daily_order_count,
            'last_error': self.metrics.last_error_type,
        }
    
    def print_status(self):
        """Print safety status."""
        status = self.get_metrics()
        print(f"\n{'='*50}")
        print(f"🛡️ SAFETY STATUS")
        print(f"{'='*50}")
        print(f"Mode:          {status['execution_mode']}")
        print(f"Circuit:      {status['circuit_state']}")
        print(f"Total Orders: {status['total_orders']}")
        print(f"Success:      {status['successful_orders']}")
        print(f"Failed:       {status['failed_orders']}")
        print(f"Rejected:     {status['rejected_orders']}")
        print(f"Daily:        {status['daily_orders']}/{RATE_LIMIT_CONFIG['orders_per_day']}")
        print(f"Errors:       {status['consecutive_errors']}/{CIRCUIT_BREAKER_CONFIG['error_threshold']}")
        print(f"{'='*50}\n")


# === Mock Broker ===

class MockBroker:
    """
    Mock broker for testing.
    
    Simulates broker responses including rejections.
    """
    
    def __init__(self, rejection_rate: float = 0.0, simulate_errors: bool = False):
        """
        Args:
            rejection_rate: 0.0-1.0 probability of rejection
            simulate_errors: If True, simulate various error conditions
        """
        self.rejection_rate = rejection_rate
        self.simulate_errors = simulate_errors
        self.logger = logging.getLogger('MockBroker')
        self.orders_placed: List[Dict] = []
        self._rejection_reasons = [
            "Invalid Token",
            "Insufficient Margin",
            "No Quotes Available",
            "Market Closed",
            "Order Value Exceeds Limit",
            "Duplicate Order",
            "Price Band Hit",
        ]
    
    def set_rejection_rate(self, rate: float):
        """Set rejection probability."""
        self.rejection_rate = max(0.0, min(1.0, rate))
    
    def should_reject(self) -> bool:
        """Determine if next order should be rejected."""
        import random
        return random.random() < self.rejection_rate
    
    def get_rejection_reason(self) -> str:
        """Get a random rejection reason."""
        import random
        return random.choice(self._rejection_reasons)
    
    def place_order(self, **params) -> Dict:
        """Simulate order placement."""
        tsym = params.get('tradingsymbol', 'UNKNOWN')
        self.logger.info(f"[MOCK] Placing order: {tsym}")
        
        # Record order
        self.orders_placed.append({**params, 'timestamp': time.time()})
        
        # Check for rejection
        if self.should_reject():
            reason = self.get_rejection_reason()
            self.logger.warning(f"[MOCK] REJECTED: {tsym} - {reason}")
            return {
                'stat': 'Not_Ok',
                'emsg': reason,
                'reason': reason,
            }
        
        # Simulate success
        norenordno = f"MOCK{int(time.time() * 1000)}"
        self.logger.info(f"[MOCK] SUCCESS: {tsym} -> order_id={norenordno}")
        
        return {
            'stat': 'Ok',
            'norenordno': norenordno,
            'order_id': norenordno,
        }
    
    def get_quotes(self, **params) -> Dict:
        """Simulate quote fetch."""
        token = params.get('token', 'UNKNOWN')
        
        import random
        price = random.uniform(100, 500)
        
        return {
            'stat': 'Ok',
            'lp': str(price),
            'ltp': str(price),
            'token': token,
        }
    
    def get_order_book(self, **params) -> Dict:
        """Simulate order book."""
        return {'stat': 'Ok', 'orders': []}
    
    def get_positions(self, **params) -> Dict:
        """Simulate positions."""
        return {'stat': 'Ok', 'positions': []}


# === Exponential Backoff ===

def exponential_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    exponential: float = 2.0
):
    """
    Decorator for exponential backoff retry.
    
    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Initial delay in seconds
        max_delay: Maximum delay in seconds
        exponential: Multiplier for each retry
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            import random
            
            logger = logging.getLogger('ExponentialBackoff')
            delay = base_delay
            
            for attempt in range(max_retries + 1):
                try:
                    result = func(*args, **kwargs)
                    
                    # Check if result indicates error
                    if isinstance(result, dict):
                        stat = result.get('stat', 'Ok')
                        if stat == 'Not_Ok':
                            error_msg = result.get('emsg', 'Unknown error')
                            
                            if attempt < max_retries:
                                logger.warning(f"⏳ Retry {attempt + 1}/{max_retries} after {delay}s: {error_msg}")
                                time.sleep(delay)
                                delay = min(delay * exponential, max_delay)
                                # Add jitter
                                delay += random.uniform(0, 0.5)
                                continue
                            else:
                                logger.error(f"❌ Max retries exceeded: {error_msg}")
                                return result
                    
                    # Success
                    return result
                    
                except Exception as e:
                    if attempt < max_retries:
                        logger.warning(f"⏳ Exception retry {attempt + 1}/{max_retries}: {e}")
                        time.sleep(delay)
                        delay = min(delay * exponential, max_delay)
                        continue
                    else:
                        logger.error(f"❌ Max retries exceeded: {e}")
                        raise
            
            return None
        
        return wrapper
    return decorator


# === Safety Decorator ===

def safe_api_call(func: Callable) -> Callable:
    """
    Decorator to wrap API calls with safety checks.
    
    In UNITTEST/PAPER mode:
    - Does NOT call the real API
    - Returns simulated response early
    
    In LIVE mode:
    - Checks circuit breaker
    - Calls the actual API
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        safety = SafetyManager()
        
        # 🚨 CRITICAL: Check execution mode FIRST
        if safety.is_unittest_mode() or safety.is_paper_mode():
            # In safety mode, DO NOT call the real API
            # Return a simulated response
            safety.logger.info(f"🛡️ SAFETY MODE: Skipping API call to {func.__name__}")
            
            # Record as success (simulated)
            call = ApiCall(
                timestamp=datetime.now().isoformat(),
                method=func.__name__,
                params=kwargs,
                success=True,
                response={'stat': 'Ok', 'simulated': True}
            )
            safety.log_api_call(call)
            
            # Return simulated response
            return {'stat': 'Ok', 'simulated': True}
        
        # Check circuit (LIVE mode only)
        if not safety.check_circuit():
            return {'stat': 'Not_Ok', 'emsg': 'Circuit breaker OPEN'}
        
        # Record API call
        call = ApiCall(
            timestamp=datetime.now().isoformat(),
            method=func.__name__,
            params=kwargs
        )
        
        try:
            result = func(*args, **kwargs)
            
            # Check response
            if isinstance(result, dict):
                if result.get('stat') == 'Not_Ok':
                    error = result.get('emsg', 'Unknown')
                    safety.record_error('API_ERROR', error)
                    call.success = False
                    call.error = error
                else:
                    safety.record_success()
                    call.success = True
            else:
                safety.record_success()
                call.success = True
            
            call.response = result
            safety.log_api_call(call)
            
            return result
            
        except Exception as e:
            safety.record_error('EXCEPTION', str(e))
            call.success = False
            call.error = str(e)
            safety.log_api_call(call)
            
            return {'stat': 'Not_Ok', 'emsg': str(e)}
    
    return wrapper


# === Global Instance ===
_safety_manager: Optional[SafetyManager] = None


def get_safety() -> SafetyManager:
    """Get global safety manager instance."""
    global _safety_manager
    if _safety_manager is None:
        _safety_manager = SafetyManager()
    return _safety_manager


# === CLI Commands ===

def safety_status():
    """Print safety status."""
    get_safety().print_status()


def safety_reset():
    """Reset circuit breaker."""
    get_safety().reset_circuit()
    print("✅ Circuit reset")


def safety_mode(mode: str):
    """Set execution mode."""
    get_safety().set_execution_mode(mode)
    print(f"✅ Mode: {mode}")


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Orbiter Safety Layer')
    parser.add_argument('command', choices=['status', 'reset', 'mode'],
                       help='Command to execute')
    parser.add_argument('--mode', help='Execution mode (UNITTEST/PAPER/LIVE)')
    
    args = parser.parse_args()
    
    if args.command == 'status':
        safety_status()
    elif args.command == 'reset':
        safety_reset()
    elif args.command == 'mode' and args.mode:
        safety_mode(args.mode)