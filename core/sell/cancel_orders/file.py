from bot_config import CANCELLED_ORDERS_FILE
import json
import os
from logs.logger_config import get_logger
from decimal import Decimal

log = get_logger()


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