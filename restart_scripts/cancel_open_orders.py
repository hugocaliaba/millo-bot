from binance.client import Client
from binance.exceptions import BinanceAPIException
from dotenv import load_dotenv
import os

load_dotenv()

API_KEY = os.getenv("Testnet_API_Key")
SECRET_KEY = os.getenv("Testnet_Secret_Key")

# Create Binance Spot Testnet client
client = Client(API_KEY, SECRET_KEY, testnet=True)

def cancel_all_open_orders():
    try:
        # Get all open orders across all symbols
        open_orders = client.get_open_orders()
        
        if not open_orders:
            print("No open orders found.")
            return
        
        print(f"Found {len(open_orders)} open orders. Cancelling...\n")

        for order in open_orders:
            symbol = order["symbol"]
            order_id = order["orderId"]

            try:
                result = client.cancel_order(symbol=symbol, orderId=order_id)
                print(f"Cancelled order {order_id} ({symbol})")
            except BinanceAPIException as e:
                print(f"Failed to cancel order {order_id} ({symbol}): {e.message}")

        print("\nAll cancel operations attempted.")
    
    except BinanceAPIException as e:
        print(f"Error fetching open orders: {e.message}")


if __name__ == "__main__":
    cancel_all_open_orders()

# TO RUN: python3 -m restart_scripts.cancel_open_orders

