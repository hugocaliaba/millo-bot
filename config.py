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
SELL_MARGIN = 0.15

# Price change threshold to trigger a rebuy (percentage):
# If the market moves up or down by this percentage from our last buy price, we rebuy.
# Example: Last buy price = 95,000 USDT, PRICE_CHANGE_THRESHOLD = 0.15 (%)
# - If price rises to 95,142.5 → we rebuy
# - If price drops to 94,857.5 → we rebuy
PRICE_CHANGE_THRESHOLD = 0.15

# Percentage added to the sell price after each "would match and take" rejection.
# We slightly increase the sell price on each retry to improve the chance of the order qualifying as a maker.
SELL_PRICE_INCREMENT = 0.10

# ==============================
# STOP-LOSS SETTINGS
# ==============================

# Enable or disable the stop-loss mechanism.
# If True → a protective stop-loss order will be placed after each buy.
STOP_LOSS = False  

# The percentage drop from the buy price that triggers the stop-loss.
# Example: Buy at 100 USDT, STOP_LOSS_PERCENT = 25 → stop triggers at 75 USDT.
# Ignored if STOP_LOSS = False.
STOP_LOSS_PERCENT = 25  

# Additional percentage below the stop price where the actual stop-limit order’s limit price will be placed.
# This helps prevent the order from failing during fast price movements.
# Example: Stop price = 75, SL_LIMIT_OFFSET = 0.5 → limit price = 74.625
# Ignored if STOP_LOSS = False.
SL_LIMIT_OFFSET = 0.5

# ==============================
# TIMEOUT SETTINGS
# ==============================

# Maximum time (in seconds) to wait for a buy order to complete.
MAX_WAIT_SECONDS = 45
# Time interval (in seconds) between each status check of the order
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
