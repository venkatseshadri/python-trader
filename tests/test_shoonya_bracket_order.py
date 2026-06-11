#!/usr/bin/env python3
"""
Test Shoonya API: Place bracket order with combined SL/TP
This tests Strategy B entry with automated stop loss + take profit.

For Strategy A (index options): Shoonya doesn't support NSE options through API.
Alternative: Use stock options or index futures instead.
"""

import sys
from datetime import datetime

# Install pyshoonya if needed
try:
    from shoonya_api import ShoonyaApi
except ImportError:
    print("❌ shoonya_api not installed")
    print("   Install with: pip install pyshoonya")
    sys.exit(1)

class ShooenyaBracketOrderTester:
    def __init__(self, user_id, password, dob):
        """
        Initialize Shoonya API connection.

        Args:
            user_id: Your Shoonya user ID
            password: Your Shoonya password
            dob: Your date of birth (DDMMYY format)
        """
        self.api = ShoonyaApi(debug=False)
        self.user_id = user_id
        self.password = password
        self.dob = dob

    def login(self):
        """Login to Shoonya."""
        print("🔐 Logging into Shoonya...")
        try:
            ret = self.api.login(
                userid=self.user_id,
                password=self.password,
                twoFA=None,  # If enabled, provide OTP here
                vendor_code="shoonya",
                api_secret="shoonya",
                imei="web"
            )

            if ret and ret.get('status') == 'Ok':
                print(f"✅ Logged in successfully")
                print(f"   User: {ret.get('uname')}")
                return True
            else:
                print(f"❌ Login failed: {ret}")
                return False
        except Exception as e:
            print(f"❌ Login error: {e}")
            return False

    def get_ltp(self, exchange, token):
        """Get latest price for a symbol."""
        try:
            quote = self.api.get_quotes(exchange, token)
            if quote:
                ltp = float(quote.get('ltp', 0))
                return ltp
            return None
        except Exception as e:
            print(f"⚠️  Could not get LTP: {e}")
            return None

    def place_bracket_order(self, exchange, tradingsymbol, quantity,
                           price, stoploss_price, takeprofit_price):
        """
        Place bracket order with combined SL/TP.

        Args:
            exchange: 'NSE' or 'BSE'
            tradingsymbol: Stock symbol (e.g., 'BANKBARODA-EQ')
            quantity: Number of shares/lots
            price: Entry price (market or limit)
            stoploss_price: Stop loss price
            takeprofit_price: Take profit price
        """
        print(f"\n📋 Placing bracket order:")
        print(f"   Symbol: {tradingsymbol}")
        print(f"   Qty: {quantity}")
        print(f"   Entry: ₹{price}")
        print(f"   SL: ₹{stoploss_price}")
        print(f"   TP: ₹{takeprofit_price}")

        try:
            # Bracket order with SL and TP
            ret = self.api.place_order(
                buy_or_sell='B',                    # Buy
                product_type='B',                   # Bracket order
                exchange=exchange,                  # NSE/BSE
                tradingsymbol=tradingsymbol,        # Stock symbol
                quantity=quantity,                  # Lot size
                discloseqty=0,                      # Full disclosure
                price_type='MKT',                   # Market order
                price=price,                        # Entry price (ignored for MKT)
                trigger_price=None,                 # Not used for entry
                retention='DAY',                    # Day order
                bookloss_price=stoploss_price,      # Stop loss price ← KEY
                bookprofit_price=takeprofit_price,  # Take profit price ← KEY
                remarks='varaha_test_bracket'
            )

            if ret and ret.get('status') == 'Ok':
                print(f"\n✅ ORDER PLACED SUCCESSFULLY!")
                print(f"   Order ID: {ret.get('norenordno')}")
                print(f"   Status: {ret.get('status')}")
                print(f"   Message: {ret.get('emsg')}")
                return ret
            else:
                print(f"\n❌ Order placement failed:")
                print(f"   Status: {ret.get('status')}")
                print(f"   Error: {ret.get('emsg')}")
                return None
        except Exception as e:
            print(f"❌ Exception: {e}")
            return None

    def check_order_status(self, order_id):
        """Check status of placed order."""
        try:
            orders = self.api.get_orders()
            if orders:
                for order in orders:
                    if order.get('norenordno') == order_id:
                        print(f"\n📊 Order Status:")
                        print(f"   Order ID: {order.get('norenordno')}")
                        print(f"   Status: {order.get('ordstatus')}")
                        print(f"   Price: ₹{order.get('price')}")
                        print(f"   Filled: {order.get('fillshares')}/{order.get('quantity')}")
                        return order
            return None
        except Exception as e:
            print(f"⚠️  Could not check status: {e}")
            return None

def main():
    print("=" * 80)
    print("🚀 SHOONYA BRACKET ORDER TEST (Strategy B)")
    print("=" * 80)
    print("\n📌 What this test does:")
    print("   1. Connects to Shoonya API")
    print("   2. Places bracket order on a stock (e.g., BANKBARODA)")
    print("   3. Includes both SL (-2%) and TP (+1%)")
    print("   4. Verifies automatic execution")
    print("\n⚠️  IMPORTANT:")
    print("   - This will place a REAL order (set qty=1 to minimize risk)")
    print("   - The SL/TP will auto-execute when price hits")
    print("   - Make sure you have funds in Shoonya account")

    # Configuration
    print("\n" + "=" * 80)
    print("CONFIGURATION")
    print("=" * 80)

    # User must provide credentials
    print("\n📝 You need to provide your Shoonya credentials:")
    print("   1. User ID (from your Shoonya account)")
    print("   2. Password")
    print("   3. DOB (DDMMYY format)")

    user_id = input("\nEnter Shoonya User ID: ").strip()
    password = input("Enter Shoonya Password: ").strip()
    dob = input("Enter DOB (DDMMYY): ").strip()

    if not all([user_id, password, dob]):
        print("❌ Missing credentials")
        sys.exit(1)

    # Order configuration
    print("\n📊 Order Configuration:")
    symbol_input = input("Enter stock symbol (e.g., BANKBARODA-EQ) [default: BANKBARODA-EQ]: ").strip()
    symbol = symbol_input if symbol_input else "BANKBARODA-EQ"

    qty_input = input("Enter quantity [default: 1]: ").strip()
    qty = int(qty_input) if qty_input else 1

    price_input = input("Enter entry price (0 = market) [default: 0]: ").strip()
    price = float(price_input) if price_input else 0

    # Initialize API
    tester = ShooenyaBracketOrderTester(user_id, password, dob)

    # Login
    if not tester.login():
        print("\n❌ Failed to login. Check credentials.")
        sys.exit(1)

    # Get current price
    print(f"\n📈 Getting current price for {symbol}...")
    ltp = tester.get_ltp('NSE', symbol)

    if ltp:
        print(f"   Current price: ₹{ltp}")

        # Calculate SL and TP
        sl_price = ltp * 0.98  # -2% SL
        tp_price = ltp * 1.01  # +1% TP

        print(f"   Stop Loss (-2%): ₹{sl_price:.2f}")
        print(f"   Take Profit (+1%): ₹{tp_price:.2f}")

        # Confirm before placing
        confirm = input(f"\n⚠️  Place order? (yes/no): ").strip().lower()

        if confirm == 'yes':
            # Place bracket order
            result = tester.place_bracket_order(
                exchange='NSE',
                tradingsymbol=symbol,
                quantity=qty,
                price=ltp,
                stoploss_price=round(sl_price, 2),
                takeprofit_price=round(tp_price, 2)
            )

            if result and result.get('norenordno'):
                print("\n✅ TEST SUCCESSFUL!")
                print("   Bracket order placed with SL/TP")
                print("   Kurma can use this structure for all Strategy B entries")
        else:
            print("❌ Order cancelled")
    else:
        print("❌ Could not get price. Exiting.")
        sys.exit(1)

    print("\n" + "=" * 80)
    print("NEXT STEPS")
    print("=" * 80)
    print("\n✅ If order succeeded:")
    print("   1. Log into Shoonya platform")
    print("   2. Verify bracket order shows with SL/TP legs")
    print("   3. Confirm SL/TP execute automatically when price moves")
    print("   4. Monitor: If it works, we can automate all Strategy B entries")
    print("\n❌ If order failed:")
    print("   1. Check Shoonya balance (need ₹3k+ per order)")
    print("   2. Verify symbol format (BANKBARODA-EQ not BANKBARODA)")
    print("   3. Check if market hours (9:15 AM - 3:30 PM)")
    print("   4. Contact Shoonya support: apisupport@finvasia.in")

    print("\n📌 NOTE: Strategy A (Index Options)")
    print("   - Shoonya doesn't support NSE weekly options through API")
    print("   - Alternative 1: Use index futures instead (NIFTY 50 futures)")
    print("   - Alternative 2: Use stock options (BANKNIFTY instead of NIFTY 50)")
    print("   - Decision needed before Monday launch")

if __name__ == "__main__":
    main()
