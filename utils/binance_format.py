from core.shared.client import client
from decimal import Decimal
from logs.logger_config import get_logger
import asyncio

log = get_logger()


async def get_filters(symbol):
    """
    Retrieves Binance filters and returns consistent Decimals
    for tickSize, stepSize, minQty, and minNotional.

    NOTE: Uses REST API instead of WebSocket API because exchange_info
    has complex nested filter structures that the WebSocket SDK doesn't
    deserialize properly (all actual_instance fields are None).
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
            log.error(f"[get_filters] No symbol info returned for {symbol}")
            return None

        symbol_info = symbols[0]  # Because we queried only 1 symbol

        # Extract filters
        price_filter = None
        lot_size_filter = None
        min_notional_filter = None

        for f in symbol_info.filters:
            inst = f.actual_instance

            if inst.filter_type == "PRICE_FILTER":
                price_filter = inst
            elif inst.filter_type == "LOT_SIZE":
                lot_size_filter = inst
            elif inst.filter_type == "NOTIONAL":
                min_notional_filter = inst

        if not price_filter or not lot_size_filter or not min_notional_filter:
            log.error(f"[get_filters] Missing filters for {symbol}")
            return None

        return {
            "tickSize": Decimal(price_filter.tick_size),
            "stepSize": Decimal(lot_size_filter.step_size),
            "minQty":   Decimal(lot_size_filter.min_qty),
            "minNotional": Decimal(min_notional_filter.min_notional),
        }

    except Exception as e:
        log.error(f"[get_filters] Unexpected error: {e}")
        return None

    

def round_step(value, step):
    """
    Rounds DOWN a value to the nearest step according to Binance rules.
    Exact with Decimal, no floating error.
    """
    value = Decimal(value)
    step = Decimal(step)

    if step == 0:
        raise ValueError("step cannot be zero")

    return (value // step) * step


def normalize_decimal(d):
    """
    Converts Decimal → string without scientific notation,
    removing trailing zeros but keeping necessary decimals.
    """
    d = d.normalize()

    # Evitar notación científica (e.g. 1E-8)
    if "E" in str(d):
        return format(d, 'f')

    return str(d)


def format_quantity(qty, step_size):
    """
    Converts qty to a Binance-valid quantity string.
    """
    rounded = round_step(qty, step_size)
    return normalize_decimal(rounded)


def format_price(price, tick_size):
    """
    Converts price to a Binance-valid price string.
    """
    rounded = round_step(price, tick_size)
    return normalize_decimal(rounded)
