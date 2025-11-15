def log_buy_order_status(order):
    try: 
        """Logs important details of a Binance Market Buy order."""
        
        print(f"Symbol: {order['symbol']}")
        print(f"Side: {order['side']} | Type: {order['type']} | Status: {order['status']}")

        # Quantities and costs
        print(f"Original Quantity (BTC): {order['origQty']}") # TODO: Make symbol of the currency variable with BASE_ASSET
        print(f"Executed Quantity (BTC): {order['executedQty']}") # TODO: Make symbol of the currency variable with BASE_ASSET
        print(f"Total Cost (USDT): {order['cummulativeQuoteQty']}") # TODO: Make symbol of the currency variable with QUOTE_ASSET
        print(f"Limit Price (USDT): {order.get('price', 'N/A')}") # TODO: Make symbol of the currency variable with QUOTE_ASSET

        print("====================================")

    except Exception as e:
        print(f"Error in log_buy_order_details(). Unexpected error: {e}")
