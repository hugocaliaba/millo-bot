from bot_config import QUOTE_ASSET, BASE_ASSET, TRADE_SYMBOL, TRADE_SIZE
from core.shared.balance import get_balance
from core.shared.orders import cancel_order
from utils.format.binance_format import get_filters, format_price, format_quantity
from enums.buy_order_status import BuyOrderStatus
from binance.exceptions import BinanceAPIException
from decimal import Decimal
from logger_config import get_logger

log = get_logger()


async def place_limit_buy(client, price: float):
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

        # PLACE LIMIT MAKER ORDER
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


async def get_quantity_to_buy(client, price: float):
    try:
        # Get balance in quote asset (e.g., USDT)
        balance = await get_balance(client, QUOTE_ASSET)
        if balance is None:
            return None

        # Calculate theoretical amount based on balance allocation
        ## price = await get_price(client)
        raw_amount = (balance * TRADE_SIZE) / price

        # Load Binance Lot Size filters
        filters = await get_filters(client, TRADE_SYMBOL)
        if not filters:
          return None
        """ step_size = filters["stepSize"]
        min_qty = filters["minQty"] """

        # Ahora, extraemos los valores de ESE diccionario específico
        step_size = filters["stepSize"]
        min_qty = filters["minQty"]

        # Format quantity to Binance-valid decimal string
        amount = await format_quantity(raw_amount, step_size)

        # Convert to Decimal for numeric comparison
        amount_dec = Decimal(amount)

        # Check if value is above minimum quantity
        if amount_dec < min_qty:
            log.error(f"[get_quantity_to_buy] Amount {amount_dec} < minQty {min_qty}. Skipping.")
            return None
        
        return amount_dec

    except Exception as e:
        log.error(f"Error in get_quantity_to_buy(). Unexpected error: {e}")
        return None