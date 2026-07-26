import asyncio
from decimal import Decimal
from typing import Any

from config import (
    BASE_ASSET,
    MAX_WAIT_SECONDS,
    POLL_INTERVAL_SECONDS,
    PRICE_CHANGE_THRESHOLD,
    QUOTE_ASSET,
)
from core.buy.limit_buy_order import place_limit_buy
from core.sell.limit_sell_order import place_limit_sell
from core.shared.orders import cancel_order, get_order
from logs.logger_config import COLOR_CIAN, COLOR_FIN, get_logger

log = get_logger()

# True while a buy order is active and we are waiting for the fill.
is_position_active = False
# Price of the most recent filled buy.
last_buy_price: Decimal | None = None
# Order object returned by Binance when placing the last buy.
last_buy_order_info: Any | None = None


async def handle_book_ticker(data: Any) -> None:
    """
    Handle incoming book ticker data.

    Calculates the mid-price from the best bid and ask, then triggers a buy
    when the price has moved at least PRICE_CHANGE_THRESHOLD percent from the
    last buy price (or when no prior buy exists).
    """
    global is_position_active, last_buy_price, last_buy_order_info

    try:
        if not data or not hasattr(data, "b") or not hasattr(data, "a"):
            log.info(f"[TRADE SOCKET] Invalid message received: {data}")
            return

        bid = Decimal(data.b)
        ask = Decimal(data.a)
        current_price = (bid + ask) / 2
        log.info(f"Current Market Price: {current_price:.2f}")

        if is_position_active:
            log.info(f"{COLOR_CIAN}[TRADE SOCKET] Waiting for last buy to fill...{COLOR_FIN}")
            return

        is_first_buy = last_buy_price is None
        price_moved_enough = False

        if last_buy_price is not None:
            price_change = abs(current_price - last_buy_price) / last_buy_price * Decimal("100")
            price_moved_enough = price_change >= Decimal(str(PRICE_CHANGE_THRESHOLD))

        if is_first_buy or price_moved_enough:
            log.info(
                f"[TRADE SOCKET] BUY opportunity {float(current_price):.2f}. "
                "Other BUY opportunities blocked until filled."
            )
            is_position_active = True
            last_buy_order_info = place_limit_buy(current_price)

            if last_buy_order_info is None:
                is_position_active = False
                return

            buy_order_id = last_buy_order_info.order_id
            await asyncio.sleep(2)  # give Binance time to register the order before polling
            last_buy_order_info = await wait_for_order_completion(buy_order_id)

            if last_buy_order_info is None:
                await safe_order_cancel(buy_order_id)
                is_position_active = False
                return

            await process_last_buy_order()

        else:
            log.info(
                f"{COLOR_CIAN}Waiting for price to move {PRICE_CHANGE_THRESHOLD}% "
                f"from last buy price: {float(last_buy_price):.2f} {BASE_ASSET}{COLOR_FIN}"
            )

    except Exception as e:
        log.error(f"[TRADE SOCKET] Error in handle_book_ticker: {e}")


async def wait_for_order_completion(order_id: int) -> Any | None:
    """
    Poll a buy order until it reaches a terminal state or MAX_WAIT_SECONDS elapses.

    Returns the latest order data object, or None if the order could never be fetched.
    Terminal states: FILLED, REJECTED, EXPIRED, CANCELED.
    """
    log.info(f"Monitoring buy order {order_id} until filled...")

    waited = 0
    order_data = None

    while waited < MAX_WAIT_SECONDS:
        order_data = get_order(order_id=order_id)

        if order_data is None:
            log.error(
                f"[wait_for_order_completion] Order {order_id} could not be fetched. Retrying..."
            )
            await asyncio.sleep(POLL_INTERVAL_SECONDS)
            waited += POLL_INTERVAL_SECONDS
            continue

        if order_data.status in ("FILLED", "REJECTED", "EXPIRED", "CANCELED"):
            log.info(
                f"BUY ORDER {order_data.order_id} {order_data.status}. "
                f"Bought {float(order_data.executed_qty)} {BASE_ASSET} "
                f"(requested: {float(order_data.orig_qty)}) "
                f"at {float(order_data.price)} {QUOTE_ASSET}"
            )
            return order_data

        await asyncio.sleep(POLL_INTERVAL_SECONDS)
        waited += POLL_INTERVAL_SECONDS

    return order_data


async def process_last_buy_order() -> None:
    """
    Act on the buy order after its monitoring window has closed.

    FILLED         → place the corresponding sell order immediately.
    PARTIALLY_FILLED → cancel, then sell whatever quantity was executed.
    NEW            → order timed out without filling; cancel it.
    """
    global is_position_active, last_buy_order_info

    try:
        status = last_buy_order_info.status
        order_id = last_buy_order_info.order_id

        if status == "FILLED":
            buy_quantity = Decimal(last_buy_order_info.executed_qty)
            buy_price = Decimal(last_buy_order_info.price)
            update_last_buy_price(buy_price)
            await place_limit_sell(buy_quantity, buy_price, order_id)

        elif status == "PARTIALLY_FILLED":
            log.warning(f"Order partially filled but timeout expired. Canceling order {order_id}.")
            cancel_response = await safe_order_cancel(order_id)

            if cancel_response:
                final_executed_qty = Decimal(cancel_response.executed_qty)
                buy_price = Decimal(cancel_response.price)
                log.warning(
                    f"Final quantity bought after cancel: "
                    f"{final_executed_qty} {BASE_ASSET} (requested: {cancel_response.orig_qty})"
                )

                if final_executed_qty > 0:
                    update_last_buy_price(buy_price)
                    log.warning(f"Selling partially filled quantity: {final_executed_qty}")
                    await place_limit_sell(
                        buy_quantity=final_executed_qty,
                        last_buy_price=buy_price,
                        buy_order_id=cancel_response.order_id,
                    )

        elif status == "NEW":
            log.warning(f"Buy order {order_id} taking too long to fill. Canceling.")
            await safe_order_cancel(order_id)

    except Exception as e:
        log.error(f"[process_last_buy_order] Unexpected error: {e}")

    finally:
        is_position_active = False


async def safe_order_cancel(order_id: int) -> Any | None:
    """
    Cancel an order and gracefully handle the race where the order fills
    at the exact moment the cancellation request is sent.

    If cancellation fails and the order turns out to be FILLED or PARTIALLY_FILLED,
    updates the last buy price and places the corresponding sell order.

    Returns the cancellation response, or None if cancellation failed.
    """
    cancel_response = cancel_order(order_id)

    if not cancel_response:
        log.warning(
            f"[safe_order_cancel] Unable to cancel buy order {order_id}. Fetching order data..."
        )
        order_data = get_order(order_id=order_id)

        if order_data and order_data.status == "FILLED":
            log.warning(
                f"[safe_order_cancel] Order {order_id} is FILLED. "
                "Updating last_buy_price and placing sell order."
            )
            buy_quantity = Decimal(order_data.executed_qty)
            buy_price = Decimal(order_data.price)
            update_last_buy_price(buy_price)
            await place_limit_sell(
                buy_quantity=buy_quantity,
                last_buy_price=buy_price,
                buy_order_id=order_data.order_id,
            )

        elif order_data and order_data.status == "PARTIALLY_FILLED":
            log.warning(
                f"[safe_order_cancel] Order {order_id} is PARTIALLY_FILLED. "
                "Selling any executed quantity."
            )
            final_executed_qty = Decimal(order_data.executed_qty)
            buy_price = Decimal(order_data.price)
            log.warning(
                f"Final quantity bought: {final_executed_qty} {BASE_ASSET} "
                f"(requested: {order_data.orig_qty})"
            )

            if final_executed_qty > 0:
                update_last_buy_price(buy_price)
                log.warning(
                    f"[safe_order_cancel] Selling partially filled quantity: {final_executed_qty}"
                )
                await place_limit_sell(
                    buy_quantity=final_executed_qty,
                    last_buy_price=buy_price,
                    buy_order_id=order_data.order_id,
                )

    return cancel_response


def update_last_buy_price(price: Decimal) -> None:
    """Update the module-level last buy price tracker."""
    global last_buy_price
    last_buy_price = price
    log.info(f"Last buy price updated to: {last_buy_price}")
