from core.sell.limit_maker_order import place_limit_maker_sell
from core.sell.stop_limit_order import place_stop_limit_sell
from config import STOP_LOSS

async def execute_sell(quantity, last_buy_price, buy_order_id, current_price):
    """
    Execute a two-step sell sequence consisting of a primary LIMIT sell order
    followed by a protective STOP-LIMIT sell order.

    If the LIMIT order fails or does not return a valid order ID,
    the STOP-LIMIT order will NOT be placed.
    """
    sell_order = await place_limit_maker_sell(quantity, last_buy_price, buy_order_id, current_price=current_price)

    if (STOP_LOSS and sell_order and sell_order.order_id):
        await place_stop_limit_sell(quantity, last_buy_price, buy_order_id, current_price=current_price)