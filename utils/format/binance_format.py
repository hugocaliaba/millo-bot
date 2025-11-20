from decimal import Decimal
from binance.exceptions import BinanceAPIException
from logger_config import get_logger

log = get_logger()


async def get_filters(client, symbol):
    try:
        info = await client.get_symbol_info(symbol)
        
        price_filter    = next(f for f in info["filters"] if f["filterType"] == "PRICE_FILTER")
        lot_size_filter = next(f for f in info["filters"] if f["filterType"] == "LOT_SIZE")

        return {
            "tickSize":     Decimal(price_filter["tickSize"]),
            "stepSize":     Decimal(lot_size_filter["stepSize"]),
            "minQty":       Decimal(lot_size_filter["minQty"]),
        }
    
    except BinanceAPIException as e:
        log.error(f"[get_filters] Error. Binance API error: {e}")
    
    except Exception as e:
        log.error(f"[get_filters] Error. Unexpected error: {e}")


async def round_step(value, step):
    """
    Rounds value DOWN to nearest valid Binance step.
    Handles LOT_SIZE (quantity) and PRICE_FILTER (price).
    """
    value = Decimal(str(value))
    step = Decimal(str(step))
    return (value // step) * step


async def format_quantity(qty, step_size):
    """
    Converts quantity to a valid Binance quantity string.
    No scientific notation, respects stepSize.
    """
    rounded_value = await round_step(qty, step_size)
    return str(rounded_value)


async def format_price(price, tick_size):
    """
    Converts price to a valid Binance price string.
    No scientific notation, respects tickSize.
    """
    rounded_value = await round_step(price, tick_size)
    return str(rounded_value)