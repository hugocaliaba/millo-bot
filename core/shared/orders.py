import time
from typing import Any

from config import TRADE_SYMBOL
from core.shared.client import client
from logs.logger_config import get_logger

log = get_logger()


def cancel_order(order_id: int) -> Any | None:
    """Cancel an active order. Returns the API response or None on failure."""
    try:
        response = client.rest_api.delete_order(
            symbol=TRADE_SYMBOL,
            order_id=str(order_id),
        )
        result = response.data()
        log.info(f"[cancel_order] Order {order_id} canceled successfully.")
        return result

    except Exception as e:
        log.error(f"[cancel_order] Unexpected error: {e}")
        return None


def get_max_open_orders(symbol: str) -> int | None:
    """Return the maximum number of open orders Binance allows for the symbol."""
    try:
        response = client.rest_api.exchange_info(symbol=symbol)
        data = response.data()
        symbols = data.symbols

        if not symbols:
            log.error(f"[get_max_open_orders] No symbol info returned for {symbol}")
            return None

        symbol_info = symbols[0]

        for f in symbol_info.filters:
            inst = f.actual_instance
            if hasattr(inst, "filter_type") and inst.filter_type == "MAX_NUM_ORDERS":
                if hasattr(inst, "max_num_orders"):
                    return int(inst.max_num_orders)
                log.error("[get_max_open_orders] max_num_orders attribute missing.")
                return None

        log.error("[get_max_open_orders] MAX_NUM_ORDERS filter not found.")
        return None

    except Exception as e:
        log.error(f"[get_max_open_orders] Unexpected error: {e}")
        return None


def get_last_orders(symbol: str, minutes: int = 5, limit: int = 1000) -> list[Any]:
    """Return all orders for *symbol* placed within the last *minutes* minutes."""
    try:
        end_time = int(time.time() * 1000)
        start_time = end_time - minutes * 60 * 1000

        response = client.rest_api.all_orders(
            symbol=symbol,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
        )
        return response.data()

    except Exception as e:
        log.error(f"[get_last_orders] Unexpected error: {e}")
        return []


def get_order(order_id: int) -> Any | None:
    """Fetch a single order by ID. Returns the order object or None on failure."""
    try:
        response = client.rest_api.get_order(
            symbol=TRADE_SYMBOL,
            order_id=order_id,
        )
        return response.data()

    except Exception as e:
        log.error(f"[get_order] Unexpected error: {e}")
        return None
