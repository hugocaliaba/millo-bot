from decimal import Decimal
from typing import Any

from config import BASE_ASSET, QUOTE_ASSET, TRADE_SIZE, TRADE_SYMBOL
from core.shared.balance import get_balance
from core.shared.client import client
from logs.logger_config import get_logger
from utils.format.binance_format import format_price, format_quantity, get_filters

log = get_logger()

INITIAL_BALANCE: Decimal | None = None


def place_limit_buy(price: Decimal) -> Any | None:
    """
    Place a LIMIT_MAKER buy order at the current best bid price.

    Validates balance, Binance lot-size and notional filters before sending
    the order. Returns the order object on success, or None if any check fails.
    """
    try:
        quote_balance = get_balance(QUOTE_ASSET)
        base_balance = get_balance(BASE_ASSET)

        if quote_balance is None or base_balance is None:
            log.error("[place_limit_buy] Balance returned None. Skipping buy.")
            return None

        log.info(
            f"Starting buying process. Balance before buying: "
            f"{quote_balance} {QUOTE_ASSET} and {base_balance} {BASE_ASSET}"
        )

        # 1) Determine quantity to buy
        quantity_raw = get_quantity_raw(price)

        if quantity_raw is None or quantity_raw <= 0:
            log.error("[place_limit_buy] Invalid quantity to buy — skipping.")
            return None

        # 2) Check if there is enough balance to buy
        required_quote = quantity_raw * Decimal(str(price))

        if required_quote > Decimal(str(quote_balance)):
            log.error(
                f"[place_limit_buy] Not enough balance to buy. "
                f"Needed {required_quote}, available {quote_balance}. Skipping buy."
            )
            return None

        # 3) Get Binance filters
        filters = get_filters(TRADE_SYMBOL)
        if filters is None:
            log.error("[place_limit_buy] Filters are None. Skipping buy.")
            return None

        step_size = Decimal(filters["stepSize"])
        min_qty = Decimal(filters["minQty"])
        quantity = Decimal(format_quantity(quantity_raw, step_size))

        if quantity < min_qty:
            log.error(f"[place_limit_buy] Quantity {quantity} < minQty {min_qty}. Skipping.")
            return None

        # 4) Determine price — use the best bid to qualify as a maker order
        response = client.rest_api.depth(symbol=TRADE_SYMBOL, limit=5)
        orderbook = response.data()
        best_bid = Decimal(orderbook.bids[0][0])
        tick_size = filters["tickSize"]
        limit_price = format_price(best_bid, tick_size)

        # 5) Min notional filter check
        min_notional = Decimal(filters["minNotional"])
        order_value = quantity * Decimal(str(limit_price))

        if order_value < min_notional:
            log.error(
                f"[place_limit_buy] Order value {order_value} {QUOTE_ASSET} "
                f"is less than minNotional {min_notional}. Skipping."
            )
            return None

        # 6) Send order to Binance
        log.info(
            f"PLACING BUY ORDER. "
            f"Price: {limit_price} {QUOTE_ASSET}  Quantity: {quantity} {BASE_ASSET}"
        )

        response = client.rest_api.new_order(
            symbol=TRADE_SYMBOL,
            side="BUY",
            # LIMIT_MAKER: auto-rejected if it would fill as a taker (prevents taker fees).
            type="LIMIT_MAKER",
            quantity=str(quantity),
            price=str(limit_price),
        )
        order = response.data()
        log.info(f"[REQUEST TO API] BUY ORDER {order.order_id} PLACED.")

        quote_balance = get_balance(QUOTE_ASSET)
        base_balance = get_balance(BASE_ASSET)
        log.info(
            f"Balance after buying: {quote_balance} {QUOTE_ASSET} {base_balance} {BASE_ASSET}"
        )

        return order

    except Exception as e:
        log.error(f"[place_limit_buy] Unexpected error: {e}")
        return None


def get_quantity_raw(price: Decimal) -> Decimal | None:
    """Calculate the raw (unrounded) quantity to buy based on the portfolio split."""
    try:
        price = Decimal(str(price))
        balance_base = get_balance_base()

        if balance_base is None:
            log.error("[get_quantity_raw] Base balance is None. Skipping.")
            return None

        quote_to_spend = balance_base / Decimal(str(TRADE_SIZE))
        quantity_raw = quote_to_spend / price

        return quantity_raw

    except Exception as e:
        log.error(f"[get_quantity_raw] Error: {e}")
        return None


def get_balance_base() -> Decimal | None:
    """
    Return the balance to use as the basis for position sizing.

    Uses the current balance when it exceeds the initial snapshot (profits are
    reinvested), otherwise falls back to the initial balance to avoid shrinking
    trade sizes during drawdowns.
    """
    global INITIAL_BALANCE

    try:
        current_balance = get_balance(QUOTE_ASSET)

        if INITIAL_BALANCE is None:
            INITIAL_BALANCE = current_balance
            return INITIAL_BALANCE

        if current_balance > INITIAL_BALANCE:
            return current_balance

        return INITIAL_BALANCE

    except Exception as e:
        log.error(f"[get_balance_base] Unexpected error: {e}")
        return INITIAL_BALANCE
