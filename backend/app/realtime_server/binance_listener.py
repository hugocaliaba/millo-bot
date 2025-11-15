import asyncio
import json
from binance import AsyncClient, BinanceSocketManager

async def listen_to_trades(client: AsyncClient, ui_queue: asyncio.Queue, bot_queue: asyncio.Queue):
    """Escucha el stream de trades y pone los datos en las colas de UI y del Bot."""
    bsm = BinanceSocketManager(client)
    socket = bsm.trade_socket('BTCUSDT')

    print("-> [Listener de Trades]: Escuchando y enviando a la UI y al Bot.")
    async with socket as stream:
        while True:
            msg = await stream.recv()
            price_data = { 'type': 'price_update', 'symbol': msg['s'], 'price': msg['p'] }
            json_message = json.dumps(price_data)
            
            # Poner el mensaje en AMBAS colas
            await ui_queue.put(json_message)
            await bot_queue.put(json_message)

async def listen_to_user_updates(client: AsyncClient, ui_queue: asyncio.Queue, bot_queue: asyncio.Queue):
    """Escucha el user socket y pone las actualizaciones en las colas de UI y del Bot."""
    bsm = BinanceSocketManager(client)
    socket = bsm.user_socket()

    print("-> [Listener de Usuario]: Escuchando y enviando a la UI y al Bot.")
    async with socket as stream:
        while True:
            msg = await stream.recv()
            data_to_send = None
            if msg['e'] == 'outboundAccountPosition':
                data_to_send = {'type': 'balance_update', 'data': msg}
            elif msg['e'] == 'executionReport':
                data_to_send = {'type': 'order_update', 'data': msg}

            if data_to_send:
                json_message = json.dumps(data_to_send)
                # Poner el mensaje en AMBAS colas
                await ui_queue.put(json_message)
                await bot_queue.put(json_message)