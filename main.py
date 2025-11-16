from binance.client import Client
from bot_config import BASE_ASSET, PRICE_CHANGE_THRESHOLD
from core.buy_orders.limit_buy_order import place_limit_buy
from core.sell_orders.limit_sell_order import place_limit_sell
import asyncio
from binance import AsyncClient, BinanceSocketManager
from bot_config import get_async_client
from bot_config import TRADE_SYMBOL, TRADE_SIZE

from utils.logs.buy_orders import log_limit_buy_order_status
from core.sell_orders.limit_sell_order import place_limit_sell
from bot_config import SELL_MARGIN
from utils.logs.logger import log_trade_summary

COLOR_CIAN = '\033[96m'
COLOR_FIN = '\033[0m' 

# Global variables
last_buy_price = None
is_position_active = False # TRUE significa que hemos comprado y estamos esperando a vender.
last_trade_cost = 0.0

# --- Tarea 1: Escuchar el precio en vivo ---
async def listen_to_trades(client: AsyncClient):
    global last_buy_price, is_position_active 
    print('last_buy_price:', last_buy_price)

    bsm = BinanceSocketManager(client)
    socket = bsm.trade_socket('BTCUSDT')

    # Imprimimos el separador una sola vez al inicio
    print("========================================================================")

    async with socket as stream:
        while True:
            try:
                msg = await stream.recv()
                current_price = float(msg['p'])

                # --- LÓGICA DE PRINT CORREGIDA ---
                # Ahora es "defensiva" y maneja todos los estados.
                status_message = "Buscando Oportunidad."
                if is_position_active:
                    # Si la posición está activa, pero aún no tenemos el precio de compra,
                    # mostramos un mensaje de espera.
                    if not last_buy_price:
                        status_message = "Esperando confirmación de compra..."
                    # Si ya tenemos el precio, mostramos el objetivo de venta.
                    else:
                        sell_target_price = last_buy_price * (1 + SELL_MARGIN)
                        status_message = f"Posición Abierta. Objetivo Venta: ~{sell_target_price:.6f}."
                
                print(f"\r{COLOR_CIAN}{status_message} | Precio Actual: {current_price:.6f} USDT{COLOR_FIN}   ", end="")
                # --- FIN DE LA LÓGICA DE PRINT ---

                # --- LÓGICA DE DECISIÓN CORREGIDA ---
                # Ahora es "atómica" para evitar compras múltiples.
                if not is_position_active:
                    should_buy = False
                    log_message = ""

                    if last_buy_price is None:
                        should_buy = True
                        log_message = ">> Oportunidad: Primera compra."
                    else:
                        if current_price < last_buy_price:
                            price_change = (last_buy_price - current_price) / last_buy_price
                            if price_change >= PRICE_CHANGE_THRESHOLD:
                                should_buy = True
                                log_message = f">> Oportunidad: Caída de precio de {price_change:.2%}."
                    
                    # Este bloque de acción solo se ejecuta UNA VEZ por decisión.
                    if should_buy:
                        # 1. Bloquear inmediatamente.
                        is_position_active = True
                        
                        # 2. Imprimir los logs.
                        print("\n") 
                        print(log_message)
                        print("--> Decisión: COMPRAR. Bloqueando compras e iniciando tarea...")
                        
                        # 3. Lanzar la tarea de compra.
                        # Asegúrate de que los argumentos son los correctos.
                        asyncio.create_task(place_limit_buy(client, current_price))
                        
                        # 4. Imprimir separador.
                        print("========================================================================")
                    ##  time.sleep(5)  # Avoid hitting rate limits
            except Exception as e:
                print(f"Error: {e}")
                ##  time.sleep(10)

# --- Tarea 2: Escuchar actualizaciones de la cuenta (balance, órdenes) ---
async def listen_to_user_updates(client: AsyncClient):
        """Escucha el user socket para notificaciones de balance y órdenes."""
        global is_position_active, last_buy_price, last_trade_cost
        bsm = BinanceSocketManager(client)
        socket = bsm.user_socket()  

        print("-> Escuchando eventos de la cuenta de usuario...")
        
        async with socket as stream:
            while True:
                msg = await stream.recv()
        
                # Reaccionamos solo a los reportes de ejecución de órdenes
                if msg['e'] == 'executionReport':
                    
                    # Usamos tu propia función de log para imprimir el estado.
                    print("\r========================================================================")
                    print(f"\rACTUALIZACIÓN DE ORDEN RECIBIDA (ID: {msg['i']})")
                    log_limit_buy_order_status(msg) # ¡Usamos el mensaje directamente!
                    
                    order_status = msg['X']
                    side = msg['S']

                    # Lógica para cuando se LLENA una orden de COMPRA
                    if order_status == 'FILLED' and side == 'BUY':
                        fill_price = float(msg['L'])
                        fill_quantity = float(msg['z'])
                        last_trade_cost = float(msg['Z']) # 'Z' is cummulative quote qty (total cost)
                        last_buy_price = fill_price
                        print(f"\n>>> Global last_buy_price updated to: {last_buy_price} <<<")

                        # Colocamos la orden de venta correspondiente
                        sell_price = fill_price * (1 + SELL_MARGIN)
                        print(f"\nColocando orden de venta para {fill_quantity} a {sell_price:.2f}...")
                        asyncio.create_task(
                            place_limit_sell(client, sell_price, fill_quantity)
                        )

                # Lógica para cuando se LLENA una orden de VENTA
                elif order_status == 'FILLED' and side == 'SELL':
                    ##sell_revenue = float(msg.get('Z', '0.00'))
                    filled_quantity = float(msg.get('z', '0.00'))
                    fill_price = float(msg.get('L', '0.00'))
                    sell_revenue = filled_quantity * fill_price
                    print(f"\n>>> VENTA COMPLETA. Ingreso: {sell_revenue:.4f}. USDT Desbloqueando para nueva compra. <<<")
                    #print("\n>>> ¡VENTA COMPLETA! Desbloqueando al bot para buscar nueva compra. <<<")
                    await log_trade_summary(client, sell_revenue, last_trade_cost)
                    is_position_active = False

                # Lógica para cuando una orden de COMPRA falla
                elif order_status in ['CANCELED', 'REJECTED', 'EXPIRED'] and side == 'BUY':
                    print("\n>>> Orden de compra fallida. Desbloqueando al bot para reintentar. <<<")
                    is_position_active = False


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