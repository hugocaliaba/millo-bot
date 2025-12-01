BASE_ASSET = "SOL"  # The asset being traded. This is the coin you buy and sell to generate profit.
QUOTE_ASSET = "USDT"    # The pricing asset. This is the currency you spend to buy the base asset and receive when selling it.
TRADE_SYMBOL = BASE_ASSET + QUOTE_ASSET    # The market pair we trade on Binance (e.g., BTC + USDT = BTCUSDT).

TRADE_SIZE = 50  # The balance is divided into 50 portions; each trade uses one portion

SELL_MARGIN = 0.5  # above buy price
PRICE_CHANGE_THRESHOLD = 0.1  # price movement to rebuy

STOP_LOSS = True # Enable or disable stop loss.
STOP_LOSS_PERCENT = 25 # Percentage of the buy price at which to trigger the stop-loss. Useless if STOP_LOSS is False.
SL_LIMIT_OFFSET = 0.5 # Percentage below stop price for actual stop-limit order. Useless if STOP_LOSS is False.

TIMEOUT_EN_MILISEGUNDOS = 0.75 * 60 * 1000 # minutos espera maximo entre compras

HEALTH_CHECKS = False # Enable or disable health checks.

CANCELLED_ORDERS_FILE = "cancelled_sell_orders.json" # Archivo donde persistimos las ordenes de venta canceladas.
