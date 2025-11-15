## ESTE ES EL SOCKET PARA LA UI
## ES UN SERVER - ENVIA LAS ACTUALIZACIONES A LOS CLIENTES CONECTADOS
import asyncio
import json
import websockets

# Conjunto para almacenar todos los clientes conectados
CONNECTED_CLIENTS = set()

async def broadcast_message(message: str):
    """Envía un mensaje a TODOS los clientes conectados de forma segura."""
    if CONNECTED_CLIENTS:
        tasks = [client.send(message) for client in CONNECTED_CLIENTS]
        await asyncio.gather(*tasks, return_exceptions=True)

async def message_broadcaster(queue: asyncio.Queue):
    """
    Toma mensajes de la cola de manera continua y los transmite
    a todos los clientes WebSocket conectados.
    """
    print("-> El transmisor de mensajes (Broadcaster) está activo y esperando mensajes.")
    while True:
        message = await queue.get()
        await broadcast_message(message)
        queue.task_done()

async def client_handler(websocket):
    """
    Gestiona una conexión de cliente individual: lo registra, le da la bienvenida
    y lo elimina cuando se desconecta.
    """
    CONNECTED_CLIENTS.add(websocket)
    print(f"Nuevo cliente conectado desde {websocket.remote_address}. Total: {len(CONNECTED_CLIENTS)}")
    try:
        welcome_message = {
            "type": "welcome",
            "message": "Conexión establecida con el servidor de Python."
        }
        await websocket.send(json.dumps(welcome_message))
        # Mantener la conexión abierta hasta que el cliente la cierre
        await websocket.wait_closed()
    finally:
        CONNECTED_CLIENTS.remove(websocket)
        print(f"Cliente desconectado. Total: {len(CONNECTED_CLIENTS)}")

async def start_websocket_server(queue: asyncio.Queue):
    """
    Inicia el servidor WebSocket y la tarea que transmite los mensajes desde la cola.
    """
    # 1. Inicia la tarea que escucha la cola y transmite mensajes a los clientes
    asyncio.create_task(message_broadcaster(queue))

    # 2. Inicia el servidor que acepta y gestiona las nuevas conexiones de clientes
    server = await websockets.serve(client_handler, "localhost", 8765)
    print("--> Servidor WebSocket listo y escuchando en ws://localhost:8765 <--")

    # Mantener el servidor corriendo
    await server.wait_closed()