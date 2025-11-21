from bot_config import TRADE_SYMBOL
from logger_config import get_logger
import asyncio

log = get_logger()


async def get_price(client, retries=3, delay=1):
    for attempt in range(1, retries + 1):
        try:
            log.info(f"[get_price] Attempt {attempt}/{retries}...")

            ticker = await client.get_symbol_ticker(symbol=TRADE_SYMBOL)

            if not ticker or ticker.get("price") is None:
                log.error("[get_price] Error: API returned empty or null price.")
                raise ValueError("Price is None")

            return float(ticker["price"])

        except Exception as e:
            log.error(f"[get_price] Error: {e}")

            if attempt < retries:
                log.warning(f"[get_price] Retrying in {delay}s...")
                await asyncio.sleep(delay)
            else:
                log.error("[get_price] Max retries reached. Failed to fetch price.")
                return None
