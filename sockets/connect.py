from config import TRADE_SYMBOL
from sockets.message_handler import handle_price_update
from core.shared.client import client
from logs.logger_config import get_logger
import asyncio
import random

log = get_logger()


async def connect_trade_socket():
    """
    Connect to Binance WebSocket and listen for book ticker updates.
    Handles reconnections safely.
    """
    reconnect_delay = 1  # start with 1 second

    while True:
        connection = None
        try:
            log.info("Connecting to Binance trade socket...")
            connection = await client.websocket_streams.create_connection()
            stream = await connection.book_ticker(symbol=TRADE_SYMBOL)
            stream.on("message", lambda msg: asyncio.create_task(handle_price_update(msg)))

            log.info("Connected to trade socket! Listening for book ticker updates...")
            reconnect_delay = 1  # reset backoff on successful connection

            # Keep the connection alive indefinitely
            while True:
                await asyncio.sleep(1)

        except asyncio.CancelledError:
            log.warning("[TRADE SOCKET] Task cancelled — closing connection...")
            await close_connection(connection)
            break

        except Exception as e:
            log.error(f"Trade socket error: {e}")
            log.info(f"[TRADE SOCKET] Reconnecting in {reconnect_delay} seconds...")
            await close_connection(connection)

            # Exponential backoff with jitter
            await asyncio.sleep(reconnect_delay + random.uniform(0, 1))
            reconnect_delay = min(reconnect_delay * 2, 60)  # max 60 seconds

        finally:
            await close_connection(connection)
            

# Close socket connection if it exists
async def close_connection(connection):
    if connection:
        try:
            await connection.close_connection(close_session=True)
        except Exception as e:
             log.warning(f"Error closing connection: {e}")
    else: 
        log.info(f"No connection to close.")
