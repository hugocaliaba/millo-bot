from core.shared.client import client
from core.shared.orders import cancel_order
from config import TRADE_SYMBOL
from sockets.websocket_api import connect_websocket_api
import asyncio

async def cancel_all_open_orders():
    try:
        await connect_websocket_api()
        response = client.rest_api.get_open_orders(symbol=TRADE_SYMBOL)
        open_orders = response.data()

        if not open_orders:
            print("No open orders found.")
            return

        print(f"Found {len(open_orders)} open orders. Cancelling...")

        for order in open_orders:
            order_id = order.order_id

            try:
                await cancel_order(order_id)
                print(f"Cancelled order {order_id}")

            except Exception as e:
                print(f"Failed to cancel order {order_id}: {e}")

        print("All cancel operations attempted.")

    except Exception as e:
        print(f"Error canceling open orders: {e}")

    finally:
        # Close WebSocket connection
        await client.websocket_api.close_connection()


if __name__ == "__main__":
    asyncio.run(cancel_all_open_orders())

# TO RUN: python3 -m scripts.cancel_open_orders

