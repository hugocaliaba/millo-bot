import asyncio
from sockets.trade.connect import connect_trade_socket
from sockets.user.connect import connect_user_socket
from health_checks.ensure_sell_orders import ensure_sell_orders


async def main():
    # Start trade and user sockets
    trade_task = asyncio.create_task(connect_trade_socket())
    user_task = asyncio.create_task(connect_user_socket())

    # Start health monitor task
    health_task = asyncio.create_task(ensure_sell_orders(trade_task, user_task))

    await asyncio.gather(trade_task, user_task, health_task)


if __name__ == "__main__":
    asyncio.run(main())





