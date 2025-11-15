from bot_config import TRADE_SYMBOL

# Get current market price
def get_price(client):
    ticker = client.get_symbol_ticker(symbol=TRADE_SYMBOL)
    return float(ticker["price"])