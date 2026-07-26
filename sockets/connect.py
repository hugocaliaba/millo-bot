import asyncio
import random
from typing import Any

from config import TRADE_SYMBOL
from core.shared.client import client
from logs.logger_config import get_logger
from sockets.message_handler import handle_book_ticker

log = get_logger()


async def connect_trade_socket() -> None:
    """
    Connect to the Binance book-ticker WebSocket stream and dispatch messages.

    Reconnects automatically on failure using exponential backoff with jitter
    (1 s → 2 s → 4 s … capped at 60 s). Exits cleanly on task cancellation.
    """
    reconnect_delay = 1

    while True:
        connection = None
        try:
            log.info("Connecting to Binance trade socket...")
            connection = await client.websocket_streams.create_connection()
            stream = await connection.book_ticker(symbol=TRADE_SYMBOL)
            stream.on("message", lambda msg: asyncio.create_task(handle_book_ticker(msg)))

            log.info("Connected to trade socket! Listening for book ticker updates...")
            reconnect_delay = 1  # reset backoff on successful connection

            while True:
                await asyncio.sleep(1)

        except asyncio.CancelledError:
            log.warning("[TRADE SOCKET] Task cancelled — closing connection...")
            await _close_connection(connection)
            break

        except Exception as e:
            log.error(f"Trade socket error: {e}")
            log.info(f"[TRADE SOCKET] Reconnecting in {reconnect_delay}s...")
            await _close_connection(connection)
            await asyncio.sleep(reconnect_delay + random.uniform(0, 1))
            reconnect_delay = min(reconnect_delay * 2, 60)

        finally:
            await _close_connection(connection)


async def _close_connection(connection: Any) -> None:
    """Close the WebSocket connection if it is open."""
    if connection:
        try:
            await connection.close_connection(close_session=True)
        except Exception as e:
            log.warning(f"Error closing connection: {e}")
    else:
        log.info("No connection to close.")
