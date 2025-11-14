from datetime import datetime

def log_buy_order_details(order):
    try: 
        """Logs important details of a Binance Market Buy order."""
        print("\n=== BUY ORDER EXECUTED ===")
        
        # Timestamp
        timestamp = datetime.fromtimestamp(order['transactTime'] / 1000)
        print(f"Symbol: {order['symbol']}")
        print(f"Side: {order['side']} | Type: {order['type']} | Status: {order['status']}")
        print(f"Time: {timestamp}")

        # Quantities and costs
        print(f"Original Quantity: {order['origQty']} BTC")
        print(f"Executed Quantity: {order['executedQty']} BTC")
        print(f"Total Cost (USDT): {order['cummulativeQuoteQty']}")

        # Fill details
        if order.get('fills'):
            num_fills = len(order['fills'])
            fill = order['fills'][0]  # For small market orders, usually only one fill
            print(f"Number of Fills: {num_fills}")
            print(f"(First Fill) Price: {fill['price']} USDT/BTC")
            print(f"(First Fill) Commission: {fill['commission']} {fill['commissionAsset']}")
            print(f"(First Fill) Trade ID: {fill['tradeId']}")

        print("==========================\n")

    except Exception as e:
        print(f"Error in log_buy_order_details(). Unexpected error: {e}")


def get_buy_price(order):
    """
    Binance does NOT return a single "buy price" field for market orders.
    Instead, a market order can be filled in multiple parts ("fills"), each at
    its own execution price and quantity. 
    So we must calculate the weighted average fill price manually.

    This function performs that calculation and returns the real buy price
    based on the actual fills returned by the Binance API.
    """
    try:
        fills = order.get('fills', [])
        if not fills:
            return None  # Should not happen for market orders

        total_cost = sum(float(f['price']) * float(f['qty']) for f in fills)
        total_qty = sum(float(f['qty']) for f in fills)
        return total_cost / total_qty
    
    except Exception as e:
        print(f"Error in get_buy_price(). Unexpected error: {e}")