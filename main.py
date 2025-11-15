from binance.client import Client
from bot_config import BASE_ASSET, PRICE_CHANGE_THRESHOLD
from core.buy_orders.limit_buy_order import place_limit_buy
from core.sell_orders.limit_sell_order import place_limit_sell
from core.shared.price import get_price
from dotenv import load_dotenv
import os
import time


# Load API keys from .env
load_dotenv()
API_KEY = os.getenv("Testnet_API_Key")
SECRET_KEY = os.getenv("Testnet_Secret_Key")

# Initialize Binance client
client = Client(API_KEY, SECRET_KEY, testnet=True)

# Global variables
last_buy_price = None
    

# Main trading loop
def trade_loop():
    global last_buy_price
    print('Last buy price:', last_buy_price)
    while True:
        try:
            current_price = get_price(client)
            print('Current price:', current_price)

            # This should happen ONLY when we start the bot. If it happens in another moment is probably a bug.
            if last_buy_price is None: 
                print('There is no last buy price, so we will buy at the current price.')
                quantity_bought = place_limit_buy(client)
                print(f'Quantity bought: {quantity_bought} {BASE_ASSET}')
                
                # If there is a quantity_bought means that the buy order was successfully executed.
                # So now we can place a sell order to sell what we bought for a higher price.
                if quantity_bought:
                    place_limit_sell(client, quantity_bought)
                
                continue # Skip the rest of the current iteration and jump to the next iteration.

            price_change = abs(current_price - last_buy_price) / last_buy_price

            if price_change >= PRICE_CHANGE_THRESHOLD:
                quantity_bought = place_limit_buy(client)
                if last_buy_price:
                    place_limit_sell(client, quantity_bought)

            time.sleep(5)  # Avoid hitting rate limits
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(10)

if __name__ == "__main__":
    trade_loop()

