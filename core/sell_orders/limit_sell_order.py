from bot_config import SELL_MARGIN, TRADE_SYMBOL, TRADE_SIZE
from binance.exceptions import BinanceAPIException


# Place a limit sell order
async def place_limit_sell(client, buy_price):
    sell_price = round(buy_price * (1 + SELL_MARGIN), 2)
    try:
        order = await client.order_limit_sell(
            symbol=TRADE_SYMBOL, quantity=TRADE_SIZE, price=str(sell_price), timeInForce="GTC"
        )
        print(f"Placed sell order for {TRADE_SIZE} BTC at: {sell_price}")
    except BinanceAPIException as e:
        print(f"Error placing sell order: {e}")