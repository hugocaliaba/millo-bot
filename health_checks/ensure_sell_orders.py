import asyncio

from config import TRADE_SYMBOL
from core.shared.orders import get_last_orders
from logs.logger_config import get_logger

log = get_logger()


async def ensure_sell_orders(trade_task: asyncio.Task) -> None:
    """
    Periodically checks that every recently filled BUY order has a corresponding SELL order.

    If the number of unmatched BUY FILLED orders exceeds the allowed tolerance,
    cancels the trade task and exits so the process can be restarted.
    """

    unmatched_tolerance = 2  # allowed unmatched BUY FILLED orders before shutdown
    check_interval_in_seconds = 30
    time_window_minutes = 180

    while True:
        try:
            last_orders = get_last_orders(symbol=TRADE_SYMBOL, minutes=time_window_minutes)

            buy_filled_orders = [o for o in last_orders if o.side == "BUY" and o.status == "FILLED"]

            unmatched_count = 0

            for buy_order in buy_filled_orders:
                related_sells = [
                    o
                    for o in last_orders
                    if o.side == "SELL"
                    and o.client_order_id == str(buy_order.order_id)
                    and o.status in ["NEW", "FILLED", "PARTIALLY_FILLED"]
                ]
                if not related_sells:
                    unmatched_count += 1

            log.info(f"[ensure_sell_orders] Unmatched buy filled orders: {unmatched_count}")

            if unmatched_count > unmatched_tolerance:
                log.error(
                    f"[ensure_sell_orders] {unmatched_count} unmatched BUY FILLED orders — "
                    "shutting down..."
                )
                trade_task.cancel()
                return

            await asyncio.sleep(check_interval_in_seconds)

        except Exception as e:
            log.error(f"[ensure_sell_orders] Error: {e}")
            await asyncio.sleep(5)
