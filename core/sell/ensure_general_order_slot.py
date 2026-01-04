from core.shared.client import client
from config import TRADE_SYMBOL
from logs.logger_config import get_logger
from core.shared.orders import cancel_order, get_max_open_orders
from utils.api_response import get_result_or_raise
from persistence.repository import redis_update_order
from decimal import Decimal
import asyncio

log = get_logger()

MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 1


async def ensure_general_order_slot(required_slots, new_order_side, current_price, new_order_price=None):
    for attempt in range(MAX_RETRIES):
        try:
            # -------------------------------------------------------------
            # 0) Initialize return value
            # -------------------------------------------------------------
            general_order_slot_available = True

            # -------------------------------------------------------------
            # 1) Get current open orders
            # -------------------------------------------------------------
            response = await client.websocket_api.open_orders_status(symbol=TRADE_SYMBOL)
            open_orders = get_result_or_raise(response)
            current_open_count = len(open_orders)

            # -------------------------------------------------------------
            # 2) Get Binance max open orders limit
            # -------------------------------------------------------------
            max_open_orders = await get_max_open_orders(symbol=TRADE_SYMBOL)
            max_open_orders = 4 # ONLY FOR TESTING. DELETE!
            if not max_open_orders:
                log.error("[ensure_general_order_slot] Error: Unable to get orders limit from Binance.")
                raise

            # -------------------------------------------------------------
            # 3) Check if there are enough free slots to place the order.
            # -------------------------------------------------------------
            if current_open_count + required_slots <= max_open_orders:
                log.info(f"[ensure_general_order_slot] Enough space in Binance for new order.")
                return general_order_slot_available # Space available — no need to cancel anything

            log.warning(
                f"[ensure_general_order_slot] Open-order limit reached "
                f"({current_open_count}/{max_open_orders})."
            )

            # -------------------------------------------------------------
            # 4) Convert current price to Decimal
            # -------------------------------------------------------------
            current_price = Decimal(str(current_price))

            # -------------------------------------------------------------
            # 5) Extract SELL orders (including stop-loss orders)
            # -------------------------------------------------------------
            open_sell_orders = [
                o for o in open_orders
                if o.side == "SELL" and o.type in ("LIMIT", "LIMIT_MAKER", "TAKE_PROFIT_LIMIT", "STOP_LOSS_LIMIT")
            ]

            if not open_sell_orders:
                log.error("[ensure_general_order_slot] Error: Open-order limit reached but no sell orders available to cancel")
                raise

            # -------------------------------------------------------------
            # 6) Find the SELL order farthest from market price
            # -------------------------------------------------------------
            def order_comparison_price(o):
                # For stop-loss orders, distance should be based on stop_price
                if o.type == "STOP_LOSS_LIMIT":
                    return Decimal(o.stop_price)
                return Decimal(o.price)

            def dist(o):
                return abs(order_comparison_price(o) - Decimal(current_price))

            farthest_order = max(open_sell_orders, key=dist)

            # -------------------------------------------------------------
            # CASE 1: New order is a BUY order. We will always free a slot for these orders.
            # No matter what, always cancel the farthest_order in binance and update is_open_on_binance = False in Redis.
            # -------------------------------------------------------------
            if new_order_side == "BUY":
                await cancel_order_and_update_redis(
                    binance_order_id=farthest_order.order_id,
                    client_order_id=farthest_order.client_order_id,
                    required_slots=required_slots
                )
                return general_order_slot_available

            # -------------------------------------------------------------
            # 7) Compare new order distance vs farthest existing SELL order
            # -------------------------------------------------------------
            new_order_dist = abs(Decimal(new_order_price) - Decimal(current_price))
            farthest_order_dist = dist(farthest_order)

            # -------------------------------------------------------------
            # CASE 2: New order is farther from market than the farthest existing order
            #         → Keep all existing orders in Binance; do NOT place the new one.
            #         → Just save the new order in Redis with is_open_on_binance = False
            # -------------------------------------------------------------
            if new_order_dist > farthest_order_dist:
                log.info(
                    f"[ensure_general_order_slot] The NEW order price ({new_order_price}) "
                    f"is farther from current price ({current_price}) than the farthest existing order "
                    f"({order_comparison_price(farthest_order)})."
                )
                general_order_slot_available = False

            # -------------------------------------------------------------
            # CASE 3: New order is closer (or equal distance) to market than the farthest existing order
            #         → Cancel farthest existing order in Binance and replace it with the new one.
            #         → Change is_open_on_binance to False in the canceled order.
            # -------------------------------------------------------------
            else:
                log.info(
                    f"[ensure_general_order_slot] The existing farthest SELL order "
                    f"({order_comparison_price(farthest_order)}) is farther from current price ({current_price}) "
                    f"than the NEW order price ({new_order_price})."
                )
                log.info(
                    f"[ensure_general_order_slot] Cancelling SELL order {farthest_order.order_id}"
                    f" priced at {order_comparison_price(farthest_order)} "
                    f"(farthest from current price {current_price})."
                )
                await cancel_order_and_update_redis(
                    binance_order_id=farthest_order.order_id,
                    client_order_id=farthest_order.client_order_id,
                    required_slots=required_slots
                )

            return general_order_slot_available

        except Exception as e:
            if attempt < MAX_RETRIES - 1:
                log.warning(f"[ensure_general_order_slot] Attempt {attempt + 1}/{MAX_RETRIES} failed: {e}. Retrying...")
                await asyncio.sleep(RETRY_DELAY_SECONDS)
            else:
                log.error(f"[ensure_general_order_slot] All {MAX_RETRIES} attempts failed: {e}")
                raise


async def cancel_order_and_update_redis(binance_order_id, client_order_id, required_slots):
    cancel_response = await cancel_order(binance_order_id)

    if cancel_response:
        log.info(
            f"[ensure_general_order_slot] Sell order {binance_order_id} canceled."
            f" {required_slots} Slots freed."
        )
        redis_update_order(
            order_id=client_order_id,
            field="is_open_on_binance",
            value=False
        )
    else:
        raise Exception(f"Failed to cancel order {binance_order_id}")
