from config import SELL_MARGIN, TRADE_SYMBOL, QUOTE_ASSET, BASE_ASSET
from core.shared.client import client
from core.sell.cancel_orders.slot_available import ensure_order_slot_available
from utils.format.binance_format import get_filters, format_price, format_quantity
from persistence.models import LimitMakerSellOrder
from persistence.repository import redis_save_order
from core.shared.balance import get_balance
from logs.logger_config import get_logger
from decimal import Decimal
import asyncio

REQUIRED_SLOTS = 1
MAX_RETRIES = 5
INITIAL_DELAY_SECONDS = 2
REDIS_KEY = "orders:limit_maker_sell"

log = get_logger()


async def place_limit_maker_sell(buy_quantity, last_buy_price, buy_order_id):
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

        # Format price and quantity
        filters = get_filters(TRADE_SYMBOL)
        step_size = filters["stepSize"]
        tick_size = filters["tickSize"]

        formatted_quantity = format_quantity(buy_quantity, step_size)
        formatted_price = format_price(raw_sell_price, tick_size)

        # Ensure we have slot to place order
        ensure_order_slot_available(REQUIRED_SLOTS)

        # Generate our own ID for the order
        client_order_id = f'TP--{buy_order_id}'

        # === API CALL WITH RETRY LOGIC ===============================
        attempts = 0
        delay = INITIAL_DELAY_SECONDS

        while attempts < MAX_RETRIES:
            try:
                log.info(
                    f"[REQUEST TO API] Attempt {attempts + 1}/{MAX_RETRIES} - "
                    f"Placing LIMIT SELL. Price: {formatted_price} Qty: {formatted_quantity}"
                )

                response = client.rest_api.new_order(
                    symbol=TRADE_SYMBOL,
                    side="SELL",
                    type="LIMIT_MAKER", # Automatically canceled if it would fill immediately as a taker. This prevents taker fees.
                    quantity=formatted_quantity,
                    price=formatted_price,
                    new_client_order_id=client_order_id,
                    new_order_resp_type="FULL" # Tell Binance to respond with the full order details.
                )

                response_data = response.data()
                log.info(f"[REQUEST RESPONSE] SELL order placed successfully. ID: {response_data.order_id}")
                break  # Successful, exit retry loop.

            except Exception as api_error:
                attempts += 1
                log.warning(
                    f"[place_limit_maker_sell] Failed to place sell order (Attempt {attempts}/{MAX_RETRIES}). "
                    f"Error: {api_error}"
                )

                if attempts >= MAX_RETRIES:
                    log.error(
                        f"[place_limit_maker_sell] All {MAX_RETRIES} attempts failed. "
                        f"Unable to place sell order for buy order {buy_order_id}"
                    )
                    raise  # Re-raise final error

                await asyncio.sleep(delay)
                delay *= 2  # exponential backoff
        # =======================================================================

        # Save order in Redis
        new_order_obj = LimitMakerSellOrder(
            order_id=client_order_id,
            binance_order_id=response_data.order_id,
            symbol=response_data.symbol,
            type=response_data.type,
            price=response_data.price,
            quantity=response_data.orig_qty
        )

        new_order = redis_save_order(new_order_obj, REDIS_KEY)

        # Check final balances after order
        base_balance = get_balance(BASE_ASSET)
        quote_balance = get_balance(QUOTE_ASSET)

        log.info(
            f'Balance after placing sell order: {base_balance} {BASE_ASSET} '
            f'{quote_balance} {QUOTE_ASSET}'
        )

        return new_order

    except Exception as e:
        log.error(f"[place_limit_maker_sell] Error placing sell order for buy order {buy_order_id}: {e}")




