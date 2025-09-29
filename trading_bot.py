# Fyers API v3 Trading Bot for Nifty 50 Opening Range Breakout Strategy
#
# Strategy:
# 1. Find the high and low of the first 15-minute candle for Nifty 50.
# 2. If the spot price crosses the high, Buy ATM Call and Sell ATM Put.
# 3. If the spot price crosses the low, Buy ATM Put and Sell ATM Call.
# 4. Place a 20-point stop-loss for each leg.
#
# Disclaimer: This is a sample script for educational purposes only.
# Trading in the stock market involves risk. The author is not responsible
# for any financial losses. Use at your own risk and after thorough testing.

import time
import datetime
from fyers_apiv3 import fyersModel

# --- Configuration ---
# Replace with your actual Fyers API credentials
CLIENT_ID = "YOUR_CLIENT_ID"
SECRET_KEY = "YOUR_SECRET_KEY"
REDIRECT_URI = "YOUR_REDIRECT_URI"

# Strategy Parameters
INDEX_SYMBOL = "NSE:NIFTY50-INDEX"
LOT_SIZE = 50
STOP_LOSS_POINTS = 20
CHECK_INTERVAL_SECONDS = 5 # Interval to check for breakout
PRODUCT_TYPE = "INTRADAY"

# --- Authentication ---

def get_access_token():
    """
    Generates an access token for the Fyers API.
    This function will open a browser window for you to log in.
    After successful login, you will be redirected to your redirect_uri with an auth_code in the URL.
    Copy the auth_code from the URL and paste it in the console.
    """
    import webbrowser

    if CLIENT_ID == "YOUR_CLIENT_ID" or SECRET_KEY == "YOUR_SECRET_KEY":
        print("ERROR: Please update CLIENT_ID and SECRET_KEY in the script.")
        return None

    session = fyersModel.SessionModel(
        client_id=CLIENT_ID,
        secret_key=SECRET_KEY,
        redirect_uri=REDIRECT_URI,
        response_type="code",
        grant_type="authorization_code"
    )

    auth_code_url = session.generate_authcode()
    print(f"Auth Code URL: {auth_code_url}")
    webbrowser.open(auth_code_url, new=1)

    auth_code = input("Please enter the auth_code from the redirected URL: ")
    session.set_token(auth_code)

    response = session.generate_token()

    if response.get("access_token"):
        print("Access token generated successfully.")
        return response["access_token"]
    else:
        print(f"Failed to generate access token: {response}")
        return None

# --- Strategy Logic ---

def get_ltp(fyers, symbol):
    """
    Gets the Last Traded Price for a given symbol.
    """
    try:
        data = {"symbols": symbol}
        response = fyers.quotes(data=data)

        if response.get("code") == 200:
            quotes_data = response.get("d", [])
            if quotes_data:
                return quotes_data[0].get("v", {}).get("lp")

        print(f"Could not fetch LTP: {response.get('message')}")
        return None
    except Exception as e:
        print(f"An unexpected error occurred while fetching LTP: {e}")
        return None

def get_opening_range(fyers):
    """
    Fetches the high and low of the first 15-minute candle for the index.
    """
    try:
        today = datetime.date.today()
        market_open_time = datetime.datetime(today.year, today.month, today.day, 9, 15)
        range_end_time = datetime.datetime(today.year, today.month, today.day, 9, 30)

        range_from_ts = int(market_open_time.timestamp())
        range_to_ts = int(range_end_time.timestamp())

        data = {
            "symbol": INDEX_SYMBOL,
            "resolution": "15",
            "date_format": "0",
            "range_from": str(range_from_ts),
            "range_to": str(range_to_ts),
            "cont_flag": "1"
        }

        response = fyers.history(data=data)

        if response.get("code") != 200:
            print(f"Error fetching history: {response.get('message')}")
            return None, None

        candles = response.get("candles")
        if not candles:
            print("No candle data received for the opening range.")
            return None, None

        first_candle = candles[0]
        opening_high = first_candle[2]
        opening_low = first_candle[3]

        print(f"Opening Range (9:15-9:30): High={opening_high}, Low={opening_low}")
        return opening_high, opening_low

    except Exception as e:
        print(f"An unexpected error occurred while fetching opening range: {e}")
        return None, None

def get_atm_strike(ltp):
    """
    Rounds the LTP to the nearest 50 to find the ATM strike.
    """
    return round(ltp / 50) * 50

def get_current_weekly_expiry_date():
    """
    Calculates the date of the current week's expiry (Thursday).
    Note: This is a simplified function. A robust version would need to
    check an exchange holiday calendar for accurate expiry dates.
    """
    today = datetime.date.today()
    # weekday() -> Monday is 0 and Sunday is 6. Thursday is 3.
    days_to_thursday = (3 - today.weekday() + 7) % 7
    expiry_date = today + datetime.timedelta(days=days_to_thursday)
    return expiry_date

def generate_option_symbols(ltp):
    """
    Generates the ATM Call and Put option symbols for the current week's expiry.
    Fyers Symbol Format: NSE:NIFTYYYMMDDSTRIKECE/PE
    Example: NSE:NIFTY2492622500CE
    """
    atm_strike = get_atm_strike(ltp)
    expiry_date = get_current_weekly_expiry_date()

    year_str = str(expiry_date.year)[-2:]

    # Fyers uses O, N, D for Oct, Nov, Dec
    month_map = {10: 'O', 11: 'N', 12: 'D'}
    month_str = month_map.get(expiry_date.month, str(expiry_date.month))

    day_str = f"{expiry_date.day:02d}"

    expiry_str_part = f"{year_str}{month_str}{day_str}"

    call_symbol = f"NSE:NIFTY{expiry_str_part}{atm_strike}CE"
    put_symbol = f"NSE:NIFTY{expiry_str_part}{atm_strike}PE"

    print(f"Determined ATM Strike: {atm_strike}")
    print(f"Generated Call Symbol: {call_symbol}")
    print(f"Generated Put Symbol: {put_symbol}")

    return call_symbol, put_symbol

# --- Order Execution ---

def place_sl_order(fyers, symbol, side, qty, trigger_price):
    """
    Places a Stop-Loss Market (SL-M) order.
    """
    try:
        data = {
            "symbol": symbol,
            "qty": qty,
            "type": 3,  # 3 for Stop-Loss Market (SL-M) order
            "side": side,  # 1 for Buy, -1 for Sell
            "productType": PRODUCT_TYPE,
            "limitPrice": 0, # For SL-M, limitPrice is 0
            "stopPrice": trigger_price,
            "validity": "DAY",
            "disclosedQty": 0,
            "offlineOrder": False,
        }
        response = fyers.place_order(data=data)

        if response.get("code") == 200:
            print(f"SL order placed successfully for {symbol} at trigger {trigger_price}. Order ID: {response.get('id')}")
            return response
        else:
            print(f"Failed to place SL order for {symbol}: {response.get('message')}")
            return None
    except Exception as e:
        print(f"An unexpected error occurred while placing SL order for {symbol}: {e}")
        return None

def place_order(fyers, symbol, side, qty):
    """
    Places a market order for a given symbol and side.
    """
    try:
        data = {
            "symbol": symbol,
            "qty": qty,
            "type": 2,  # 2 for Market order
            "side": side,  # 1 for Buy, -1 for Sell
            "productType": PRODUCT_TYPE,
            "limitPrice": 0,
            "stopPrice": 0,
            "validity": "DAY",
            "disclosedQty": 0,
            "offlineOrder": False,
        }
        response = fyers.place_order(data=data)

        if response.get("code") == 200:
            print(f"Order placed successfully for {symbol}. Order ID: {response.get('id')}")
            return response
        else:
            print(f"Failed to place order for {symbol}: {response.get('message')}")
            return None
    except Exception as e:
        print(f"An unexpected error occurred while placing order for {symbol}: {e}")
        return None

def get_avg_trade_price(fyers, order_id):
    """
    Fetches the average trade price for a given order ID from the tradebook.
    """
    if not order_id:
        return None

    try:
        # Give a moment for the trade to appear in the tradebook.
        time.sleep(2)

        tradebook_response = fyers.tradebook()

        if tradebook_response.get("code") != 200:
            print(f"Could not fetch tradebook: {tradebook_response.get('message')}")
            return None

        trades = tradebook_response.get("tradebook", [])
        if not trades:
            print("Tradebook is empty.")
            return None

        # Find all trades for the given order ID and calculate the average price
        total_value = 0
        total_qty = 0
        for trade in trades:
            # The order ID from place_order response corresponds to orderNumber in tradebook
            if trade.get("orderNumber") == order_id:
                total_value += abs(trade.get("tradeValue", 0))
                total_qty += trade.get("filledQty", 0)

        if total_qty > 0:
            avg_price = total_value / total_qty
            print(f"Found avg trade price for order {order_id}: {avg_price:.2f}")
            return avg_price
        else:
            print(f"Could not find trade for order ID {order_id} in tradebook.")
            return None

    except Exception as e:
        print(f"An unexpected error occurred while fetching trade price: {e}")
        return None

# --- Main Bot Logic ---

def main():
    print("Starting Nifty 50 ORB Trading Bot...")

    access_token = get_access_token()
    if not access_token:
        return

    fyers = fyersModel.FyersModel(client_id=CLIENT_ID, is_async=False, token=access_token, log_path=".")
    print("Authentication successful.")

    while datetime.datetime.now().time() < datetime.time(9, 30):
        print("Waiting for market to establish opening range... (pre-9:30 AM)")
        time.sleep(20)

    opening_high, opening_low = get_opening_range(fyers)
    if opening_high is None or opening_low is None:
        print("Could not determine opening range. Exiting.")
        return

    print("Bot is now monitoring for breakout...")
    trade_executed = False
    while not trade_executed:
        if datetime.datetime.now().time() > datetime.time(15, 15):
            print("Market is closing soon. Stopping bot.")
            break

        ltp = get_ltp(fyers, INDEX_SYMBOL)
        if ltp is None:
            time.sleep(CHECK_INTERVAL_SECONDS)
            continue

        print(f"Current Nifty 50 LTP: {ltp} | High: {opening_high} | Low: {opening_low}")

        if ltp > opening_high:
            print(f"--- Breakout Detected! LTP {ltp} crossed High {opening_high} ---")
            trade_executed = True
            call_symbol, put_symbol = generate_option_symbols(ltp)

            print(f"Executing Bullish Strategy: Buy {call_symbol}, Sell {put_symbol}")
            buy_call_order = place_order(fyers, call_symbol, 1, LOT_SIZE)
            sell_put_order = place_order(fyers, put_symbol, -1, LOT_SIZE)

            # Place stop-loss orders
            if buy_call_order and buy_call_order.get("id"):
                buy_price = get_avg_trade_price(fyers, buy_call_order["id"])
                if buy_price:
                    sl_trigger = round(buy_price - STOP_LOSS_POINTS, 1)
                    place_sl_order(fyers, call_symbol, -1, LOT_SIZE, sl_trigger)

            if sell_put_order and sell_put_order.get("id"):
                sell_price = get_avg_trade_price(fyers, sell_put_order["id"])
                if sell_price:
                    sl_trigger = round(sell_price + STOP_LOSS_POINTS, 1)
                    place_sl_order(fyers, put_symbol, 1, LOT_SIZE, sl_trigger)


        elif ltp < opening_low:
            print(f"--- Breakout Detected! LTP {ltp} crossed Low {opening_low} ---")
            trade_executed = True
            call_symbol, put_symbol = generate_option_symbols(ltp)

            print(f"Executing Bearish Strategy: Buy {put_symbol}, Sell {call_symbol}")
            buy_put_order = place_order(fyers, put_symbol, 1, LOT_SIZE)
            sell_call_order = place_order(fyers, call_symbol, -1, LOT_SIZE)

            # Place stop-loss orders
            if buy_put_order and buy_put_order.get("id"):
                buy_price = get_avg_trade_price(fyers, buy_put_order["id"])
                if buy_price:
                    sl_trigger = round(buy_price - STOP_LOSS_POINTS, 1)
                    place_sl_order(fyers, put_symbol, -1, LOT_SIZE, sl_trigger)

            if sell_call_order and sell_call_order.get("id"):
                sell_price = get_avg_trade_price(fyers, sell_call_order["id"])
                if sell_price:
                    sl_trigger = round(sell_price + STOP_LOSS_POINTS, 1)
                    place_sl_order(fyers, call_symbol, 1, LOT_SIZE, sl_trigger)

        time.sleep(CHECK_INTERVAL_SECONDS)

    print("Bot has finished execution for the day.")


if __name__ == "__main__":
    main()