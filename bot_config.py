# BOT PARAMETERS

BASE_ASSET = "BTC"  # The asset being traded. This is the coin you buy and sell to generate profit.
QUOTE_ASSET = "USDT"    # The pricing asset. This is the currency you spend to buy the base asset and receive when selling it.
TRADE_SYMBOL = BASE_ASSET + QUOTE_ASSET    # The market pair we trade on Binance (e.g., BTC + USDT = BTCUSDT).

SELL_MARGIN = 0.001  # 0.1% above buy price
TRADE_SIZE = 0.02  # 2% of balance per trade
PRICE_CHANGE_THRESHOLD = 0.003  # 0.3% price movement to rebuy