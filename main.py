from binance.client import Client
from bot_config import BASE_ASSET, PRICE_CHANGE_THRESHOLD, TIMEOUT_EN_MILISEGUNDOS
from core.buy_orders.limit_buy_order import place_limit_buy
from core.sell_orders.limit_sell_order import place_limit_sell
import asyncio
from binance import AsyncClient, BinanceSocketManager
from bot_config import get_async_client
from bot_config import TRADE_SYMBOL, TRADE_SIZE
from core.shared.orders import cancel_order
from bot_config import SELL_MARGIN
import time
from logger_config import get_logger


log = get_logger()

COLOR_CIAN = '\033[96m'
COLOR_FIN = '\033[0m' 

# --- Memoria del Bot ---
is_position_active = False  # True si hemos comprado y estamos esperando la venta.
last_buy_price = None       # El único precio que nos importa: el de la última compra.
last_order_info = None

# --- Tarea 1: Escuchar el precio en vivo ---
async def listen_to_trades(client: AsyncClient):
    global is_position_active, last_buy_price, last_order_info
    bsm = BinanceSocketManager(client)
    socket = bsm.trade_socket(TRADE_SYMBOL)

    # Imprimimos el separador una sola vez al inicio
    log.info("[TRADE SOCKET] Escuchando precio en tiempo real...")

    async with socket as stream:
        while True:
            try:  
                msg = await stream.recv()

                if not msg or 'p' not in msg:
                    log.info(f"\n[TRADE SOCKET] Mensaje inválido recibido: {msg}")
                    continue

                current_price = float(msg['p'])

                # Si ya tenemos una BUY NEW, no hacemos NADA más.
                if is_position_active:
                    ##funcion que se fije que esa ordn no esta hace siglos
                    ##cancel_order(client, order_id=None) # <--- PENDIENTE: pasar el ID correcto de la orden pendiente
                    tiempo_de_la_orden = last_order_info.get('transactTime')
                    tiempo_actual = int(time.time() * 1000)

                    if tiempo_de_la_orden + TIMEOUT_EN_MILISEGUNDOS < tiempo_actual: # tiempo maximo de espera para confirmacion de compra
                        await cancel_order(client, order_id=last_order_info.get('orderId'))
                        is_position_active = False
                        last_buy_price = None
                        log.warning(f"\n[TRADE SOCKET] Cancelada orden de compra por timeout. Precio actual: {current_price:.2f}")
                        continue
                    status_message = f"[TRADE SOCKET] Waiting confirmation on last buy... | Precio: {current_price:.2f}"
                    log.info(f"\r{COLOR_CIAN}{status_message}{COLOR_FIN}")
                    continue # Ignoramos la siguiente logica de compra.

                # ------- Lógica de Compra ---------- #
                # Condición 1: Es la primera compra de todas.
                is_first_buy = last_buy_price is None
                price_moved_enough = False
                # Condición 2: El precio se ha movido lo suficiente (hacia arriba o abajo).
                if last_buy_price is not None: 
                    # NOTA: Aquí puedes decidir si quieres que se mueva en cualquier dirección (abs) o solo si baja (sin abs)
                    price_moved_enough = abs(current_price - last_buy_price) >= PRICE_CHANGE_THRESHOLD

                # Si es la primera compra O el precio se movió lo suficiente, compramos. 
                if is_first_buy or price_moved_enough:
                    log.info(f"\n[TRADE SOCKET] BUY oportunity {current_price:.2f}. Other BUY oportunities blocked till filled.")
                    # ¡BLOQUEAMOS! Indicamos que entramos en un ciclo.
                    
                    # Lanzamos la tarea para comprar.
                    is_position_active = True
                    last_order_info =  await asyncio.create_task(place_limit_buy(client, current_price))

                else:
                    # Mensaje de estado mientras esperamos una oportunidad
                    status_message = f"Waiting movement of: {PRICE_CHANGE_THRESHOLD} {BASE_ASSET} from last buy price: {last_buy_price:.2f} | Current Price: {current_price:.2f}"
                    log.info(f"\r{COLOR_CIAN}{status_message}{COLOR_FIN}   ")
            except Exception as e:
                log.error(f"Error en listen_to_trades: {e}")
                await asyncio.sleep(10) 

# --- Tarea 2: Escuchar actualizaciones de la cuenta (balance, órdenes) ---
async def listen_to_user_updates(client: AsyncClient):
        """Escucha el user socket para notificaciones de balance y órdenes."""
        global is_position_active, last_buy_price
        bsm = BinanceSocketManager(client)
        socket = bsm.user_socket()  

        log.info("-> Escuchando eventos de la cuenta de usuario...")
        
        async with socket as stream:
            while True:
                try:
                    msg = await stream.recv()
                    log.info(f"\n[USER SOCKET] Mensaje recibido: {msg}")
                    # Reaccionamos solo a los reportes de ejecución de órdenes
                    if not msg or msg.get('e') != 'executionReport':
                        continue

                    order_status = msg.get('X') 
                    side = msg.get('S')
                    order_id = msg.get('i', 'N/A')

                    # Lógica para cuando se LLENA una orden de COMPRA
                    if order_status == 'FILLED' and side == 'BUY':
                        # Este es ahora el ÚNICO lugar que imprime para una compra llenada.
                        log.info(f"\r[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg.get('i', 'N/A')}): BUY FILLED")
                       
                        # Extraemos los datos de ESTA compra específica
                        buy_price = float(msg.get('L', 0.0))
                        buy_quantity = float(msg.get('z', 0.0))
                    
                        last_buy_price = buy_price
                        
                        # Calculamos el objetivo y colocamos la venta para esta compra.
                        target_price = buy_price + SELL_MARGIN
                        log.info(f"\r[REQUEST TO API] Send SELL order request. AT: {target_price:.2f}... Last buy price: {last_buy_price:.2f}. ")
                        await place_limit_sell(client, target_price, buy_quantity)
                        is_position_active = False  # Desbloqueamos para nuevas compras
                        
                    elif order_status == 'NEW' and side == 'BUY':
                        log.info(f"\r[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg.get('i', 'N/A')}): BUY NEW")

                    # Lógica para cuando se LLENA una orden de VENTA
                    elif order_status == 'FILLED' and side == 'SELL':
                        log.info(f"\r[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg.get('i', 'N/A')}): SELL FILLED")

                    elif order_status == 'NEW' and side == 'SELL':
                        log.info(f"\r[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg.get('i', 'N/A')}): SELL NEW")
                                        
                except Exception as e:
                    log.error(f"Error en listen_to_user_updates: {e}")
                    await asyncio.sleep(10)


# --- Función Principal (Orquestador) ---
async def main():
        client = await get_async_client()

        # Lanzamos las tareas en paralelo
        await asyncio.gather(
            listen_to_trades(client),
            listen_to_user_updates(client)
        )

        # Esta línea solo se ejecutará si las tareas de arriba terminan (en este caso, nunca)
        await client.close_connection()


if __name__ == "__main__":
    try:
        # Llamamos a la función principal que orquesta todo
        asyncio.run(main())
    except KeyboardInterrupt:
        log.error("\n\nConexión cerrada.")
    except Exception as e:
        log.error(f"\nOcurrió un error inesperado: {e}")