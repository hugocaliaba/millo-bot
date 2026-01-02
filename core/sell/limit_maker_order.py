from config import SELL_MARGIN, TRADE_SYMBOL, QUOTE_ASSET, BASE_ASSET, REDIS_TP_KEY, RETRY_PRICE_ADJUSTMENT_PERCENT
from core.shared.client import client
from core.sell.ensure_general_order_slot import ensure_general_order_slot
from utils.binance_format import get_filters, format_price, format_quantity
from utils.api_response import get_result_or_raise
from utils.order_ids import build_tp_id
from persistence.models import LimitMakerSellOrder
from persistence.repository import redis_save_order
from core.shared.balance import get_balance
from logs.logger_config import get_logger
from decimal import Decimal
import asyncio

REQUIRED_SLOTS = 1
MAX_RETRIES = 10
INITIAL_DELAY_SECONDS = 2

log = get_logger()


async def place_limit_maker_sell(quantity, last_buy_price, buy_order_id, price=None, is_restore=False, current_price=None, filters=None, open_orders=None):
    try:
        # Skip balance checks when restoring to save API calls
        if not is_restore:
            balances = await get_balance([BASE_ASSET, QUOTE_ASSET])
            base_balance = balances[BASE_ASSET]
            quote_balance = balances[QUOTE_ASSET]

            log.info(
                f'Starting LIMIT-MAKER sell process for buy order {buy_order_id}. '
                f'Balance before starting: {base_balance} {BASE_ASSET} and {quote_balance} {QUOTE_ASSET}'
            )
        else:
            log.info(f'Starting LIMIT-MAKER sell process for buy order {buy_order_id} (restore mode)')

        # Use the provided sell price if given; otherwise calculate it using the last buy price and the sell margin
        if price is not None:
            raw_sell_price = price
        else:
            raw_sell_price = last_buy_price * (
                Decimal('1') + Decimal(str(SELL_MARGIN)) / Decimal('100')
            )

        # Format price and quantity
        # Use provided filters to avoid redundant API call during batch restore
        if filters is None:
            filters = await get_filters(TRADE_SYMBOL)
        step_size = filters["stepSize"]
        tick_size = filters["tickSize"]

        formatted_quantity = format_quantity(quantity, step_size)
        formatted_price = format_price(raw_sell_price, tick_size)

        # ---------------------------------------------------------
        # MIN NOTIONAL FILTER CHECK
        # ---------------------------------------------------------
        min_notional = Decimal(filters["minNotional"])
        order_value = Decimal(formatted_quantity) * Decimal(formatted_price)

        if order_value < min_notional:
            log.error(
                f"[place_limit_maker_sell] Order value {order_value} {QUOTE_ASSET} "
                f"is less than minNotional {min_notional}. Skipping."
            )
            return None

        # Ensure we have a slot to place order
        general_order_slot_available = await ensure_general_order_slot(
            required_slots=REQUIRED_SLOTS,
            new_order_side="SELL",
            new_order_price=formatted_price,
            current_price=current_price,
            open_orders=open_orders,
        )

        # === API CALL WITH RETRY LOGIC ===============================
        if (general_order_slot_available):
            attempts = 0
            delay = INITIAL_DELAY_SECONDS
            current_price = formatted_price  # start with original price

            while attempts < MAX_RETRIES:
                try:
                    log.info(
                        f"[REQUEST TO API] Attempt {attempts + 1}/{MAX_RETRIES} - "
                        f"Placing LIMIT SELL. Price: {current_price} Qty: {formatted_quantity}"
                    )

                    response = await client.websocket_api.order_place(
                        symbol=TRADE_SYMBOL,
                        side="SELL",
                        type="LIMIT_MAKER", # Automatically canceled if it would fill immediately as a taker. This prevents taker fees.
                        quantity=formatted_quantity,
                        price=current_price,
                        new_client_order_id=build_tp_id(buy_order_id),
                        new_order_resp_type="FULL" # Tell Binance to respond with the full order details.
                    )
                    response_data = get_result_or_raise(response)

                    log.info(f"[REQUEST RESPONSE] SELL order placed successfully. ID: {response_data.order_id}")
                    break  # Successful, exit retry loop.

                except Exception as api_error:
                    error_msg = str(api_error).lower()
                    attempts += 1

                    log.warning(
                        f"[place_limit_maker_sell] Failed to place sell order (Attempt {attempts}/{MAX_RETRIES}). "
                        f"Error: {api_error}"
                    )

                    # All attempts exhausted
                    if attempts >= MAX_RETRIES:
                        log.error(
                            f"[place_limit_maker_sell] All {MAX_RETRIES} attempts failed. "
                            f"Unable to place sell order for buy order {buy_order_id}"
                        )
                        raise  # Re-raise final error

                    # Increase the price when Binance rejects the order because it would be a taker.
                    # We slightly increase the sell price on each retry to improve the chance of the order qualifying as a maker.
                    # Binance error code → 2010
                    if "immediately match and take" in error_msg or '2010' in error_msg:
                        increment_factor = Decimal("1") + (Decimal(str(RETRY_PRICE_ADJUSTMENT_PERCENT)) / Decimal("100"))
                        new_raw_price = Decimal(current_price) * increment_factor
                        current_price = format_price(new_raw_price, tick_size)

                        log.warning(
                            f"[place_limit_sell] Increasing sell price by {RETRY_PRICE_ADJUSTMENT_PERCENT}% → "
                            f"New price: {current_price}"
                        )

                    await asyncio.sleep(delay)
        # =======================================================================

        # Build fields depending on whether the Binance order was actually placed
        if general_order_slot_available:
            fields = {
                "order_id": build_tp_id(buy_order_id),
                "binance_order_id": response_data.order_id,
                "symbol": response_data.symbol,
                "type": response_data.type,
                "price": response_data.price,
                "quantity": response_data.orig_qty,
                "is_open_on_binance": True,
            }
        else:
            fields = {
                "order_id": build_tp_id(buy_order_id),
                "binance_order_id": None,
                "symbol": TRADE_SYMBOL,
                "type": "LIMIT_MAKER",
                "price": formatted_price,
                "quantity": formatted_quantity,
                "is_open_on_binance": False,
            }

        # Do not save the order in Redis when restoring the order in Binance fails
        # due to no available order slot. In this case, the Redis data of the order should remain unchanged.
        skip_save_order = is_restore and not general_order_slot_available
        
        new_order = None  # Initialize the return value here so it doesn't break when skip_save_order is True.

        # Save order in Redis
        if not skip_save_order:
            new_order_obj = LimitMakerSellOrder(**fields)
            new_order = redis_save_order(new_order_obj, REDIS_TP_KEY)

        # Skip final balance check when restoring to save API calls
        if not is_restore:
            # Check final balances after order
            balances = await get_balance([BASE_ASSET, QUOTE_ASSET])
            base_balance = balances[BASE_ASSET]
            quote_balance = balances[QUOTE_ASSET]

            log.info(
                f'Balance after LIMIT-MAKER sell process: '
                f'{base_balance} {BASE_ASSET} and '
                f'{quote_balance} {QUOTE_ASSET}'
            )

        return new_order

    except Exception as e:
        log.error(f"[place_limit_maker_sell] Error placing sell order for buy order {buy_order_id}: {e}")
        return None