from sockets.user.message_handler import handle_user_stream
from sockets.shared.close_connection import close_connection
from core.shared.client import client
from logs.logger_config import get_logger
import asyncio
import random

log = get_logger()


async def connect_user_socket():
    """
    Connect to Binance WebSocket API and listen for user account updates.
    Handles reconnections safely.
    """
    reconnect_delay = 1 # start with 1 second

    while True:
        connection = None
        try:
            log.info("Connecting to Binance user stream...")
            connection = await client.websocket_api.create_connection()
            res = await connection.user_data_stream_subscribe_signature()
            res.stream.on("message", handle_user_stream)

            log.info("Connected to user stream! Listening for account updates...")
            reconnect_delay = 1  # reset backoff on successful connection

            # Keep the connection alive indefinitely
            while True:
                await asyncio.sleep(1)

        except asyncio.CancelledError:
            log.warning("[USER SOCKET] Task cancelled — closing connection...")
            await close_connection(connection)
            break

        except Exception as e:
            log.error(f"User socket error: {e}")
            log.info(f"[USER SOCKET] Reconnecting in {reconnect_delay} seconds...")
            await close_connection(connection)

            # Exponential backoff with jitter
            await asyncio.sleep(reconnect_delay + random.uniform(0, 1))
            reconnect_delay = min(reconnect_delay * 2, 60)  # max 60 seconds

        finally:
            await close_connection(connection)