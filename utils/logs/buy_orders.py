from bot_config import BASE_ASSET, QUOTE_ASSET


def log_limit_buy_order_status(order):
    try: 
        """Logs important details of a Binance Limit Buy order."""
        
        print(f"Symbol: {order['symbol']}")
        print(f"Side: {order['side']} | Type: {order['type']} | Status: {order['status']}")

        # Quantities and costs
        print(f"Original Quantity {BASE_ASSET}: {order['origQty']}")
        print(f"Executed Quantity {BASE_ASSET}: {order['executedQty']}")
        print(f"Total Cost {QUOTE_ASSET}: {order['cummulativeQuoteQty']}")
        print(f"Limit Price {QUOTE_ASSET}: {order.get('price', 'N/A')}")

        print("====================================")

    except Exception as e:
        print(f"[log_limit_buy_order_status] Error. Unexpected error: {e}")
