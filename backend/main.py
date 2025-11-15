import sys
import asyncio
from binance import AsyncClient

# Importamos TODOS los componentes que vamos a necesitar
from app.common.config import API_KEY, SECRET_KEY
from app.realtime_server.websocket_server import start_websocket_server
from app.realtime_server.binance_listener import listen_to_trades, listen_to_user_updates
from app.trading_bot.bot_engine import run_event_driven_bot # ¡Nuestra nueva función del motor!

async def main():
    """
    Orquesta TODA la aplicación asíncrona: el servidor de UI y el bot de trading.
    """
    if not API_KEY or not SECRET_KEY:
        print("Error: Las claves de API no están configuradas en el archivo .env")
        return

    # 1. Crear DOS colas de mensajes separadas
    ui_queue = asyncio.Queue()
    bot_queue = asyncio.Queue()

    # 2. Crear un único cliente de Binance que usarán todos los componentes
    client = await AsyncClient.create(API_KEY, SECRET_KEY, testnet=True)
    print("Cliente de Binance (Async) conectado a Testnet.")

    # 3. Lanzar TODAS las tareas para que se ejecuten en paralelo
    print("Lanzando todos los componentes en modo asíncrono...")
    await asyncio.gather(
        # La UI sigue funcionando igual, pero con su propia cola
        start_websocket_server(ui_queue),
        
        # El bot ahora corre como una tarea asíncrona, escuchando su propia cola
        run_event_driven_bot(bot_queue, client),

        # Los listeners ahora deben alimentar AMBAS colas
        listen_to_trades(client, ui_queue, bot_queue),
        listen_to_user_updates(client, ui_queue, bot_queue)
    )

    await client.close_connection()

if __name__ == "__main__":
    # Ahora solo hay un modo de ejecución: todo a la vez.
    try:
        print("Iniciando aplicación completa (Servidor UI + Bot de Trading)...")
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nCerrando aplicación.")
    except Exception as e:
        print(f"\nOcurrió un error inesperado: {e}")