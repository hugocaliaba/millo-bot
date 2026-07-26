from decimal import Decimal

import core.sell.cancel_orders.state as state
from config import TRADE_SYMBOL
from core.sell.cancel_orders.file import save_cancelled_orders_to_file
from core.shared.client import client
from core.shared.orders import cancel_order, get_max_open_orders
from core.shared.price import get_price
from logs.logger_config import get_logger

log = get_logger()


def ensure_order_slot_available(required_slots: int) -> None:
    """
    Ensure there is at least *required_slots* free open-order slot on Binance.

    If the exchange limit is reached, cancels the SELL order farthest from the
    current price (least likely to fill next) and persists it so it can be
    restored later. For OCO orders, Binance automatically cancels both legs.
    """
    try:
        # 1) Get current open orders
        response = client.rest_api.get_open_orders(symbol=TRADE_SYMBOL)
        open_orders = response.data()
        current_open_count = len(open_orders)

        # 2) Get Binance max open orders limit
        max_open_orders = get_max_open_orders(symbol=TRADE_SYMBOL)
        if not max_open_orders:
            log.error("[ensure_order_slot_available] Unable to get max_open_orders from Binance.")
            return

        # 3) Check if there are enough free slots
        if current_open_count + required_slots <= max_open_orders:
            return

        log.warning(
            f"[ensure_order_slot_available] Open-order limit reached "
            f"({current_open_count}/{max_open_orders}). A SELL order must be canceled."
        )

        # 4) Fetch market price to evaluate distance of SELL orders
        current_price = get_price()

        # 5) Extract SELL limit-like orders (OCO children included)
        open_sell_orders = [
            o
            for o in open_orders
            if o.side == "SELL" and o.type in ("LIMIT", "LIMIT_MAKER", "TAKE_PROFIT_LIMIT")
        ]

        if not open_sell_orders:
            log.error(
                "[ensure_order_slot_available] Open-order limit reached "
                "but no sell orders are available to cancel."
            )
            return

        # 6) Select the SELL order farthest from the current price
        def dist(o):
            return abs(float(o.price) - current_price)

        order_to_cancel = max(open_sell_orders, key=dist)

        log.info(
            f"[ensure_order_slot_available] Cancelling SELL order {order_to_cancel.order_id} "
            f"at {order_to_cancel.price} (farthest from current price {current_price}). "
            "If part of an OCO, Binance will also cancel the associated STOP-LOSS order."
        )

        # 7) Cancel the order. If OCO, Binance auto-cancels both legs.
        cancel_order(order_to_cancel.order_id)

        log.info(
            f"[ensure_order_slot_available] Sell order {order_to_cancel.order_id} canceled. "
            f"{required_slots} slot(s) freed."
        )

        # 8) Save cancellation to file so it can be restored later
        state.cancelled_sell_orders.append({
            "orderId": order_to_cancel.order_id,
            "price": Decimal(order_to_cancel.price),
            "quantity": Decimal(order_to_cancel.orig_qty),
            "original_buy_order_id": order_to_cancel.client_order_id,
        })

        save_cancelled_orders_to_file()
        log.info(
            f"[ensure_order_slot_available] Sell order {order_to_cancel.order_id} "
            "saved to cancelled-orders file."
        )

    except Exception as e:
        log.error(f"[ensure_order_slot_available] Unexpected error: {e}")
