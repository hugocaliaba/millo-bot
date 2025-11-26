from core.shared.orders import get_last_orders 
import asyncio
from bot_config import TRADE_SYMBOL
from logger_config import get_logger
from binance import AsyncClient

log = get_logger()


async def ensure_sell_orders(client: AsyncClient, trade_task, user_task, keepalive_task):
    """
    Periodically checks that every recently filled BUY order has a corresponding SELL order.
    
    If the number of unmatched BUY FILLED orders exceeds the allowed tolerance, 
    cancels the trading, user, and keepalive tasks and closes the client connection.
    """

    unmatched_tolerance = 2   # Number of allowed unmatched BUY FILLED orders
    check_interval_in_seconds = 60   # Run this check every X seconds
    time_window_minutes = 180   # Time window (in minutes) to fetch recent orders

    while True:
        try:
            # Get last orders for the symbol
            last_orders = await get_last_orders(client, TRADE_SYMBOL, minutes=time_window_minutes)
                        
            # Find all BUY FILLED orders
            buy_filled_orders = [o for o in last_orders if o['side'] == 'BUY' and o['status'] == 'FILLED']
            
            unmatched_count = 0
            
            for buy_order in buy_filled_orders:
                # Check if corresponding SELL exists
                related_sells = [
                    o for o in last_orders
                    if o['side'] == 'SELL'
                    and o['clientOrderId'] == str(buy_order.get('orderId'))
                    and o['status'] in ['NEW', 'FILLED', 'PARTIALLY_FILLED']
                ]
                if not related_sells:
                    unmatched_count += 1
            
            if unmatched_count > unmatched_tolerance:
                log.error(f"{unmatched_count} unmatched BUY FILLED orders! Shutting down sockets...")
                
                # Cancel tasks
                trade_task.cancel()
                user_task.cancel()
                keepalive_task.cancel()
                
                await client.close_connection()
                return  # exit monitoring loop
            
            await asyncio.sleep(check_interval_in_seconds)
        
        except Exception as e:
            log.error(f"[ensure_sell_orders] Error: {e}")
            await asyncio.sleep(5)


