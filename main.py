import os
import time
from binance.client import Client
from binance.exceptions import BinanceAPIException
from dotenv import load_dotenv
import math


# Load API keys from .env
load_dotenv()
API_KEY = os.getenv("Testnet_API_Key")
SECRET_KEY = os.getenv("Testnet_Secret_Key")

# Initialize Binance client
client = Client(API_KEY, SECRET_KEY, testnet=True)

# Bot parameters
TRADE_SYMBOL = "BTCUSDT"
SELL_MARGIN = 0.005  # 0.5% above buy price
TRADE_SIZE = 0.02  # 2% of balance per trade
PRICE_CHANGE_THRESHOLD = 0.003  # 0.3% price movement to rebuy
last_buy_price = None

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
def get_trade_size():
    try:
        balance = float(client.get_asset_balance(asset="USDT")["free"])
        trade_size = (balance * TRADE_SIZE) / get_price()

        # Get min trade size and step size
        _, step_size = get_min_trade_size()
        
        if step_size:
            # Calculate the number of decimal places in step_size
            step_size_decimals = abs(int(math.log10(step_size)))

            # Round trade_size to the allowed decimal places
            trade_size = round(math.floor(trade_size / step_size) * step_size, step_size_decimals)

        return trade_size
    except Exception as e:
        print(f"Error fetching trade size: {e}")
    return None

# Calculate trade size based on account balance

# Place a market buy order
def place_market_buy():
    """Place a market buy order if trade size meets minimum requirements."""
    global last_buy_price

    try:
        trade_size = get_trade_size()
        min_trade_size, _ = get_min_trade_size()  # Unpack minQty and stepSize

        print(f"Trade size: {trade_size}, Min trade size: {min_trade_size}")

        if trade_size is None or trade_size <= 0:
            print("Invalid trade size. Skipping buy order.")
            return None

        if min_trade_size is None:
            print("Failed to fetch minimum trade size. Order will not be placed.")
            return None

        if trade_size < min_trade_size:
            print(f"Trade size {trade_size} is below min required {min_trade_size}. Order skipped.")
            return None

        # Execute market buy order
        order = client.order_market_buy(symbol=TRADE_SYMBOL, quantity=trade_size)
        last_buy_price = get_price()

        print(f"Bought {trade_size} {TRADE_SYMBOL} at {last_buy_price}")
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
                print('attempting initial buy...')
                last_buy_price = place_market_buy()
                if last_buy_price:
                    place_limit_sell(last_buy_price, get_trade_size())
                continue

            price_change = abs(current_price - last_buy_price) / last_buy_price

            if price_change >= PRICE_CHANGE_THRESHOLD:
                last_buy_price = place_market_buy()
                if last_buy_price:
                    place_limit_sell(last_buy_price, get_trade_size())

            time.sleep(5)  # Avoid hitting rate limits
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(10)

if __name__ == "__main__":
    trade_loop()

