import asyncio
import os
import json # NUEVO: Para convertir diccionarios a texto JSON
import websockets # NUEVO: La librería para nuestro servidor
from dotenv import load_dotenv
from binance import AsyncClient, BinanceSocketManager

# Un conjunto para guardar todos los navegadores (clientes UIs) que se conecten. Usamos un 'set' porque automáticamente previene duplicados y es rápido.
CONNECTED_CLIENTS = set()

async def send_to_clients(message: str):
    """    Envía un mensaje a TODAS las UIs conectadas de forma segura.    """
    if CONNECTED_CLIENTS:
        # Prepara las tareas para enviar el mensaje a cada cliente
        tasks = [client.send(message) for client in CONNECTED_CLIENTS]
        await asyncio.gather(*tasks, return_exceptions=True)

async def client_handler(websocket):
    """    Gestiona una conexión de cliente individual.    """
    CONNECTED_CLIENTS.add(websocket)
    print(f"Nuevo cliente conectado desde {websocket.remote_address}. Total: {len(CONNECTED_CLIENTS)}")
    try:
        # --- NUEVO: Enviar un mensaje de bienvenida para probar la conexión ---
        welcome_message = {
            "type": "welcome",
            "message": "Conexión establecida con el servidor de Python."
        }
        await websocket.send(json.dumps(welcome_message))
        print("DEBUG: Mensaje de bienvenida enviado al nuevo cliente.")
        # ---------------------------------------------------------------------

        # Mantener la conexión abierta
        await websocket.wait_closed()
    finally:
        # Quitar al cliente cuando se desconecta
        CONNECTED_CLIENTS.remove(websocket)
        print(f"Cliente desconectado. Total: {len(CONNECTED_CLIENTS)}")

# --- Tarea 1: Escuchar el precio en vivo ---
async def listen_to_trades(client: AsyncClient):
    """Escucha el stream de trades y lo retransmite a los clientes WebSocket."""
    bsm = BinanceSocketManager(client)
    socket = bsm.trade_socket('BTCUSDT')

    print("-> Escuchando trades de BTCUSDT (para retransmitir a la UI)...")
    async with socket as stream:
        while True:
            msg = await stream.recv()
            
            # --- NUEVO: Imprimir para confirmar que se reciben datos de Binance ---
            print(f"Recibido trade de Binance. Precio: {msg['p']}")
            # --------------------------------------------------------------------

            price_data = {
                'type': 'price_update',
                'symbol': 'BTCUSDT',
                'price': msg['p']
            }
            # Convertimos el diccionario a un string JSON y lo enviamos.
            await send_to_clients(json.dumps(price_data))

# --- Tarea 2: Escuchar actualizaciones de la cuenta  ---
async def listen_to_user_updates(client: AsyncClient):
    """Escucha el user socket y lo retransmite a los clientes WebSocket."""
    bsm = BinanceSocketManager(client)
    socket = bsm.user_socket()

    print("-> Escuchando eventos de la cuenta (para retransmitir a la UI)...")
    async with socket as stream:
        while True:
            msg = await stream.recv()
            data_to_send = None # Variable para guardar lo que enviaremos
            if msg['e'] == 'outboundAccountPosition':
                print("\n¡Cambio de Balance detectado! Enviando a la UI...")
                data_to_send = {'type': 'balance_update', 'data': msg}
            elif msg['e'] == 'executionReport':
                print("\n¡Actualización de Orden detectada! Enviando a la UI...")
                data_to_send = {'type': 'order_update', 'data': msg}

            if data_to_send:
                await send_to_clients(json.dumps(data_to_send))

# --- Función Principal (Orquestador) ---
async def main():
    """Orquesta las tareas de Binance y lanza nuestro servidor WebSocket."""
    load_dotenv()
    api_key = os.getenv("Testnet_API_Key")
    api_secret = os.getenv("Testnet_Secret_Key")

    if not api_key or not api_secret:
        print("Error: Revisa que las variables de API estén en tu archivo .env")
        return

    # Creamos el cliente de Binance (esto no cambia)
    client = await AsyncClient.create(api_key, api_secret, testnet=True)
    print("Cliente de Binance conectado a Testnet.")

    # --- Iniciar nuestro servidor WebSocket Para ---
    # Cada conexión será gestionada por nuestra función `client_handler`.
    start_server = websockets.serve(client_handler, "localhost", 8765)
    print("--> Servidor WebSocket listo y escuchando en ws://localhost:8765 <--")

    # --- Lanzamos TODAS las tareas para que se ejecuten en paralelo ---
    await asyncio.gather(
        start_server,  # Tarea 1: Nuestro servidor WebSocket
        listen_to_trades(client), # Tarea 2: Escuchar precios de Binance
        listen_to_user_updates(client) # Tarea 3: Escuchar cuenta de Binance
    )

    await client.close_connection()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nServidor y conexión cerrados.")
    except Exception as e:
        print(f"\nOcurrió un error inesperado: {e}")