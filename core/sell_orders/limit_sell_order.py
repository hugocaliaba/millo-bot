from bot_config import SELL_MARGIN, TRADE_SYMBOL, TRADE_SIZE
from binance.exceptions import BinanceAPIException
from utils.format.binance_format import get_filters, format_price, format_quantity
from logger_config import get_logger


log = get_logger()

# Place a limit sell order
async def place_limit_sell(client, sell_price: float, quantity: float):
    try:
        # CAMBIO 1: Obtener los filtros para saber el 'step_size'
        filters = await get_filters(client, TRADE_SYMBOL)
        step_size = filters["stepSize"]
        tick_size = filters["tickSize"] 
        
        # CAMBIO 2: Formatear la cantidad para evitar la notación científica
        formatted_quantity = await format_quantity(quantity, step_size)
        formatted_price = await format_price(sell_price, tick_size)
        
        # CAMBIO 3: Usar la cantidad formateada en la llamada a la API
        order = await client.create_order( # Usamos create_order para consistencia
            symbol=TRADE_SYMBOL, 
            side="SELL",
            type="LIMIT_MAKER",
            ##timeInForce="GTC",
            quantity=formatted_quantity, # <-- Usamos la cantidad recién formateada
            price=formatted_price
        )

        log.info(f"\n[REQUEST RESPONSE] SELL order sent. ID: {order.get('orderId', 'N/A')}, Status: {order.get('status', 'N/A')}")
        ##print(f"    - Quantity: {formatted_quantity}")
        ##print(f"    - Price: {formatted_price} USDT")
        return order 
    except BinanceAPIException as e:
        log.error(f"Error placing sell order: {e}")