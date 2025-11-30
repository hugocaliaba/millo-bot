BASE_ASSET = "SOL"  # The asset being traded. This is the coin you buy and sell to generate profit.
QUOTE_ASSET = "USDT"    # The pricing asset. This is the currency you spend to buy the base asset and receive when selling it.
TRADE_SYMBOL = BASE_ASSET + QUOTE_ASSET    # The market pair we trade on Binance (e.g., BTC + USDT = BTCUSDT).

TRADE_SIZE = 50  # The balance is divided into 50 portions; each trade uses one portion

SELL_MARGIN = 0.1  # above buy price
PRICE_CHANGE_THRESHOLD = 0.1  # price movement to rebuy

TIMEOUT_EN_MILISEGUNDOS = 0.75 * 60 * 1000 # minutos espera maximo entre compras

HEALTH_CHECKS = False # Enable or disable health checks.