# ==============================
# TRADING PAIR SETTINGS
# ==============================

# The asset being traded. This is the coin you buy and sell to generate profit.
BASE_ASSET = "BTC"

# The pricing asset. This is the currency you spend to buy the base asset and receive when selling it.
QUOTE_ASSET = "USDT"

# The market pair we trade on Binance (e.g., BTC + USDT = BTCUSDT).
TRADE_SYMBOL = BASE_ASSET + QUOTE_ASSET

# ==============================
# TRADE SIZE & POSITION SETTINGS
# ==============================

# Fraction of your total balance to use per trade.
# Example: If your total balance is $10,000 and TRADE_SIZE = 0.02, each trade will use 0.02 × 10,000 = $200.
# Note: The higher your balance, the larger the trade size; the lower the balance, the smaller the trade size.
TRADE_SIZE = 0.02  

# ==========================
# SELL & REBUY SETTINGS
# ==========================

# IMPORTANT: We highly recommend keeping these two values the same for simplicity,
# at least in the beginning.

# Fixed profit for selling:
# We want to place a sell order at a fixed dollar profit above our buy price.
# For example, if we buy BTC at 95,000 USDT and SELL_MARGIN = 400,
# we will place a sell order at 95,400 USDT.
# SELL_MARGIN = 400
SELL_MARGIN = 250

# Fixed price change to trigger a rebuy:
# If the market moves up or down by this fixed amount from our last buy price, we buy again.
# Example: Last buy price = 95,000 USDT, PRICE_CHANGE_TO_REBUY = 400
# - If price rises to 95,400 → we rebuy
# - If price drops to 94,600 → we rebuy
# PRICE_CHANGE_TO_REBUY = 400
PRICE_CHANGE_TO_REBUY = 250



