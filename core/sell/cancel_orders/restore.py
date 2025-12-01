from decimal import Decimal
from bot_config import SELL_MARGIN, STOP_LOSS
from core.sell.limit_sell_order import place_limit_sell
from core.sell.oco_sell_order import place_oco_sell
from core.sell.cancel_orders.file import save_cancelled_orders_to_file
from logger_config import get_logger
import core.sell.cancel_orders.state as state

log = get_logger()


def restore_cancelled_sell_orders(current_price: Decimal):
    """
    Revisa si alguna orden SELL cancelada debe recolocarse porque el precio
    actual del mercado está suficientemente cerca de su precio original
    usando SELL_MARGIN como diferencia máxima en USDT.
    """

    if not state.cancelled_sell_orders:
        return

    for order in list(state.cancelled_sell_orders):
        try:
            target_price = order["price"]
            diff = target_price - current_price

            # ─────────────────────────────────────────────────────────────
            # REPLACE CONDITIONS:
            #
            # 1. If current price >= target price:
            #       - Market reached or exceeded the sell price → replace
            #
            # 2. If current price < target price:
            #       - Replace when price is approaching within SELL_MARGIN
            # ─────────────────────────────────────────────────────────────

            should_replace = False

            if current_price >= target_price:
                should_replace = True

            elif diff <= Decimal(str(SELL_MARGIN)):
                # Price is below target BUT close enough
                should_replace = True

            if should_replace:
                log.info(
                    f"[RESTORE SELL] Current price {current_price} is close/exceeds target "
                    f"{target_price}. Restoring cancelled sell order {order['orderId']}..."
                )

                if STOP_LOSS:
                    place_oco_sell(
                        buy_quantity=order["quantity"],
                        last_buy_price=target_price - Decimal(str(SELL_MARGIN)),
                        buy_order_id=order.get("original_buy_order_id")
                    )
                else:
                    place_limit_sell(
                        buy_quantity=order["quantity"],
                        last_buy_price=target_price - Decimal(str(SELL_MARGIN)),
                        buy_order_id=order.get("original_buy_order_id")
                    )

                state.cancelled_sell_orders.remove(order)
                save_cancelled_orders_to_file()

                log.info("[RESTORE SELL] Sell order created and removed from cancelled list.")

        except Exception as e:
            log.error(f"[RESTORE SELL] Error restoring cancelled sell order {order['orderId']}: {e}")