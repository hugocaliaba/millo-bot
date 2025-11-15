from bot_config import QUOTE_ASSET, BASE_ASSET, TRADE_SYMBOL, TRADE_SIZE
from core.shared.balance import get_balance
from core.shared.orders import cancel_order
## core.shared.price import get_price
from utils.format.binance_format import get_filters, format_price, format_quantity
from utils.logs.buy_orders import log_limit_buy_order_status
from enums.buy_order_status import BuyOrderStatus
from binance.exceptions import BinanceAPIException
from decimal import Decimal
import asyncio


async def place_limit_buy(client, price: float):
    global last_buy_price

    try:
        quote_balance = await get_balance(client, QUOTE_ASSET)
        base_balance = await get_balance(client, BASE_ASSET)

        print(f'\nStarting buying process.'
              f'\nBalance before buying:'
              f'\n- {quote_balance} {QUOTE_ASSET}'
              f'\n- {base_balance} {BASE_ASSET}')

        # Determine buy quantity
        quantity_to_buy = await get_quantity_to_buy(client, price) 
        if quantity_to_buy is None or quantity_to_buy <= 0:
            print("Invalid trade size. Skipping buy order.")
            return None

        # Get best BID to place maker order
        orderbook = await client.get_order_book(symbol=TRADE_SYMBOL)
        best_bid = float(orderbook["bids"][0][0])
        raw_limit_price = best_bid * 0.9999999999999999999 # <-- # Slightly below best bid to ensure the order is not filled inmediately as a taker.

        # Fetch binance filters
        filters = await get_filters(client, TRADE_SYMBOL)
        tick_size = filters["tickSize"]
        step_size = filters["stepSize"]

        # Format quantity & price
        quantity = await format_quantity(quantity_to_buy, step_size)
        limit_price = await format_price(raw_limit_price, tick_size)

        print(
            f"\n===== PLACING BUY ORDER: =====\n"
            f"Symbol: {TRADE_SYMBOL}\n"
            f"Price: {limit_price} {QUOTE_ASSET} (Best bid: {best_bid})\n"
            f"Quantity: {quantity} {BASE_ASSET}\n"
            f"===================================="
        )

        # PLACE LIMIT MAKER ORDER
        order = await client.create_order(
            symbol=TRADE_SYMBOL,
            side="BUY",
            type="LIMIT_MAKER", # <-- Automatically canceled if it would fill immediately as a taker. This prevents taker fees.
            quantity=quantity,
            price=limit_price
        )

        order_id = order["orderId"]

        print(
            f"\n===== BUY ORDER PLACED: =====\n"
            f"- Order ID: {order_id}\n"
            f"===================================="
        )

        # Wait for fills
        print("\nWaiting for limit maker buy order to fill...")

        max_wait_seconds = 45
        poll_interval = 2 # every 2 seconds
        waited = 0

        executed_qty = 0.0
        requested_qty = 0.0
        order_status = None

        while waited < max_wait_seconds:

            order_data = await client.get_order(symbol=TRADE_SYMBOL, orderId=order_id)

            print(f"\n===== STATUS OF BUY ORDER {order_id}: =====")
            log_limit_buy_order_status(order_data)
            
            executed_qty = float(order_data.get('executedQty', 0)) # Actual quantity bought
            requested_qty = float(order_data.get('origQty', 0)) # Original quantity requested
            order_status = order_data["status"]

            if order_status == BuyOrderStatus.FILLED.value:
                print(f"\nBUY ORDER {order_data['orderId']} FILLED. \nBought: {executed_qty} {QUOTE_ASSET} (requested: {requested_qty})")
                break

            if order_status  == BuyOrderStatus.PARTIALLY_FILLED.value:
                print(f"\nBUY ORDER {order_data['orderId']} PARTIALLY FILLED. \nBought: {executed_qty} {QUOTE_ASSET} (requested: {requested_qty})")

            # LIMIT_MAKER orders are either:
            # - accepted and sit until filled
            # - immediately rejected if would take liquidity (if it is rejected could be because of this).
            if order_status == BuyOrderStatus.REJECTED.value or order_status == BuyOrderStatus.EXPIRED.value or order_status == BuyOrderStatus.CANCELED.value:
                print(f"\nBUY ORDER {order_data['orderId']} {order_status}. \nOrder full information: {order_data}")
                return None

            ##time.sleep(poll_interval)
            await asyncio.sleep(poll_interval)
            waited += poll_interval
        
        # Handle when order is not fully filled within timeout
        if order_status != BuyOrderStatus.FILLED.value:
            print("\nOrder not filled within timeout. Canceling order...")
            cancel_response = await cancel_order(client, order_id)

            # Get final executed quantity from cancel response (more reliable)
            final_executed = float(cancel_response.get("executedQty", executed_qty))

            print(f"\nFinal quantity bought (after cancel): {final_executed} {QUOTE_ASSET} (requested: {requested_qty})")

            # If partially filled, return partial qty instead of None
            if final_executed > 0:
                print("Returning partially filled amount.")
                return final_executed

            # Completely unfilled
            return None
        
        # Update balance & last buy price
        quote_balance = await get_balance(client, QUOTE_ASSET)
        base_balance = await get_balance(client, BASE_ASSET)
        print(f'\nBalance after buying: '
              f'\n- {quote_balance} {QUOTE_ASSET} '
              f'\n- {base_balance} {BASE_ASSET}\n')

        last_buy_price = limit_price
        print(f"Last buy price updated to: {last_buy_price}")

        return executed_qty

    except BinanceAPIException as e:
        print(f"Error in place_limit_buy(). Binance API error: {e}")
        return None

    except Exception as e:
        print(f"Error in place_limit_buy(). Unexpected error: {e}")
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

        # CORRECTO
        # Usamos una "list comprehension" para encontrar el diccionario correcto
        ##lot_size_filter = [f for f in filters if f['filterType'] == 'LOT_SIZE'][0]

        # Ahora, extraemos los valores de ESE diccionario específico
        step_size = filters["stepSize"]
        min_qty = filters["minQty"]

        # Format quantity to Binance-valid decimal string
        amount = await format_quantity(raw_amount, step_size)

        # Convert to Decimal for numeric comparison
        amount_dec = Decimal(amount)

        # Check if value is above minimum quantity
        if amount_dec < min_qty:
            print(f"[get_quantity_to_buy] Amount {amount_dec} < minQty {min_qty}. Skipping.")
            return None
        
        return amount_dec

    except Exception as e:
        print(f"Error in get_quantity_to_buy(). Unexpected error: {e}")
        return None