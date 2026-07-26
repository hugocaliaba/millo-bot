import asyncio
from decimal import Decimal
from typing import Any

from config import BASE_ASSET, QUOTE_ASSET, SELL_MARGIN, SELL_PRICE_INCREMENT, TRADE_SYMBOL
from core.sell.cancel_orders.slot_available import ensure_order_slot_available
from core.shared.balance import get_balance
from core.shared.client import client
from logs.logger_config import get_logger
from utils.format.binance_format import format_price, format_quantity, get_filters

log = get_logger()

REQUIRED_SLOTS = 1
MAX_RETRIES = 5
INITIAL_DELAY_SECONDS = 2


async def place_limit_sell(buy_quantity: Any, last_buy_price: Decimal, buy_order_id: Any) -> None:
    """
    Place a LIMIT_MAKER sell order above the buy price by SELL_MARGIN percent.

    Retries up to MAX_RETRIES times with exponential backoff. If Binance rejects
    the order because it would immediately match as a taker, the price is bumped
    by SELL_PRICE_INCREMENT percent on each retry.
    """
    try:
        base_balance = get_balance(BASE_ASSET)
        quote_balance = get_balance(QUOTE_ASSET)

        log.info(
            f"Starting selling process. Balance before placing sell order: "
            f"{base_balance} {BASE_ASSET} and {quote_balance} {QUOTE_ASSET}"
        )
        log.info(f"Selling what was bought in buy order {buy_order_id}.")

        raw_sell_price = last_buy_price * (
            Decimal("1") + Decimal(str(SELL_MARGIN)) / Decimal("100")
        )

        filters = get_filters(TRADE_SYMBOL)
        step_size = filters["stepSize"]
        tick_size = filters["tickSize"]

        formatted_quantity = format_quantity(buy_quantity, step_size)
        formatted_price = format_price(raw_sell_price, tick_size)

        ensure_order_slot_available(REQUIRED_SLOTS)

        attempts = 0
        delay = INITIAL_DELAY_SECONDS
        current_price = formatted_price

        while attempts < MAX_RETRIES:
            try:
                log.info(
                    f"[REQUEST TO API] Attempt {attempts + 1}/{MAX_RETRIES} - "
                    f"Placing LIMIT_MAKER SELL. Price: {current_price}  Qty: {formatted_quantity}"
                )

                response = client.rest_api.new_order(
                    symbol=TRADE_SYMBOL,
                    side="SELL",
                    # LIMIT_MAKER: auto-rejected if it would fill as a taker (prevents taker fees).
                    type="LIMIT_MAKER",
                    quantity=formatted_quantity,
                    price=current_price,
                    new_client_order_id=buy_order_id,
                )

                order = response.data()
                log.info(f"[place_limit_sell] SELL order placed. ID: {order.order_id}")
                break

            except Exception as api_error:
                error_msg = str(api_error).lower()
                attempts += 1

                log.warning(
                    f"[place_limit_sell] Attempt {attempts}/{MAX_RETRIES} failed. "
                    f"Error: {api_error}"
                )

                if attempts >= MAX_RETRIES:
                    log.error(
                        f"[place_limit_sell] All {MAX_RETRIES} attempts failed. "
                        f"Unable to place sell order for buy order {buy_order_id}."
                    )
                    raise

                # Bump price slightly when Binance rejects as would-be taker.
                if "immediately match and take" in error_msg:
                    factor = Decimal("1") + Decimal(str(SELL_PRICE_INCREMENT)) / Decimal("100")
                    current_price = format_price(Decimal(current_price) * factor, tick_size)
                    log.warning(
                        f"[place_limit_sell] Increasing sell price by "
                        f"{SELL_PRICE_INCREMENT}% → {current_price}"
                    )

                await asyncio.sleep(delay)
                delay *= 2

        base_balance = get_balance(BASE_ASSET)
        quote_balance = get_balance(QUOTE_ASSET)
        log.info(
            f"Balance after placing sell order: {base_balance} {BASE_ASSET} "
            f"{quote_balance} {QUOTE_ASSET}"
        )

    except Exception as e:
        log.error(f"[place_limit_sell] Error placing sell order for buy order {buy_order_id}: {e}")
