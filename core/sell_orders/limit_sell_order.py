import time
from binance.exceptions import BinanceAPIException
from bot_config import SELL_MARGIN, TRADE_SYMBOL, BASE_ASSET, QUOTE_ASSET
from utils.format.binance_format import get_filters, format_price, format_quantity
from core.shared.balance import get_balance
from core.shared.orders import get_max_open_orders, cancel_order
from core.shared.price import get_price
from logger_config import get_logger

log = get_logger()


# Place a limit sell order with retry mechanism
def place_limit_sell(client, quantity_to_sell, last_buy_price, buy_order_id):

    max_retries=3
    retry_delay=2
    attempt = 0

    while attempt < max_retries:
        try:
            base_balance = get_balance(client, BASE_ASSET)
            quote_balance = get_balance(client, QUOTE_ASSET)

            log.info(
                f'Starting selling process for buy order {buy_order_id}.'
                f'\nBalance before placing sell order:'
                f'\n- {base_balance} {BASE_ASSET}'
                f'\n- {quote_balance} {QUOTE_ASSET}\n'
            )

            # Calculate desired sell price
            raw_sell_price = last_buy_price + SELL_MARGIN

            # Format quantity and price 
            filters = get_filters(client, TRADE_SYMBOL)
            step_size = filters["stepSize"]
            tick_size = filters["tickSize"] 

            formatted_quantity = format_quantity(quantity_to_sell, step_size)
            formatted_price = format_price(raw_sell_price, tick_size)

            log.info(
                f"\n===== PLACING SELL ORDER: =====\n"
                f"Symbol: {TRADE_SYMBOL}\n"
                f"Price: {formatted_price} {QUOTE_ASSET}\n"
                f"Quantity: {formatted_quantity} {BASE_ASSET}\n"
                f"====================================\n"
            )

            # Ensure we do not exceed Binance's max open orders limit before placing a new sell order.
            # If the limit would be exceeded, cancel the existing sell order that is farthest from the current price
            # to free up a slot for the new order.
            ensure_order_slot_available(client)

            order = client.create_order(
                symbol=TRADE_SYMBOL,
                side="SELL",
                type="LIMIT_MAKER",
                quantity=formatted_quantity,
                price=formatted_price
            )

            order_id = order["orderId"]
            log.info(
                f"\n===== SELL ORDER PLACED: =====\n"
                f"- Order ID: {order_id}\n"
                f"====================================\n"
            )

            # Get balance again to see the changes after executing the sell order
            base_balance = get_balance(client, BASE_ASSET)
            quote_balance = get_balance(client, QUOTE_ASSET)
            log.info(
                f'Balance after placing sell order:'
                f'\n- {base_balance} {BASE_ASSET}'
                f'\n- {quote_balance} {QUOTE_ASSET}\n'
            )

            # If order placed successfully, exit loop
            return

        except BinanceAPIException as e:
            attempt += 1
            log.error(f"[place_limit_sell] Error: Attempt {attempt} failed with BinanceAPIException: {e}\n")
        except Exception as e:
            attempt += 1
            log.error(f"[place_limit_sell] Error: Attempt {attempt} failed with unexpected error: {e}\n")

        if attempt < max_retries:
            log.warning(f"[place_limit_sell] Retrying in {retry_delay} seconds...\n")
            time.sleep(retry_delay)
        else:
            log.error(
                f"[place_limit_sell] Error: Maximum retry attempts reached.\n"
                f"Placing sell order for buy order {buy_order_id} failed.\n"
            )


# Frees up an order slot if placing a new order would exceed Binance's open order limit
def ensure_order_slot_available(client):

    # Get current open orders
    open_orders = client.get_open_orders(symbol=TRADE_SYMBOL)
    current_open_count = len(open_orders)

    # Get max open orders from exchange info
    max_open_orders = get_max_open_orders(client)

    # Safety fallback if filter missing
    if not max_open_orders:
        log.error("[ensure_order_slot_available] Error: Unable to get max_open_orders from Binance, so we can't check max orders limit.\n")
        return

    # If placing a new order would exceed the limit → free a slot
    if current_open_count + 1 > max_open_orders:

        log.warning(f"[ensure_order_slot_available] Warning: Open order limit reached ({current_open_count}/{max_open_orders}).\n")
        log.warning("A sell order must be canceled before placing a new one.\n")

        # Fetch current market price to measure distance
        current_price = get_price(client)

        # Filter only SELL limit(-like) orders
        open_sell_orders = [
            o for o in open_orders 
            if o["side"] == "SELL" and o["type"] in ("LIMIT", "LIMIT_MAKER", "STOP_LOSS_LIMIT", "TAKE_PROFIT_LIMIT")
        ]

        if not open_sell_orders:
            log.error("[ensure_order_slot_available] Error: Open-order limit reached but no sell orders available to cancel.\n")
            return

        # Select the sell order farthest from the current price
        def distance_from_current(o):
            return abs(float(o["price"]) - current_price)

        order_to_cancel = max(open_sell_orders, key=distance_from_current)

        log.info(
            f"[ensure_order_slot_available] Cancelling sell order {order_to_cancel['orderId']}\n"
            f"with price {order_to_cancel['price']} (farthest from current price {current_price})"
        )
        
        # Cancel the selected order
        cancel_order(client, order_to_cancel["orderId"])
        log.info("[ensure_order_slot_available] ✔ Sell order canceled. Slot freed.\n")
