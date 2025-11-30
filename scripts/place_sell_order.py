 
from core.shared.client import client
from bot_config import TRADE_SYMBOL

def place_sell_order():
    response = client.rest_api.new_order(
        symbol=TRADE_SYMBOL,
        side="SELL",
        type="LIMIT_MAKER",
        quantity="0.5",
        price="145",
        new_client_order_id='script_generated'
    )
    order = response.data()
    print(f"SELL order placed. ID: {order.order_id}")


if __name__ == "__main__":
    place_sell_order()

# TO RUN: python3 -m scripts.place_sell_order