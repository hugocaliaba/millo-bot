from binance.client import Client
from bot_config import BASE_ASSET, PRICE_CHANGE_THRESHOLD
from core.buy_orders.limit_buy_order import place_limit_buy
from core.sell_orders.limit_sell_order import place_limit_sell
import asyncio
from binance import AsyncClient, BinanceSocketManager
from bot_config import get_async_client
from bot_config import TRADE_SYMBOL, TRADE_SIZE

from utils.logs.order_log_utils import log_limit_buy_order_status
from bot_config import SELL_MARGIN
from utils.logs.logger import log_trade_summary
import time

COLOR_CIAN = '\033[96m'
COLOR_FIN = '\033[0m' 


# --- Memoria del Bot ---
is_position_active = False  # True si hemos comprado y estamos esperando la venta.
last_buy_price = None       # El único precio que nos importa: el de la última compra.

# --- Configuración de la Estrategia Grid ---
##SELL_PROFIT_MARGIN = 0.002  # 0.2% de ganancia # Define tu objetivo de ganancia sobre el precio PROMEDIO de compra.
##GRID_INTERVAL_PERCENTAGE = 0.002  # 1% de caída para promediar # Define cuánto debe bajar el precio para que el bot haga una compra adicional.
##MAX_GRID_ORDERS = 5 # Define el número máximo de compras que quieres acumular antes de vender.

# --- Tarea 1: Escuchar el precio en vivo ---
async def listen_to_trades(client: AsyncClient):
    global is_position_active, last_buy_price
    bsm = BinanceSocketManager(client)
    socket = bsm.trade_socket(TRADE_SYMBOL)

    # Imprimimos el separador una sola vez al inicio
    print("Escuchando precio en tiempo real...")

    async with socket as stream:
        while True:
            try:  
                msg = await stream.recv()
                current_price = float(msg['p'])

                # Si ya tenemos una BUY NEW, no hacemos NADA más.
                if is_position_active:
                    status_message = f"BUY NEW - Esperando ... | Precio: {current_price:.2f}"
                    print(f"\r{COLOR_CIAN}{status_message}{COLOR_FIN}   ", end="")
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
                    print(f"\n--> BUY oportunity {current_price:.2f}. Other BUY oportunities blocked till filled.")
                    
                    # ¡BLOQUEAMOS! Indicamos que entramos en un ciclo.
                    is_position_active = True 
                    
                    # Lanzamos la tarea para comprar.
                    asyncio.create_task(place_limit_buy(client, current_price))
                
                else:
                    # Mensaje de estado mientras esperamos una oportunidad.
                    status_message = f"Waiting movement of: {PRICE_CHANGE_THRESHOLD} {BASE_ASSET} from las buy price: {last_buy_price:.2f} | Current Price: {current_price:.2f}"
                    print(f"\r{COLOR_CIAN}{status_message}{COLOR_FIN}   ", end="")
            except Exception as e:
                print(f"Error en listen_to_trades: {e}")
                await asyncio.sleep(10)

# --- Tarea 2: Escuchar actualizaciones de la cuenta (balance, órdenes) ---
async def listen_to_user_updates(client: AsyncClient):
        """Escucha el user socket para notificaciones de balance y órdenes."""
        global is_position_active, last_buy_price
        bsm = BinanceSocketManager(client)
        socket = bsm.user_socket()  

        print("-> Escuchando eventos de la cuenta de usuario...")
        
        async with socket as stream:
            while True:
                try:
                    msg = await stream.recv()
                    # Reaccionamos solo a los reportes de ejecución de órdenes
                    if not msg or msg.get('e') != 'executionReport':
                        continue

                    order_status = msg.get('X') 
                    side = msg.get('S')
                    order_id = msg.get('i', 'N/A')

                    # Lógica para cuando se LLENA una orden de COMPRA
                    if order_status == 'FILLED' and side == 'BUY':
                        # Este es ahora el ÚNICO lugar que imprime para una compra llenada.
                        print(f"\r[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg.get('i', 'N/A')}): BUY FILLED")
                        ##log_limit_buy_order_status(msg)
                       
                        # Extraemos los datos de ESTA compra específica
                        buy_price = float(msg.get('L', 0.0))
                        buy_quantity = float(msg.get('z', 0.0))
                    
                        last_buy_price = buy_price
                        
                        # Calculamos el objetivo y colocamos la venta para esta compra.
                        target_price = buy_price + SELL_MARGIN
                        print(f"\n [REQUEST TO API] PLACE SELL ORDER AT: {target_price:.2f}... Last buy price: {last_buy_price:.2f}. ")
                        is_position_active = False  # Desbloqueamos para nuevas compras
                        await place_limit_sell(client, target_price, buy_quantity)
                        
                    elif order_status == 'NEW' and side == 'BUY':
                        print(f"\r[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg.get('i', 'N/A')}): BUY NEW")
                        ##log_limit_buy_order_status(msg)

                    # Lógica para cuando se LLENA una orden de VENTA
                    elif order_status == 'FILLED' and side == 'SELL':
                        ##log_limit_buy_order_status(msg)
                        print(f"\r[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg.get('i', 'N/A')}): SELL FILLED")

                    elif order_status == 'NEW' and side == 'SELL':
                        print(f"\r[USER SOCKET] ACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg.get('i', 'N/A')}): SELL NEW")
                        ##log_limit_buy_order_status(msg)
                                        
                except Exception as e:
                    print(f"Error en listen_to_user_updates: {e}")
                    await asyncio.sleep(10)


# --- Función Principal (Orquestador) ---
async def main():
        # Tarea inicial: Chequear balance al arrancar
        client = await get_async_client()
        account_info = await client.get_account()
        balances = account_info['balances']
        print("--- Balances Iniciales (solo saldos > 0) ---")
        for asset in balances:
            if float(asset['free']) > 0 or float(asset['locked']) > 0:
                print(f"- Activo: {asset['asset']}, Libre: {asset['free']}, Bloqueado: {asset['locked']}")
        print("-" * 50)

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
        print("\n\nConexión cerrada.")
    except Exception as e:
        print(f"\nOcurrió un error inesperado: {e}")