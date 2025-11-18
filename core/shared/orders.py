import time
from bot_config import TRADE_SYMBOL


def cancel_order(client, order_id, retries=3, delay=1):
    for attempt in range(1, retries + 1):
        try:
            print(f"[cancel_order] Cancel attempt {attempt}/{retries}...")
            response = client.cancel_order(symbol=TRADE_SYMBOL, orderId=order_id)
            print(f"[cancel_order] Order {order_id} canceled successfully.")
            return response

        except Exception as e:
            print(f"[cancel_order] Unexpected error: {e}")

            if attempt < retries:
                print(f"[cancel_order] Retrying in {delay}s...")
                time.sleep(delay)
            else:
                print("[cancel_order] Error. Max retries reached. Cancel failed.")
                return None
            

def get_max_open_orders(client, retries=3, delay=1):
    for attempt in range(1, retries + 1):
        try:
            print(f"[get_max_open_orders] Attempt {attempt}/{retries}...")

            info = client.get_exchange_info()

            for symbol in info["symbols"]:
                if symbol["symbol"] == TRADE_SYMBOL:
                    for f in symbol["filters"]:
                        if f["filterType"] == "MAX_NUM_ORDERS":
                            value = int(f["maxNumOrders"])
                            return value

            print("[get_max_open_orders] Error: MAX_NUM_ORDERS filter not found.")
            return None  # If symbol exists but filter missing

        except Exception as e:
            print(f"[get_max_open_orders] Error. Unexpected error: {e}")

            if attempt < retries:
                print(f"[get_max_open_orders] Retrying in {delay}s...\n")
                time.sleep(delay)
            else:
                print("[get_max_open_orders] Error. Max retries reached. Failed.\n")
                return None

                