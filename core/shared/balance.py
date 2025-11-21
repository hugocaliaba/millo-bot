from binance.exceptions import BinanceAPIException
from logger_config import get_logger

log = get_logger()


# Get balance for the specified asset
async def get_balance(client, asset):
        try:
            balance = float((await client.get_asset_balance(asset=asset))["free"])
            return balance
        
        except BinanceAPIException as e:
            log.error(f"[get_balance] Error. Binance API error: {e}")
            return None

        except Exception as e:
            log.error(f"[get_balance] Error. Unexpected error: {e}")
            return None