import os
import time
from binance.client import Client
from binance.exceptions import BinanceAPIException
from dotenv import load_dotenv
import math
from buy import log_buy_order_details, get_buy_price
from enums.buy_order_status import BuyOrderStatus

# Load API keys from .env
load_dotenv()
API_KEY = os.getenv("Testnet_API_Key")
SECRET_KEY = os.getenv("Testnet_Secret_Key")

# Initialize Binance client
client = Client(API_KEY, SECRET_KEY, testnet=True)

# Bot parameters
BASE_ASSET = "BTC"      # The asset being traded. This is the coin you buy and sell to generate profit.
QUOTE_ASSET = "USDT"    # The pricing asset. This is the currency you spend to buy the base asset and receive when selling it.
TRADE_SYMBOL = BASE_ASSET + QUOTE_ASSET # The market pair we trade on Binance (e.g., BTC + USDT = BTCUSDT).

SELL_MARGIN = 0.001  # 0.1% above buy price
TRADE_SIZE = 0.02  # 2% of balance per trade
PRICE_CHANGE_THRESHOLD = 0.003  # 0.3% price movement to rebuy

last_buy_price = None

# Get balance for the specified asset
def get_balance(asset):
    try:
        balance = float(client.get_asset_balance(asset=asset)["free"])
        return balance
    
    except BinanceAPIException as e:
        print(f"Error in get_balance(). Binance API error: {e}")
        return None

    except Exception as e:
        print(f"Error in get_balance(). Unexpected error: {e}")
        return None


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
            
    except BinanceAPIException as e:
        print(f"Error in get_min_trade_size(). Binance API error: {e}")
        return None, None
            
    except Exception as e:
        print(f"Error in get_min_trade_size(). Unexpected error: {e}")
        return None, None  # Default fallback
    

# Calculate trade size based on available USDT balance and Binance precision.
def get_amount_to_buy():
    try:
        balance = get_balance(QUOTE_ASSET)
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
        print(f"Error in get_amount_to_buy(). Unexpected error: {e}")
        return None

# Place a market buy order
def place_market_buy():
    """Place a market buy order if trade size meets minimum requirements."""

    quote_balance = get_balance(QUOTE_ASSET)
    base_balance = get_balance(BASE_ASSET)
    print(f'\nStarting buying process. Balance before buying: \n- {quote_balance} {QUOTE_ASSET} \n- {base_balance} {BASE_ASSET}')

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

        # Place a market buy order.
        # IMPORTANT: Market orders are "FILL OR KILL".
        # This means Binance will attempt to execute the order IMMEDIATELY at the best available price.
        # They usually fill completely for liquid trading pairs.
        # HOWEVER, if only a partial fill occurs, Binance WILL NOT try to fill the remaining quantity later.
        # Any unfilled portion is AUTOMATICALLY CANCELED. Check 'executedQty' to know how much was actually bought.
        order = client.order_market_buy(symbol=TRADE_SYMBOL, quantity=amount_to_buy)

        # Log the order details for this buy
        log_buy_order_details(order)

        # Get balance again to see balance after buying
        quote_balance = get_balance(QUOTE_ASSET)
        base_balance = get_balance(BASE_ASSET) 
        print(f'Balance after buying: \n- {quote_balance} {QUOTE_ASSET} \n- {base_balance} {BASE_ASSET}\n')

        order_status = BuyOrderStatus(order['status'])
        executed_qty = float(order.get('executedQty', 0))

        # Check the status of the buy order and handle accordingly.
        order_status = BuyOrderStatus(order['status'])
        requested_qty = float(order.get('origQty', 0))   # Original quantity requested
        executed_qty = float(order.get('executedQty', 0))  # Actual quantity bought

        if order_status == BuyOrderStatus.FILLED:
            print(f"Buy order fully executed. Bought {executed_qty} {TRADE_SYMBOL.split('USDT')[0]} successfully (requested {requested_qty}).")
            last_buy_price = get_buy_price(order)
            print(f"Last buy price updated to: {last_buy_price:.2f}")
            return last_buy_price, executed_qty

        elif order_status == BuyOrderStatus.PARTIALLY_FILLED:
            print(f"Buy order partially executed. Bought {executed_qty} {TRADE_SYMBOL.split('USDT')[0]} of requested {requested_qty}.")
            last_buy_price = get_buy_price(order)
            print(f"Last buy price updated to: {last_buy_price:.2f}")
            return last_buy_price, executed_qty

        else:
            print(f"Buy order failed or was rejected. Status: {order_status}")
            return None

    except BinanceAPIException as e:
        print(f"Error in place_market_buy(). Binance API error: {e}")
        return None
    
    except Exception as e:
        print(f"Error in place_market_buy(). Unexpected error: {e}")
        return None


# Place a limit sell order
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
    print('Last buy price:', last_buy_price)
    while True:
        try:
            current_price = get_price()
            print('Current price:', current_price)

            # This should happen ONLY when we start the bot. If it happens in another moment is probably a bug.
            if last_buy_price is None: 
                print('There is no last buy price, so we will buy at the current price.')
                last_buy_price, bought_amount = place_market_buy() 
                
                # If there is a last_buy_price and a bought_amount means that the buy order was successfully executed.
                # So now we can place a sell order to sell what we bought for a higher price.
                if last_buy_price and bought_amount:
                    print('last_buy_price', last_buy_price)
                    print('bought_amount', bought_amount) 

                    place_limit_sell(last_buy_price, bought_amount)
                
                continue

            price_change = abs(current_price - last_buy_price) / last_buy_price

            if price_change >= PRICE_CHANGE_THRESHOLD:
                last_buy_price = place_market_buy()
                if last_buy_price:
                    place_limit_sell(last_buy_price, bought_amount)

            time.sleep(5)  # Avoid hitting rate limits
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(10)

if __name__ == "__main__":
    trade_loop()

