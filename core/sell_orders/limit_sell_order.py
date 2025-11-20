from bot_config import SELL_MARGIN, TRADE_SYMBOL, QUOTE_ASSET, BASE_ASSET
from binance.exceptions import BinanceAPIException
from utils.format.binance_format import get_filters, format_price, format_quantity
from decimal import Decimal
from core.shared.balance import get_balance
from logger_config import get_logger
import asyncio

log = get_logger()


# Place a limit sell order
async def place_limit_sell(client, buy_quantity, last_buy_price, buy_order_id):

    max_retries=3
    retry_delay=2
    attempt = 0

    while attempt < max_retries:
        try:

            base_balance = await get_balance(client, BASE_ASSET)
            quote_balance = await get_balance(client, QUOTE_ASSET)

            log.info(f'Starting selling process. Balance before placing sell order: {base_balance} {BASE_ASSET} and {quote_balance} {QUOTE_ASSET}')
            log.info(f'We will sell what we bought in Buy Order {buy_order_id}')

            # Calculate desired sell price
            raw_sell_price = last_buy_price + Decimal(str(SELL_MARGIN))

            # Format quantity and price 
            filters = await get_filters(client, TRADE_SYMBOL)
            step_size = filters["stepSize"]
            tick_size = filters["tickSize"] 

            formatted_quantity = await format_quantity(buy_quantity, step_size)
            formatted_price = await format_price(raw_sell_price, tick_size)

            log.info(f"\r[REQUEST TO API] PLACING SELL ORDER. Price: {formatted_price} Quantity: {formatted_quantity} ")
            
            # PLACE LIMIT MAKER SELL ORDER
            order = await client.create_order(
                symbol=TRADE_SYMBOL,
                side="SELL",
                type="LIMIT_MAKER",
                quantity=formatted_quantity,
                price=formatted_price
            )

            log.info(f"[REQUEST RESPONSE] SELL order placed. ID: {order.get('orderId', 'N/A')}")

            # Get balance again to see the changes after executing the sell order
            base_balance = await get_balance(client, BASE_ASSET)
            quote_balance = await get_balance(client, QUOTE_ASSET)
            log.info(f'Balance after placing sell order: {base_balance} {BASE_ASSET} {quote_balance} {QUOTE_ASSET}')

            # If order placed successfully, exit loop
            return

        except BinanceAPIException as e:
            attempt += 1
            log.error(f"[place_limit_sell] Error: Attempt {attempt} failed with BinanceAPIException: {e}\n")
        except Exception as e:
            attempt += 1
            log.error(f"[place_limit_sell] Error: Attempt {attempt} failed with unexpected error: {e}\n")

        if attempt < max_retries:
            log.warning(f"[place_limit_sell] Retrying in {retry_delay} seconds...\n")
            await asyncio.sleep(retry_delay)

        else:
            log.error(
                f"[place_limit_sell] Error: Maximum retry attempts reached.\n"
                f"Placing sell order for buy order {buy_order_id} failed.\n"
            )