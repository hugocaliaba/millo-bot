from bot_config import SELL_MARGIN, TRADE_SYMBOL, QUOTE_ASSET, BASE_ASSET
from core.shared.client import client
from utils.format.binance_format import get_filters, format_price, format_quantity
from core.shared.orders import get_max_open_orders, cancel_order
from core.shared.price import get_price
from core.shared.balance import get_balance
from decimal import Decimal
from logger_config import get_logger
import json
import os

log = get_logger()

CANCELLED_ORDERS_FILE = "cancelled_sell_orders.json" # Archivo donde persistimos las ordenes de venta canceladas.
cancelled_sell_orders = [] # Almacenamiento en memoria (RAM) de las ordenes de venta canceladas.


# Place a limit sell order
def place_limit_sell(buy_quantity, last_buy_price, buy_order_id):
    try:

        base_balance = get_balance(BASE_ASSET)
        quote_balance = get_balance(QUOTE_ASSET)

        log.info(f'Starting selling process. Balance before placing sell order: {base_balance} {BASE_ASSET} and {quote_balance} {QUOTE_ASSET}')
        log.info(f'We will sell what we bought in Buy Order {buy_order_id}')

        # Calculate desired sell price
        raw_sell_price = last_buy_price + Decimal(str(SELL_MARGIN))

        # Format quantity and price 
        filters = get_filters(TRADE_SYMBOL)
        step_size = filters["stepSize"]
        tick_size = filters["tickSize"] 

        formatted_quantity = format_quantity(buy_quantity, step_size)
        formatted_price = format_price(raw_sell_price, tick_size)
        
        # Ensure we do not exceed Binance's max open orders limit before placing a new sell order.
        # If the limit would be exceeded, cancel the existing sell order that is farthest from the current price
        # to free up a slot for the new order.
        ensure_order_slot_available()

        log.info(f"[REQUEST TO API] PLACING SELL ORDER. Price: {formatted_price} Quantity: {formatted_quantity} ")

        # PLACE LIMIT MAKER SELL ORDER
        response = client.rest_api.new_order(
            symbol=TRADE_SYMBOL,
            side="SELL",
            type="LIMIT_MAKER", # Automatically canceled if it would fill immediately as a taker. This prevents taker fees.
            quantity=formatted_quantity,
            price=formatted_price,
            new_client_order_id=buy_order_id
        )
        order = response.data()

        log.info(f"[REQUEST RESPONSE] SELL order placed. ID: {order.order_id}")

        # Get balance again to see the changes after executing the sell order
        base_balance =  get_balance(BASE_ASSET)
        quote_balance = get_balance(QUOTE_ASSET)
        log.info(f'Balance after placing sell order: {base_balance} {BASE_ASSET} {quote_balance} {QUOTE_ASSET}')

    except Exception as e:
        log.error(f"[place_limit_sell] Error placing sell order for buy order {buy_order_id}: {e}")


# Frees up an order slot if placing a new order would exceed Binance's open order limit
def ensure_order_slot_available():
    try:
        # Get current open orders
        response = client.rest_api.get_open_orders(symbol=TRADE_SYMBOL)
        open_orders = response.data()    
        current_open_count = len(open_orders)

        # Get max open orders from exchange info
        max_open_orders = get_max_open_orders(symbol=TRADE_SYMBOL)

        # # Safety fallback if filter missing
        if not max_open_orders:
            log.error("[ensure_order_slot_available] Error: Unable to get max_open_orders from Binance, so we can't check max orders limit.")
            return

        # If placing a new order would exceed the limit → free a slot
        if current_open_count + 1 > max_open_orders:

            log.warning(f"[ensure_order_slot_available] Warning: Open order limit reached ({current_open_count}/{max_open_orders}).")
            log.warning("A sell order must be canceled before placing a new one.")

            # Fetch current market price to measure distance
            current_price = get_price()
    
            # Filter only SELL limit(-like) orders
            open_sell_orders = [
                o for o in open_orders
                if o.side == "SELL" and o.type in ("LIMIT", "LIMIT_MAKER", "STOP_LOSS_LIMIT", "TAKE_PROFIT_LIMIT")
            ]

            if not open_sell_orders:
                log.error("[ensure_order_slot_available] Error: Open-order limit reached but no sell orders available to cancel.")
                return

            # Select the sell order farthest from the current price
            def distance_from_current(o):
                return abs(float(o.price) - current_price)

            order_to_cancel = max(open_sell_orders, key=distance_from_current)

            log.info(
                f"[ensure_order_slot_available] Cancelling sell order {order_to_cancel.order_id}"
                f" with price {order_to_cancel.price} (farthest from current price {current_price})"
            )
            
            # Cancel the selected order
            cancel_order(order_to_cancel.order_id)
            log.info(f"[ensure_order_slot_available] ✔ Sell order {order_to_cancel.order_id} canceled. Slot freed.")

            cancelled_sell_orders.append({
                "orderId": order_to_cancel.order_id,
                "price": Decimal(order_to_cancel.price),
                "quantity": Decimal(order_to_cancel.orig_qty),
                "original_buy_order_id": order_to_cancel.client_order_id
            })

            save_cancelled_orders_to_file()
            log.info(f"[ensure_order_slot_available] ✔ Sell order {order_to_cancel.order_id} saved.")
        
    except Exception as e:
        log.error(f"[ensure_order_slot_available] Unexpected error: {e}")


def restore_cancelled_sell_orders(current_price: Decimal):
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

                place_limit_sell(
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
