from binance.client import Client
from bot_config import PRICE_CHANGE_TO_REBUY
from core.buy_orders.limit_buy_order import place_limit_buy
from core.sell_orders.limit_sell_order import place_limit_sell
from core.shared.price import get_price
from dotenv import load_dotenv
import os
import time
from logger_config import get_logger

# Load API keys from .env
load_dotenv()
API_KEY = os.getenv("Testnet_API_Key")
SECRET_KEY = os.getenv("Testnet_Secret_Key")

# Initialize Binance client
client = Client(API_KEY, SECRET_KEY, testnet=True)

# Global variables
last_buy_price = None

# Logger
log = get_logger()



def buy_and_place_sell_order():
    global last_buy_price

    # Execute the buy order. This attempts to buy the base asset and returns:
    #   - quantity_bought: the amount successfully bought
    #   - buy_price: the price at which the asset was bought
    #   - buy_order_id: the ID of the executed buy order
    quantity_bought, buy_price, buy_order_id = place_limit_buy(client)
    
    # If there is a quantity_bought, a buy_price, and a buy_order_id, 
    # it means that the buy order was successfully executed. So now we will:
    #   1. Update last_buy_price with the new buy_price
    #   2. Place a sell order to sell what we bought at a higher price.
    if quantity_bought and buy_price and buy_order_id:
        last_buy_price = buy_price
        log.info(f"Last buy price updated to: {last_buy_price}")
        place_limit_sell(client, quantity_bought, last_buy_price, buy_order_id)


def main_trade_loop():
    global last_buy_price
    log.info(f"Last buy price: {last_buy_price}")

    while True:
        try:
            current_price = get_price(client)
            log.info(f"Market Current Price: {current_price}")

            # Determine if this is the first buy
            is_first_buy = last_buy_price is None

            # If the market moves up or down by a fixed amount (PRICE_CHANGE_TO_REBUY) from our last buy price, we buy again.
            # Example: Last buy price = 95,000 USDT, PRICE_CHANGE_TO_REBUY = 400
            #   - If price rises to 95,400 → we rebuy
            #   - If price drops to 94,600 → we rebuy
            price_moved_enough = (
                last_buy_price is not None and 
                abs(current_price - last_buy_price) >= PRICE_CHANGE_TO_REBUY
            )

            if price_moved_enough:
                log.info('Market price moved enough from our last buy price, so we will buy at the current price.')
                buy_and_place_sell_order()

            elif is_first_buy:
                log.info('There is no last buy price, so we will buy at the market current price.')
                buy_and_place_sell_order()

            time.sleep(3)  # Avoid hitting rate limits
            
        except Exception as e:
            log.error(f"[main_trade_loop] Error. Unexpected error: {e}")
            time.sleep(3)

if __name__ == "__main__":
    main_trade_loop()






