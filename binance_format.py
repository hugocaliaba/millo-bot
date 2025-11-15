from decimal import Decimal

def round_step(value, step):
    """
    Rounds value DOWN to nearest valid Binance step.
    Handles LOT_SIZE (quantity) and PRICE_FILTER (price).
    """
    value = Decimal(str(value))
    step = Decimal(str(step))
    return (value // step) * step


def format_quantity(qty, step_size):
    """
    Converts quantity to a valid Binance quantity string.
    No scientific notation, respects stepSize.
    """
    return str(round_step(qty, step_size))


def format_price(price, tick_size):
    """
    Converts price to a valid Binance price string.
    No scientific notation, respects tickSize.
    """
    return str(round_step(price, tick_size))
