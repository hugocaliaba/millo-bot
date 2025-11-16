from binance.client import Client
from bot_config import BASE_ASSET, PRICE_CHANGE_THRESHOLD
from core.buy_orders.limit_buy_order import place_limit_buy
from core.sell_orders.limit_sell_order import place_limit_sell

#NEW
import asyncio
from binance import AsyncClient, BinanceSocketManager
from bot_config import get_async_client
from bot_config import TRADE_SYMBOL, TRADE_SIZE

# Global variables
last_buy_price = None
    
async def listen_to_trades():
    client = await get_async_client()
    global last_buy_price
    print('last_buy_price:', last_buy_price)

    bsm = BinanceSocketManager(client)
    socket = bsm.trade_socket('BTCUSDT')
   
    async with socket as stream:
        while True:
            try:
                msg = await stream.recv()
                current_price = float(msg['p'])

                print(
                    f"====================================\n"
                    f'NEW CURRENT PRICE: {current_price}\n'
                    f"===================================="
                )

                if last_buy_price is None:
                    print('There is no last buy price, so we will buy at the current price.')
                    quantity_bought = await place_limit_buy(client, current_price)
                    print(f'Quantity bought: {quantity_bought} {BASE_ASSET}')
                    
                    # If there is a quantity_bought means that the buy order was successfully executed.
                    # So now we can place a sell order to sell what we bought for a higher price.
                    if quantity_bought:
                        place_limit_sell(client, quantity_bought)
                    continue # Skip the rest of the current iteration and jump to the next iteration.

                """ price_change = abs(current_price - last_buy_price) / last_buy_price

                if price_change >= PRICE_CHANGE_THRESHOLD:
                    quantity_bought = place_limit_buy(client)
                    if last_buy_price:
                        place_limit_sell(client, quantity_bought) """

                ##  time.sleep(5)  # Avoid hitting rate limits
            except Exception as e:
                print(f"Error: {e}")
                ##  time.sleep(10)

if __name__ == "__main__":
    print("Starting trading bot...")
asyncio.run(listen_to_trades())