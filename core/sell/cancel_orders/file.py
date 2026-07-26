import json
import os
from decimal import Decimal

import core.sell.cancel_orders.state as state
from config import CANCELLED_ORDERS_FILE
from logs.logger_config import get_logger

log = get_logger()


def save_cancelled_orders_to_file() -> None:
    """Persist the in-memory cancelled-order list to disk as JSON."""
    try:
        with open(CANCELLED_ORDERS_FILE, "w") as f:
            json.dump(state.cancelled_sell_orders, f, default=decimal_to_str, indent=4)
    except Exception as e:
        log.error(f"[save_cancelled_orders_to_file] Error saving file: {e}")


def load_cancelled_orders_from_file() -> None:
    """Load previously cancelled orders from disk into memory on startup."""
    if not os.path.exists(CANCELLED_ORDERS_FILE):
        return

    try:
        with open(CANCELLED_ORDERS_FILE) as f:
            data = json.load(f)

        for order in data:
            order["price"] = Decimal(order["price"])
            order["quantity"] = Decimal(order["quantity"])

        state.cancelled_sell_orders = data
        log.info(
            f"[load_cancelled_orders_from_file] Loaded "
            f"{len(state.cancelled_sell_orders)} cancelled orders."
        )

    except Exception as e:
        log.error(f"[load_cancelled_orders_from_file] Error loading file: {e}")


def decimal_to_str(obj: object) -> str:
    if isinstance(obj, Decimal):
        return str(obj)
    raise TypeError(f"Type not serializable: {type(obj)}")
