from persistence.redis_client import redis_client
from config import TRADE_SYMBOL, REDIS_TP_KEY, REDIS_SL_KEY
from utils.order_ids import extract_buy_order_id, build_sl_id, build_tp_id
from utils.api_response import get_result_or_raise
from persistence.repository import redis_delete_order, redis_get_order
from core.shared.orders import cancel_order
from logs.logger_config import get_logger
from core.shared.client import client
import asyncio

log = get_logger()


async def open_orders_cleanup_job():
    """
    Ensures Redis only contains currently-open orders.
    Removes the stop loss opposite order when one take profit order is removed and viceversa.
    IMPORTANT: Because this runs every X seconds, open orders in Redis are not in real-time sync with Binance orders state.
    """

    log.info("Starting open_orders_cleanup job")

    # --------------------------------------------------------
    # 1) Get open SELL orders from Binance
    # --------------------------------------------------------
    open_orders_resp = await client.websocket_api.open_orders_status(symbol=TRADE_SYMBOL)
    open_orders = get_result_or_raise(open_orders_resp)

    open_sell_orders = [o for o in open_orders if getattr(o, "side", None) == "SELL"]
    binance_open_ids = {order.client_order_id for order in open_sell_orders}

    log.info(f"[open_orders_cleanup_job] Binance open SELL orders: {binance_open_ids}")

    # --------------------------------------------------------
    # 2) Load TP + SL orders from Redis where is_open_on_binance == True
    # --------------------------------------------------------
    def filter_open_orders(redis_key):
        ids = redis_client.smembers(redis_key)
        result = set()

        for oid in ids:
            data = redis_get_order(oid)
            if data and data.get("is_open_on_binance") is True:
                result.add(oid)

        return result

    tp_orders = filter_open_orders(REDIS_TP_KEY)
    sl_orders = filter_open_orders(REDIS_SL_KEY)

    log.info(f"[open_orders_cleanup_job] Redis TP: {tp_orders}")
    log.info(f"[open_orders_cleanup_job] Redis SL: {sl_orders}")

    # --------------------------------------------------------
    # 3) Determine stale orders (in Redis but NOT on Binance)
    # --------------------------------------------------------
    all_redis_orders = tp_orders.union(sl_orders)
    stale_orders = all_redis_orders - binance_open_ids

    if not stale_orders:
        log.info("[open_orders_cleanup_job] No stale orders found.")
        return

    log.info(f"[open_orders_cleanup_job] Stale Redis orders: {stale_orders}")

    # --------------------------------------------------------
    # 4) Remove stale orders and their opposite OCO pair
    # --------------------------------------------------------
    for order_id in stale_orders:
        try:
            buy_order_id = extract_buy_order_id(order_id)
            if not buy_order_id:
                log.error(f"[open_orders_cleanup_job] Invalid order id: {order_id}")
                continue

            is_tp = order_id.startswith("TP--")
            is_sl = order_id.startswith("SL--")

            # Remove stale order from its Redis set
            if is_tp:
                redis_delete_order(order_id, REDIS_TP_KEY)
            elif is_sl:
                redis_delete_order(order_id, REDIS_SL_KEY)
            else:
                log.error(f"[open_orders_cleanup_job] Unknown order type: {order_id}")
                continue

            # Determine opposite pair ID
            opposite_id = build_sl_id(buy_order_id) if is_tp else build_tp_id(buy_order_id)

            if opposite_id not in tp_orders and opposite_id not in sl_orders:
                continue  # No opposite order stored

            log.info(f"[open_orders_cleanup_job] Opposite pair exists, removing: {opposite_id}")

            # Load opposite order data from Redis
            opposite_order = redis_get_order(opposite_id)
            if not opposite_order:
                log.error(f"[open_orders_cleanup_job] Redis hash missing for {opposite_id}, removing set entry anyway.")
                if opposite_id.startswith("TP--"):
                    redis_delete_order(opposite_id, REDIS_TP_KEY)
                else:
                    redis_delete_order(opposite_id, REDIS_SL_KEY)
                continue

            # We must use the real Binance order ID
            binance_id = opposite_order.get("binance_order_id")
            if not binance_id:
                log.error(f"[open_orders_cleanup_job] Missing binance_order_id for {opposite_id}")
                continue

            # Cancel opposite order in Binance
            cancel_response = await cancel_order(binance_id)
            if cancel_response:
                if opposite_id.startswith("TP--"):
                    redis_delete_order(opposite_id, REDIS_TP_KEY)
                else:
                    redis_delete_order(opposite_id, REDIS_SL_KEY)

        except Exception as e:
            log.error(f"[open_orders_cleanup_job] Error processing stale order {order_id}: {e}")

    log.info("Finished open_orders_cleanup job")


async def schedule_open_orders_cleanup():
    while True:
        try:
            await open_orders_cleanup_job()
        except Exception as e:
            log.error(f"[schedule_open_orders_cleanup] Error running job: {e}")
        await asyncio.sleep(0.5 * 60)  # 3 minutes








