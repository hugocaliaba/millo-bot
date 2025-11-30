from bot_config import BASE_ASSET, PRICE_CHANGE_THRESHOLD, TIMEOUT_EN_MILISEGUNDOS
import sockets.shared.state as state
from core.buy.limit_buy_order import place_limit_buy
from core.sell.limit_sell_order import restore_cancelled_sell_orders
from core.shared.orders import cancel_order
from logger_config import get_logger, COLOR_CIAN, COLOR_FIN
from decimal import Decimal
import time

log = get_logger()


def handle_book_ticker(data):
    """
    Handle incoming book ticker data.
    """
    try:
        if not data or not hasattr(data, 'b') or not hasattr(data, 'a'):
            log.info(f"[TRADE SOCKET] Invalid message received: {data}")
            return
        
        bid = Decimal(data.b)
        ask = Decimal(data.a)
        current_price = (bid + ask) / 2
        log.info(f"Current Market Price: {current_price:.2f}")

        # Chequeamos si podemos recolocar alguna de las ordenes de venta que cancelamos 
        # por exceder el limite de ordenes abiertas de Binance
        # restore_cancelled_sell_orders(current_price) # Test before enabling

        # Si ya tenemos una BUY NEW, no hacemos nada más hasta que sea FILLED.
        # Lo unico que hacemos es chequear que no este hace mucho tiempo intentando completarse.
        if state.is_position_active:
            order_id = state.last_order_info.order_id
            tiempo_de_la_orden = state.last_order_info.transact_time
            tiempo_actual = int(time.time() * 1000)

            if (tiempo_de_la_orden + TIMEOUT_EN_MILISEGUNDOS < tiempo_actual):
                log.warning(f"[TRADE SOCKET] We will cancel buy order {order_id} because it's taking too long to fill.")
                cancel_order(order_id)
                state.is_position_active = False
                return

            log.info(f"{COLOR_CIAN}[TRADE SOCKET] Waiting for last buy to fill...{COLOR_FIN}")
            return # Ignoramos la siguiente logica de compra.

        # ------- Lógica de Compra ---------- #

        is_first_buy = state.last_buy_price is None # Es la primera compra de todas.
        price_moved_enough = False # El precio se ha movido lo suficiente (hacia arriba o abajo).
        
        if state.last_buy_price is not None:
            price_moved_enough = abs(current_price - state.last_buy_price) >= Decimal(str(PRICE_CHANGE_THRESHOLD)) # Calculamos si el precio se movio lo suficiente.

        # Si es la primera compra o el precio se movió lo suficiente, compramos. 
        if is_first_buy or price_moved_enough:
            log.info(f"[TRADE SOCKET] BUY oportunity {float(current_price):.2f}. Other BUY oportunities blocked till filled.")                    
            state.is_position_active = True # Bloqueamos cualquier otra compra.
            state.last_order_info =  place_limit_buy(current_price) # Lanzamos la tarea para comprar

            # Si last_order_info es None significa que la orden de compra no se coloco. 
            # Entonces desbloqueamos para que pueda volver a intentar poner otra.
            if state.last_order_info == None:
                state.is_position_active = False

        else:
            # Mensaje de estado mientras esperamos una oportunidad
            log.info(
                f"{COLOR_CIAN}Waiting movement of: {PRICE_CHANGE_THRESHOLD} {BASE_ASSET} "
                f"from last buy price: {float(state.last_buy_price):.2f}{COLOR_FIN}"
            )

    except Exception as e:
        log.error(f"[TRADE SOCKET] Error in handle_book_ticker: {e}")




                        