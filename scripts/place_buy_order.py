 
from core.shared.client import client
from bot_config import TRADE_SYMBOL

def place_buy_order():
    response = client.rest_api.new_order(
        symbol=TRADE_SYMBOL,
        side="BUY",
        type="MARKET",
        quantity='0.5'
    )
    order = response.data()

    print(f"[REQUEST TO API] BUY ORDER {order.order_id} PLACED. User socket will confirm.")

if __name__ == "__main__":
    place_buy_order()

# TO RUN: python3 -m scripts.place_buy_order