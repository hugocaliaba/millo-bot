import os
from dotenv import load_dotenv
from binance import AsyncClient

## ACOUNTS AND KEYS
async def get_async_client():
    """ Loads API keys from .env and creates an async Binance client. """
    load_dotenv()
    api_key = os.getenv("Testnet_API_Key")
    api_secret = os.getenv("Testnet_Secret_Key")

    if not api_key or not api_secret:
        raise ValueError("API key and secret key must be set in the .env file.")

    client = await AsyncClient.create(api_key, api_secret, testnet=True)
    client.API_URL = 'https://testnet.binance.vision/api' ## Esto es solo para el server aws

    return client

# BOT PARAMETERS
BASE_ASSET = "SOL"  # The asset being traded. This is the coin you buy and sell to generate profit.
QUOTE_ASSET = "USDT"    # The pricing asset. This is the currency you spend to buy the base asset and receive when selling it.
TRADE_SYMBOL = BASE_ASSET + QUOTE_ASSET    # The market pair we trade on Binance (e.g., BTC + USDT = BTCUSDT).

TRADE_SIZE = 50  # The balance is divided into 50 portions; each trade uses one portion

SELL_MARGIN = 0.33  # above buy price
PRICE_CHANGE_THRESHOLD = 0.33  # price movement to rebuy

TIMEOUT_EN_MILISEGUNDOS = 0.75 * 60 * 1000 # minutos espera maximo entre compras