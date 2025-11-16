from binance.client import Client
from bot_config import BASE_ASSET, PRICE_CHANGE_THRESHOLD
from core.buy_orders.limit_buy_order import place_limit_buy
from core.sell_orders.limit_sell_order import place_limit_sell
import asyncio
from binance import AsyncClient, BinanceSocketManager
from bot_config import get_async_client
from bot_config import TRADE_SYMBOL, TRADE_SIZE

from utils.logs.buy_orders import log_limit_buy_order_status
from bot_config import SELL_MARGIN
from utils.logs.logger import log_trade_summary
import time
from core.sell_orders.sell_logic import update_consolidated_sell_order

COLOR_CIAN = '\033[96m'
COLOR_FIN = '\033[0m' 


# --- Memoria del Bot ---
open_orders = [] # La lista que guardará los detalles de cada compra que hagamos.
current_sell_order_id = None # Guardaremos el ID de nuestra orden de venta para poder cancelarla y actualizarla.
buy_cooldown_until = 0  # Timestamp hasta el cual no se permiten nuevas compras.

# --- Configuración de la Estrategia Grid ---
SELL_PROFIT_MARGIN = 0.002  # 0.2% de ganancia # Define tu objetivo de ganancia sobre el precio PROMEDIO de compra.
GRID_INTERVAL_PERCENTAGE = 0.01  # 1% de caída para promediar # Define cuánto debe bajar el precio para que el bot haga una compra adicional.
MAX_GRID_ORDERS = 5 # Define el número máximo de compras que quieres acumular antes de vender.

# --- Tarea 1: Escuchar el precio en vivo ---
async def listen_to_trades(client: AsyncClient):
    ##global last_buy_price, is_position_active 
    ##print('last_buy_price:', last_buy_price)
    global buy_cooldown_until
    bsm = BinanceSocketManager(client)
    socket = bsm.trade_socket(TRADE_SYMBOL)

    # Imprimimos el separador una sola vez al inicio
    print("========================================================================")

    async with socket as stream:
        while True:
            try:  
                msg = await stream.recv()
                current_price = float(msg['p'])
                status_message = ""
                in_cooldown = time.time() < buy_cooldown_until
                can_buy = False

                # --- 1. Lógica para la primera compra ---
                if not in_cooldown:
                    if not open_orders:
                        ##print("\n>> Oportunidad de entrada detectada (mercado plano). <<")
                        can_buy = True
                    
                    # --- 2. Lógica para promediar (comprar más si el precio baja) ---
                    elif len(open_orders) < MAX_GRID_ORDERS:
                        try:
                            last_order_price = open_orders[-1]['price']
                            if current_price < last_order_price * (1 - GRID_INTERVAL_PERCENTAGE):
                                ##print(f"\n>> Oportunidad de promediar: El precio ({current_price:.2f}) ha caído. <<")
                                can_buy = True
                        except IndexError:
                            continue # La lista fue vaciada, saltamos a la siguiente iteración.

                # Este bloque es el único que lanza compras y activa el cooldown.
                if can_buy:
                    buy_cooldown_until = time.time() + 60
                    print(f"\n>> Oportunidad detectada. Precio: {current_price:.2f} <<")
                    print("--> Decisión: COMPRAR. Lanzando tarea y activando cooldown...")
                    asyncio.create_task(place_limit_buy(client, current_price))

                # --- Visualización del Estado (siempre se ejecuta) ---
                status_message = ""
                if open_orders:
                    status_message = f"Posición con {len(open_orders)}/{MAX_GRID_ORDERS} compras. Esperando... | Precio: {current_price:.2f} USDT"
                elif time.time() < buy_cooldown_until: # Usamos una comprobación fresca
                    status_message = f"Enfriamiento de compra activo... | Precio: {current_price:.6f} USDT"
                else:
                    status_message = f"Buscando oportunidad... | Precio: {current_price:.6f} USDT"

                print(f"\r{COLOR_CIAN}{status_message}{COLOR_FIN}   ", end="")
                
            except Exception as e:
                print(f"Error en listen_to_trades: {e}")
                await asyncio.sleep(10)

# --- Tarea 2: Escuchar actualizaciones de la cuenta (balance, órdenes) ---
async def listen_to_user_updates(client: AsyncClient):
        """Escucha el user socket para notificaciones de balance y órdenes."""
        ##global is_position_active, last_buy_price, last_trade_cost
        global open_orders, current_sell_order_id  # Asegúrate de que 'last_trade_cost' NO está aquí.

        bsm = BinanceSocketManager(client)
        socket = bsm.user_socket()  

        print("-> Escuchando eventos de la cuenta de usuario...")
        
        async with socket as stream:
            while True:
                try:
                    msg = await stream.recv()
            
                    # Reaccionamos solo a los reportes de ejecución de órdenes
                    if msg['e'] == 'executionReport':
                        order_status = msg['X']
                        side = msg['S']

                        # Lógica para cuando se LLENA una orden de COMPRA
                        if order_status == 'FILLED' and side == 'BUY':
                            print("\r========================================================================")
                            print(f"\rACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg['i']}): COMPRA LLENADA")
                            log_limit_buy_order_status(msg)

                            order_info = {
                                "price": float(msg.get('L', 0.0)),
                                "qty": float(msg.get('z', 0.0)),
                                "cost": float(msg.get('Z', 0.0))
                            }
                            if order_info['cost'] > 0 and not any(o['cost'] == order_info['cost'] for o in open_orders):
                                open_orders.append(order_info)
                                new_id = await update_consolidated_sell_order(client, open_orders, current_sell_order_id)
                                current_sell_order_id = new_id

                    # Lógica para cuando se LLENA una orden de VENTA
                    elif order_status == 'FILLED' and side == 'SELL':
                        # Solo reaccionamos si tenemos órdenes abiertas y el ID de la venta es el que esperamos.
                        if open_orders and msg.get('i')  == current_sell_order_id:
                            print("\r========================================================================")
                            print(f"\rACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg['i']}): ¡VENTA COMPLETADA!")
                            log_limit_buy_order_status(msg)

                            # --- CÁLCULO DE COSTO Y BENEFICIO CORRECTO ---
                            sell_revenue = float(msg.get('Z', 0.0))
                            # Ya no usamos 'last_trade_cost'. Calculamos el costo total sumando todas nuestras compras.
                            total_cost_of_all_buys = sum(o['cost'] for o in open_orders)

                            # Pasamos el costo total a la función de log.
                            await log_trade_summary(client, sell_revenue, total_cost_of_all_buys)
                            # --- EL GRAN RESET ---
                            print(">>> Ciclo de Grid finalizado. Reseteando memoria del bot. <<<")
                            open_orders.clear()
                            current_sell_order_id = None
                            print("========================================================================")
                    
                except KeyError as e:
                    # Capturamos específicamente el KeyError para saber qué pasa, pero no detenemos el bot.
                    ##print(f"\n[Aviso] Se recibió un mensaje sin la clave esperada: {e}. Mensaje: {msg}")
                    continue # Continuamos al siguiente mensaje.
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