import asyncio
from sockets.trade.connect import connect_trade_socket
from sockets.user.connect import connect_user_socket
from health_checks.ensure_sell_orders import ensure_sell_orders
from core.sell.cancel_orders.file import load_cancelled_orders_from_file
from bot_config import HEALTH_CHECKS


async def main():
    # Load cancelled sell orders in memory (RAM)
    load_cancelled_orders_from_file()

    # Start trade and user sockets
    trade_task = asyncio.create_task(connect_trade_socket())
    user_task = asyncio.create_task(connect_user_socket())

    tasks = [trade_task, user_task]

    # Start health check tasks only if enabled
    if HEALTH_CHECKS:
        health_task = asyncio.create_task(ensure_sell_orders(trade_task, user_task))
        tasks.append(health_task)

    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())





