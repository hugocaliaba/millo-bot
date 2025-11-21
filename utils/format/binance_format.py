from decimal import Decimal, getcontext
from binance.exceptions import BinanceAPIException
from logger_config import get_logger

log = get_logger()


async def get_filters(client, symbol):
    """
    Retrieves Binance filters and returns consistent Decimals
    for tickSize, stepSize, and minQty.
    """
    try:
        info = await client.get_symbol_info(symbol)
        if not info:
            log.error(f"[get_filters] No symbol info returned for {symbol}")
            return None

        price_filter = next((f for f in info["filters"] if f["filterType"] == "PRICE_FILTER"), None)
        lot_size_filter = next((f for f in info["filters"] if f["filterType"] == "LOT_SIZE"), None)

        if not price_filter or not lot_size_filter:
            log.error(f"[get_filters] Missing filters for {symbol}")
            return None

        return {
            "tickSize": Decimal(price_filter["tickSize"]),
            "stepSize": Decimal(lot_size_filter["stepSize"]),
            "minQty":   Decimal(lot_size_filter["minQty"]),
        }

    except BinanceAPIException as e:
        log.error(f"[get_filters] Binance API error: {e}")
        return None

    except Exception as e:
        log.error(f"[get_filters] Unexpected error: {e}")
        return None


async def round_step(value, step):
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

    # Evitar que 1E-8 aparezca como notación científica
    if "E" in str(d):
        return format(d, 'f')

    return str(d)


async def format_quantity(qty, step_size):
    """
    Converts qty to a Binance-valid quantity string.
    """
    rounded = await round_step(qty, step_size)
    return normalize_decimal(rounded)


async def format_price(price, tick_size):
    """
    Converts price to a Binance-valid price string.
    """
    rounded = await round_step(price, tick_size)
    return normalize_decimal(rounded)
