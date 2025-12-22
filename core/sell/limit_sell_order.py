from config import SELL_MARGIN, TRADE_SYMBOL, QUOTE_ASSET, BASE_ASSET, SELL_PRICE_INCREMENT
from core.shared.client import client
from core.sell.cancel_orders.slot_available import ensure_order_slot_available
from utils.format.binance_format import get_filters, format_price, format_quantity
from core.shared.balance import get_balance
from decimal import Decimal
from logs.logger_config import get_logger
import asyncio

log = get_logger()

REQUIRED_SLOTS = 1
MAX_RETRIES = 5
INITIAL_DELAY_SECONDS = 2


async def place_limit_sell(buy_quantity, last_buy_price, buy_order_id):
    try:
        base_balance = get_balance(BASE_ASSET)
        quote_balance = get_balance(QUOTE_ASSET)

        log.info(
            f'Starting selling process. Balance before placing sell order: '
            f'{base_balance} {BASE_ASSET} and {quote_balance} {QUOTE_ASSET}'
        )
        log.info(f'We will sell what we bought in Buy Order {buy_order_id}')

        # Calculate desired sell price
        raw_sell_price = last_buy_price * (
            Decimal('1') + Decimal(str(SELL_MARGIN)) / Decimal('100')
        )

        filters = get_filters(TRADE_SYMBOL)
        step_size = filters["stepSize"]
        tick_size = filters["tickSize"]

        formatted_quantity = format_quantity(buy_quantity, step_size)
        formatted_price = format_price(raw_sell_price, tick_size)

        # Ensure we have slot to place order
        ensure_order_slot_available(REQUIRED_SLOTS)

        # === API CALL WITH RETRY LOGIC===============================
        attempts = 0
        delay = INITIAL_DELAY_SECONDS
        current_price = formatted_price  # start with original price


        while attempts < MAX_RETRIES:
            try:
                log.info(
                    f"[REQUEST TO API] Attempt {attempts + 1}/{MAX_RETRIES} - "
                    f"Placing LIMIT_MAKER SELL. Price: {current_price} Qty: {formatted_quantity}"
                )

                response = client.rest_api.new_order(
                    symbol=TRADE_SYMBOL,
                    side="SELL",
                    type="LIMIT_MAKER", # Automatically canceled if it would fill immediately as a taker. This prevents taker fees.
                    quantity=formatted_quantity,
                    price=current_price,
                    new_client_order_id=buy_order_id
                )

                order = response.data()
                log.info(f"[place_limit_sell] SELL order placed successfully. ID: {order.order_id}")
                break  # Successful, exit retry loop.

            except Exception as api_error:
                error_msg = str(api_error).lower()
                attempts += 1

                log.warning(
                    f"[place_limit_sell] Failed to place sell order (Attempt {attempts}/{MAX_RETRIES}). "
                    f"Error: {api_error}"
                )

                # All attempts exhausted
                if attempts >= MAX_RETRIES:
                    log.error(
                        f"[place_limit_sell] All {MAX_RETRIES} attempts failed. "
                        f"Unable to place sell order for buy order {buy_order_id}"
                    )
                    raise  # Re-raise final error

                # Increase the price when Binance rejects the order because it would be a taker.
                # We slightly increase the sell price on each retry to improve the chance of the order qualifying as a maker.
                if "immediately match and take" in error_msg:
                    increment_factor = Decimal("1") + (Decimal(str(SELL_PRICE_INCREMENT)) / Decimal("100"))
                    new_raw_price = Decimal(current_price) * increment_factor
                    current_price = format_price(new_raw_price, tick_size)

                    log.warning(
                        f"[place_limit_sell] Increasing sell price by {SELL_PRICE_INCREMENT}% → "
                        f"New price: {current_price}"
                    )

                await asyncio.sleep(delay)
                delay *= 2  # exponential backoff
        # =======================================================================

        # Check final balances after order
        base_balance = get_balance(BASE_ASSET)
        quote_balance = get_balance(QUOTE_ASSET)

        log.info(
            f'Balance after placing sell order: {base_balance} {BASE_ASSET} '
            f'{quote_balance} {QUOTE_ASSET}'
        )

    except Exception as e:
        log.error(f"[place_limit_sell] Error placing sell order for buy order {buy_order_id}: {e}")




