from config import SELL_MARGIN, TRADE_SYMBOL, QUOTE_ASSET, BASE_ASSET
from core.shared.client import client
from core.shared.slot_available import ensure_order_slot_available
from utils.format.binance_format import get_filters, format_price, format_quantity
from core.shared.balance import get_balance
from persistence.crud import db_create_limit_sell
from decimal import Decimal
from logs.logger_config import get_logger

log = get_logger()
REQUIRED_SLOTS = 1


# Place a limit sell order
async def place_limit_sell(buy_quantity, last_buy_price, buy_order_id):
    try:

        base_balance = get_balance(BASE_ASSET)
        quote_balance = get_balance(QUOTE_ASSET)

        log.info(f'Starting selling process. Balance before placing sell order: {base_balance} {BASE_ASSET} and {quote_balance} {QUOTE_ASSET}')
        log.info(f'We will sell what we bought in Buy Order {buy_order_id}')

        # Calculate desired sell price
        raw_sell_price = last_buy_price + Decimal(str(SELL_MARGIN))

        # Format quantity and price 
        filters = get_filters(TRADE_SYMBOL)
        step_size = filters["stepSize"]
        tick_size = filters["tickSize"] 

        formatted_quantity = format_quantity(buy_quantity, step_size)
        formatted_price = format_price(raw_sell_price, tick_size)
        
        # Ensure we do not exceed Binance's max open orders limit before placing a new sell order.
        # If the limit would be exceeded, cancel the existing sell order that is farthest from the 
        # current price to free up a slot for the new order.
        await ensure_order_slot_available(REQUIRED_SLOTS)

        log.info(f"PLACING LIMIT SELL ORDER. Price: {formatted_price} Quantity: {formatted_quantity} ")

        # PLACE LIMIT MAKER SELL ORDER
        response = client.rest_api.new_order(
            symbol=TRADE_SYMBOL,
            side="SELL",
            type="LIMIT_MAKER", # Automatically canceled if it would fill immediately as a taker. This prevents taker fees.
            quantity=formatted_quantity,
            price=formatted_price,
            new_client_order_id=f"{buy_order_id}--TP",
            new_order_resp_type="FULL" # Tell Binance to respond with the full order details.
        )
        order = response.data()

        log.info(f"SELL order placed. ID: {order.order_id}")

        # Get balance again to see the changes after executing the sell order
        base_balance =  get_balance(BASE_ASSET)
        quote_balance = get_balance(QUOTE_ASSET)
        log.info(f'Balance after placing sell order: {base_balance} {BASE_ASSET} {quote_balance} {QUOTE_ASSET}')
        
        # Save the new order in the database
        db_create_limit_sell(
            binance_id=order.order_id,
            symbol=order.symbol,
            buy_order_id=order.client_order_id,
            price=order.price,
            quantity=order.orig_qty
        )
        
        return order

    except Exception as e:
        log.error(f"[place_limit_sell] Error placing sell order for buy order {buy_order_id}: {e}")
        return None




