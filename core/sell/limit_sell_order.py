from bot_config import SELL_MARGIN, TRADE_SYMBOL, QUOTE_ASSET, BASE_ASSET
from binance.exceptions import BinanceAPIException
from utils.format.binance_format import get_filters, format_price, format_quantity
from core.shared.orders import get_max_open_orders, cancel_order
from core.shared.price import get_price
from core.shared.balance import get_balance
from decimal import Decimal
from logger_config import get_logger
import asyncio
import json
import os

log = get_logger()

CANCELLED_ORDERS_FILE = "cancelled_sell_orders.json" # Archivo donde persistimos las ordenes de venta canceladas.
cancelled_sell_orders = [] # Almacenamiento en memoria (RAM) de las ordenes de venta canceladas.


# Place a limit sell order
async def place_limit_sell(client, buy_quantity, last_buy_price, buy_order_id):

    max_retries=3
    retry_delay=2
    attempt = 0

    while attempt < max_retries:
        try:

            base_balance = await get_balance(client, BASE_ASSET)
            quote_balance = await get_balance(client, QUOTE_ASSET)

            log.info(f'Starting selling process. Balance before placing sell order: {base_balance} {BASE_ASSET} and {quote_balance} {QUOTE_ASSET}')
            log.info(f'We will sell what we bought in Buy Order {buy_order_id}')

            # Calculate desired sell price
            raw_sell_price = last_buy_price + Decimal(str(SELL_MARGIN))

            # Format quantity and price 
            filters = await get_filters(client, TRADE_SYMBOL)
            step_size = filters["stepSize"]
            tick_size = filters["tickSize"] 

            formatted_quantity = await format_quantity(buy_quantity, step_size)
            formatted_price = await format_price(raw_sell_price, tick_size)
            
            # Ensure we do not exceed Binance's max open orders limit before placing a new sell order.
            # If the limit would be exceeded, cancel the existing sell order that is farthest from the current price
            # to free up a slot for the new order.
            await ensure_order_slot_available(client)

            log.info(f"[REQUEST TO API] PLACING SELL ORDER. Price: {formatted_price} Quantity: {formatted_quantity} ")

            # PLACE LIMIT MAKER SELL ORDER
            order = await client.create_order(
                symbol=TRADE_SYMBOL,
                side="SELL",
                type="LIMIT_MAKER",
                quantity=formatted_quantity,
                price=formatted_price,
                newClientOrderId=buy_order_id
            )

            log.info(f"[REQUEST RESPONSE] SELL order placed. ID: {order.get('orderId', 'N/A')}")

            # Get balance again to see the changes after executing the sell order
            base_balance = await get_balance(client, BASE_ASSET)
            quote_balance = await get_balance(client, QUOTE_ASSET)
            log.info(f'Balance after placing sell order: {base_balance} {BASE_ASSET} {quote_balance} {QUOTE_ASSET}')

            # If order placed successfully, exit loop
            return

        except BinanceAPIException as e:
            attempt += 1
            log.error(f"[place_limit_sell] Error: Attempt {attempt} failed with BinanceAPIException: {e}")

        except Exception as e:
            attempt += 1
            log.error(f"[place_limit_sell] Error: Attempt {attempt} failed with unexpected error: {e}")

        if attempt < max_retries:
            log.warning(f"[place_limit_sell] Retrying in {retry_delay} seconds...")
            await asyncio.sleep(retry_delay)

        else:
            log.error(
                f"[place_limit_sell] Error: Maximum retry attempts reached."
                f"Placing sell order for buy order {buy_order_id} failed."
            )


# Frees up an order slot if placing a new order would exceed Binance's open order limit
async def ensure_order_slot_available(client):

    try:
        # Get current open orders
        open_orders = await client.get_open_orders(symbol=TRADE_SYMBOL)
        current_open_count = len(open_orders)

        # Get max open orders from exchange info
        max_open_orders = await get_max_open_orders(client)

        # Safety fallback if filter missing
        if not max_open_orders:
            log.error("[ensure_order_slot_available] Error: Unable to get max_open_orders from Binance, so we can't check max orders limit.")
            return

        # If placing a new order would exceed the limit → free a slot
        if current_open_count + 1 > max_open_orders:

            log.warning(f"[ensure_order_slot_available] Warning: Open order limit reached ({current_open_count}/{max_open_orders}).")
            log.warning("A sell order must be canceled before placing a new one.")

            # Fetch current market price to measure distance
            current_price = await get_price(client)

            # Filter only SELL limit(-like) orders
            open_sell_orders = [
                o for o in open_orders 
                if o["side"] == "SELL" and o["type"] in ("LIMIT", "LIMIT_MAKER", "STOP_LOSS_LIMIT", "TAKE_PROFIT_LIMIT")
            ]

            if not open_sell_orders:
                log.error("[ensure_order_slot_available] Error: Open-order limit reached but no sell orders available to cancel.")
                return

            # Select the sell order farthest from the current price
            def distance_from_current(o):
                return abs(float(o["price"]) - current_price)

            order_to_cancel = max(open_sell_orders, key=distance_from_current)

            log.info(
                f"[ensure_order_slot_available] Cancelling sell order {order_to_cancel['orderId']}"
                f"with price {order_to_cancel['price']} (farthest from current price {current_price})"
            )
            
            # Cancel the selected order
            await cancel_order(client, order_to_cancel["orderId"])
            log.info(f"[ensure_order_slot_available] ✔ Sell order {order_to_cancel['orderId']} canceled. Slot freed.")

            cancelled_sell_orders.append({
                "orderId": order_to_cancel["orderId"],
                "price": Decimal(order_to_cancel["price"]),
                "quantity": Decimal(order_to_cancel["origQty"]),
                "original_buy_order_id": order_to_cancel.get("clientOrderId", None)
            })

            save_cancelled_orders_to_file()
            log.info(f"[ensure_order_slot_available] ✔ Sell order {order_to_cancel['orderId']} saved.")

    except BinanceAPIException as e:
        log.error(f"[ensure_order_slot_available] BinanceAPIException: {e}")
        
    except Exception as e:
        log.error(f"[ensure_order_slot_available] Unexpected error:: {e}")


async def restore_cancelled_sell_orders(client, current_price: Decimal):
    """
    Revisa si alguna orden SELL cancelada debe recolocarse porque el precio
    actual del mercado está suficientemente cerca de su precio original
    usando SELL_MARGIN como diferencia máxima en USDT.
    """

    if not cancelled_sell_orders:
        return

    for order in list(cancelled_sell_orders):
        try:
            target_price = order["price"]
            diff = target_price - current_price

            # ─────────────────────────────────────────────────────────────
            # REPLACE CONDITIONS:
            #
            # 1. If current price >= target price:
            #       - Market reached or exceeded the sell price → replace
            #
            # 2. If current price < target price:
            #       - Replace when price is approaching within SELL_MARGIN
            # ─────────────────────────────────────────────────────────────

            should_replace = False

            if current_price >= target_price:
                should_replace = True

            elif diff <= Decimal(str(SELL_MARGIN)):
                # Price is below target BUT close enough
                should_replace = True

            if should_replace:
                log.info(
                    f"[RESTORE SELL] Current price {current_price} is close/exceeds target "
                    f"{target_price}. Restoring cancelled sell order {order['orderId']}..."
                )

                await place_limit_sell(
                    client=client,
                    buy_quantity=order["quantity"],
                    last_buy_price=target_price - Decimal(str(SELL_MARGIN)),
                    buy_order_id=order.get("original_buy_order_id")
                )

                cancelled_sell_orders.remove(order)
                save_cancelled_orders_to_file()

                log.info("[RESTORE SELL] Sell order created and removed from cancelled list.")

        except Exception as e:
            log.error(f"[RESTORE SELL] Error restoring cancelled sell order {order['orderId']}: {e}")



def save_cancelled_orders_to_file():
    try:
        with open(CANCELLED_ORDERS_FILE, "w") as f:
            json.dump(cancelled_sell_orders, f, default=decimal_to_str, indent=4)
    except Exception as e:
        log.error(f"[save_cancelled_orders_to_file] Error saving file: {e}")


def load_cancelled_orders_from_file():
    global cancelled_sell_orders
    
    if not os.path.exists(CANCELLED_ORDERS_FILE):
        return

    try:
        with open(CANCELLED_ORDERS_FILE, "r") as f:
            data = json.load(f)

        # Convertir str → Decimal
        for order in data:
            order["price"] = Decimal(order["price"])
            order["quantity"] = Decimal(order["quantity"])

        cancelled_sell_orders = data

        log.info(f"[load_cancelled_orders_from_file] Loaded {len(cancelled_sell_orders)} cancelled orders.")
    except Exception as e:
        log.error(f"[load_cancelled_orders_from_file] Error loading file: {e}")


def decimal_to_str(obj):
    if isinstance(obj, Decimal):
        return str(obj)
    raise TypeError(f"Type not serializable: {type(obj)}")
