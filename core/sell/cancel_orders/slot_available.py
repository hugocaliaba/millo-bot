from core.shared.client import client
from bot_config import TRADE_SYMBOL
from logs.logger_config import get_logger
from core.shared.price import get_price
from core.shared.orders import cancel_order, get_max_open_orders
import core.sell.cancel_orders.state as state
from core.sell.cancel_orders.file import save_cancelled_orders_to_file
from decimal import Decimal

log = get_logger()

def ensure_order_slot_available(required_slots):
    try:
        # --------------------------------------------------------
        # 1) Get current open orders
        # --------------------------------------------------------
        response = client.rest_api.get_open_orders(symbol=TRADE_SYMBOL)
        open_orders = response.data()    
        current_open_count = len(open_orders)

        # --------------------------------------------------------
        # 2) Get Binance max open orders limit
        # --------------------------------------------------------
        max_open_orders = get_max_open_orders(symbol=TRADE_SYMBOL)
        if not max_open_orders:
            log.error("[ensure_order_slot_available] Error: Unable to get max_open_orders from Binance.")
            return

        # --------------------------------------------------------
        # 3) Check if there are enough free slots to place the order.
        # --------------------------------------------------------

        if current_open_count + required_slots <= max_open_orders:
            return  # Space available — no need to cancel anything

        log.warning(
            f"[ensure_order_slot_available] Open-order limit reached "
            f"({current_open_count}/{max_open_orders})."
        )
        log.warning("A SELL order must be canceled before placing a new order.")

        # --------------------------------------------------------
        # 4) Fetch market price to evaluate how far SELL orders are
        # --------------------------------------------------------
        current_price =  get_price()

        # --------------------------------------------------------
        # 5) Extract SELL limit-like orders (OCO children included)
        # --------------------------------------------------------
        open_sell_orders = [
            o for o in open_orders
            if o.side == "SELL" and o.type in ("LIMIT", "LIMIT_MAKER", "TAKE_PROFIT_LIMIT")
        ]

        if not open_sell_orders:
            log.error("[ensure_order_slot_available] Error: Open-order limit reached but no sell orders available to cancel")
            return

        # --------------------------------------------------------
        # 6) Select the SELL order farthest from price
        # --------------------------------------------------------
        def dist(o):
            return abs(float(o.price) - current_price)

        order_to_cancel = max(open_sell_orders, key=dist)

        log.info(
            f"[ensure_order_slot_available] Cancelling SELL order {order_to_cancel.order_id}"
            f" priced at {order_to_cancel.price} (farthest from current price {current_price})."
            f" If sell order was part of an OCO order, Binance will also auto-cancel it's associated STOP-LOSS order."
        )

        # --------------------------------------------------------
        # 7) Cancel the selected order
        #     If OCO, Binance auto-cancels both children.
        # --------------------------------------------------------
        cancel_order(order_to_cancel.order_id)

        log.info(
            f"[ensure_order_slot_available] ✔ Sell order {order_to_cancel.order_id} canceled."
            f" If sell order was part of an OCO order, Binance should have also cancelled it's associated STOP-LOSS order."
            f" {required_slots} Slots freed."
        )

        # --------------------------------------------------------
        # 8) Save cancellation to file
        # --------------------------------------------------------
        state.cancelled_sell_orders.append({
            "orderId": order_to_cancel.order_id,
            "price": Decimal(order_to_cancel.price),
            "quantity": Decimal(order_to_cancel.orig_qty),
            "original_buy_order_id": order_to_cancel.client_order_id
        })

        save_cancelled_orders_to_file()
        log.info(f"[ensure_order_slot_available] ✔ Sell order {order_to_cancel.order_id} saved to cancelled-orders file.")

    except Exception as e:
        log.error(f"[ensure_order_slot_available] Unexpected error: {e}")