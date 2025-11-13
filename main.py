import os
import time
from binance.client import Client
from binance.exceptions import BinanceAPIException
from dotenv import load_dotenv
import math
from buy import log_buy_order_details

# Load API keys from .env
load_dotenv()
API_KEY = os.getenv("Testnet_API_Key")
SECRET_KEY = os.getenv("Testnet_Secret_Key")

# Initialize Binance client
client = Client(API_KEY, SECRET_KEY, testnet=True)

# Bot parameters
BALANCE_SYMBOL = "USDT" # The coin of the account balance
TRADE_SYMBOL = "BTCUSDT" 
SELL_MARGIN = 0.001  # 0.1% above buy price
TRADE_SIZE = 0.02  # 2% of balance per trade
PRICE_CHANGE_THRESHOLD = 0.003  # 0.3% price movement to rebuy

last_buy_price = None

# Get current account balance
def get_balance():
    balance = float(client.get_asset_balance(asset=BALANCE_SYMBOL)["free"])
    return balance

# Get current market price
def get_price():
    ticker = client.get_symbol_ticker(symbol=TRADE_SYMBOL)
    return float(ticker["price"])

# Fetch the minimum trade size and step size for the trading pair.
def get_min_trade_size():
    try:
        info = client.get_symbol_info(TRADE_SYMBOL)
        for f in info["filters"]:
            if f["filterType"] == "LOT_SIZE":
                return float(f["minQty"]), float(f["stepSize"])
    except Exception as e:
        print(f"Error fetching min trade size: {e}")
    return None, None  # Default fallback

# Calculate trade size based on available USDT balance and Binance precision.
def get_amount_to_buy():
    try:
        balance = get_balance()
        amount_to_buy = (balance * TRADE_SIZE) / get_price()

        # Get min trade size and step size
        _, step_size = get_min_trade_size()
        
        if step_size:
            # Calculate the number of decimal places in step_size
            step_size_decimals = abs(int(math.log10(step_size)))

            # Round trade_size to the allowed decimal places
            amount_to_buy = round(math.floor(amount_to_buy / step_size) * step_size, step_size_decimals)

        return amount_to_buy
    except Exception as e:
        print(f"Error fetching trade size: {e}")
    return None


def place_market_buy():
    """Place a market buy order if trade size meets minimum requirements."""

    balance = get_balance()
    print(f'Starting buying process. Balance before buying is: {balance} {BALANCE_SYMBOL}')
    global last_buy_price

    try:
        amount_to_buy = get_amount_to_buy()
        min_trade_size, _ = get_min_trade_size()  # Unpack minQty and stepSize

        if amount_to_buy is None or amount_to_buy <= 0:
            print("Invalid trade size. Skipping buy order.")
            return None

        if min_trade_size is None:
            print("Failed to fetch minimum trade size. Order will not be placed.")
            return None

        if amount_to_buy < min_trade_size:
            print(f"Amount to buy {amount_to_buy} is below min required {min_trade_size}. Order skipped.")
            return None

        # Place market BUY order
        order = client.order_market_buy(symbol=TRADE_SYMBOL, quantity=amount_to_buy)

        # Log the order details for this buy
        log_buy_order_details(order)

        # Get balance again to see balance after buying
        balance = get_balance() 
        print(f'Balance after buying is: {balance} {BALANCE_SYMBOL}')

        last_buy_price = get_price()
        return last_buy_price

    except BinanceAPIException as e:
        print(f"Binance API error placing buy order: {e}")
    except Exception as e:
        print(f"Unexpected error placing buy order: {e}")

    return None
    
# Place a limit sell order slightly above the buy price
def place_limit_sell(buy_price, trade_size):
    sell_price = round(buy_price * (1 + SELL_MARGIN), 2)
    try:
        order = client.order_limit_sell(
            symbol=TRADE_SYMBOL, quantity=trade_size, price=str(sell_price), timeInForce="GTC"
        )
        print(f"Placed sell order for {trade_size} BTC at: {sell_price}")
    except BinanceAPIException as e:
        print(f"Error placing sell order: {e}")

# Main trading loop
def trade_loop():
    global last_buy_price
    print('last_buy_price:', last_buy_price)
    while True:
        try:
            current_price = get_price()
            print('current price:', current_price)

            if last_buy_price is None:
                print('There is no last buy price, so we will buy at the current price.')
                last_buy_price = place_market_buy()
                if last_buy_price:
                    place_limit_sell(last_buy_price, get_amount_to_buy())
                continue

            price_change = abs(current_price - last_buy_price) / last_buy_price

            if price_change >= PRICE_CHANGE_THRESHOLD:
                last_buy_price = place_market_buy()
                if last_buy_price:
                    place_limit_sell(last_buy_price, get_amount_to_buy())

            time.sleep(5)  # Avoid hitting rate limits
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(10)

if __name__ == "__main__":
    trade_loop()

