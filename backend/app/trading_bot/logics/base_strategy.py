# backend/app/trading_bot/strategies/strategy.py

from app.trading_bot.bot_state import BotState
from app.trading_bot.logics.order_manager import OrderManager
from app.common.config import PRICE_CHANGE_THRESHOLD

class SimplePriceChangeStrategy:
    """
    Estrategia unificada.

    Responsabilidades:
    - Comprar si no hay una compra previa activa.
    - Recomprar si el precio se mueve más de un umbral definido.
    """

    def should_buy(self, price: float, state: BotState, order_manager: OrderManager) -> bool:
        """
        Define la lógica principal para decidir si comprar.
        """
        # Condición 1: Ya tenemos una orden de venta abierta. No hacemos nada.
        # (En un futuro, aquí podríamos comprobar si la orden se ha completado
        # para resetear el estado y permitir una nueva compra).
        if state.open_sell_order_id:
            return False
            
        # Condición 2: Es la primera compra del ciclo (no hay precio de compra guardado).
        if state.last_buy_price is None:
            print(f"[ESTRATEGIA]: Precio actual {price}. No hay compra previa. Decisión -> COMPRAR.")
            return True
        
        # Condición 3: El precio ha cambiado lo suficiente desde la última compra.
        price_change = abs(price - state.last_buy_price) / state.last_buy_price
        
        if price_change >= PRICE_CHANGE_THRESHOLD:
            print(f"[ESTRATEGIA]: Precio actual {price}. El cambio ({price_change:.2%}) supera el umbral de {PRICE_CHANGE_THRESHOLD:.2%}. Decisión -> RECOMPRAR.")
            # Antes de recomprar, es buena práctica cancelar cualquier orden de venta abierta que pudiera haber quedado huérfana.
            # (Esta lógica se podría añadir aquí en el futuro).
            return True
            
        # Si no se cumple ninguna condición de compra, no hacemos nada.
        return False