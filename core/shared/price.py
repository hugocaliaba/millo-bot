from config import TRADE_SYMBOL
from logs.logger_config import get_logger
from core.shared.client import client

log = get_logger()


async def get_price():
    try:
        response = await client.websocket_api.ticker_price(symbol=TRADE_SYMBOL)
        data = response.data()

        # WebSocket API ticker_price uses oneOf schema with actual_instance
        if not data.actual_instance or not hasattr(data.actual_instance, "result"):
            log.error("[get_price] Error: API returned malformed response.")
            return None

        ticker = data.actual_instance.result

        if not ticker or not hasattr(ticker, "price"):
            log.error("[get_price] Error: API returned empty or null price.")
            return None

        return float(ticker.price)

    except Exception as e:
        log.error(f"[get_price] Error: {e}")
        return None

