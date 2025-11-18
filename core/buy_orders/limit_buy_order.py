from bot_config import QUOTE_ASSET, BASE_ASSET, TRADE_SYMBOL, TRADE_SIZE
from core.shared.balance import get_balance
from core.shared.orders import cancel_order
from core.shared.price import get_price
from utils.format.binance_format import get_filters, format_price, format_quantity
from utils.logs.buy_orders import log_limit_buy_order_status
from enums.buy_order_status import BuyOrderStatus
from binance.exceptions import BinanceAPIException
import time
from decimal import Decimal
from logger_config import get_logger

log = get_logger()


def place_limit_buy(client):

    try:
        quote_balance = get_balance(client, QUOTE_ASSET)
        base_balance = get_balance(client, BASE_ASSET)

        log.info(
            f'Starting buying process...\n'
            f'Balance before buying:\n'
            f'- {quote_balance} {QUOTE_ASSET}\n'
            f'- {base_balance} {BASE_ASSET}\n'
        )

        # Determine buy quantity
        quantity_to_buy = get_quantity_to_buy(client)
        if quantity_to_buy is None or quantity_to_buy <= 0:
            log.error("[place_limit_buy] Error: Invalid quantity to buy, skipping buy order.")
            return None, None, None

        # Get best BID to place maker order
        orderbook = client.get_order_book(symbol=TRADE_SYMBOL)
        best_bid = float(orderbook["bids"][0][0])
        raw_limit_price = best_bid
        # raw_limit_price = best_bid * 0.99999 # <-- # Slightly below best bid to ensure the order is not filled inmediately as a taker.

        # Fetch binance filters
        filters = get_filters(client, TRADE_SYMBOL)
        tick_size = filters["tickSize"]
        step_size = filters["stepSize"]

        # Format quantity & price
        quantity = format_quantity(quantity_to_buy, step_size)
        limit_price = format_price(raw_limit_price, tick_size)

        log.info(
            f"\n===== PLACING BUY ORDER: =====\n"
            f"Symbol: {TRADE_SYMBOL}\n"
            f"Price: {limit_price} {QUOTE_ASSET} (Best bid: {best_bid})\n"
            f"Quantity: {quantity} {BASE_ASSET}\n"
            f"====================================\n"
        )

        # PLACE LIMIT MAKER ORDER
        order = client.create_order(
            symbol=TRADE_SYMBOL,
            side="BUY",
            type="LIMIT_MAKER", # <-- Automatically canceled if it would fill immediately as a taker. This prevents taker fees.
            quantity=quantity,
            price=limit_price
        )

        order_id = order["orderId"]
        log.info(
            f"\n===== BUY ORDER PLACED: =====\n"
            f"- Order ID: {order_id}\n"
            f"====================================\n"
        )

        # Wait for fills
        log.info(f"Monitoring buy order {order_id} until it's filled...")

        max_wait_seconds = 45
        poll_interval = 3 # every 3 seconds
        waited = 0

        executed_qty = 0.0
        requested_qty = 0.0
        order_limit_price = None
        order_status = None

        while waited < max_wait_seconds:

            order_data = client.get_order(symbol=TRADE_SYMBOL, orderId=order_id)

            log_limit_buy_order_status(order_data)
            
            executed_qty = float(order_data.get('executedQty')) # Actual quantity bought
            requested_qty = float(order_data.get('origQty')) # Original quantity requested
            order_limit_price = float(order_data.get('price')) # Price we bought at
            order_status = order_data.get('status')

            if order_status == BuyOrderStatus.FILLED.value:
                log.info(
                    f"BUY ORDER {order_data['orderId']} FILLED."
                    f"\nBought {executed_qty} {BASE_ASSET} (requested: {requested_qty}) at {order_limit_price} {QUOTE_ASSET}"
                )
                break

            if order_status  == BuyOrderStatus.PARTIALLY_FILLED.value:
                log.info(
                    f"BUY ORDER {order_data['orderId']} PARTIALLY FILLED." 
                    f"\nBought {executed_qty} {BASE_ASSET} (requested: {requested_qty}) at {order_limit_price} {QUOTE_ASSET}"
                )

            # LIMIT_MAKER orders are either:
            # - accepted and sit until filled
            # - immediately rejected if would take liquidity (if it is rejected could be because of this).
            if order_status == BuyOrderStatus.REJECTED.value or order_status == BuyOrderStatus.EXPIRED.value or order_status == BuyOrderStatus.CANCELED.value:
                log.error(
                    f"[place_limit_buy] Error: Buy order {order_data['orderId']} {order_status}." 
                    f"\nBuy order full information: {order_data}"
                )
                return None, None, None

            time.sleep(poll_interval)
            waited += poll_interval
        
        # Handle when order is not fully filled within timeout
        if order_status != BuyOrderStatus.FILLED.value:
            log.warning(f"Order not filled within timeout. We will cancel order {order_id}")
            cancel_response = cancel_order(client, order_id)

            # Get final executed quantity from cancel response (more reliable)
            final_executed_qty = float(cancel_response.get("executedQty", executed_qty))

            log.warning(
                f"Final quantity bought (after cancel):\n" 
                f"{final_executed_qty} {BASE_ASSET} (requested: {requested_qty}) at {order_limit_price} {QUOTE_ASSET}\n"
            )

            # If partially filled, return partial qty instead of None
            if final_executed_qty > 0:
                log.warning(f"Returning partially filled amount: {final_executed_qty} (requested: {requested_qty})")
                return final_executed_qty, order_limit_price, order_id

            # Completely unfilled
            return None, None, None
        
        # Get balance again to see the changes after executing the buy order
        quote_balance = get_balance(client, QUOTE_ASSET)
        base_balance = get_balance(client, BASE_ASSET)
        log.info(f'Balance after buying:'
              f'\n- {quote_balance} {QUOTE_ASSET}'
              f'\n- {base_balance} {BASE_ASSET}\n')

        return executed_qty, order_limit_price, order_id

    except BinanceAPIException as e:
        log.error(f"[place_limit_buy] Error. Binance API error: {e}")
        return None, None, None

    except Exception as e:
        log.error(f"[place_limit_buy] Error. Unexpected error: {e}")
        return None, None, None


def get_quantity_to_buy(client):
    try:
        # Get balance in quote asset (e.g., USDT)
        balance = get_balance(client, QUOTE_ASSET)
        if balance is None:
            return None

        # Calculate theoretical amount based on balance allocation
        price = get_price(client)
        raw_amount = (balance * TRADE_SIZE) / price

        # Load Binance Lot Size filters
        filters = get_filters(client, TRADE_SYMBOL)
        step_size = filters["stepSize"]
        min_qty = filters["minQty"]

        # Format quantity to Binance-valid decimal string
        amount = format_quantity(raw_amount, step_size)

        # Convert to Decimal for numeric comparison
        amount_dec = Decimal(amount)

        # Check if value is above minimum quantity
        if amount_dec < min_qty:
            log.error(f"[get_quantity_to_buy] Error: Amount {amount_dec} < minQty {min_qty}. Skipping.")
            return None
        
        return amount_dec

    except Exception as e:
        log.error(f"[get_quantity_to_buy] Error. Unexpected error: {e}")
        return None