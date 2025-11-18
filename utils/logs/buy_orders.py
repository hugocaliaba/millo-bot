from bot_config import BASE_ASSET, QUOTE_ASSET
from logger_config import get_logger

log = get_logger()


def log_limit_buy_order_status(order):
    try:  
        log.info(f"\n===== STATUS OF BUY ORDER {order['orderId']}: =====")
        log.info(f"Side: {order['side']} | Type: {order['type']} | Status: {order['status']}")

        # Quantities and costs
        log.info(f"Original Quantity {BASE_ASSET}: {order['origQty']}")
        log.info(f"Executed Quantity {BASE_ASSET}: {order['executedQty']}")
        log.info(f"Total Cost {QUOTE_ASSET}: {order['cummulativeQuoteQty']}")
        log.info(f"Limit Price {QUOTE_ASSET}: {order.get('price', 'N/A')}\n")

    except Exception as e:
        log.error(f"[log_limit_buy_order_status] Error. Unexpected error: {e}")
