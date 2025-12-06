from decimal import Decimal
from config import SELL_MARGIN, STOP_LOSS
from core.sell.limit_sell_order import place_limit_sell
from core.sell.oco_sell_order import place_oco_sell
from core.sell.cancel_orders.file import save_cancelled_orders_to_file
from logs.logger_config import get_logger
import core.sell.cancel_orders.state as state

log = get_logger()


def restore_cancelled_sell_orders(current_price: Decimal):
    """
    Checks if any cancelled SELL orders should be restored because the
    current market price is close enough to the original target price.
    """

    if not state.cancelled_sell_orders:
        return

    for order in list(state.cancelled_sell_orders):
        try:
            target_price = order["price"]
            # Difference relative to target price in percentage
            diff_percent = (target_price - current_price) / target_price * Decimal('100')

            # ─────────────────────────────────────────────────────────────
            # REPLACE CONDITIONS:
            #
            # 1. If current price >= target price:
            #       - Market reached or exceeded the sell price → replace
            #
            # 2. If current price < target price:
            #       - Replace when price is approaching within SELL_MARGIN percentage
            # ─────────────────────────────────────────────────────────────

            should_replace = False

            if current_price >= target_price:
                should_replace = True

            elif diff_percent <= Decimal(str(SELL_MARGIN)):
                # Price is below target BUT within SELL_MARGIN percentage
                should_replace = True

            if should_replace:
                log.info(
                    f"[RESTORE SELL] Current price {current_price} is close/exceeds target "
                    f"{target_price}. Restoring cancelled sell order {order['orderId']}..."
                )

                # Adjust last_buy_price based on SELL_MARGIN percentage below target
                adjusted_last_buy_price = target_price / (Decimal('1') + Decimal(str(SELL_MARGIN)) / Decimal('100'))

                sell_func = place_oco_sell if STOP_LOSS else place_limit_sell
                sell_func(
                    buy_quantity=order["quantity"],
                    last_buy_price=adjusted_last_buy_price, 
                    buy_order_id=order.get("original_buy_order_id")
                )

                # Remove restored order from cancelled list
                state.cancelled_sell_orders.remove(order)
                save_cancelled_orders_to_file()

                log.info("[RESTORE SELL] Sell order created and removed from cancelled list.")

        except Exception as e:
            log.error(f"[RESTORE SELL] Error restoring cancelled sell order {order['orderId']}: {e}")
