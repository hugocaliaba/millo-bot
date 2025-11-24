from bot_config import QUOTE_ASSET, BASE_ASSET, TRADE_SYMBOL, TRADE_SIZE
from core.shared.balance import get_balance
from utils.format.binance_format import get_filters, format_price, format_quantity
from binance.exceptions import BinanceAPIException
from decimal import Decimal
from logger_config import get_logger

log = get_logger()

INITIAL_BALANCE = None


async def place_limit_buy(client, price):
    try:
        quote_balance = await get_balance(client, QUOTE_ASSET)
        base_balance = await get_balance(client, BASE_ASSET)

        log.info(f'Starting buying process. Balance before buying: {quote_balance} {QUOTE_ASSET} and {base_balance} {BASE_ASSET}')

        # Determine buy quantity
        quantity_to_buy = await get_quantity_to_buy(client, price) 
        if quantity_to_buy is None or quantity_to_buy <= 0:
            log.error("[place_limit_buy] Error: Invalid quantity to buy, skipping buy order.")
            return None
        
        # Get best BID to place maker order
        orderbook = await client.get_order_book(symbol=TRADE_SYMBOL)
        best_bid = float(orderbook["bids"][0][0])
        raw_limit_price = best_bid * 1 # <-- # Slightly below best bid to ensure the order is not filled inmediately as a taker.

        # Fetch binance filters
        filters = await get_filters(client, TRADE_SYMBOL)
        tick_size = filters["tickSize"]
        step_size = filters["stepSize"]

        # Format quantity & price
        quantity = await format_quantity(quantity_to_buy, step_size)
        limit_price = await format_price(raw_limit_price, tick_size)

        log.info(f"[INTERNAL] PLACING BUY ORDER. Price: {limit_price} {QUOTE_ASSET} Quantity: {quantity} {BASE_ASSET}")

        # PLACE LIMIT MAKER BUY ORDER
        order = await client.create_order(
            symbol=TRADE_SYMBOL,
            side="BUY",
            type="LIMIT_MAKER", # <-- Automatically canceled if it would fill immediately as a taker. This prevents taker fees.
            quantity=quantity,
            price=limit_price
        )

        log.info(f"[REQUEST TO API] BUY ORDER {order.get('orderId', 'N/A')} PLACED. User socket will confirm.")

        # Get balance again to see the changes after executing the buy order
        quote_balance = await get_balance(client, QUOTE_ASSET)
        base_balance = await get_balance(client, BASE_ASSET)
        log.info(f'Balance after buying: {quote_balance} {QUOTE_ASSET} {base_balance} {BASE_ASSET}')
        
        return order
    
    except BinanceAPIException as e:
        log.error(f"[place_limit_buy] Error. Binance API error: {e}")
        return None

    except Exception as e:
        log.error(f"[place_limit_buy] Error. Unexpected error: {e}")
        return None
    

async def get_quantity_to_buy(client, price):
    try:
        price = Decimal(str(price))

        # Obtener balance base
        balance_base = await get_balance_base(client)

        # La cantidad del BASE_ASSET (e.g. USDT) que vamos a gastar
        amount_to_spend = balance_base / Decimal(str(TRADE_SIZE))

        # La cantidad del QUOTE_ASSET (e.g. BTC) que vamos a comprar
        raw_amount = amount_to_spend / price

        # Obtener filtros de Binance
        filters = await get_filters(client, TRADE_SYMBOL)
        step_size = Decimal(filters["stepSize"])
        min_qty = Decimal(filters["minQty"])

        # Ajustar a stepSize
        amount = await format_quantity(raw_amount, step_size)
        amount_dec = Decimal(amount)

        if amount_dec < min_qty:
            log.error(f"[get_quantity_to_buy] Amount {amount_dec} < minQty {min_qty}. Skipping")
            return None

        return amount_dec

    except Exception as e:
        log.error(f"[get_quantity_to_buy] Error: {e}")
        return None


async def get_balance_base(client):
    try:
        global INITIAL_BALANCE
        current_balance = await get_balance(client, QUOTE_ASSET)
        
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
