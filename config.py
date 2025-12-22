# ==============================
# TRADING PAIR SETTINGS
# ==============================

# The asset being traded. This is the coin you buy and sell to generate profit.
BASE_ASSET = "SOL"

# The pricing asset. This is the currency you spend to buy the base asset and receive when selling it.
QUOTE_ASSET = "USDT"

# The market pair we trade on Binance (e.g., BTC + USDT = BTCUSDT).
TRADE_SYMBOL = BASE_ASSET + QUOTE_ASSET

# ==============================
# TRADE SIZE & POSITION SETTINGS
# ==============================

# The balance is divided into 50 portions; each trade uses one portion
TRADE_SIZE = 167

# ==========================
# SELL & REBUY SETTINGS
# ==========================

# Profit margin for selling (percentage):
# We want to place a sell order at a percentage above our buy price.
# For example, if we buy BTC at 95,000 USDT and SELL_MARGIN = 0.15 (%),
# we will place a sell order at 95,142.5 USDT (95,000 * 1.0015).
SELL_MARGIN = 0.8

# Price change threshold to trigger a rebuy (percentage):
# If the market moves up or down by this percentage from our last buy price, we rebuy.
# Example: Last buy price = 95,000 USDT, PRICE_CHANGE_THRESHOLD = 0.15 (%)
# - If price rises to 95,142.5 → we rebuy
# - If price drops to 94,857.5 → we rebuy
PRICE_CHANGE_THRESHOLD = 0.05

# Percentage added to the sell price after each "would match and take" rejection.
# We slightly increase the sell price on each retry to improve the chance of the order qualifying as a maker.
SELL_PRICE_INCREMENT = 0.10

# ==============================
# STOP-LOSS SETTINGS
# ==============================

# Enable or disable the stop-loss mechanism.
# If True → a protective stop-loss order will be placed after each buy.
STOP_LOSS = True  

# The percentage drop from the buy price that triggers the stop-loss.
# Example: Buy at 100 USDT, STOP_LOSS_PERCENT = 25 → stop triggers at 75 USDT.
# Ignored if STOP_LOSS = False.
STOP_LOSS_PERCENT = 25  

# Additional percentage below the stop price where the actual stop-limit order’s limit price will be placed.
# This helps prevent the order from failing during fast price movements.
# Example: Stop price = 75, SL_LIMIT_OFFSET = 0.5 → limit price = 74.625
# Ignored if STOP_LOSS = False.
SL_LIMIT_OFFSET = 0.5

# The percentage by which the stop-loss distance is increased on each retry if Binance 
# rejects the STOP-LOSS order with the error: "Stop price would trigger immediately".
#
# Example:
#   STOP_LOSS_PERCENT = 0.09   → initial stop is 0.09% below buy price
#   SL_ADJUST_PERCENT_PER_RETRY = 0.1
#
#   If Binance rejects the order:
#       Retry 1 → stop adjusted to 0.19% below buy price
#       Retry 2 → stop adjusted to 0.29% below buy price
#       Retry 3 → stop adjusted to 0.39% below buy price
#
# This makes the stop-loss safer on each retry and increases the chance of the order being accepted.
SL_ADJUST_PERCENT_PER_RETRY = 0.1

# ==============================
# TIMEOUT SETTINGS
# ==============================

# Maximum time to wait for a buy order to complete.
MAX_WAIT_SECONDS = 45

# Time interval between each status check of a buy order
POLL_INTERVAL_SECONDS = 3  

# ==============================
# HEALTH CHECKS
# ==============================

# Enable or disable periodic bot health checks.
# Useful for debugging or monitoring system performance.
HEALTH_CHECKS = False  

# ==============================
# DATA PERSISTENCE
# ==============================

# File where cancelled sell orders are saved.
# This allows the bot to remember past cancelled orders after restarting.
CANCELLED_ORDERS_FILE = "cancelled_sell_orders.json"

REDIS_TP_KEY = "open_orders:limit_maker_sell" # Take profit orders
REDIS_SL_KEY = "open_orders:stop_limit_sell" # Stop loss orders
