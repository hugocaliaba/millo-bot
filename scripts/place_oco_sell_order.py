from core.shared.client import client
from bot_config import TRADE_SYMBOL

quantity = '0.5',
tp_price = '131.20'
stop_price = '131.05'
stop_limit_price = '131.00'

def place_oco_sell():
    response = client.rest_api.order_oco(
        symbol=TRADE_SYMBOL,
        side="SELL",
        quantity=quantity,
        price=tp_price,    # Take-profit
        stop_price=stop_price,    # Stop-loss trigger
        stop_limit_price=stop_limit_price,    # Stop-limit
        stop_limit_time_in_force="GTC",
        list_client_order_id="script_generated",    # A unique Id for the entire orderList
        limit_client_order_id="script_generated",    # A unique Id for the limit order
    )
    data = response.data()

    tp_order = data.orders[1]   # LIMIT_MAKER (take-profit)
    sl_order = data.orders[0]   # STOP_LOSS_LIMIT (stop-loss)

    print(
        f"[REQUEST RESPONSE] OCO SELL order placed."
        f" OrderListId: {data.order_list_id}"
        f" TP Order ID: {tp_order.order_id}"
        f" SL Order ID: {sl_order.order_id}"
    )

if __name__ == "__main__":
    place_oco_sell()

# TO RUN: python3 -m scripts.place_oco_sell_order