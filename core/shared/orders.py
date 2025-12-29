from config import TRADE_SYMBOL
from logs.logger_config import get_logger
from core.shared.client import client
from utils.api_response import get_result_or_raise
import time
import asyncio

log = get_logger()


async def cancel_order(order_id):
    """
    Cancel an active order.
    """
    try:
        response = await client.websocket_api.order_cancel(
            symbol=TRADE_SYMBOL,
            order_id=str(order_id)
        )
        result = get_result_or_raise(response)
        log.info(f"[cancel_order] Order {order_id} canceled successfully.")
        return result

    except Exception as e:
        log.error(f"[cancel_order] Unexpected error: {e}")
        return None
            

async def get_max_open_orders(symbol):
    """
    Get the number of maximum open orders Binance allows.

    NOTE: Uses REST API instead of WebSocket API because exchange_info
    has complex nested filter structures that the WebSocket SDK doesn't
    deserialize properly.
    """
    try:
        # Use REST API for exchange_info (reference data)
        # Run in thread pool to avoid blocking the event loop
        response = await asyncio.to_thread(
            client.rest_api.exchange_info,
            symbol=symbol
        )
        data = response.data()
        symbols = data.symbols

        if not symbols or len(symbols) == 0:
            log.error(f"[get_max_open_orders] No symbol info returned for {symbol}")
            return None

        symbol_info = symbols[0]  # Because we queried only 1 symbol

        for f in symbol_info.filters:
            inst = f.actual_instance
            if hasattr(inst, "filter_type") and inst.filter_type == "MAX_NUM_ORDERS":
                if hasattr(inst, "max_num_orders"):
                    return int(inst.max_num_orders)
                else:
                    log.error("[get_max_open_orders] max_num_orders attribute missing.")
                    return None

        log.error("[get_max_open_orders] Error: MAX_NUM_ORDERS filter not found.")
        return None

    except Exception as e:
        log.error(f"[get_max_open_orders] Error. Unexpected error: {e}")
        return None
    

async def get_max_open_algo_orders(symbol):
    """
    Get the number of maximum open ALGO orders Binance allows for a symbol.

    NOTE: Uses REST API instead of WebSocket API because exchange_info
    has complex nested filter structures that the WebSocket SDK doesn't
    deserialize properly.
    """
    try:
        # Use REST API for exchange_info (reference data)
        # Run in thread pool to avoid blocking the event loop
        response = await asyncio.to_thread(
            client.rest_api.exchange_info,
            symbol=symbol
        )
        data = response.data()
        symbols = data.symbols

        if not symbols or len(symbols) == 0:
            log.error(f"[get_max_open_algo_orders] No symbol info returned for {symbol}")
            return None

        symbol_info = symbols[0]  # Only one symbol requested

        for f in symbol_info.filters:
            inst = f.actual_instance
            if hasattr(inst, "filter_type") and inst.filter_type == "MAX_NUM_ALGO_ORDERS":
                if hasattr(inst, "max_num_algo_orders"):
                    return int(inst.max_num_algo_orders)
                else:
                    log.error("[get_max_open_algo_orders] max_num_algo_orders attribute missing.")
                    return None

        log.error("[get_max_open_algo_orders] Error: MAX_NUM_ALGO_ORDERS filter not found.")
        return None

    except Exception as e:
        log.exception(f"[get_max_open_algo_orders] Exception occurred: {e}")
        return None
    

async def get_last_orders(symbol, minutes=5, limit=1000):
    try:
        end_time = int(time.time() * 1000)   # now
        start_time = end_time - minutes * 60 * 1000   # X minutes ago

        response = await client.websocket_api.all_orders(
            symbol=symbol,
            start_time=start_time,
            end_time=end_time,
            limit=limit
        )
        orders = get_result_or_raise(response)

        return orders

    except Exception as e:
        log.error(f"[get_last_orders] Unexpected error: {e}")


async def get_order(order_id):
    try:
        response = await client.websocket_api.order_status(
            symbol=TRADE_SYMBOL,
            order_id=order_id
        )
        data = get_result_or_raise(response)
        return data

    except Exception as e:
        log.error(f"[get_order] Unexpected error: {e}")
        return None
