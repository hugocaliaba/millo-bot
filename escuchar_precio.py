import asyncio
import os
from dotenv import load_dotenv
from binance import AsyncClient, BinanceSocketManager

async def listen_to_price():
    load_dotenv()
    api_key = os.getenv("Testnet_API_Key")
    api_secret = os.getenv("Testnet_Secret_Key")

    client = await AsyncClient.create(api_key, api_secret, testnet=True)
    bsm = BinanceSocketManager(client)
    socket = bsm.kline_socket('BTCUSDT', interval='1m')

    print("Conectando al WebSocket de Binance...")
    print("Presiona Ctrl+C para detener.")

    async with socket as stream:
        while True:
            msg = await stream.recv()
            kline = msg['k']
            close_price = kline['c']
            print(f"--> Precio BTC/USDT: {close_price}", end='\r')

    await client.close_connection()

if __name__ == "__main__":
    try:
        asyncio.run(listen_to_price())
    except KeyboardInterrupt:
        print("\n\nConexión cerrada.")