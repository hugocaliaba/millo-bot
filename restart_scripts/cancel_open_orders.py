from core.shared.client import client
from core.shared.orders import cancel_order
from bot_config import TRADE_SYMBOL

def cancel_all_open_orders():
    try:
        response = client.rest_api.get_open_orders(symbol=TRADE_SYMBOL)
        open_orders = response.data()    
        
        if not open_orders:
            print("No open orders found.")
            return
        
        print(f"Found {len(open_orders)} open orders. Cancelling...")

        for order in open_orders:
            order_id = order.order_id

            try:
                cancel_order(order_id)
                print(f"Cancelled order {order_id}")

            except Exception as e:
                print(f"Failed to cancel order {order_id}: {e}")

        print("All cancel operations attempted.")
    
    except Exception as e:
        print(f"Error canceling open orders: {e}")


if __name__ == "__main__":
    cancel_all_open_orders()

# TO RUN: python3 -m restart_scripts.cancel_open_orders

