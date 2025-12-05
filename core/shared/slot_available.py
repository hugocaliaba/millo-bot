from core.shared.client import client
from config import TRADE_SYMBOL
from logs.logger_config import get_logger
from core.shared.price import get_price
from core.shared.orders import cancel_order, get_max_open_orders
import core.sell.cancel_orders.state as state
from core.sell.cancel_orders.file import save_cancelled_orders_to_file
from decimal import Decimal
import asyncio

log = get_logger()


async def ensure_order_slot_available(required_slots):
    """
    Ensure that enough open-order slots are available on Binance before placing new orders.

    This function checks the user's current number of open orders and compares it against 
    Binance’s maximum allowed open orders. If there is not a free slots for the new order,
    it selects the SELL order priced farthest from the current market price and cancels it 
    to free space.

    Stores the cancelled order's details in the in-memory `state.cancelled_sell_orders`
    object and saves them to file.
    
    """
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
        # 5) Extract SELL limit-like orders
        # --------------------------------------------------------
        open_sell_orders = [
            o for o in open_orders
            if o.side == "SELL" and o.type in ("LIMIT", "LIMIT_MAKER", "TAKE_PROFIT_LIMIT", "STOP_LOSS_LIMIT")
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
            f"[ensure_order_slot_available] Cancelling {order_to_cancel.type} order {order_to_cancel.order_id}"
            f" priced at {order_to_cancel.price} (farthest from current price {current_price})."
        )

        # --------------------------------------------------------
        # 7) Cancel the selected order
        # --------------------------------------------------------
        cancel_response = cancel_order(order_to_cancel.order_id)

        log.info(
            f"[ensure_order_slot_available] ✔ Sell order {order_to_cancel.order_id} canceled in Binance."
            f" {required_slots} Slots freed."
        )

        # --------------------------------------------------------
        # 8) Add the cancelled order to the in-memory object
        # --------------------------------------------------------
        state.cancelled_sell_orders.append({
            "orderId": cancel_response.order_id,
            "price": Decimal(cancel_response.price),
            "quantity": Decimal(cancel_response.orig_qty),
            "type": cancel_response.type,
            "original_buy_order_id": cancel_response.orig_client_order_id
        })

        # TODO: if cancel is successful, change its state in the DB to "Not in Binance" (or similar).
        save_cancelled_orders_to_file()

        log.info(f"[ensure_order_slot_available] ✔ Sell order {order_to_cancel.order_id} saved to cancelled-orders file.")
        await asyncio.sleep(2) # Wait so the order slot in Binance is effectively freed.

    except Exception as e:
        log.error(f"[ensure_order_slot_available] Unexpected error: {e}")