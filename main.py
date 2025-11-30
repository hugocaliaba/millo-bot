import asyncio
from sockets.trade.connect import connect_trade_socket
from sockets.user.connect import connect_user_socket


async def connect_sockets():
    """
    Run both trade and user sockets concurrently.
    """
    await asyncio.gather(
        connect_trade_socket(),
        connect_user_socket()
    )

if __name__ == "__main__":
    asyncio.run(connect_sockets())



