from config import BASE_ASSET, PRICE_CHANGE_THRESHOLD, QUOTE_ASSET, STOP_LOSS, MAX_WAIT_SECONDS, POLL_INTERVAL_SECONDS
from core.buy.limit_buy_order import place_limit_buy
from core.sell.oco_sell_order import place_oco_sell
from core.sell.limit_sell_order import place_limit_sell
from core.sell.cancel_orders.restore import restore_cancelled_sell_orders
from core.shared.orders import cancel_order, get_order
from logs.logger_config import get_logger, COLOR_CIAN, COLOR_FIN
from decimal import Decimal
import asyncio

log = get_logger()

is_position_active = False  # True si hemos comprado y estamos esperando la venta.
last_buy_price = None   # Precio de la ultima compra.
last_buy_order_info = None  # La informacion de la ultima orden de compra que pusimos (BUY NEW).


async def handle_book_ticker(data):
    """
    Handle incoming book ticker data.
    """
    global is_position_active, last_buy_price, last_buy_order_info

    try:
        if not data or not hasattr(data, 'b') or not hasattr(data, 'a'):
            log.info(f"[TRADE SOCKET] Invalid message received: {data}")
            return
        
        bid = Decimal(data.b)
        ask = Decimal(data.a)
        current_price = (bid + ask) / 2
        log.info(f"Current Market Price: {current_price:.2f}")

        # Recolocamos ordenes de venta que cancelamos por exceder el limite de ordenes abiertas de Binance.
        restore_cancelled_sell_orders(current_price)

        # Si ya tenemos una BUY NEW, no hacemos nada más hasta que sea FILLED.
        if is_position_active:
            log.info(f"{COLOR_CIAN}[TRADE SOCKET] Waiting for last buy to fill...{COLOR_FIN}")
            return

        # ------- Lógica de Compra ---------- #

        is_first_buy = last_buy_price is None
        price_moved_enough = False
        
        if last_buy_price is not None:
            # Calculamos el cambio porcentual
            price_change = abs(current_price - last_buy_price) / last_buy_price * Decimal('100')
            
            # Verificamos si el cambio supera el umbral
            price_moved_enough = price_change >= Decimal(str(PRICE_CHANGE_THRESHOLD))

        # Si es la primera compra o el precio se movió lo suficiente, compramos. 
        if is_first_buy or price_moved_enough:
            log.info(f"[TRADE SOCKET] BUY oportunity {float(current_price):.2f}. Other BUY oportunities blocked till filled.")                    
            is_position_active = True # Bloqueamos cualquier otra compra.
            last_buy_order_info = place_limit_buy(current_price) # Lanzamos la tarea para comprar

            # Si last_order_info es None significa que la orden de compra no se coloco. 
            # Desbloqueamos para que pueda volver a intentar poner otra.
            if last_buy_order_info == None:
                is_position_active = False
                return
            
            buy_order_id = last_buy_order_info.order_id
            await asyncio.sleep(2) # Wait so the order we will monitor exists.
            last_buy_order_info = await wait_for_order_completion(buy_order_id)

            # Si last_order_info es None aqui, significa no pudimos obtener los datos actualizados de la orden.
            # Por las dudas, cancelamos la orden (si existe) y desbloqueamos para pueda volver a intentar poner otra.
            if last_buy_order_info == None:
                cancel_order(buy_order_id)
                is_position_active = False
                return
            
            process_last_buy_order()
            
        else:
            # Mensaje de estado mientras esperamos una oportunidad
            log.info(
                f"{COLOR_CIAN}Waiting for price to move {PRICE_CHANGE_THRESHOLD}% "
                f"from last buy price: {float(last_buy_price):.2f} {BASE_ASSET}{COLOR_FIN}"
            )

    except Exception as e:
        log.error(f"[TRADE SOCKET] Error in handle_book_ticker: {e}")


async def wait_for_order_completion(order_id):
    log.info(f"Monitoring buy order {order_id} until it's filled...")

    waited = 0
    order_data = None

    while waited < MAX_WAIT_SECONDS:
        order_data = get_order(order_id=order_id)

        if order_data is None:
            log.error(f"[wait_for_order_completion] Order {order_id} could not be fetched. Retrying...")
            await asyncio.sleep(POLL_INTERVAL_SECONDS)
            waited += POLL_INTERVAL_SECONDS
            continue
        
        if order_data.status in ('FILLED', 'REJECTED', 'EXPIRED', 'CANCELED'):
            log.info(
                f"BUY ORDER {order_data.order_id} {order_data.status}."
                f" Bought {float(order_data.executed_qty)} {BASE_ASSET} (requested: {float(order_data.orig_qty)}) at {float(order_data.price)} {QUOTE_ASSET}"
            )
            return order_data
        
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
        waited += POLL_INTERVAL_SECONDS

    return order_data


def process_last_buy_order():
    global is_position_active, last_buy_order_info

    try:
        status = last_buy_order_info.status
        order_id = last_buy_order_info.order_id

        def update_last_buy_price(price):
            global last_buy_price
            last_buy_price = price
            log.info(f"Last buy price updated to: {last_buy_price}")

        def execute_sell(quantity, price, order_id):
            sell_func = place_oco_sell if STOP_LOSS else place_limit_sell
            sell_func(quantity, price, order_id)

        if status == 'FILLED':
            buy_quantity = Decimal(last_buy_order_info.executed_qty)
            buy_price = Decimal(last_buy_order_info.price)

            update_last_buy_price(buy_price)
            execute_sell(buy_quantity, buy_price, order_id)

        elif status == 'PARTIALLY_FILLED':
            log.warning(f"Order partially filled but timeout expired. Canceling order {order_id}")
            cancel_response = cancel_order(order_id)

            final_executed_qty = Decimal(cancel_response.executed_qty)
            buy_price = Decimal(cancel_response.price)
            buy_order_id = cancel_response.order_id

            update_last_buy_price(buy_price)
            log.warning(f"Final quantity bought (after cancel): {final_executed_qty} {BASE_ASSET} (requested: {cancel_response.orig_qty})")

            if final_executed_qty > 0:
                log.warning(f"We will sell the partially filled quantity: {final_executed_qty}")
                execute_sell(final_executed_qty, buy_price, buy_order_id)

        elif status == 'NEW':
            log.warning(f"Buy order {order_id} taking too long to fill. Canceling.")
            cancel_order(order_id)

    except Exception as e:
        log.error(f"[process_last_buy_order] Unexpected error: {e}")

    finally:
        # Desbloqueamos para nuevas compras
        is_position_active = False 









                        