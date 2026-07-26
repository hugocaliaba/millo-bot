from decimal import Decimal
from typing import Any

from core.shared.client import client
from logs.logger_config import get_logger

log = get_logger()


def get_filters(symbol: str) -> dict[str, Decimal] | None:
    """
    Fetch Binance exchange filters for a symbol.

    Returns a dict with Decimal values for tickSize, stepSize, minQty, and
    minNotional, or None if the data cannot be retrieved.
    """
    try:
        response = client.rest_api.exchange_info(symbol=symbol)
        data = response.data()
        symbols = data.symbols

        if not symbols:
            log.error(f"[get_filters] No symbol info returned for {symbol}")
            return None

        symbol_info = symbols[0]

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
            "minQty": Decimal(lot_size_filter.min_qty),
            "minNotional": Decimal(min_notional_filter.min_notional),
        }

    except Exception as e:
        log.error(f"[get_filters] Unexpected error: {e}")
        return None


def round_step(value: Any, step: Any) -> Decimal:
    """Round DOWN value to the nearest step using exact Decimal arithmetic."""
    value = Decimal(value)
    step = Decimal(step)

    if step == 0:
        raise ValueError("step cannot be zero")

    return (value // step) * step


def normalize_decimal(d: Decimal) -> str:
    """
    Convert a Decimal to a plain string without scientific notation,
    stripping trailing zeros while preserving required decimal places.
    """
    d = d.normalize()

    if "E" in str(d):
        return format(d, "f")

    return str(d)


def format_quantity(qty: Any, step_size: Any) -> str:
    """Return a Binance-valid quantity string rounded down to the lot step size."""
    rounded = round_step(qty, step_size)
    return normalize_decimal(rounded)


def format_price(price: Any, tick_size: Any) -> str:
    """Return a Binance-valid price string rounded down to the tick size."""
    rounded = round_step(price, tick_size)
    return normalize_decimal(rounded)
