from config import CHECK_INTERVAL_SECONDS
from restore_service.restore_orders import restore_not_in_binance_orders
from restore_service import price_listener
from logs.logger_config import get_logger
import asyncio

log = get_logger()

# Lock to prevent concurrent restore operations
restore_lock = asyncio.Lock()


async def run_restore_checks():
    """
    Main event loop for the restore service.
    Periodically checks if orders need to be restored based on current market price.
    """
    log.info(f"[RESTORE-SERVICE] Starting restore check loop (interval: {CHECK_INTERVAL_SECONDS}s)")

    while True:
        try:
            # Wait for the configured interval
            await asyncio.sleep(CHECK_INTERVAL_SECONDS)

            # Get current price from price_listener
            async with price_listener.price_lock:
                current_price = price_listener.current_price

            if current_price is None:
                log.warning("[RESTORE-SERVICE] No price data available yet, skipping restore check")
                continue

            log.info(f"[RESTORE-SERVICE] Running restore check at price: {current_price}")

            # Acquire lock to prevent concurrent restore operations
            async with restore_lock:
                await restore_not_in_binance_orders(current_price)

            log.info("[RESTORE-SERVICE] Restore check completed")

        except asyncio.CancelledError:
            log.warning("[RESTORE-SERVICE] Restore check loop cancelled")
            break

        except Exception as e:
            log.error(f"[RESTORE-SERVICE] Error in restore check loop: {e}")
            # Continue running despite errors
            continue
