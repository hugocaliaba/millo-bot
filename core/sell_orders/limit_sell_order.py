from bot_config import SELL_MARGIN, TRADE_SYMBOL, BASE_ASSET, QUOTE_ASSET
from binance.exceptions import BinanceAPIException
from utils.format.binance_format import get_filters, format_price, format_quantity
from core.shared.balance import get_balance


# Place a limit sell order
def place_limit_sell(client, quantity_to_sell, last_buy_price):

    base_balance = get_balance(client, BASE_ASSET)
    quote_balance = get_balance(client, QUOTE_ASSET)

    print(
        f'\nStarting selling process.'
        f'\nBalance before placing sell order:'
        f'\n- {base_balance} {BASE_ASSET}'
        f'\n- {quote_balance} {QUOTE_ASSET}'
    )

    # Calculate desired sell price
    raw_sell_price = last_buy_price * (1 + SELL_MARGIN)    
    
    # Format quantity and price 
    filters = get_filters(client, TRADE_SYMBOL)
    step_size = filters["stepSize"]
    tick_size = filters["tickSize"] 
    
    formatted_quantity = format_quantity(quantity_to_sell, step_size)
    formatted_price = format_price(raw_sell_price, tick_size)

    print(
        f"\n===== PLACING SELL ORDER: =====\n"
        f"Symbol: {TRADE_SYMBOL}\n"
        f"Price: {formatted_price} {QUOTE_ASSET}\n"
        f"Quantity: {formatted_quantity} {BASE_ASSET}\n"
        f"===================================="
    )

    try:
        order = client.create_order(
            symbol=TRADE_SYMBOL,
            side="SELL",
            type="LIMIT_MAKER",
            quantity=formatted_quantity,
            price=formatted_price
        )

        order_id = order["orderId"]

        print(
            f"\n===== SELL ORDER PLACED: =====\n"
            f"- Order ID: {order_id}\n"
            f"===================================="
        )

        # Sell order monitoring is not implemented yet
        print("\nCheck Binance directly to track sell order completion.")

        # Get balance again to see the changes after executing the sell order
        base_balance = get_balance(client, BASE_ASSET)
        quote_balance = get_balance(client, QUOTE_ASSET)
        print(
            f'\nBalance after placing sell order:'
            f'\n- {base_balance} {BASE_ASSET}'
            f'\n- {quote_balance} {QUOTE_ASSET}'
        )
    
    except BinanceAPIException as e:
        print(f"Error placing sell order: {e}")
    
    except Exception as e:
        print(f"Error in place_limit_sell(). Unexpected error: {e}")