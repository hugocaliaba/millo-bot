import os
import time
from binance.client import Client
from binance.exceptions import BinanceAPIException
from dotenv import load_dotenv
import math
from buy import log_buy_order_status
from enums.buy_order_status import BuyOrderStatus
from decimal import Decimal
from binance_format import format_quantity, format_price


# Load API keys from .env
load_dotenv()
API_KEY = os.getenv("Testnet_API_Key")
SECRET_KEY = os.getenv("Testnet_Secret_Key")

# Initialize Binance client
client = Client(API_KEY, SECRET_KEY, testnet=True)

# Bot parameters
BASE_ASSET = "BTC"  # The asset being traded. This is the coin you buy and sell to generate profit.
QUOTE_ASSET = "USDT"    # The pricing asset. This is the currency you spend to buy the base asset and receive when selling it.
TRADE_SYMBOL = BASE_ASSET + QUOTE_ASSET    # The market pair we trade on Binance (e.g., BTC + USDT = BTCUSDT).

SELL_MARGIN = 0.001  # 0.1% above buy price
TRADE_SIZE = 0.02  # 2% of balance per trade
PRICE_CHANGE_THRESHOLD = 0.003  # 0.3% price movement to rebuy

last_buy_price = None

def cancel_order(order_id, retries=3, delay=1):
    for attempt in range(1, retries + 1):
        try:
            print(f"Cancel attempt {attempt}/{retries}...")
            response = client.cancel_order(symbol=TRADE_SYMBOL, orderId=order_id)
            print(f"Order {order_id} canceled successfully.")
            return response

        except Exception as e:
            print(f"Error in cancel_order(). Unexpected error: {e}")

            if attempt < retries:
                print(f"Retrying in {delay}s...")
                time.sleep(delay)
            else:
                print("Error in cancel_order(). Max retries reached. Cancel failed.")
                return None


def get_filters(symbol):
    try:
        info = client.get_symbol_info(symbol)

        price_filter    = next(f for f in info["filters"] if f["filterType"] == "PRICE_FILTER")
        lot_size_filter = next(f for f in info["filters"] if f["filterType"] == "LOT_SIZE")

        return {
            "tickSize":     Decimal(price_filter["tickSize"]),
            "stepSize":     Decimal(lot_size_filter["stepSize"]),
            "minQty":       Decimal(lot_size_filter["minQty"]),
        }
    
    except BinanceAPIException as e:
        print(f"Error in get_filters(). Binance API error: {e}")
    
    except Exception as e:
        print(f"Error in get_filters(). Unexpected error: {e}")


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
    

def get_quantity_to_buy():
    try:
        # Get balance in quote asset (e.g., USDT)
        balance = get_balance(QUOTE_ASSET)
        if balance is None:
            return None

        # Calculate theoretical amount based on balance allocation
        price = get_price()
        raw_amount = (balance * TRADE_SIZE) / price

        # Load Binance Lot Size filters
        filters = get_filters(TRADE_SYMBOL)
        step_size = filters["stepSize"]
        min_qty = filters["minQty"]

        # Format quantity to Binance-valid decimal string
        amount = format_quantity(raw_amount, step_size)

        # Convert to Decimal for numeric comparison
        amount_dec = Decimal(amount)

        # Check if value is above minimum quantity
        if amount_dec < min_qty:
            print(f"[get_quantity_to_buy] Amount {amount_dec} < minQty {min_qty}. Skipping.")
            return None
        
        return amount_dec

    except Exception as e:
        print(f"Error in get_quantity_to_buy(). Unexpected error: {e}")
        return None


def place_limit_buy():
    global last_buy_price

    try:
        quote_balance = get_balance(QUOTE_ASSET)
        base_balance = get_balance(BASE_ASSET)

        print(f'\nStarting buying process.'
              f'\nBalance before buying:'
              f'\n- {quote_balance} {QUOTE_ASSET}'
              f'\n- {base_balance} {BASE_ASSET}')

        # Determine buy quantity
        quantity_to_buy = get_quantity_to_buy()
        if quantity_to_buy is None or quantity_to_buy <= 0:
            print("Invalid trade size. Skipping buy order.")
            return None

        # Get best BID to place maker order
        orderbook = client.get_order_book(symbol=TRADE_SYMBOL)
        best_bid = float(orderbook["bids"][0][0])
        raw_limit_price = best_bid * 0.9999999999999999999 # <-- # Slightly below best bid to ensure the order is not filled inmediately as a taker.

        # Fetch binance filters
        filters = get_filters(TRADE_SYMBOL)
        tick_size = filters["tickSize"]
        step_size = filters["stepSize"]

        # Format quantity & price
        quantity = format_quantity(quantity_to_buy, step_size)
        limit_price = format_price(raw_limit_price, tick_size)

        print(
            f"\n===== PLACING BUY ORDER: =====\n"
            f"Symbol: {TRADE_SYMBOL}\n"
            f"Price: {limit_price} {QUOTE_ASSET} (Best bid: {best_bid})\n"
            f"Quantity: {quantity} {BASE_ASSET}\n"
            f"===================================="
        )

        # PLACE LIMIT MAKER ORDER
        order = client.create_order(
            symbol=TRADE_SYMBOL,
            side="BUY",
            type="LIMIT_MAKER", # <-- Automatically canceled if it would fill immediately as a taker. This prevents taker fees.
            quantity=quantity,
            price=limit_price
        )

        order_id = order["orderId"]

        print(
            f"\n===== BUY ORDER PLACED: =====\n"
            f"- Order ID: {order_id}\n"
            f"===================================="
        )

        # Wait for fills
        print("\nWaiting for limit maker buy order to fill...")

        max_wait_seconds = 45
        poll_interval = 2 # every 2 seconds
        waited = 0

        executed_qty = 0.0
        requested_qty = 0.0
        order_status = None

        while waited < max_wait_seconds:

            order_data = client.get_order(symbol=TRADE_SYMBOL, orderId=order_id)

            print(f"\n===== STATUS OF BUY ORDER {order_id}: =====")
            log_buy_order_status(order_data)
            
            executed_qty = float(order_data.get('executedQty', 0)) # Actual quantity bought
            requested_qty = float(order_data.get('origQty', 0)) # Original quantity requested
            order_status = order_data["status"]

            if order_status == BuyOrderStatus.FILLED.value:
                print(f"\nBUY ORDER {order_data['orderId']} FILLED. \nBought: {executed_qty} {QUOTE_ASSET} (requested: {requested_qty})")
                break

            if order_status  == BuyOrderStatus.PARTIALLY_FILLED.value:
                print(f"\nBUY ORDER {order_data['orderId']} PARTIALLY FILLED. \nBought: {executed_qty} {QUOTE_ASSET} (requested: {requested_qty})")

            # LIMIT_MAKER orders are either:
            # - accepted and sit until filled
            # - immediately rejected if would take liquidity (if it is rejected could be because of this).
            if order_status == BuyOrderStatus.REJECTED.value or order_status == BuyOrderStatus.EXPIRED.value or order_status == BuyOrderStatus.CANCELED.value:
                print(f"\nBUY ORDER {order_data['orderId']} {order_status}. \nOrder full information: {order_data}")
                return None

            time.sleep(poll_interval)
            waited += poll_interval
        
        # Handle when order is not fully filled within timeout
        if order_status != BuyOrderStatus.FILLED.value:
            print("\nOrder not filled within timeout. Canceling order...")
            cancel_response = cancel_order(order_id)

            # Get final executed quantity from cancel response (more reliable)
            final_executed = float(cancel_response.get("executedQty", executed_qty))

            print(f"\nFinal executed amount (after cancel): {final_executed} {QUOTE_ASSET} (requested: {requested_qty})")

            # If partially filled, return partial qty instead of None
            if final_executed > 0:
                print("Returning partially filled amount.")
                return final_executed

            # Completely unfilled
            return None
        
        # Update balance & last buy price
        quote_balance = get_balance(QUOTE_ASSET)
        base_balance = get_balance(BASE_ASSET)
        print(f'\nBalance after buying: '
              f'\n- {quote_balance} {QUOTE_ASSET} '
              f'\n- {base_balance} {BASE_ASSET}\n')

        last_buy_price = limit_price
        print(f"Last buy price updated to: {last_buy_price}")

        return executed_qty

    except BinanceAPIException as e:
        print(f"Error in place_limit_buy(). Binance API error: {e}")
        return None

    except Exception as e:
        print(f"Error in place_limit_buy(). Unexpected error: {e}")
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
                quantity_bought = place_limit_buy()
                print(f'Quantity bought: {quantity_bought} {BASE_ASSET}')
                
                # If there is a quantity_bought means that the buy order was successfully executed.
                # So now we can place a sell order to sell what we bought for a higher price.
                if quantity_bought:
                    place_limit_sell(quantity_bought)
                
                continue # Skip the rest of the current iteration and jump to the next iteration.

            price_change = abs(current_price - last_buy_price) / last_buy_price

            if price_change >= PRICE_CHANGE_THRESHOLD:
                quantity_bought = place_limit_buy()
                if last_buy_price:
                    place_limit_sell(quantity_bought)

            time.sleep(5)  # Avoid hitting rate limits
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(10)

if __name__ == "__main__":
    trade_loop()

