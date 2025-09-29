import webbrowser
from fyers_apiv3 import fyersModel

# --- Start of Configuration ---

# 1. Client ID and Secret Key
# Replace with your actual Client ID and Secret Key from the Fyers API dashboard.
# You can create an app and get these credentials here: https://myapi.fyers.in/dashboard/
client_id = "YOUR_CLIENT_ID"
secret_key = "YOUR_SECRET_KEY"

# 2. Redirect URI
# This should be the same Redirect URI you provided when creating your app on the Fyers dashboard.
redirect_uri = "YOUR_REDIRECT_URI"

# --- End of Configuration ---

# Do not change the following variables
grant_type = "authorization_code"
response_type = "code"

def get_access_token():
    """
    Generates an access token for the Fyers API.
    This function will open a browser window for you to log in.
    After successful login, you will be redirected to your redirect_uri with an auth_code in the URL.
    Copy the auth_code from the URL and paste it in the console.
    """
    session = fyersModel.SessionModel(
        client_id=client_id,
        secret_key=secret_key,
        redirect_uri=redirect_uri,
        response_type=response_type,
        grant_type=grant_type
    )

    # Generate the auth code URL
    auth_code_url = session.generate_authcode()
    print(f"Auth Code URL: {auth_code_url}")
    webbrowser.open(auth_code_url, new=1)

    # Prompt the user to enter the auth code
    auth_code = input("Please enter the auth_code from the redirected URL: ")
    session.set_token(auth_code)

    # Generate the access token
    response = session.generate_token()

    if response.get("access_token"):
        return response["access_token"]
    else:
        print("Failed to generate access token.")
        print(f"Response: {response}")
        return None

def get_open_positions(fyers):
    """
    Fetches and prints the current open positions with robust error handling.
    """
    try:
        positions_response = fyers.positions()

        # Check for a successful API response
        if positions_response.get("code") != 200:
            error_message = positions_response.get("message", "Unknown error")
            print(f"Error fetching positions: {error_message}")
            return

        # Safely access the list of positions
        all_positions = positions_response.get("netPositions")
        if all_positions is None:
            print("API response did not contain 'netPositions'.")
            return

        # Filter for positions with a non-zero net quantity
        open_positions = [p for p in all_positions if p.get("netQty") != 0]

        if not open_positions:
            print("No open positions found.")
            return

        print("\n--- Current Open Positions ---")
        for position in open_positions:
            symbol = position.get('symbol', 'N/A')
            quantity = position.get('netQty', 0)
            avg_price = position.get('avgPrice', 0)
            pnl = position.get('netPnl', 0)

            print(f"Symbol: {symbol}")
            print(f"  Quantity: {quantity}")
            print(f"  Average Price: {avg_price}")
            print(f"  Net P&L: {pnl}")
            print("-" * 20)

    except Exception as e:
        print(f"An unexpected error occurred: {e}")

def place_order(fyers, order_data):
    """
    Places a single order with the given data.
    """
    try:
        response = fyers.place_order(data=order_data)
        if response.get("code") == 200:
            print(f"Successfully placed order. Order ID: {response.get('id')}")
        else:
            print(f"Failed to place order: {response.get('message')}")
        return response
    except Exception as e:
        print(f"An unexpected error occurred while placing order: {e}")
        return None

if __name__ == "__main__":
    print("Connecting to Fyers API...")

    if client_id == "YOUR_CLIENT_ID" or secret_key == "YOUR_SECRET_KEY" or redirect_uri == "YOUR_REDIRECT_URI":
        print("\nERROR: Please fill in your API credentials in the script.")
        print("You need to replace 'YOUR_CLIENT_ID', 'YOUR_SECRET_KEY', and 'YOUR_REDIRECT_URI' with your actual credentials.")
    else:
        # Step 1: Get Access Token
        access_token = get_access_token()

        if access_token:
            print("\nSuccessfully generated access token!")

            # Initialize the FyersModel instance
            fyers = fyersModel.FyersModel(client_id=client_id, is_async=False, token=access_token, log_path=".")

            # Step 2: Get Open Positions
            get_open_positions(fyers)

            # --- Example of Placing an Order ---
            # Uncomment the following lines to place an order.
            # Make sure to set the correct symbol and other details.
            #
            # order_details = {
            #     "symbol": "NSE:SBIN-EQ",  # e.g., "NSE:SBIN-EQ"
            #     "qty": 1,
            #     "type": 2,  # 1 for Limit, 2 for Market
            #     "side": 1,  # 1 for Buy, -1 for Sell
            #     "productType": "INTRADAY",  # "INTRADAY", "CNC", "MARGIN", "CO"
            #     "limitPrice": 0,  # Required for Limit order, 0 for Market
            #     "stopPrice": 0,   # Required for Stoploss order, 0 for others
            #     "validity": "DAY",
            #     "disclosedQty": 0,
            #     "offlineOrder": False,
            # }
            # print("\n--- Placing Example Order ---")
            # place_order(fyers, order_details)