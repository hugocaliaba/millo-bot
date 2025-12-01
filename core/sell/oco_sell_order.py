from bot_config import SELL_MARGIN, TRADE_SYMBOL, QUOTE_ASSET, BASE_ASSET, STOP_LOSS_PERCENT, SL_LIMIT_OFFSET
from core.shared.client import client
from utils.format.binance_format import get_filters, format_price, format_quantity
from core.sell.cancel_orders.slot_available import ensure_order_slot_available
from core.shared.balance import get_balance
from decimal import Decimal
from logs.logger_config import get_logger

log = get_logger()

REQUIRED_SLOTS = 2 # OCO adds 2 orders to the EXCHANGE_MAX_ORDERS filter and the MAX_NUM_ORDERS filter.


# Place a oco sell order
def place_oco_sell(buy_quantity, last_buy_price, buy_order_id):
    try:
        base_balance = get_balance(BASE_ASSET)
        quote_balance = get_balance(QUOTE_ASSET)
        log.info(
            f"Starting OCO selling process. Balance before placing OCO order: "
            f"{format(base_balance, 'f')} {BASE_ASSET} and "
            f"{format(quote_balance, 'f')} {QUOTE_ASSET}"
        )
        log.info(f"We will sell what we bought in Buy Order {buy_order_id}")

        # -----------------------------------------------
        # 1) Calculate required OCO prices
        # -----------------------------------------------
        
        # Take-profit limit price
        take_profit_raw = last_buy_price + Decimal(str(SELL_MARGIN)) 

        # Stop loss trigger as percentage of last_buy_price
        stop_price_raw = last_buy_price * (Decimal("1") - Decimal(str(STOP_LOSS_PERCENT)) / Decimal("100")) 

        # Actual stop-limit price as percentage below stop_price_raw 
        stop_limit_raw = stop_price_raw * (Decimal("1") - Decimal(str(SL_LIMIT_OFFSET)) / Decimal("100"))  

        # -----------------------------------------------
        # 2) Format quantity and prices
        # -----------------------------------------------

        filters = get_filters(TRADE_SYMBOL)
        step_size = filters["stepSize"]
        tick_size = filters["tickSize"]

        formatted_quantity =  format_quantity(buy_quantity, step_size)
        formatted_tp_price =  format_price(take_profit_raw, tick_size)
        formatted_stop_price =  format_price(stop_price_raw, tick_size)
        formatted_stop_limit_price =  format_price(stop_limit_raw, tick_size)

        # -----------------------------------------------
        # 3) Ensure we have free slot for a new order
        # -----------------------------------------------

        ensure_order_slot_available(REQUIRED_SLOTS)

        log.info(
            f"[REQUEST TO API] PLACING OCO SELL ORDER:"
            f" TP Limit Price: {formatted_tp_price}"
            f" Stop Price: {formatted_stop_price}"
            f" Stop-Limit Price: {formatted_stop_limit_price}"
            f" Quantity: {formatted_quantity}"
        )

        # # -----------------------------------------------
        # # 4) Place OCO Order
        # # -----------------------------------------------

        response = client.rest_api.order_oco(
            symbol=TRADE_SYMBOL,
            side="SELL",
            quantity=formatted_quantity,
            price=formatted_tp_price,    # Take-profit
            stop_price=formatted_stop_price,    # Stop-loss trigger
            stop_limit_price=formatted_stop_limit_price,    # Stop-limit
            stop_limit_time_in_force="GTC",
            list_client_order_id=buy_order_id,    # A unique Id for the entire orderList
            limit_client_order_id=buy_order_id,    # A unique Id for the limit order
        )
        data = response.data()

        tp_order = data.orders[1]   # LIMIT_MAKER (take-profit)
        sl_order = data.orders[0]   # STOP_LOSS_LIMIT (stop-loss)
        log.info(
            f"[REQUEST RESPONSE] OCO SELL order placed."
            f" OrderListId: {data.order_list_id}"
            f" TP Order ID: {tp_order.order_id}"
            f" SL Order ID: {sl_order.order_id}"
        )

        # # -----------------------------------------------
        # # 5) Recheck balances after placing order
        # # -----------------------------------------------

        base_balance =  get_balance(BASE_ASSET)
        quote_balance =  get_balance(QUOTE_ASSET)
        log.info(
            f"Balance after placing OCO order: "
            f"{format(base_balance, 'f')} {BASE_ASSET} and "
            f"{format(quote_balance, 'f')} {QUOTE_ASSET}"
        )

    except Exception as e:
        log.error(f"[place_oco_sell] Unexpected error: {e}")