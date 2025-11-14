import asyncio
import os
from dotenv import load_dotenv
from binance import AsyncClient, BinanceSocketManager

# --- Tarea 1: Escuchar el precio en vivo ---
async def listen_to_trades(client: AsyncClient):
    """Escucha el stream de trades para el precio en vivo."""
    bsm = BinanceSocketManager(client)
    socket = bsm.trade_socket('BTCUSDT')

    print("-> Escuchando trades de BTCUSDT (precio en vivo)...")
    async with socket as stream:
        while True:
            msg = await stream.recv()
            # Usamos flush=True para forzar la impresión inmediata en la misma línea
            print(f"   Precio VIVO BTC/USDT: {msg['p']}", end='\r', flush=True)

    # --- Tarea 2: Escuchar actualizaciones de la cuenta (balance, órdenes) ---
async def listen_to_user_updates(client: AsyncClient):
        """Escucha el user socket para notificaciones de balance y órdenes."""
        bsm = BinanceSocketManager(client)
        socket = bsm.user_socket()

        print("-> Escuchando eventos de la cuenta de usuario...")
        async with socket as stream:
            while True:
                msg = await stream.recv()
                if msg['e'] == 'outboundAccountPosition':
                    print("\n¡Cambio de Balance Detectado!")
                    print(msg)
                elif msg['e'] == 'executionReport':
                    print("\n¡Actualización de Orden Detectada!")
                    print(msg)

    # --- Función Principal (Orquestador) ---
async def main():
        """Esta es la función principal que organiza y lanza las tareas."""
        load_dotenv()
        api_key = os.getenv("Testnet_API_Key")
        api_secret = os.getenv("Testnet_Secret_Key")

        if not api_key or not api_secret:
            print("Error: Revisa que las variables de API estén en tu archivo .env")
            return

        client = await AsyncClient.create(api_key, api_secret, testnet=True)
        print("Cliente de Binance conectado a Testnet.")

        # Tarea inicial: Chequear balance al arrancar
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