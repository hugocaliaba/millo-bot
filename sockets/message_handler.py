from config import BASE_ASSET, PRICE_CHANGE_THRESHOLD, QUOTE_ASSET, MAX_WAIT_SECONDS, POLL_INTERVAL_SECONDS
from core.buy.limit_maker_order import place_limit_maker_buy
from core.sell.execute_sell import execute_sell
from core.shared.orders import cancel_order, get_order
from logs.logger_config import get_logger, COLOR_CIAN, COLOR_FIN
from decimal import Decimal
import asyncio
import time

log = get_logger()

is_position_active = False  # True si hemos comprado y estamos esperando la venta.
last_buy_price = None   # Precio de la ultima compra.
last_buy_order_info = None  # La informacion de la ultima orden de compra que pusimos (BUY NEW).
last_seen_price = None  # Último precio recibido por el socket
price_update_lock = asyncio.Lock()  # Prevents race conditions when processing price updates

# Exponential backoff for failed buy attempts
buy_failure_count = 0  # Number of consecutive failed buy attempts
last_buy_failure_time = None  # Timestamp of the last failed buy attempt
BASE_BACKOFF_SECONDS = 5  # Initial backoff time in seconds
MAX_BACKOFF_SECONDS = 300  # Maximum backoff time (5 minutes)


async def handle_price_update(data):
    """
    Handle incoming market price updates.
    """
    global is_position_active, last_buy_price, last_buy_order_info, last_seen_price

    try:
        if not data or not hasattr(data, 'b') or not hasattr(data, 'a'):
            log.info(f"[TRADE SOCKET] Invalid message received: {data}")
            return

        bid = Decimal(data.b)
        ask = Decimal(data.a)
        current_price = (bid + ask) / 2

        # --------- LOCKED SECTION (state decisions only) --------- #
        async with price_update_lock:
            # Skip processing if price did not change
            if last_seen_price is not None and current_price == last_seen_price:
                return

            # Update last seen price
            last_seen_price = current_price
            log.info(f"{COLOR_CIAN}Current Market Price: {current_price}{COLOR_FIN}")

            # Checkeamos si existen órdenes en nuestro sistema (Redis) que no están abiertas en Binance y deben ser creadas.
            # await restore_not_in_binance_orders(current_price)

            # Si ya tenemos una BUY NEW, no hacemos nada más hasta que sea FILLED.
            if is_position_active:
                log.info(f"{COLOR_CIAN}[TRADE SOCKET] Waiting for last buy to fill...{COLOR_FIN}")
                return

            # ------- Lógica de Compra ---------- #

            is_first_buy = last_buy_price is None
            price_moved_enough = False

            if last_buy_price is not None:
                # Calculamos el cambio porcentual
                price_change = abs(current_price - last_buy_price) / last_buy_price * Decimal('100')

                # Verificamos si el cambio supera el umbral
                price_moved_enough = price_change >= Decimal(str(PRICE_CHANGE_THRESHOLD))

            # Si es la primera compra o el precio se movió lo suficiente, compramos.
            if not (is_first_buy or price_moved_enough):
                log.info(
                    f"{COLOR_CIAN}Waiting for price to move {PRICE_CHANGE_THRESHOLD}% "
                    f"from last buy price: {float(last_buy_price):.5f} {BASE_ASSET} "
                )
                return

            # Check if we should wait due to exponential backoff from previous failed attempts
            if should_wait_for_backoff():
                backoff_time = calculate_backoff_time()
                elapsed = time.time() - last_buy_failure_time
                remaining = backoff_time - elapsed
                log.info(
                    f"{COLOR_CIAN}[EXPONENTIAL BACKOFF] Waiting {remaining:.1f}s more "
                    f"before next buy attempt (failure #{buy_failure_count}){COLOR_FIN}"
                )
                return

            log.info(
                f"[TRADE SOCKET] BUY oportunity {float(current_price):.5f}. "
                f"Other BUY oportunities blocked till filled."
            )

            # Bloqueamos cualquier otra compra.
            is_position_active = True

        # --------- UNLOCKED SECTION (slow / network ops) --------- #

        last_buy_order_info = await place_limit_maker_buy(current_price, bid)

        # Si last_order_info es None significa que la orden de compra no se coloco.
        # Desbloqueamos para que pueda volver a intentar poner otra.
        if last_buy_order_info is None:
            record_buy_failure()  # Track failed attempt for exponential backoff
            async with price_update_lock:
                is_position_active = False
            return

        # Buy order was placed successfully - reset backoff tracking
        reset_buy_backoff()

        buy_order_id = last_buy_order_info.order_id
        await asyncio.sleep(2)  # Wait so the order we will monitor exists.
        last_buy_order_info = await wait_for_order_completion(buy_order_id)

        # Si last_order_info es None aqui, significa que hubo un error al obtener los datos actualizados de la orden.
        # Por las dudas, cancelamos la orden (si existe) y desbloqueamos para pueda volver a intentar poner otra.
        if last_buy_order_info is None:
            await safe_order_cancel(buy_order_id)
            async with price_update_lock:
                is_position_active = False
            return

        await process_last_buy_order()

    except Exception as e:
        log.error(f"[TRADE SOCKET] Error in handle_book_ticker: {e}")



async def wait_for_order_completion(order_id):
    """
    Monitors a buy order until it reaches a final state or until the maximum wait time expires.
    This function repeatedly polls the order at regular intervals. 

    - If the order becomes FILLED, REJECTED, EXPIRED, or CANCELED, the function immediately returns
      the final order data.

    - If the order cannot be fetched temporarily, it logs the issue and retries until timeout.

    - If the maximum wait time (MAX_WAIT_SECONDS) is reached without a final state, the function
      returns the latest retrieved order data (which may still be NEW or PARTIALLY_FILLED).
    """
    log.info(f"Monitoring buy order {order_id} until it's filled...")

    waited = 0
    order_data = None

    while waited < MAX_WAIT_SECONDS:
        order_data = await get_order(order_id=order_id)

        if order_data is None:
            log.error(f"[wait_for_order_completion] Order {order_id} could not be fetched. Retrying...")
            await asyncio.sleep(POLL_INTERVAL_SECONDS)
            waited += POLL_INTERVAL_SECONDS
            continue
        
        if order_data.status in ('FILLED', 'REJECTED', 'EXPIRED', 'CANCELED'):
            log.info(
                f"BUY ORDER {order_data.order_id} {order_data.status}."
                f" Bought {float(order_data.executed_qty)} {BASE_ASSET} (requested: {float(order_data.orig_qty)}) at {float(order_data.price)} {QUOTE_ASSET}"
            )
            return order_data
        
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
        waited += POLL_INTERVAL_SECONDS

    return order_data


async def process_last_buy_order():
    """
    Processes the most recent buy order after its waiting period has expired.

    This function is called when an active buy order reaches its timeout window.
    Since the order may have been fully filled, partially filled, or not filled at all,
    the function inspects the final state and applies the appropriate logic:

    - If the order is FILLED:
        Updates the last buy price and immediately places the corresponding limit sell order.

    - If the order is PARTIALLY_FILLED:
        Attempts to cancel the order (because the timeout expired), then uses the final executed
        quantity reported by the exchange. If any quantity was indeed filled, it updates the last
        buy price and places a limit sell order for the filled portion.

    - If the order is still NEW (not filled at all):
        The order took too long, so `safe_order_cancel()` is called to handle the possibility
        that the order may have been filled at the exact moment cancellation is attempted.

    Finally, the function resets `is_position_active` so new buy orders may be placed.
    """
    global is_position_active, last_buy_order_info

    try:
        status = last_buy_order_info.status
        order_id = last_buy_order_info.order_id

        if status == 'FILLED':
            quantity = Decimal(last_buy_order_info.executed_qty)
            buy_price = Decimal(last_buy_order_info.price)

            update_last_buy_price(buy_price)
            await execute_sell(quantity, buy_price, order_id, last_seen_price)

        elif status == 'PARTIALLY_FILLED':
            log.warning(f"Order partially filled but timeout expired. Canceling order {order_id}")
            cancel_response = await safe_order_cancel(order_id)

            if (cancel_response):

                final_executed_qty = Decimal(cancel_response.executed_qty)
                buy_price = Decimal(cancel_response.price)
                log.warning(f"Final quantity bought (after cancel): {final_executed_qty} {BASE_ASSET} (requested: {cancel_response.orig_qty})")

                if final_executed_qty > 0:
                    update_last_buy_price(buy_price)
                    log.warning(f"We will sell the partially filled quantity: {final_executed_qty}")
                    await execute_sell(
                        quantity=final_executed_qty,
                        last_buy_price=buy_price,
                        buy_order_id=cancel_response.order_id,
                        current_price=last_seen_price
                    )

        elif status == 'NEW':
            log.warning(f"Buy order {order_id} taking too long to fill. Canceling.")
            await safe_order_cancel(order_id)

    except Exception as e:
        log.error(f"[process_last_buy_order] Unexpected error: {e}")

    finally:
        # Desbloqueamos para nuevas compras
        is_position_active = False 


async def safe_order_cancel(order_id):
    """
    Safely attempts to cancel an order and handles the case where the order
    becomes filled or partially filled at the exact moment cancellation is attempted.

    Sometimes an order may get filled right as we issue a cancellation request.
    In such cases, the cancellation fails, but the order actually executed.
    This function retrieves the order data when cancellation fails and ensures:
      - The last buy price is updated correctly.
      - A corresponding limit sell order is placed for the filled or partially filled quantity.
    """
    cancel_response = await cancel_order(order_id)

    if (not cancel_response):
        log.warning(f"[safe_cancel_order] Unable to cancel buy order {order_id}. Getting order data...")
        order_data = await get_order(order_id=order_id)
        
        if (order_data and order_data.status == 'FILLED'):
            log.warning(
                f"[safe_cancel_order] Order {order_id} status is {order_data.status}. "
                f"We will update last_buy_price and place the corresponding sell order."
            )
            quantity = Decimal(order_data.executed_qty)
            buy_price = Decimal(order_data.price)

            update_last_buy_price(buy_price)
            await execute_sell(
                quantity=quantity,
                last_buy_price=buy_price,
                buy_order_id=order_data.order_id,
                current_price=last_seen_price
            )

        elif (order_data and order_data.status == 'PARTIALLY_FILLED'):
            log.warning(
                f"[safe_cancel_order] Order {order_id} status is {order_data.status}. "
                f"If there is an executed qty, we will update last_buy_price and place the corresponding sell order."
            )

            final_executed_qty = Decimal(order_data.executed_qty)
            buy_price = Decimal(order_data.price)
            log.warning(f"Final quantity bought: {final_executed_qty} {BASE_ASSET} (requested: {order_data.orig_qty})")

            if final_executed_qty > 0:
                update_last_buy_price(buy_price)
                log.warning(f"[safe_cancel_order] We will sell the partially filled quantity: {final_executed_qty}")
                await execute_sell(
                    quantity=final_executed_qty,
                    last_buy_price=buy_price,
                    buy_order_id=order_data.order_id,
                    current_price=last_seen_price
                )

    return cancel_response


def update_last_buy_price(price):
    """
    Updates the global `last_buy_price` variable.
    """
    global last_buy_price
    last_buy_price = price
    log.info(f"Last buy price updated to: {last_buy_price}")


# Failed buy attempts backoff functions

def calculate_backoff_time():
    """
    Calculate the exponential backoff time based on the number of consecutive failures.
    Returns the number of seconds to wait before attempting another buy.

    Formula: min(BASE_BACKOFF_SECONDS * 2^failure_count, MAX_BACKOFF_SECONDS)
    Examples:
        - 1st failure: 5 seconds
        - 2nd failure: 10 seconds
        - 3rd failure: 20 seconds
        - 4th failure: 40 seconds
        - 5th failure: 80 seconds
        - 6th failure: 160 seconds
        - 7th+ failure: 300 seconds (capped)
    """
    if buy_failure_count == 0:
        return 0

    backoff = BASE_BACKOFF_SECONDS * (2 ** (buy_failure_count - 1))
    return min(backoff, MAX_BACKOFF_SECONDS)


def should_wait_for_backoff():
    """
    Check if we should wait before attempting another buy due to exponential backoff.
    Returns True if we're still in the backoff period, False otherwise.
    """
    if last_buy_failure_time is None or buy_failure_count == 0:
        return False

    backoff_time = calculate_backoff_time()
    elapsed_time = time.time() - last_buy_failure_time

    return elapsed_time < backoff_time


def reset_buy_backoff():
    """
    Reset the exponential backoff tracking variables.
    Called when a buy order is successfully placed.
    """
    global buy_failure_count, last_buy_failure_time
    buy_failure_count = 0
    last_buy_failure_time = None


def record_buy_failure():
    """
    Record a failed buy attempt for exponential backoff tracking.
    """
    global buy_failure_count, last_buy_failure_time
    buy_failure_count += 1
    last_buy_failure_time = time.time()

    backoff_time = calculate_backoff_time()
    log.warning(
        f"[EXPONENTIAL BACKOFF] Buy order failed (attempt #{buy_failure_count}). "
        f"Waiting {backoff_time}s before next buy attempt."
    )










                        