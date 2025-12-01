from bot_config import STOP_LOSS
from core.sell.oco_sell_order import place_oco_sell
from core.sell.limit_sell_order import place_limit_sell
from logger_config import get_logger
from decimal import Decimal
import sockets.shared.state as state

log = get_logger()


def handle_user_stream(data):
    try:
        # Make sure there is a data object
        if not data:
            return

        # Only process ExecutionReport events
        event_type = type(data.actual_instance).__name__
        if event_type != "ExecutionReport":
            return

        # Now safely use the ExecutionReport fields
        exec_report = data.actual_instance

        order_status = getattr(exec_report, 'X', None)
        side = getattr(exec_report, 'S', None)
        buy_order_id = getattr(exec_report, 'i', 'N/A')

        # BUY FILLED
        if order_status == 'FILLED' and side == 'BUY':
            log.info(f"[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {buy_order_id}): BUY FILLED")
        
            # Extraemos los datos de ESTA orden de compra
            buy_price = getattr(exec_report, 'L', None)
            buy_quantity = getattr(exec_report, 'z', None)

            if buy_price and buy_quantity:
        
                # Actualizamos last_buy_price con el precio de la compra completada
                state.last_buy_price = Decimal(buy_price)
                log.info(f"[USER SOCKET] Last buy price updated to: {state.last_buy_price}")

                # Ponemos la orden de venta
                if STOP_LOSS:
                    place_oco_sell(buy_quantity, state.last_buy_price, buy_order_id)
                else:
                    place_limit_sell(buy_quantity, state.last_buy_price, buy_order_id)
                                
                # Desbloqueamos para nuevas compras
                state.is_position_active = False  

        # BUY NEW
        elif order_status == 'NEW' and side == 'BUY':
            log.info(f"[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {buy_order_id}): BUY NEW")

        # SELL FILLED
        elif order_status == 'FILLED' and side == 'SELL':
            log.info(f"[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {buy_order_id}): SELL FILLED")

        # SELL NEW
        elif order_status == 'NEW' and side == 'SELL':
            log.info(f"[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {buy_order_id}): SELL NEW")

    except Exception as e:
        log.error(f"[USER SOCKET] Error in handle_user_stream: {e}")


