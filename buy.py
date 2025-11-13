from datetime import datetime

def log_buy_order_details(order):
    """Logs important details of a Binance BUY order (market) in a clear way."""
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
        print(f"Fill Price: {fill['price']} USDT/BTC")
        print(f"Commission: {fill['commission']} {fill['commissionAsset']}")
        print(f"Trade ID: {fill['tradeId']}")

    print("==========================\n")