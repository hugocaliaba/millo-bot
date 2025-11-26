from bot_config import BASE_ASSET, PRICE_CHANGE_THRESHOLD, TIMEOUT_EN_MILISEGUNDOS
from core.buy.limit_buy_order import place_limit_buy
from core.sell.limit_sell_order import place_limit_sell, load_cancelled_orders_from_file, restore_cancelled_sell_orders
import asyncio
from binance import AsyncClient, BinanceSocketManager
from bot_config import get_async_client
from bot_config import TRADE_SYMBOL
from core.shared.orders import cancel_order
import time
from decimal import Decimal
from logger_config import get_logger
from health_checks.ensure_sell_orders import ensure_sell_orders

log = get_logger()

COLOR_CIAN = '\033[96m'
COLOR_FIN = '\033[0m' 

# Variables globales
is_position_active = False  # True si hemos comprado y estamos esperando la venta.
last_buy_price = None       # Precio de la ultima compra.
last_order_info = None      # La informacion de la ultima orden de compra que pusimos (BUY NEW).


# --- Socket 1: Escuchar el precio en vivo
async def listen_to_trades(client: AsyncClient):

    global is_position_active
    global last_buy_price
    global last_order_info

    while True:  # Loop de reconexión
        stream = None
        try:
            bsm = BinanceSocketManager(client)
            stream = bsm.trade_socket(TRADE_SYMBOL)
            async with stream as s:
                log.info("[TRADE SOCKET] Conectado y escuchando precio en tiempo real...")

                while True:
                    try:
                        msg = await s.recv()

                        if not msg or 'p' not in msg:
                            log.info(f"[TRADE SOCKET] Mensaje inválido recibido: {msg}")
                            continue

                        current_price = Decimal(msg['p'])
                        log.info(f'[TRADE SOCKET] Current market price: {float(current_price):.2f}')

                        # Chequeamos si podemos recolocar alguna de las ordenes de venta que cancelamos 
                        # por exceder el limite de ordenes abiertas de Binance
                        await restore_cancelled_sell_orders(client, current_price)

                        # Si ya tenemos una BUY NEW, no hacemos NADA más.
                        if is_position_active:
                            order_id = last_order_info.get('orderId')
                            tiempo_de_la_orden = last_order_info.get('transactTime')
                            tiempo_actual = int(time.time() * 1000)

                            if tiempo_de_la_orden + TIMEOUT_EN_MILISEGUNDOS < tiempo_actual: # Tiempo maximo de espera para confirmacion de compra
                                
                                log.warning(f"[TRADE SOCKET] We will attempt to cancel buy order {order_id} because it's taking too long to FILL")
                                await cancel_order(client, order_id=order_id)
                                is_position_active = False
                                
                                continue

                            log.info(f"{COLOR_CIAN}[TRADE SOCKET] Waiting for last buy to fill...{COLOR_FIN}")
                            
                            continue # Ignoramos la siguiente logica de compra.

                        # ------- Lógica de Compra ---------- #

                        is_first_buy = last_buy_price is None # Es la primera compra de todas.
                        price_moved_enough = False # El precio se ha movido lo suficiente (hacia arriba o abajo).
                        
                        if last_buy_price is not None:
                            price_moved_enough = abs(current_price - last_buy_price) >= Decimal(str(PRICE_CHANGE_THRESHOLD)) # Calculamos si el precio se movio lo suficiente.

                        # Si es la primera compra o el precio se movió lo suficiente, compramos. 
                        if is_first_buy or price_moved_enough:
                            
                            log.info(f"[TRADE SOCKET] BUY oportunity {float(current_price):.2f}. Other BUY oportunities blocked till filled.")                    
                            is_position_active = True # Bloqueamos cualquier otra compra.
                            last_order_info =  await asyncio.create_task(place_limit_buy(client, current_price)) # Lanzamos la tarea para comprar

                            # Si last_order_info es None significa que la orden de compra no se coloco. 
                            # Entonces desbloqueamos para que pueda volver a intentar poner otra.
                            if last_order_info == None:
                                is_position_active = False

                        else:
                            # Mensaje de estado mientras esperamos una oportunidad
                            log.info(
                                f"{COLOR_CIAN}Waiting movement of: {PRICE_CHANGE_THRESHOLD} {BASE_ASSET} "
                                f"from last buy price: {float(last_buy_price):.2f}{COLOR_FIN}"
                            )

                    # Bloque pensando para errores de desconexion. 
                    # Hacemos 'break' para que vaya al finally y cierre la conexion para volver a crear una nueva.
                    except Exception as e:
                        log.error(f"[TRADE SOCKET] Error in inner loop: {e}")
                        break 

        except Exception as e:
            log.error(f"[TRADE SOCKET] Error in outer loop: {e}")
            await asyncio.sleep(5)

        finally:
            if stream:
                try:
                    await stream.close()
                    log.info("[TRADE SOCKET] Stream cerrado correctamente antes de reconectar.")
                except Exception as e2:
                    log.warning(f"[TRADE SOCKET] No se pudo cerrar el stream: {e2}")
            await asyncio.sleep(2)  # Espera antes de reconectar


# --- Socket 2: Escuchar actualizaciones de la cuenta (balance, órdenes)
async def listen_to_user_updates(client: AsyncClient):
        
    global is_position_active
    global last_buy_price

    while True:  # Loop de reconexión
        stream = None
        try:
            bsm = BinanceSocketManager(client)
            stream = bsm.user_socket()
            async with stream as s:
                log.info("[USER SOCKET] Conectado y escuchando eventos de la cuenta...")

                while True:
                    try:
                        msg = await stream.recv()
                        
                        # Reaccionamos solo a los reportes de ejecución de órdenes
                        if not msg or msg.get('e') != 'executionReport':
                            continue

                        order_status = msg.get('X') 
                        side = msg.get('S')
                        buy_order_id = msg.get('i', 'N/A')

                        # Lógica para cuando se LLENA una orden de COMPRA
                        if order_status == 'FILLED' and side == 'BUY':

                            log.info(f"[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg.get('i', 'N/A')}): BUY FILLED")
                        
                            # Extraemos los datos de ESTA orden de compra
                            buy_price = msg.get('L')
                            buy_quantity = msg.get('z')

                            if (buy_price and buy_quantity):
                        
                                # Actualizamos last_buy_price con el precio de la compra completada
                                last_buy_price = Decimal(buy_price)
                                log.info(f"[USER SOCKET] Last buy price updated to: {last_buy_price}")
                                
                                # Ponemos la orden de venta
                                await place_limit_sell(client, buy_quantity, last_buy_price, buy_order_id)
                                
                                # Desbloqueamos para nuevas compras
                                is_position_active = False  
                            
                        # Lógica para cuando se CREA una orden de COMPRA
                        elif order_status == 'NEW' and side == 'BUY':
                            log.info(f"[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg.get('i', 'N/A')}): BUY NEW")

                        # Lógica para cuando se LLENA una orden de VENTA
                        elif order_status == 'FILLED' and side == 'SELL':
                            log.info(f"[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg.get('i', 'N/A')}): SELL FILLED")

                        # Lógica para cuando se CREA una orden de VENTA
                        elif order_status == 'NEW' and side == 'SELL':
                            log.info(f"[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg.get('i', 'N/A')}): SELL NEW")

                    # Bloque pensando para errores de desconexion. 
                    # Hacemos 'break' para que vaya al finally y cierre la conexion para volver a crear una nueva.
                    except Exception as e:
                        log.error(f"[USER SOCKET] Error in inner loop: {e}")
                        break

        except Exception as e:
            log.error(f"[USER SOCKET] Error in outer loop: {e}")
            await asyncio.sleep(5)

        finally:
            if stream:
                try:
                    await stream.close()
                    log.info("[USER SOCKET] Stream cerrado correctamente antes de reconectar.")
                except Exception as e2:
                    log.warning(f"[USER SOCKET] No se pudo cerrar el stream: {e2}")
            await asyncio.sleep(3)  # Espera antes de reconectar


async def keep_listen_key_alive(client, listen_key):
    while True:
        await asyncio.sleep(1800)
        await client.stream_keepalive(listen_key)


async def main():
    client = await get_async_client()
    listen_key = await client.stream_get_listen_key()

    load_cancelled_orders_from_file()

    # Launch sockets
    trade_socket_task = asyncio.create_task(listen_to_trades(client))
    user_socket_task = asyncio.create_task(listen_to_user_updates(client))
    keepalive_task = asyncio.create_task(keep_listen_key_alive(client, listen_key))
    
    # Launch ensure sell orders health check
    monitor_task = asyncio.create_task(
        ensure_sell_orders(client, trade_socket_task, user_socket_task, keepalive_task)
    )

    await asyncio.gather(
        trade_socket_task,
        user_socket_task,
        keepalive_task,
        monitor_task
    )


if __name__ == "__main__":
    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        log.error("Conexión cerrada.")

    except Exception as e:
        log.error(f"Ocurrió un error inesperado: {e}")