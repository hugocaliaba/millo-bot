# ==============================
# TRADING PAIR SETTINGS
# ==============================

# The asset being traded. This is the coin you buy and sell to generate profit.
BASE_ASSET = "SOL"

# The pricing asset. This is the currency you spend to buy the base asset and receive when selling it.
QUOTE_ASSET = "USDT"

# The market pair we trade on Binance (e.g., BTC + USDT = BTCUSDT).
TRADE_SYMBOL = BASE_ASSET + QUOTE_ASSET                                                                                          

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

# Percentage adjustment applied on each retry when Binance rejects an order.
# This value is used for both TAKE PROFIT and STOP-LOSS orders:
#
# TAKE PROFIT (LIMIT_MAKER):
#   When Binance rejects with "Order would immediately match and take" (-2010):
#   → Increases the sell price UP by this percentage on each retry
#   → Makes the order more likely to qualify as a maker order
#   Example:
#     Initial sell price = 100 USDT
#     Retry 1 → 100.10 USDT (100 * 1.001)
#     Retry 2 → 100.20 USDT
#     Retry 3 → 100.30 USDT
#
# STOP-LOSS (STOP_LIMIT):
#   When Binance rejects with "Stop price would trigger immediately" (-2010):
#   → Increases the stop-loss distance DOWN by this percentage on each retry
#   → Moves the stop price further away from current market price
#   Example:
#     Buy price = 100 USDT, STOP_LOSS_PERCENT = 20%
#     Initial stop = 80 USDT (20% below)
#     Retry 1 → 79.9 USDT (20.1% below buy price)
#     Retry 2 → 79.8 USDT (20.2% below buy price)
#     Retry 3 → 79.7 USDT (20.3% below buy price)
RETRY_PRICE_ADJUSTMENT_PERCENT = 0.2

# ==============================
# STOP-LOSS SETTINGS
# ==============================

# Enable or disable the stop-loss mechanism.
# If True → a protective stop-loss order will be placed after each buy.
STOP_LOSS = True  

# The percentage drop from the buy price that triggers the stop-loss.
# Example: Buy at 100 USDT, STOP_LOSS_PERCENT = 25 → stop triggers at 75 USDT.
# Ignored if STOP_LOSS = False.
STOP_LOSS_PERCENT = 15  

# Additional percentage below the stop price where the actual stop-limit order's limit price will be placed.
# This helps prevent the order from failing during fast price movements.
# Example: Stop price = 75, SL_LIMIT_OFFSET = 0.5 → limit price = 74.625
# Ignored if STOP_LOSS = False.
SL_LIMIT_OFFSET = 0.5

# ==============================
# TRADE SIZE & POSITION SETTINGS
# ==============================

# The balance is divided into the portions specified here; each trade uses one portion
# We want the bot to survive a continuous price drop until it reaches the stop-loss zone where recovery begins.
#                                                                                                                                                               
# Example:                                                                                                                                                                                                                                                                                        
#   1. Price drops continuously: Bot buys every 0.1% (PRICE_CHANGE_THRESHOLD)                                                                            
#   2. Balance depletes: Each buy spends INITIAL_BALANCE / TRADE_SIZE                                                                                    
#   3. Stop-losses placed: Each at -20% (STOP_LOSS_PERCENT) from buy price                                                                               
#   4. Price must recover: Eventually hits stop-loss levels and recovers 80% of capital                                                                  
#                                                                                                                                                    
# The Key Insight:                                                                                                                                                                                                                                                                                          
#   How far can price drop before hitting the first stop-loss?                                                                                                                                                                                                                                             
#   If the bot buys at $100, the stop-loss is at $80 (20% drop). During that 20% drop, the bot buys every 0.1%:                                                                                                                                                                                           
#   Number of buys during a 20% drop = 20% / 0.1% = 200 buys                                                                                                                                                                                                                             
#   So the bot needs enough balance for 200 consecutive buys before stop-losses start triggering and recovering balance.                                                                                                                                                                                  
#   The Formula: TRADE_SIZE = STOP_LOSS_PERCENT / PRICE_CHANGE_THRESHOLD                                                                                                                                                                                                                                                       
TRADE_SIZE = STOP_LOSS_PERCENT / PRICE_CHANGE_THRESHOLD    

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

REDIS_TP_KEY = "open_orders:limit_maker_sell" # Take profit orders
REDIS_SL_KEY = "open_orders:stop_limit_sell" # Stop loss orders

# ==============================
# RESTORE SERVICE SETTINGS
# ==============================

# How often the restore service checks for orders to restore
CHECK_INTERVAL_SECONDS = 15
