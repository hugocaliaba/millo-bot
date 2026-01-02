from decimal import Decimal
from persistence.redis_client import redis_client
from persistence.repository import redis_get_order
from core.sell.limit_maker_order import place_limit_maker_sell
from core.sell.stop_limit_order import place_stop_limit_sell
from config import SELL_MARGIN, STOP_LOSS, TRADE_SYMBOL
from config import REDIS_TP_KEY, REDIS_SL_KEY
from utils.order_ids import extract_buy_order_id
from utils.binance_format import get_filters
from utils.api_response import get_result_or_raise
from core.shared.client import client
from logs.logger_config import get_logger

log = get_logger()


async def restore_not_in_binance_orders(current_price: Decimal):
    """
    Checks if any SELL orders where is_open_on_binance = False should be restored
    because the current market price is close enough to the original target price.
    """
    try:
        # -------------------------------
        # BATCH FETCH SHARED DATA
        # -------------------------------
        # Fetch filters and open orders once to reuse across all restore operations
        filters = await get_filters(TRADE_SYMBOL)
        response = await client.websocket_api.open_orders_status(symbol=TRADE_SYMBOL)
        open_orders = get_result_or_raise(response)

        # -------------------------------
        # TAKE PROFIT (LIMIT MAKER)
        # -------------------------------
        # Retrieve all take-profit order IDs stored in the Redis set
        tp_order_ids = redis_client.smembers(REDIS_TP_KEY) 

        # Iterate through all order IDs in the Redis set
        for order_id in tp_order_ids:
            try:
                order = redis_get_order(order_id)
                if not order:
                    continue

                if order["is_open_on_binance"]:
                    continue

                order_price = order["price"]

                # Calculate price difference in percentage.
                # Example:  If price_diff_percent is 15%, it means that the current market price 
                #           differs from the order price by an amount equal to 15% of the order price.
                price_diff_percent = abs(current_price - order_price) / order_price * Decimal('100')

                # Restore the order if the current market price is within SELL_MARGIN of the order price.
                # Direction does not matter because abs() is used: the order is restored whether the market price
                # is above or below the order price, as long as it stays within SELL_MARGIN.
                if price_diff_percent <= Decimal(str(SELL_MARGIN)):

                    log.info(
                        f"[restore_not_in_binance_orders] "
                        f"Restoring order {order_id} | "
                        f"Market price={current_price} Order price={order_price}"
                    )

                    order_quantity = order["quantity"]
                    buy_order_id = extract_buy_order_id(order_id)

                    await place_limit_maker_sell(
                        quantity=order_quantity,
                        last_buy_price=None,
                        buy_order_id=buy_order_id,
                        price=order_price,
                        is_restore=True,
                        current_price=current_price,
                        filters=filters,
                        open_orders=open_orders
                    )

            except Exception as e:
                log.error(f"[restore_not_in_binance_orders] Error when checking order {order_id} : {e}")

        # -------------------------------
        # STOP LOSS (STOP LIMIT)
        # -------------------------------
        # Retrieve all stop-loss order IDs stored in the Redis set
        sl_order_ids = redis_client.smembers(REDIS_SL_KEY)

        # Iterate through all order IDs in the Redis set
        for order_id in sl_order_ids:
            try:
                order = redis_get_order(order_id)
                if not order:
                    continue

                if order["is_open_on_binance"]:
                    continue

                stop_price = order["stop_price"]

                # Calculate price difference in percentage.
                # Example:  If price_diff_percent is 15%, it means that the current market price 
                #           differs from the order stop price by an amount equal to 15% of the order stop price.
                price_diff_percent = abs(current_price - stop_price) / stop_price * Decimal('100')

                # Restore the order if the current market price is within SELL_MARGIN of the order stop price.
                # Direction does not matter because abs() is used: the order is restored whether the market price
                # is above or below the order stop price, as long as it stays within SELL_MARGIN.
                if price_diff_percent <= Decimal(str(SELL_MARGIN)):

                    log.info(
                        f"[restore_not_in_binance_orders] "
                        f"Restoring order {order_id} | "
                        f"Market price={current_price} Order price={stop_price}"
                    )

                    order_quantity = order["quantity"]
                    buy_order_id = extract_buy_order_id(order_id)
                    limit_price = order["price"]

                    await place_stop_limit_sell(
                        quantity=order_quantity,
                        last_buy_price=None,
                        buy_order_id=buy_order_id,
                        stop_price=stop_price,
                        price=limit_price,
                        is_restore=True,
                        current_price=current_price,
                        filters=filters,
                        open_orders=open_orders
                    )

            except Exception as e:
                log.error(f"[restore_not_in_binance_orders] Error when checking order {order_id} : {e}")


    except Exception as e:
        log.error(f"[restore_not_in_binance_orders] Unexpected error: {e}")