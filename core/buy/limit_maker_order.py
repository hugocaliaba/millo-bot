from config import QUOTE_ASSET, BASE_ASSET, TRADE_SYMBOL, TRADE_SIZE, RETRY_PRICE_ADJUSTMENT_PERCENT
from core.shared.balance import get_balance
from utils.binance_format import get_filters, format_price, format_quantity
from utils.api_response import get_result_or_raise
from core.sell.ensure_general_order_slot import ensure_general_order_slot
from decimal import Decimal
from logs.logger_config import get_logger
from core.shared.client import client
import asyncio

log = get_logger()

INITIAL_BALANCE = None
REQUIRED_SLOTS = 1
MAX_RETRIES = 10
INITIAL_DELAY_SECONDS = 1


async def place_limit_maker_buy(price, bid):
    try:
        balances = await get_balance([QUOTE_ASSET, BASE_ASSET])
        quote_balance = balances[QUOTE_ASSET]
        base_balance = balances[BASE_ASSET]

        if quote_balance is None or base_balance is None:
            log.error("[place_limit_maker_buy] Error: Balance returned None. Skipping buy.")
            return None

        log.info(
            f"Starting buying process. Balance before buying: "
            f"{quote_balance} {QUOTE_ASSET} and {base_balance} {BASE_ASSET}"
        )

        # -----------------------------------------------
        # 1) Determine quantity to buy
        # -----------------------------------------------
        quantity_raw = await get_quantity_raw(price)

        if quantity_raw is None or quantity_raw <= 0:
            log.error("[place_limit_maker_buy] Error: Invalid quantity to buy → skipping.")
            return None

        # -----------------------------------------------
        # 2) Check if there is enough balance to buy
        # -----------------------------------------------
        required_quote = quantity_raw * Decimal(str(price))

        if required_quote > Decimal(str(quote_balance)):
            log.error(
                f"[place_limit_maker_buy] Error: Not enough balance to buy. "
                f"Needed {required_quote}, available {quote_balance}. Skipping buy."
            )
            return None

        # -----------------------------------------------
        # 3) Get Binance filters
        # -----------------------------------------------
        filters = await get_filters(TRADE_SYMBOL)
        if filters is None:
            log.error("[place_limit_maker_buy] Error: filters are None. Skipping buy.")
            return None

        step_size = Decimal(filters["stepSize"])
        min_qty = Decimal(filters["minQty"])

        quantity = Decimal(format_quantity(quantity_raw, step_size))

        if quantity < min_qty:
            log.error(
                f"[place_limit_maker_buy] Quantity {quantity} < minQty {min_qty}. Skipping."
            )
            return None

        # -----------------------------------------------
        # 4) Determine price
        # -----------------------------------------------
        # Use current market price as the price of the maker order
        tick_size = filters["tickSize"]
        raw_limit_price = Decimal(str(price))
        limit_price = format_price(raw_limit_price, tick_size)

        # -----------------------------------------------
        # 5) Min Notional filter check
        # -----------------------------------------------
        min_notional = Decimal(filters["minNotional"])
        order_value = quantity * Decimal(str(limit_price))

        if order_value < min_notional:
            log.error(
                f"[place_limit_maker_buy] Order value {order_value} {QUOTE_ASSET} "
                f"is less than minNotional {min_notional}. Skipping."
            )
            return None
        
        # -----------------------------------------------
        # 6) Ensure we have a slot to place order
        # -----------------------------------------------
        await ensure_general_order_slot(
            required_slots=REQUIRED_SLOTS,
            new_order_side="BUY",
            current_price=price
        )

        # -----------------------------------------------
        # 7) Send order to Binance with retry logic
        # -----------------------------------------------
        attempts = 0
        delay = INITIAL_DELAY_SECONDS
        current_price = limit_price  # start with calculated price

        while attempts < MAX_RETRIES:
            try:
                log.info(
                    f"[REQUEST TO API] Attempt {attempts + 1}/{MAX_RETRIES} - "
                    f"Placing LIMIT BUY. Price: {current_price} {QUOTE_ASSET} Qty: {quantity} {BASE_ASSET}"
                )

                response = await client.websocket_api.order_place(
                    symbol=TRADE_SYMBOL,
                    side="BUY",
                    type="LIMIT_MAKER",  # Automatically canceled if it would fill immediately as a taker. This prevents taker fees.
                    quantity=str(quantity),
                    price=str(current_price)
                )
                order = get_result_or_raise(response)

                log.info(f"[REQUEST RESPONSE] BUY order placed successfully. Binance ID: {order.order_id}")
                break  # Successful, exit retry loop

            except Exception as api_error:
                error_msg = str(api_error).lower()
                attempts += 1

                log.warning(
                    f"[place_limit_maker_buy] Failed to place buy order (Attempt {attempts}/{MAX_RETRIES}). "
                    f"Error: {api_error}"
                )

                # All attempts exhausted
                if attempts >= MAX_RETRIES:
                    log.error(
                        f"[place_limit_maker_buy] All {MAX_RETRIES} attempts failed. "
                        f"Unable to place buy order."
                    )
                    raise  # Re-raise final error

                # Decrease the price when Binance rejects the order because it would be a taker.
                # We slightly decrease the buy price on each retry to improve the chance of the order qualifying as a maker.
                # Binance error code → 2010
                if "immediately match and take" in error_msg or '2010' in error_msg:
                    decrement_factor = Decimal("1") - (Decimal(str(RETRY_PRICE_ADJUSTMENT_PERCENT)) / Decimal("100"))
                    new_raw_price = Decimal(current_price) * decrement_factor
                    current_price = format_price(new_raw_price, tick_size)

                    log.warning(
                        f"[place_limit_maker_buy] Decreasing buy price by {RETRY_PRICE_ADJUSTMENT_PERCENT}% → "
                        f"New price: {current_price}"
                    )

                await asyncio.sleep(delay)

        # Show updated balances
        balances = await get_balance([QUOTE_ASSET, BASE_ASSET])
        quote_balance = balances[QUOTE_ASSET]
        base_balance = balances[BASE_ASSET]
        log.info(
            f"Balance after buying: {quote_balance} {QUOTE_ASSET} "
            f"{base_balance} {BASE_ASSET}"
        )

        return order

    except Exception as e:
        log.error(f"[place_limit_maker_buy] Unexpected error: {e}")
        return None
    

async def get_quantity_raw(price):
    try:
        price = Decimal(str(price))

        # Obtener balance base
        balance_base = await get_balance_base()
        if balance_base is None:
            log.error("[get_quantity_raw] ERROR: base balance is None. Skipping.")
            return None

        # La cantidad del BASE_ASSET (e.g. USDT) que vamos a gastar
        base_asset_to_spend = balance_base / Decimal(str(TRADE_SIZE))

        # La cantidad del QUOTE_ASSET (e.g. BTC) que vamos a comprar
        quantity_raw = base_asset_to_spend / price

        return quantity_raw

    except Exception as e:
        log.error(f"[get_quantity_raw] Error: {e}")
        return None


async def get_balance_base():
    try:
        global INITIAL_BALANCE
        balances = await get_balance([QUOTE_ASSET])
        current_balance = balances[QUOTE_ASSET]

        # Asignar balance inicial la primera vez
        if INITIAL_BALANCE is None:
            INITIAL_BALANCE = current_balance
            return INITIAL_BALANCE

        # Si hay ganancias → usar el balance actual para que las ganancias aumenten el trade size
        if current_balance > INITIAL_BALANCE:
            return current_balance

        # Si no hay ganancias → usar el balance inicial
        if current_balance <= INITIAL_BALANCE:
            return INITIAL_BALANCE

    except Exception as e:
        log.error(f"[get_balance_base] Error. Unexpected error {e}")
        return INITIAL_BALANCE
