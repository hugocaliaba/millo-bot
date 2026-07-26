# ==============================
# TRADING PAIR SETTINGS
# ==============================

# The asset being traded. This is the coin you buy and sell to generate profit.
BASE_ASSET = "SOL"

# The pricing asset. Currency you spend to buy the base asset and receive when selling.
QUOTE_ASSET = "USDT"

# The market pair traded on Binance (e.g., BTC + USDT = BTCUSDT).
TRADE_SYMBOL = BASE_ASSET + QUOTE_ASSET

# ==============================
# TRADE SIZE & POSITION SETTINGS
# ==============================

# The balance is divided into TRADE_SIZE portions; each trade uses one portion.
TRADE_SIZE = 167

# ==========================
# SELL & REBUY SETTINGS
# ==========================

# Profit margin for selling (percentage).
# Example: buy SOL at 95,000 USDT with SELL_MARGIN = 0.15 →
#   sell target = 95,142.5 USDT (95,000 × 1.0015).
SELL_MARGIN = 0.15

# Price movement required to trigger a new buy (percentage).
# Example: last buy = 95,000 USDT, PRICE_CHANGE_THRESHOLD = 0.15 →
#   rebuy triggers above 95,142.5 or below 94,857.5.
PRICE_CHANGE_THRESHOLD = 0.15

# Percentage added to the sell price after each "would immediately match" rejection.
# Slightly increases the sell price on each retry so the order qualifies as a maker.
SELL_PRICE_INCREMENT = 0.10

# ==============================
# STOP-LOSS SETTINGS
# ==============================

# Enable or disable the stop-loss mechanism.
# If True, a protective stop-loss order is placed after each buy (uses OCO orders).
STOP_LOSS = False

# Percentage drop from the buy price that triggers the stop-loss.
# Example: buy at 100 USDT, STOP_LOSS_PERCENT = 25 → stop triggers at 75 USDT.
# Ignored when STOP_LOSS = False.
STOP_LOSS_PERCENT = 25

# Percentage below the stop price used as the stop-limit order's limit price.
# Provides a small buffer during fast price movements.
# Example: stop price = 75, SL_LIMIT_OFFSET = 0.5 → limit price = 74.625.
# Ignored when STOP_LOSS = False.
SL_LIMIT_OFFSET = 0.5

# ==============================
# TIMEOUT SETTINGS
# ==============================

# Maximum time (in seconds) to wait for a buy order to fill before cancelling it.
MAX_WAIT_SECONDS = 45

# Polling interval (in seconds) between order status checks.
POLL_INTERVAL_SECONDS = 3

# ==============================
# HEALTH CHECKS
# ==============================

# Enable periodic checks that every filled BUY has a corresponding SELL order.
HEALTH_CHECKS = False

# ==============================
# DATA PERSISTENCE
# ==============================

# File where cancelled sell orders are stored across bot restarts.
CANCELLED_ORDERS_FILE = "cancelled_sell_orders.json"
