from bot_config import TRADE_SYMBOL
from logger_config import get_logger


log = get_logger()

# Get current market price
async def get_price(client):
    ticker = await client.get_symbol_ticker(symbol=TRADE_SYMBOL)
    return float(ticker["price"])