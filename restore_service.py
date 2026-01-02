from sockets.websocket_api import connect_websocket_api
from restore_service.price_listener import connect_price_stream
from restore_service.main_loop import run_restore_checks
from logs.logger_config import get_logger
import asyncio

log = get_logger()


async def main():
    """
    Main entry point for the restore-orders microservice.

    Initialization sequence:
    1. Connect to Binance WebSocket API (required for order placement)
    2. Start price stream listener (real-time market data)
    3. Start periodic restore check loop
    """
    log.info("[RESTORE-SERVICE] ========================================")
    log.info("[RESTORE-SERVICE] Starting Restore Orders Microservice")
    log.info("[RESTORE-SERVICE] ========================================")

    # Initialize WebSocket API connection (required for placing orders)
    await connect_websocket_api()

    # Start the price stream listener
    price_task = asyncio.create_task(connect_price_stream())

    # Start the restore check loop
    restore_task = asyncio.create_task(run_restore_checks())

    # Run all tasks concurrently
    tasks = [price_task, restore_task]

    try:
        await asyncio.gather(*tasks)
    except KeyboardInterrupt:
        log.info("[RESTORE-SERVICE] Shutting down gracefully...")
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())
