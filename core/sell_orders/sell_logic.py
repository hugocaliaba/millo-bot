# Esta es la versión final de la función cerebro.
# Asegúrate de importar tu función al principio del fichero donde la pongas.
# from core.sell_orders.limit_sell_order import place_limit_sell
from bot_config import SELL_MARGIN
from bot_config import TRADE_SYMBOL, TRADE_SIZE
from core.sell_orders.limit_sell_order import place_limit_sell
from binance import AsyncClient 

async def update_consolidated_sell_order(client: AsyncClient, open_orders: list, current_sell_order_id: str | None    ) -> str | None:
    """
    Función CEREBRO: Cancela la orden de venta anterior, recalcula la posición 
    y coloca una NUEVA orden de venta consolidada usando nuestra propia lógica.
    """
    # 1. Cancelar la orden de venta anterior (si existe)
    if current_sell_order_id:
        try:
            print(f"\nCancelando orden de venta anterior (ID: {current_sell_order_id})...")
            await client.cancel_order(symbol=TRADE_SYMBOL, orderId=current_sell_order_id)
            print("Orden anterior cancelada.")
        except Exception as e:
            print(f"Aviso: No se pudo cancelar la orden de venta anterior: {e}")
        current_sell_order_id = None

    # 2. Calcular la nueva posición consolidada
    if not open_orders:
        return None

    total_quantity = sum(o['qty'] for o in open_orders)
    total_cost = sum(o['cost'] for o in open_orders)

    if total_quantity == 0:
        return None

    average_buy_price = total_cost / total_quantity

    # 3. Calcular el nuevo precio de venta objetivo
    target_price = average_buy_price * (1 + SELL_MARGIN)

    print(f"Precio de compra promedio: {average_buy_price:.2f}. Objetivo de venta: {target_price:.2f}")

    # 4. Colocar la nueva orden de venta USANDO TU FUNCIÓN
    try:
        # --- ¡AQUÍ ESTÁ LA INTEGRACIÓN! ---
        # Llamamos a TU función para colocar la orden.
        sell_order = await place_limit_sell(client, target_price, total_quantity)
        
        # Comprobamos si la orden se creó con éxito antes de intentar acceder a ella.
        if sell_order:
            new_order_id = sell_order['orderId']
            print(f"SELL ACEPTADA - ESTADO: NEW ID: {new_order_id} Target: {target_price}")
            # Devolvemos el nuevo ID para que el bot lo recuerde.
            return new_order_id
        else:
            print("Error: La colocación de la orden de venta falló y no devolvió una orden.")
            return None

    except Exception as e:
        print(f"Error CRÍTICO al colocar la orden de venta consolidada: {e}")
        return None