from decimal import Decimal
from config import TRADE_SYMBOL
from core.shared.client import client
from logs.logger_config import get_logger
import asyncio
import random

log = get_logger()

# Module-level shared state
current_price: Decimal | None = None
price_lock = asyncio.Lock()


async def update_price_handler(data):
    """
    Handle incoming price updates from WebSocket stream.
    Updates the module-level current_price variable.
    """
    global current_price
    try:
        bid = Decimal(str(data.b))
        ask = Decimal(str(data.a))
        new_price = (bid + ask) / Decimal('2')

        async with price_lock:
            current_price = new_price

        log.debug(f"[RESTORE-SERVICE] Price updated: {current_price}")
    except Exception as e:
        log.error(f"[RESTORE-SERVICE] Error updating price: {e}")


async def connect_price_stream():
    """
    Connect to Binance WebSocket and listen for book ticker updates.
    Handles reconnections safely with exponential backoff.
    """
    reconnect_delay = 1  # start with 1 second

    while True:
        connection = None
        try:
            log.info("[RESTORE-SERVICE] Connecting to Binance price stream...")
            connection = await client.websocket_streams.create_connection()
            stream = await connection.book_ticker(symbol=TRADE_SYMBOL)
            stream.on("message", lambda msg: asyncio.create_task(update_price_handler(msg)))

            log.info("[RESTORE-SERVICE] Connected to price stream! Listening for book ticker updates...")
            reconnect_delay = 1  # reset backoff on successful connection

            # Keep the connection alive indefinitely
            while True:
                await asyncio.sleep(1)

        except asyncio.CancelledError:
            log.warning("[RESTORE-SERVICE] Price stream task cancelled — closing connection...")
            await close_connection(connection)
            break

        except Exception as e:
            log.error(f"[RESTORE-SERVICE] Price stream error: {e}")
            log.info(f"[RESTORE-SERVICE] Reconnecting in {reconnect_delay} seconds...")
            await close_connection(connection)

            # Exponential backoff with jitter
            await asyncio.sleep(reconnect_delay + random.uniform(0, 1))
            reconnect_delay = min(reconnect_delay * 2, 60)  # max 60 seconds

        finally:
            await close_connection(connection)


async def close_connection(connection):
    """Close socket connection if it exists."""
    if connection:
        try:
            await connection.close_connection(close_session=True)
        except Exception as e:
            log.warning(f"[RESTORE-SERVICE] Error closing connection: {e}")
    else:
        log.debug("[RESTORE-SERVICE] No connection to close.")
