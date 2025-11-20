import asyncio
from bot_config import TRADE_SYMBOL
from logger_config import get_logger


log = get_logger()

async def cancel_order(client, order_id, retries=3, delay=1):
    for attempt in range(1, retries + 1):
        try:
            log.info(f"[cancel_order] Cancel attempt {attempt}/{retries}...")
            response = await client.cancel_order(symbol=TRADE_SYMBOL, orderId=order_id)
            log.info(f"[cancel_order] Order {order_id} canceled successfully.")
            return response

        except Exception as e:
            log.error(f"[cancel_order] Unexpected error: {e}")

            if attempt < retries:
                log.info(f"[cancel_order] Retrying in {delay}s...")
                await asyncio.sleep(delay)
            else:
                log.error("[cancel_order] Error. Max retries reached. Cancel failed.")
                return None