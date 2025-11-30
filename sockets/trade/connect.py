from bot_config import TRADE_SYMBOL
from sockets.trade.message_handler import handle_book_ticker
from core.shared.client import client
from logger_config import get_logger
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
            stream.on("message", handle_book_ticker)

            log.info("Connected to trade socket! Listening for book ticker updates...")
            reconnect_delay = 1  # reset backoff on successful connection

            # Keep the connection alive indefinitely
            await asyncio.Event().wait()

        except Exception as e:
            log.error(f"Trade socket error: {e}")
            log.info(f"[TRADE SOCKET] Reconnecting in {reconnect_delay} seconds...")

            # Close connection if it exists
            if connection:
                try:
                    await connection.close_connection(close_session=True)
                except Exception as close_err:
                    log.warning(f"Error closing connection: {close_err}")

            # Exponential backoff with jitter
            await asyncio.sleep(reconnect_delay + random.uniform(0, 1))
            reconnect_delay = min(reconnect_delay * 2, 60)  # max 60 seconds

        finally:
            if connection:
                try:
                    await connection.close_connection(close_session=True)
                except Exception:
                    pass