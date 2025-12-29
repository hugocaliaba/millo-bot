from sockets.connect import connect_trade_socket
from sockets.websocket_api import connect_websocket_api
from health_checks.ensure_sell_orders import ensure_sell_orders
from jobs.open_orders_cleanup import schedule_open_orders_cleanup
from config import HEALTH_CHECKS
import asyncio
from logs.logger_config import get_logger

log = get_logger()


async def main():
    # Initialize WebSocket API connection
    await connect_websocket_api()

    # Start the trade socket
    trade_task = asyncio.create_task(connect_trade_socket())

    # Start the open orders cleanup job
    cleanup_task = asyncio.create_task(schedule_open_orders_cleanup())

    tasks = [trade_task, cleanup_task]

    # Start health check tasks only if enabled
    if HEALTH_CHECKS:
        health_task = asyncio.create_task(ensure_sell_orders(trade_task))
        tasks.append(health_task)

    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())





