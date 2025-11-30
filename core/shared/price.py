from bot_config import TRADE_SYMBOL
from logger_config import get_logger
import asyncio
from core.shared.client import client

log = get_logger()


def get_price():
    try:
        response = client.rest_api.ticker_price(symbol=TRADE_SYMBOL)
        ticker_wrapper = response.data() 
        ticker = ticker_wrapper.actual_instance

        if not ticker or not hasattr(ticker, "price"):
            log.error("[get_price] Error: API returned empty or null price.")
            return None

        return float(ticker.price)

    except Exception as e:
        log.error(f"[get_price] Error: {e}")
        return None

