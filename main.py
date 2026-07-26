import asyncio

from config import HEALTH_CHECKS
from core.sell.cancel_orders.file import load_cancelled_orders_from_file
from health_checks.ensure_sell_orders import ensure_sell_orders
from sockets.connect import connect_trade_socket


async def main() -> None:
    load_cancelled_orders_from_file()

    trade_task = asyncio.create_task(connect_trade_socket())
    tasks = [trade_task]

    if HEALTH_CHECKS:
        health_task = asyncio.create_task(ensure_sell_orders(trade_task))
        tasks.append(health_task)

    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())
