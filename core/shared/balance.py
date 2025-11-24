from binance.exceptions import BinanceAPIException
from logger_config import get_logger
import asyncio
from decimal import Decimal

log = get_logger()


# Get balance for the specified asset
async def get_balance(client, asset, retries=3, delay=1):
    for attempt in range(1, retries + 1):
        try:
            balance_response = await client.get_asset_balance(asset=asset)
            balance = Decimal(str(balance_response["free"]))
            return balance

        except BinanceAPIException as e:
            log.error(f"[get_balance] Binance API error: {e}")

        except Exception as e:
            log.error(f"[get_balance] Unexpected error: {e}")

        if attempt < retries:
            log.info(f"[get_balance] Retry {attempt}/{retries} failed. Retrying in {delay}s...")
            await asyncio.sleep(delay)
        else:
            log.error(f"[get_balance] Max retries reached ({retries}). Returning None.")
            return None