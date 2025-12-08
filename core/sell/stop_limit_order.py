from config import TRADE_SYMBOL, QUOTE_ASSET, BASE_ASSET, STOP_LOSS_PERCENT, SL_LIMIT_OFFSET
from core.shared.client import client
from utils.format.binance_format import get_filters, format_price, format_quantity
from persistence.models import StopLimitSellOrder
from persistence.repository import redis_save_order
# from core.shared.slot_available import ensure_order_slot_available
from core.shared.balance import get_balance
from decimal import Decimal
from logs.logger_config import get_logger
import asyncio


REQUIRED_SLOTS = 1  # STOP_LIMIT creates 1 order
MAX_RETRIES = 5
INITIAL_DELAY_SECONDS = 2
REDIS_KEY = "orders:stop_limit_sell"

log = get_logger()


async def place_stop_limit_sell(buy_quantity, last_buy_price, buy_order_id):
    """
    Place a STOP-LIMIT SELL order for the amount purchased by a previous buy order.
    """
    try:
        # ---------------------------------------------------------
        # 1) Log balances before placing order
        # ---------------------------------------------------------
        base_balance = get_balance(BASE_ASSET)
        quote_balance = get_balance(QUOTE_ASSET)
        log.info(
            f"Starting STOP-LIMIT selling process. Balance before placing order: "
            f"{format(base_balance, 'f')} {BASE_ASSET} and "
            f"{format(quote_balance, 'f')} {QUOTE_ASSET}"
        )
        log.info(f"We will sell what we bought in Buy Order {buy_order_id}")

        # ---------------------------------------------------------
        # 2) Calculate STOP and STOP-LIMIT prices
        # ---------------------------------------------------------

        # Stop trigger: percentage below last buy price
        stop_price_raw = last_buy_price * (Decimal("1") - Decimal(str(STOP_LOSS_PERCENT)) / Decimal("100"))

        # Stop-limit: further offset below stop price
        stop_limit_raw = stop_price_raw * (Decimal("1") - Decimal(str(SL_LIMIT_OFFSET)) / Decimal("100"))

        # ---------------------------------------------------------
        # 3) Format quantity and price using filters
        # ---------------------------------------------------------
        filters = get_filters(TRADE_SYMBOL)
        step_size = filters["stepSize"]
        tick_size = filters["tickSize"]

        formatted_quantity = format_quantity(buy_quantity, step_size)
        formatted_stop_price = format_price(stop_price_raw, tick_size)
        formatted_stop_limit_price = format_price(stop_limit_raw, tick_size)

        # ---------------------------------------------------------
        # 4) Check available order slots
        # ---------------------------------------------------------
        # await ensure_order_slot_available(REQUIRED_SLOTS)

        # Generate our own ID for the order
        client_order_id = f'SL--{buy_order_id}'

        # === API CALL WITH RETRY LOGIC ===============================
        attempts = 0
        delay = INITIAL_DELAY_SECONDS

        while attempts < MAX_RETRIES:
            try:
                log.info(
                    f"[REQUEST TO API] Attempt {attempts + 1}/{MAX_RETRIES} - "
                    f"PLACING STOP-LIMIT SELL ORDER:"
                    f" Stop Price: {formatted_stop_price}"
                    f" Stop-Limit Price: {formatted_stop_limit_price}"
                    f" Quantity: {formatted_quantity}"
                )

                response = client.rest_api.new_order(
                    symbol=TRADE_SYMBOL,
                    side="SELL",
                    type="STOP_LOSS_LIMIT",
                    quantity=formatted_quantity,
                    price=formatted_stop_limit_price, # The price of the actual limit sell order that gets placed once the stop_price is reached.
                    stop_price=formatted_stop_price, # The price at which the order activates and is placed on the order book.
                    time_in_force="GTC",
                    new_client_order_id=client_order_id,
                    new_order_resp_type="FULL" # Tell Binance to respond with the full order details.
                )

                response_data = response.data()
                log.info(
                    f"[REQUEST RESPONSE] STOP-LIMIT SELL order placed."
                    f" Order ID: {response_data.order_id}"
                )
                break  # Successful, exit retry loop.

            except Exception as api_error:
                attempts += 1
                log.warning(
                    f"[place_stop_limit_sell] Failed to place sell order (Attempt {attempts}/{MAX_RETRIES}). "
                    f"Error: {api_error}"
                )

                if attempts >= MAX_RETRIES:
                    log.error(
                        f"[place_stop_limit_sell] All {MAX_RETRIES} attempts failed. "
                        f"Unable to place sell order for buy order {buy_order_id}"
                    )
                    raise  # Re-raise final error

                await asyncio.sleep(delay)
                delay *= 2  # exponential backoff
        # =======================================================================
        # ---------------------------------------------------------
        # 6) Save order in Redis
        # ---------------------------------------------------------
        new_order_obj = StopLimitSellOrder(
            order_id=client_order_id,
            binance_order_id=response_data.order_id,
            symbol=response_data.symbol,
            type=response_data.type,
            price=response_data.price,
            stop_price=response_data.additional_properties.get("stopPrice"),
            quantity=response_data.orig_qty
        )

        redis_save_order(new_order_obj, REDIS_KEY)
   
        # ---------------------------------------------------------
        # 7) Log balances after placing order
        # ---------------------------------------------------------
        base_balance = get_balance(BASE_ASSET)
        quote_balance = get_balance(QUOTE_ASSET)

        log.info(
            f"Balance after placing STOP-LIMIT order: "
            f"{format(base_balance, 'f')} {BASE_ASSET} and "
            f"{format(quote_balance, 'f')} {QUOTE_ASSET}"
        )

    except Exception as e:
        log.error(f"[place_stop_limit_sell] Unexpected error: {e}")