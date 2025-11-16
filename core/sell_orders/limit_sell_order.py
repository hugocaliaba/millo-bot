import time
from binance.exceptions import BinanceAPIException
from bot_config import SELL_MARGIN, TRADE_SYMBOL, BASE_ASSET, QUOTE_ASSET
from utils.format.binance_format import get_filters, format_price, format_quantity
from core.shared.balance import get_balance

# Place a limit sell order with retry mechanism
def place_limit_sell(client, quantity_to_sell, last_buy_price, buy_order_id):

    max_retries=3
    retry_delay=2
    attempt = 0

    while attempt < max_retries:
        try:
            base_balance = get_balance(client, BASE_ASSET)
            quote_balance = get_balance(client, QUOTE_ASSET)

            print(
                f'\nStarting selling process for buy order {buy_order_id}.'
                f'\nBalance before placing sell order:'
                f'\n- {base_balance} {BASE_ASSET}'
                f'\n- {quote_balance} {QUOTE_ASSET}'
            )

            # Calculate desired sell price
            raw_sell_price = last_buy_price * (1 + SELL_MARGIN)    

            # Format quantity and price 
            filters = get_filters(client, TRADE_SYMBOL)
            step_size = filters["stepSize"]
            tick_size = filters["tickSize"] 

            formatted_quantity = format_quantity(quantity_to_sell, step_size)
            formatted_price = format_price(raw_sell_price, tick_size)

            print(
                f"\n===== PLACING SELL ORDER: =====\n"
                f"Symbol: {TRADE_SYMBOL}\n"
                f"Price: {formatted_price} {QUOTE_ASSET}\n"
                f"Quantity: {formatted_quantity} {BASE_ASSET}\n"
                f"===================================="
            )

            # TODO: CHECK IF WE ARE GOING TO HIT MAX ORDERS LIMIT BEFORE PUTTING A NEW ONE.
            # IF SO, CANCEL THE SELL ORDER WITH THE FAREST PRICE FROM THE CURRENT PRICE, AND THEN PLACE THE NEW ONE.

            order = client.create_order(
                symbol=TRADE_SYMBOL,
                side="SELL",
                type="LIMIT_MAKER",
                quantity=formatted_quantity,
                price=formatted_price
            )

            order_id = order["orderId"]
            print(
                f"\n===== SELL ORDER PLACED: =====\n"
                f"- Order ID: {order_id}\n"
                f"===================================="
            )

            print("\nCheck Binance directly to track sell order completion.")

            # Get balance again to see the changes after executing the sell order
            base_balance = get_balance(client, BASE_ASSET)
            quote_balance = get_balance(client, QUOTE_ASSET)
            print(
                f'\nBalance after placing sell order:'
                f'\n- {base_balance} {BASE_ASSET}'
                f'\n- {quote_balance} {QUOTE_ASSET}'
            )

            # If order placed successfully, exit loop
            return

        except BinanceAPIException as e:
            attempt += 1
            print(f"\n[place_limit_sell] Attempt {attempt} failed with BinanceAPIException: {e}")
        except Exception as e:
            attempt += 1
            print(f"\n[place_limit_sell] Attempt {attempt} failed with unexpected error: {e}")

        if attempt < max_retries:
            print(f"\n[place_limit_sell] Retrying in {retry_delay} seconds...\n")
            time.sleep(retry_delay)
        else:
            print(
                f"\n[place_limit_sell] Maximum retry attempts reached."
                f"\n Placing sell order for buy order {buy_order_id} failed."
            )
