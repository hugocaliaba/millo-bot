import time
import asyncio
from bot_config import TRADE_SYMBOL

async def cancel_order(client, order_id, retries=3, delay=1):
    for attempt in range(1, retries + 1):
        try:
            print(f"Cancel attempt {attempt}/{retries}...")
            response = await client.cancel_order(symbol=TRADE_SYMBOL, orderId=order_id)
            print(f"Order {order_id} canceled successfully.")
            return response

        except Exception as e:
            print(f"Error in cancel_order(). Unexpected error: {e}")

            if attempt < retries:
                print(f"Retrying in {delay}s...")
                ##time.sleep(delay)
                await asyncio.sleep(delay)
            else:
                print("Error in cancel_order(). Max retries reached. Cancel failed.")
                return None