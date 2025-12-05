from sockets.connect import connect_trade_socket
from health_checks.ensure_sell_orders import ensure_sell_orders
from core.sell.cancel_orders.file import load_cancelled_orders_from_file
from persistence.database import engine, Base
from config import HEALTH_CHECKS
import asyncio


async def main():

    # Create database tables (if they don't exist)
    Base.metadata.create_all(bind=engine)

    # Load cancelled sell orders in memory (RAM)
    load_cancelled_orders_from_file()

    # Start trade and user sockets
    trade_task = asyncio.create_task(connect_trade_socket())

    tasks = [trade_task]

    # Start health check tasks only if enabled
    if HEALTH_CHECKS:
        health_task = asyncio.create_task(ensure_sell_orders(trade_task))
        tasks.append(health_task)

    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())





