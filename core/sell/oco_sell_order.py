from decimal import Decimal

from config import (
    BASE_ASSET,
    QUOTE_ASSET,
    SELL_MARGIN,
    SL_LIMIT_OFFSET,
    STOP_LOSS_PERCENT,
    TRADE_SYMBOL,
)
from core.sell.cancel_orders.slot_available import ensure_order_slot_available
from core.shared.balance import get_balance
from core.shared.client import client
from logs.logger_config import get_logger
from utils.format.binance_format import format_price, format_quantity, get_filters

log = get_logger()

# OCO counts as 2 orders toward both the EXCHANGE_MAX_ORDERS and MAX_NUM_ORDERS filters.
REQUIRED_SLOTS = 2


def place_oco_sell(buy_quantity, last_buy_price, buy_order_id):
    """Place an OCO (One-Cancels-the-Other) sell order combining take-profit and stop-loss."""
    try:
        base_balance = get_balance(BASE_ASSET)
        quote_balance = get_balance(QUOTE_ASSET)
        log.info(
            f"Starting OCO selling process. Balance before placing OCO order: "
            f"{format(base_balance, 'f')} {BASE_ASSET} and "
            f"{format(quote_balance, 'f')} {QUOTE_ASSET}"
        )
        log.info(f"Selling what was bought in buy order {buy_order_id}.")

        # 1) Calculate OCO prices
        take_profit_raw = last_buy_price + Decimal(str(SELL_MARGIN))

        stop_price_raw = last_buy_price * (
            Decimal("1") - Decimal(str(STOP_LOSS_PERCENT)) / Decimal("100")
        )

        stop_limit_raw = stop_price_raw * (
            Decimal("1") - Decimal(str(SL_LIMIT_OFFSET)) / Decimal("100")
        )

        # 2) Format quantity and prices
        filters = get_filters(TRADE_SYMBOL)
        step_size = filters["stepSize"]
        tick_size = filters["tickSize"]

        formatted_quantity = format_quantity(buy_quantity, step_size)
        formatted_tp_price = format_price(take_profit_raw, tick_size)
        formatted_stop_price = format_price(stop_price_raw, tick_size)
        formatted_stop_limit_price = format_price(stop_limit_raw, tick_size)

        # 3) Ensure free slots for both OCO legs
        ensure_order_slot_available(REQUIRED_SLOTS)

        log.info(
            f"[REQUEST TO API] PLACING OCO SELL ORDER:"
            f" TP Price: {formatted_tp_price}"
            f" Stop Price: {formatted_stop_price}"
            f" Stop-Limit Price: {formatted_stop_limit_price}"
            f" Qty: {formatted_quantity}"
        )

        # 4) Place OCO order
        response = client.rest_api.order_oco(
            symbol=TRADE_SYMBOL,
            side="SELL",
            quantity=formatted_quantity,
            price=formatted_tp_price,
            stop_price=formatted_stop_price,
            stop_limit_price=formatted_stop_limit_price,
            stop_limit_time_in_force="GTC",
            list_client_order_id=buy_order_id,
            limit_client_order_id=buy_order_id,
        )
        data = response.data()

        tp_order = data.orders[1]  # LIMIT_MAKER (take-profit)
        sl_order = data.orders[0]  # STOP_LOSS_LIMIT (stop-loss)
        log.info(
            f"[REQUEST RESPONSE] OCO SELL placed. "
            f"OrderListId: {data.order_list_id}  "
            f"TP: {tp_order.order_id}  SL: {sl_order.order_id}"
        )

        # 5) Recheck balances
        base_balance = get_balance(BASE_ASSET)
        quote_balance = get_balance(QUOTE_ASSET)
        log.info(
            f"Balance after placing OCO order: "
            f"{format(base_balance, 'f')} {BASE_ASSET} and "
            f"{format(quote_balance, 'f')} {QUOTE_ASSET}"
        )

    except Exception as e:
        log.error(f"[place_oco_sell] Unexpected error: {e}")
