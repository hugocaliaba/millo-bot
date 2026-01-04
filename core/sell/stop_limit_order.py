from config import (
    TRADE_SYMBOL, QUOTE_ASSET, BASE_ASSET,
    STOP_LOSS_PERCENT, SL_LIMIT_OFFSET, RETRY_PRICE_ADJUSTMENT_PERCENT,
    REDIS_SL_KEY
)
from core.shared.client import client
from utils.binance_format import get_filters, format_price, format_quantity
from utils.api_response import get_result_or_raise
from persistence.models import StopLimitSellOrder
from persistence.repository import redis_save_order
from utils.order_ids import build_sl_id
from core.sell.ensure_general_order_slot import ensure_general_order_slot
from core.sell.ensure_algo_order_slot import ensure_algo_order_slot
from core.shared.balance import get_balance
from decimal import Decimal
from logs.logger_config import get_logger
import asyncio

log = get_logger()

REQUIRED_SLOTS = 1  # STOP_LIMIT creates 1 order
MAX_RETRIES = 10
INITIAL_DELAY_SECONDS = 2


async def place_stop_limit_sell(quantity, last_buy_price, buy_order_id, current_price, stop_price=None, price=None, is_restore=False, filters=None, open_orders=None):
    """
    Place a STOP-LIMIT SELL order for the amount purchased by a previous buy order.
    """
    try:
        # Skip balance checks when restoring to save API calls
        if not is_restore:
            balances = await get_balance([BASE_ASSET, QUOTE_ASSET])
            base_balance = balances[BASE_ASSET]
            quote_balance = balances[QUOTE_ASSET]

            log.info(
                f"Starting STOP-LIMIT sell process for buy order {buy_order_id}. "
                f"Balance before starting: {base_balance} {BASE_ASSET} and {quote_balance} {QUOTE_ASSET}"
            )
        else:
            log.info(f"Starting STOP-LIMIT sell process for buy order {buy_order_id} (restore mode)")

        # ---------------------------------------------------------
        # 1. BASE CALCULATIONS
        # ---------------------------------------------------------
        # Stop price trigger: percentage below last buy price.
        # Use the provided stop price if given; otherwise calculate it using the last buy price and the sell margin.
        if price is not None:
            base_stop_price = stop_price
        else:
            base_stop_price = last_buy_price * (
                Decimal("1") - Decimal(str(STOP_LOSS_PERCENT)) / Decimal("100")
            )

        # Limit price: further offset below stop price.
        # Use the provided limit price if given; otherwise calculate it using the base_stop_price and SL_LIMIT_OFFSET.
        if stop_price is not None:
            base_limit_price = price
        else:
            base_limit_price = base_stop_price * (
                Decimal("1") - Decimal(str(SL_LIMIT_OFFSET)) / Decimal("100")
            )

        # Use provided filters to avoid redundant API call during batch restore
        if filters is None:
            filters = await get_filters(TRADE_SYMBOL)
        step_size = filters["stepSize"]
        tick_size = filters["tickSize"]

        formatted_quantity = format_quantity(quantity, step_size)
        formatted_stop_price = format_price(base_stop_price, tick_size)
        formatted_limit_price = format_price(base_limit_price, tick_size)

        # ---------------------------------------------------------
        # 2. MIN NOTIONAL FILTER CHECK
        # ---------------------------------------------------------
        min_notional = Decimal(filters["minNotional"])
        order_value = Decimal(formatted_quantity) * Decimal(formatted_limit_price)

        if order_value < min_notional:
            log.error(
                f"[place_stop_limit_sell] Order value {order_value} {QUOTE_ASSET} "
                f"is less than minNotional {min_notional}. Skipping."
            )
            return None

        # ---------------------------------------------------------
        # 3. ENSURE WE HAVE A SLOT TO PLACE THE ORDER
        # ---------------------------------------------------------
        general_order_slot_available = await ensure_general_order_slot(
            required_slots=REQUIRED_SLOTS,
            new_order_side="SELL",
            new_order_price=formatted_stop_price,
            current_price=current_price,
            open_orders=open_orders
        )

        algo_order_slot_available = None # Initialize variable here so it doesn't break later when general_order_slot_available is False.

        if (general_order_slot_available):
            algo_order_slot_available = await ensure_algo_order_slot(
                required_slots=REQUIRED_SLOTS,
                new_order_price=formatted_stop_price,
                current_price=current_price
            )

            if (algo_order_slot_available):
            # ---------------------------------------------------------
            # 4. API CALL WITH RETRY LOGIC
            # ---------------------------------------------------------
                attempts = 0
                delay = INITIAL_DELAY_SECONDS

                adjustment_percent = Decimal("0")  # increases with every failed retry

                # Start with base prices
                current_stop_price = base_stop_price
                current_limit_price = base_limit_price

                while attempts < MAX_RETRIES:
                    # Format updated prices
                    formatted_stop_price = format_price(current_stop_price, tick_size)
                    formatted_limit_price = format_price(current_limit_price, tick_size)

                    try:
                        log.info(
                            f"[REQUEST TO API] Attempt {attempts + 1}/{MAX_RETRIES} - "
                            f"PLACING STOP-LIMIT SELL ORDER → Stop: {formatted_stop_price} | "
                            f"Limit: {formatted_limit_price} | Qty: {formatted_quantity} "
                        )

                        response = await client.websocket_api.order_place(
                            symbol=TRADE_SYMBOL,
                            side="SELL",
                            type="STOP_LOSS_LIMIT",
                            quantity=formatted_quantity,
                            price=formatted_limit_price, # The price of the actual limit sell order that gets placed once the stop_price is reached.
                            stop_price=formatted_stop_price, # The price at which the order activates and is placed on the order book.
                            time_in_force="GTC",
                            new_client_order_id=build_sl_id(buy_order_id),
                            new_order_resp_type="FULL" # Tell Binance to respond with the full order details.
                        )

                        response_data = get_result_or_raise(response)
                        log.info(
                            f"[place_stop_limit_sell] STOP-LIMIT order placed successfully. "
                            f"Binance Order ID: {response_data.order_id}"
                        )
                        break  # Successful, exit retry loop.

                    except Exception as api_error:
                        attempts += 1
                        error_msg = str(api_error).lower()

                        log.warning(
                            f"[place_stop_limit_sell] Failed to place STOP-LIMIT "
                            f"(Attempt {attempts}/{MAX_RETRIES}). Error: {api_error}"
                        )

                        if attempts >= MAX_RETRIES:
                            log.error(
                                f"[place_stop_limit_sell] All {MAX_RETRIES} attempts failed. "
                                f"Unable to place STOP-LIMIT order for buy order {buy_order_id}"
                            )
                            raise # Re-raise final error

                        # ---------------------------------------------------------
                        # SPECIAL CASE: Stop price would trigger immediately
                        # → Increase SL distance further away from price.
                        # → Binance error code: 2010
                        # ---------------------------------------------------------
                        if "trigger immediately"  in error_msg or "2010" in error_msg:
                            adjustment_percent += Decimal(str(RETRY_PRICE_ADJUSTMENT_PERCENT))

                            # Recalculate with deeper SL
                            if last_buy_price is not None:
                                # Normal mode: recalculate from buy price
                                current_stop_price = last_buy_price * (
                                    Decimal("1") - (Decimal(str(STOP_LOSS_PERCENT)) + adjustment_percent) / Decimal("100")
                                )
                            else:
                                # Restore mode: adjust from base stop price since we don't have last_buy_price
                                current_stop_price = base_stop_price * (
                                    Decimal("1") - adjustment_percent / Decimal("100")
                                )

                            current_limit_price = current_stop_price * (
                                Decimal("1") - Decimal(str(SL_LIMIT_OFFSET)) / Decimal("100")
                            )

                            log.warning(
                                f"[place_stop_limit_sell] Binance rejected SL as too close. "
                                f"Increasing SL distance by {RETRY_PRICE_ADJUSTMENT_PERCENT}% "
                                f"(total adj: {adjustment_percent}%). "
                                f"New stop: {format_price(current_stop_price, tick_size)} | "
                                f"New limit: {format_price(current_limit_price, tick_size)}"
                            )

                        # Wait and retry
                        await asyncio.sleep(delay)

        # ---------------------------------------------------------
        # 5. SAVE ORDER TO REDIS
        # ---------------------------------------------------------
        # Build fields depending on whether the Binance order was actually placed
        if general_order_slot_available and algo_order_slot_available:
            fields = {
                "order_id": build_sl_id(buy_order_id),
                "binance_order_id": response_data.order_id,
                "symbol": response_data.symbol,
                "type": response_data.type,
                "price": response_data.price,
                "stop_price": formatted_stop_price, # Binance websocket API doesn't return this value in the response
                "quantity": response_data.orig_qty,
                "is_open_on_binance": True,
            }
        else:
            fields = {
                "order_id": build_sl_id(buy_order_id),
                "binance_order_id": None,
                "symbol": TRADE_SYMBOL,
                "type": "STOP_LOSS_LIMIT",
                "price": formatted_limit_price,
                "stop_price": formatted_stop_price,
                "quantity": formatted_quantity,
                "is_open_on_binance": False,
            }

        # Do not save the order in Redis when restoring the order in Binance fails
        # due to no available order slot. In this case, the Redis data of the order should remain unchanged.
        skip_save_order = is_restore and (not general_order_slot_available or not algo_order_slot_available)
        
        new_order = None  # Initialize the return value here so it doesn't break when skip_save_order is True.

        # Save order in Redis
        if not skip_save_order:
            new_order_obj = StopLimitSellOrder(**fields)
            new_order = redis_save_order(new_order_obj, REDIS_SL_KEY)

        # ---------------------------------------------------------
        # 6. LOG BALANCES AFTER PLACING ORDER
        # ---------------------------------------------------------
        # Skip final balance check when restoring to save API calls
        if not is_restore:
            balances = await get_balance([BASE_ASSET, QUOTE_ASSET])
            base_balance = balances[BASE_ASSET]
            quote_balance = balances[QUOTE_ASSET]

            log.info(
                f"Balance after STOP-LIMIT sell process: "
                f"{format(base_balance, 'f')} {BASE_ASSET} and "
                f"{format(quote_balance, 'f')} {QUOTE_ASSET}"
            )

        return new_order

    except Exception as e:
        log.error(f"[place_stop_limit_sell] Unexpected error: {e}")
        return None