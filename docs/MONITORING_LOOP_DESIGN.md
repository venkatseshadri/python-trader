# 🔄 Trailing Stop Monitoring Loop Design

## Overview

Instead of relying on broker bracket orders (which may have implementation unknowns), **Varaha continuously monitors positions and adjusts SL as profits accumulate**.

**Key Principle**: Lock in profits programmatically by raising the SL order as P&L improves.

**Architecture**: 
- ❌ **NOT polling** (`get_quotes()` every 60 seconds) - wasteful, slow
- ✅ **WebSocket-based** (real-time callbacks) - efficient, immediate reactions
- Only **ONE WebSocket connection** per account (Shoonya API limit)
- Both price updates AND order updates come through same WebSocket

---

## API Response Structures (Shoonya)

### 1. Get Quote (Current Price)

```python
quote = api.get_quotes(exchange='NSE', token='BANKBARODA-EQ')
# Returns:
{
    'ltp': '315.75',      # Last traded price (string)
    'pc': '+0.25',        # % change
    'v': '1250000',       # Volume
    'o': '315.00',        # Open
    'h': '316.50',        # High
    'l': '314.50',        # Low
    'c': '315.50',        # Close
}

# Extract usable data:
current_price = float(quote['ltp'])  # ₹315.75
```

### 2. Get Position (Entry Price + Current P&L)

```python
positions = api.get_positions()
# Returns list, each position has:
{
    'exch': 'NSE',
    'tsym': 'BANKBARODA-EQ',
    'netqty': '1',              # Current position qty
    'netavgprice': '315.50',    # Average entry price
    'urmtom': '500.00',         # Unrealized M2M (current profit in ₹)
    'rpnl': '0.00',             # Realized P&L
}

# Extract usable data:
entry_price = float(position['netavgprice'])  # ₹315.50
current_pnl = float(position['urmtom'])       # ₹500.00
qty = int(position['netqty'])                 # 1 lot
```

### 3. Get Order History (SL Order Status)

```python
order_history = api.single_order_history(orderno='ORDER_ID_123')
# Returns list, each order has:
{
    'exch': 'NSE',
    'tsym': 'BANKBARODA-EQ',
    'qty': '1',           # Order quantity
    'prc': '315.50',      # Limit price
    'trgprc': '309.00',   # Trigger price (SL level)
    'rpt': 'COMPLETE',    # Report status (COMPLETE, PENDING, REJECTED)
    'exsz': '0',          # Executed size
}

# Extract usable data:
sl_trigger = float(order['trgprc'])  # ₹309.00
sl_status = order['rpt']             # Is it still pending?
```

### 4. Modify Order (Raise SL as Profit Grows)

```python
response = api.modify_order(
    exchange='NSE',
    tradingsymbol='BANKBARODA-EQ',
    orderno='ORDER_ID_123',
    newprice_type='SL-LMT',          # Stop-loss with limit
    newprice=310.00,                 # New limit price
    newtrigger_price=309.50,         # New trigger (SL level)
    newquantity=1
)
# Returns:
{
    'stat': 'Ok',
    'norenordno': 'ORDER_ID_123',
    'emsg': ''
}
```

---

## Monitoring Loop Logic (Single WebSocket, Multiple Positions)

The **single WebSocket callback receives ALL price updates mixed together**. Simple routing:

```python
# Global state: Track all open positions
# Key format: 'NSE|11630' (exchange|token) - matches WebSocket message format
active_positions = {
    'NSE|11630': {  # BANKBARODA-EQ
        'symbol': 'BANKBARODA-EQ',
        'entry_price': 315.50,
        'entry_qty': 1,
        'entry_order_id': 'ORD123',
        'sl_order_id': 'ORD124',
        'current_price': 315.50,
        'current_pnl': 0,
        'locked_profits': {},
        'last_sl': 309.00,
        'profit_thresholds': [500, 1000, 1500, 2000]
    },
    'NSE|7329': {  # IOC-EQ
        'symbol': 'IOC-EQ',
        'entry_price': 450.00,
        'entry_qty': 1,
        'entry_order_id': 'ORD125',
        'sl_order_id': 'ORD126',
        'current_price': 450.00,
        'current_pnl': 0,
        'locked_profits': {},
        'last_sl': 441.00,
        'profit_thresholds': [500, 1000, 1500, 2000]
    }
}

def on_price_update(message):
    """
    Called for EVERY price tick of EVERY subscribed symbol.
    WebSocket sends message with format:
    {
      'e': 'NSE',          # Exchange
      'tk': '11630',       # Token
      'lp': '315.75',      # Last price
      'pc': '+0.25',       # % change
      'v': '1250000',      # Volume
      ...
    }
    """
    try:
        # Build key in format 'NSE|11630' to match active_positions keys
        key = message.get('e') + '|' + message.get('tk')
        
        if key not in active_positions:
            return  # Not tracking this symbol
        
        # Update price for this symbol
        position = active_positions[key]
        position['current_price'] = float(message.get('lp', position['current_price']))
        
        # Check P&L and adjust SL if needed
        check_and_lock_profits(key)
        
    except Exception as e:
        print(f"❌ Price update error: {e}")

def check_and_lock_profits(key):
    """Check if profit thresholds hit and modify SL
    
    Args:
        key: 'NSE|11630' format (exchange|token)
    """
    position = active_positions[key]
    symbol_name = position['symbol']  # e.g., 'BANKBARODA-EQ'
    
    # Get current P&L from broker (REST API call, not callback)
    try:
        positions = api.get_positions()
        broker_position = next((p for p in positions if p['tsym'] == symbol_name), None)
        
        if not broker_position:
            print(f"❌ Position {symbol_name} closed")
            del active_positions[key]
            return
        
        position['current_pnl'] = float(broker_position.get('urmtom', 0))
        current_qty = int(broker_position.get('netqty', 0))
        
        # Check profit thresholds
        for threshold in position['profit_thresholds']:
            if position['current_pnl'] >= threshold and threshold not in position['locked_profits']:
                # Lock in profit
                profit_to_lock = threshold / 2
                new_sl = position['entry_price'] + profit_to_lock
                
                response = api.modify_order(
                    exchange='NSE',
                    tradingsymbol=symbol_name,
                    orderno=position['sl_order_id'],
                    newprice_type='SL-LMT',
                    newprice=new_sl - 0.5,
                    newtrigger_price=new_sl,
                    newquantity=current_qty
                )
                
                if response.get('stat') == 'Ok':
                    position['locked_profits'][threshold] = new_sl
                    position['last_sl'] = new_sl
                    print(f"🔒 {symbol_name}: Locked ₹{threshold} → SL at ₹{new_sl:.2f}")
        
        # Log
        pnl_pct = (position['current_pnl'] / (position['entry_price'] * position['entry_qty'])) * 100
        print(f"📊 {symbol_name}: Price ₹{position['current_price']:.2f} | P&L ₹{position['current_pnl']:.0f} ({pnl_pct:.1f}%)")
        
    except Exception as e:
        print(f"❌ Error checking {symbol_name}: {e}")

def on_order_update(message):
    """Called when any order status changes
    
    Message format:
    {
      'norenordno': 'ORD123',
      'ordstatus': 'COMPLETE',
      'exsz': '1',
      'tsym': 'BANKBARODA-EQ',
      ...
    }
    """
    try:
        order_id = message.get('norenordno')
        status = message.get('ordstatus')
        
        # Check if any SL order was filled
        for key, pos in list(active_positions.items()):
            # Match by order ID
            if order_id == pos['sl_order_id'] and status == 'COMPLETE':
                symbol_name = pos['symbol']
                print(f"✅ {symbol_name}: SL order filled, position closed")
                del active_positions[key]
                break
            
            if order_id == pos['entry_order_id'] and status == 'REJECTED':
                symbol_name = pos['symbol']
                print(f"❌ {symbol_name}: Entry order rejected!")
                del active_positions[key]
                break
                
    except Exception as e:
        print(f"❌ Order update error: {e}")

def on_websocket_open():
    """Called when WebSocket connects"""
    print("✅ WebSocket connected")
    # Subscribe to all symbol prices at once
    # Format: 'NSE|11630', 'NSE|7329', etc (exchange|token)
    symbols_to_subscribe = list(active_positions.keys())
    if symbols_to_subscribe:
        api.subscribe(symbols_to_subscribe)  # Subscribe to all at once
    # Get all order updates
    api.subscribe_orders()
    print(f"📡 Subscribed to {len(symbols_to_subscribe)} symbols")
```

**Key Insight**: Single callback routes to multiple positions by checking symbol ID

---

## Profit Locking Strategy

### Example Scenario: BANKBARODA Entry at ₹315.50

```
Entry Price: ₹315.50
Initial Qty: 1 lot
Initial SL: ₹309.00 (-2%)
Thresholds: [₹500, ₹1000, ₹1500, ₹2000]

Timeline:
═════════════════════════════════════════════════════════

Time: 09:40 AM | Price: ₹316.25
  Current P&L: ₹75 (0.02%)
  → No action (below ₹500 threshold)

Time: 10:15 AM | Price: ₹318.25
  Current P&L: ₹550 (0.17%)
  → ✅ Threshold ₹500 hit!
  → Lock: Move SL to ₹315.50 + ₹250 = ₹315.75 (breakeven +₹250)
  → Now: Even if price drops, we keep ₹250 minimum profit

Time: 11:30 AM | Price: ₹320.00
  Current P&L: ₹1,125 (0.36%)
  → ✅ Threshold ₹1000 hit!
  → Lock: Move SL to ₹315.50 + ₹500 = ₹316.00
  → Now: Even if price drops, we keep ₹500 minimum profit

Time: 12:45 PM | Price: ₹322.50
  Current P&L: ₹2,100 (0.67%)
  → ✅ Threshold ₹1500 & ₹2000 hit!
  → Lock: Move SL to ₹315.50 + ₹750 = ₹316.25
  → Now: Protected with ₹750 locked in

Time: 1:00 PM | Price: ₹318.00 (pullback)
  Current P&L: ₹800 (down from ₹2,100)
  → SL still at ₹316.25 (locked ₹750)
  → ✅ Protected! If price hits ₹316.25, we close with minimum ₹750 profit

Time: 1:15 PM | Price: ₹316.00 (further pullback)
  Current P&L: ₹500
  → SL still at ₹316.25
  → ✅ Still protected!

Time: 1:20 PM | Price: ₹316.10
  → SL at ₹316.25 triggers! Position closes with ₹750 locked profit
  → Exit price: ₹316.10
  → Final P&L: ₹750 (locked in) + some realized
```

---

## Implementation Pseudocode

```python
def entry_and_monitor(api, symbol, qty):
    """
    1. Place main entry order
    2. Place initial SL order
    3. Monitor and adjust SL
    """
    
    # STEP 1: Place market entry order
    entry_response = api.place_order(
        buy_or_sell='B',
        product_type='C',        # CNC (normal order)
        exchange='NSE',
        tradingsymbol=symbol,
        quantity=qty,
        price_type='MKT',        # Market order
        retention='DAY'
    )
    
    entry_order_id = entry_response['norenordno']
    print(f"✅ Entry order placed: {entry_order_id}")
    
    # Wait for order to fill
    time.sleep(2)
    entry_history = api.single_order_history(orderno=entry_order_id)
    entry_filled_price = float(entry_history[0]['prc'])
    
    print(f"📈 Entry filled at: ₹{entry_filled_price}")
    
    # STEP 2: Place initial SL order at -2%
    sl_price = entry_filled_price * 0.98
    
    sl_response = api.place_order(
        buy_or_sell='S',         # Sell (exit)
        product_type='C',
        exchange='NSE',
        tradingsymbol=symbol,
        quantity=qty,
        price_type='SL',         # Stop-loss
        trigger_price=sl_price,  # Trigger at -2%
        price=sl_price - 1,      # Limit (slightly below trigger)
        retention='DAY'
    )
    
    sl_order_id = sl_response['norenordno']
    print(f"🛑 SL order placed at ₹{sl_price:.2f}: {sl_order_id}")
    
    # STEP 3: Start monitoring loop
    result = trailing_stop_monitor(
        api=api,
        symbol=symbol,
        entry_order_id=entry_order_id,
        sl_order_id=sl_order_id,
        entry_price=entry_filled_price,
        initial_qty=qty,
        profit_thresholds=[500, 1000, 1500, 2000]
    )
    
    print(f"📊 Trade result: {result}")
    return result
```

---

## Error Handling

### Scenario 1: Position Closed Unexpectedly
```python
if not position:
    # Position disappeared (might have been closed externally)
    # Action: Return with status, alert user
    return {'status': 'CLOSED_EXTERNALLY', 'reason': 'Position not found'}
```

### Scenario 2: Modify Order Fails
```python
if response.get('stat') != 'Ok':
    # SL modification failed
    # Action: Log error, keep trying, or close position manually
    print(f"⚠️  SL modify failed: {response.get('emsg')}")
    # Try again on next loop iteration
```

### Scenario 3: Network Disconnect
```python
try:
    quote = api.get_quotes(...)
except Exception as e:
    # Network error
    # Action: Retry after delay, don't crash
    print(f"⚠️  API error: {e}")
    sleep(5)
    continue  # Retry
```

### Scenario 4: Position Goes Against You (Hit Hard Stop)
```python
if current_price <= last_sl:
    # Price hit SL threshold
    # Action: Cancel SL order, close position, exit loop
    api.cancel_order(orderno=sl_order_id)
    return {'status': 'CLOSED_BY_SL', 'pnl': current_pnl}
```

---

## Key Advantages of This Approach

✅ **Full control**: You adjust SL, not the broker
✅ **Transparent**: Every modification is logged
✅ **Testable**: Can backtest the logic easily
✅ **Flexible**: Can add complex rules (trailing stops, dynamic thresholds)
✅ **Safe**: Hard stop-loss always in place (never unlimited risk)

---

## Critical Limitation: Single WebSocket Connection

⚠️ **ONLY ONE WebSocket per account** (Shoonya API hard limit)

This means you **cannot open separate connections for separate positions**. Instead:

```python
# ❌ WRONG - Will fail (second connection not allowed)
ws1 = api.start_websocket()  # Works
ws2 = api.start_websocket()  # FAILS - only 1 allowed

# ✅ RIGHT - Single connection for all positions
api.start_websocket()  # Open once
api.subscribe('NSE|BANKBARODA-EQ')  # Subscribe to symbol 1
api.subscribe('NSE|IOC-EQ')         # Subscribe to symbol 2
api.subscribe('NSE|DLF-EQ')         # Subscribe to symbol 3
api.subscribe_orders()              # Get all order updates

# All price updates for all 3 symbols come through same callback!
```

**Implication for Strategy B** (multiple stock positions):
- All positions monitored through single WebSocket
- Single `on_price_update()` callback handles ALL price updates
- Must route updates to correct position monitor:

```python
def on_price_update(quote_message):
    symbol = quote_message.get('tk')  # Get symbol token
    # Route to correct monitor
    if symbol in monitors_by_token:
        monitors_by_token[symbol].update_price(quote_message)
```

---

## Other Limitations

⚠️ **Kurma must stay running**: If process crashes, monitoring stops (but SL order still active as broker safeguard)
⚠️ **Slippage on modify**: Changing SL takes 1-2 seconds; price might overshoot trigger
⚠️ **WebSocket connection stability**: Network interruption kills monitoring (need auto-reconnect)
⚠️ **Market hours only**: Loop should only run 9:30 AM - 3:50 PM (WebSocket closes at EOD)

---

## Integration with Varaha

Architecture: **Single WebSocket → Single Callback → Route to All Positions**

```python
# In varaha_trading_main.py

import time
from datetime import datetime

def main():
    global active_positions
    
    # 9:30 AM: Entry phase - place all orders
    entries = enter_based_on_scores()  
    # Returns: [{'symbol': 'BANKBARODA-EQ', 'entry_order_id': '123', 'sl_order_id': '124', ...}]
    
    if not entries:
        print("No entry signals")
        return
    
    # Build active_positions dict from entries
    # Key format: 'NSE|11630' (exchange|token) to match WebSocket message format
    for entry in entries:
        key = f"{entry['exchange']}|{entry['token']}"  # e.g., 'NSE|11630'
        active_positions[key] = {
            'symbol': entry['symbol'],  # e.g., 'BANKBARODA-EQ'
            'entry_price': entry['fill_price'],
            'entry_qty': entry['qty'],
            'entry_order_id': entry['entry_order_id'],
            'sl_order_id': entry['sl_order_id'],
            'current_price': entry['fill_price'],
            'current_pnl': 0,
            'locked_profits': {},
            'last_sl': entry['sl_price'],
            'profit_thresholds': [500, 1000, 1500, 2000]
        }
    
    print(f"📈 Entered {len(active_positions)} positions")
    
    # 9:35 AM: Open WebSocket ONCE for all positions
    print("🔌 Opening WebSocket...")
    api.start_websocket(
        order_update_callback=on_order_update,
        subscribe_callback=on_price_update,
        socket_open_callback=on_websocket_open
    )
    
    # 9:35 AM - 3:50 PM: WebSocket callbacks handle everything
    # (No polling, no loops, no threads - callbacks do all the work)
    
    # 3:50 PM: Force-close remaining positions
    print("⏰ 3:50 PM - EOD close")
    for symbol in list(active_positions.keys()):
        close_position(symbol)
    
    # 4:00 PM: Close WebSocket
    time.sleep(10)
    api.close_websocket()
    
    print("✅ Trading day complete")
```

**Architecture Summary**:
```
Entry (9:30-9:35)
    ↓
    Place orders → active_positions dict
    ↓
Open WebSocket (1 connection)
    ↓
    Subscribe to all symbols → on_websocket_open()
    ↓
Monitoring (9:35-15:50)
    ↓
    Price updates → on_price_update(msg) → check_and_lock_profits(symbol)
    Order updates → on_order_update(msg) → remove closed positions
    ↓
    Callbacks modify SL when profit thresholds hit
    ↓
EOD (15:50)
    ↓
    Close remaining positions
    Close WebSocket
```

**Why this is clean**:
- Single WebSocket connection ✅
- All positions in one dict ✅
- Callbacks route via symbol ✅
- No threads, no polling ✅
- Scales to 5+ positions ✅

---

## WebSocket Pattern: Based on Official Test Files

From `ShoonyaApi-py/tests/test_websocket_feed.py`:

```python
# CORRECT: Key format matches WebSocket message
key = message['e'] + '|' + message['tk']  # 'NSE|11630'
SYMBOLDICT[key] = message

# Subscribe to multiple symbols at once
api.subscribe(['NSE|11630', 'NSE|7329', 'NSE|22'])  # Multiple tokens

# Each price update comes with this key
# Route by checking if key in active_positions
```

**Key learnings**:
1. ✅ Use `'EXCHANGE|TOKEN'` as dict key (not symbol name)
2. ✅ Can subscribe to multiple symbols in single call: `api.subscribe([...])`
3. ✅ Each price update has `message['e']` (exchange) and `message['tk']` (token)
4. ✅ Store/update using that key in a global dict
5. ✅ Callbacks receive individual updates, not a batch

---

## Polling vs WebSocket: Why WebSocket Wins

| Aspect | Polling (Every 60s) | WebSocket (Real-time) |
|--------|-----|-----------|
| **Price latency** | Up to 60 seconds stale | <1ms - immediate |
| **CPU usage** | High (continuous checks) | Low (event-driven) |
| **Network usage** | High (repeated API calls) | Low (stream, not requests) |
| **Order fill detection** | Delayed up to 60s | Immediate notification |
| **Profit locking speed** | Slow (wait for next poll) | Instant when threshold hit |
| **Slippage risk** | Higher (delayed reaction) | Lower (immediate reaction) |
| **API rate limits** | At risk (many requests) | Safe (single connection) |
| **Complexity** | Simple loop | Callbacks, async handling |

**Example**: Stock rises to TP at 10:32:15 AM
- **Polling**: You miss it until next 60-second check (10:32:45-10:33:15). SL might close position unfavorably in meantime.
- **WebSocket**: You know instantly (10:32:15.001). Can adjust immediately.

---

## Implementation Roadmap

### Phase 1: Proof of Concept (This Week)
```
[ ] Create websocket_monitor.py with TrailingStopMonitor class
[ ] Test with 1 stock (₹2k risk max) on paper trading
[ ] Verify: price updates → SL modifications → position closure
[ ] Verify: WebSocket reconnection on network error
```

### Phase 2: Multi-Position Handling
```
[ ] Extend to handle 3+ stocks simultaneously
[ ] Test callback routing (symbol → correct monitor)
[ ] Verify: No interference between positions
[ ] Verify: All SL adjustments complete before EOD
```

### Phase 3: Integration with Varaha Entry
```
[ ] Connect to varaha_daily_scorer.py output
[ ] Auto-launch monitors when positions entered
[ ] EOD force-close remaining positions (3:50 PM)
[ ] Track P&L per stock, per strategy
```

---

**Status**: Ready to implement  
**Next Step**: Create websocket_monitor.py with actual implementation, then test with 1 stock  
**Risk**: Monitor failure → positions stuck (but SL order still protects, brokerside)
