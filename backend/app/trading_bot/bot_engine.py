# backend/app/trading_bot/bot_engine.py

import asyncio
import json
from binance import AsyncClient
from app.trading_bot.bot_state import BotState
from app.common.config import API_KEY, SECRET_KEY

# ¡IMPORTANTE! Importamos el gestor de órdenes REAL
from app.trading_bot.logics.order_manager import OrderManager

# --- SIMULACIÓN DE LA ESTRATEGIA (LA NECESITAMOS POR AHORA) ---

class MockStrategy:
    """
    Simulador de la estrategia de trading.
    Este es el "cerebro" temporal que toma las decisiones.
    """
    def should_buy(self, price: float, state: BotState) -> bool:
        if state.last_buy_price is None:
            print(f"[ESTRATEGIA - SIMULADA]: Precio actual {price}. Decisión -> COMPRAR.")
            return True
        return False

# --- FIN DE LA SIMULACIÓN ---

async def run_event_driven_bot(bot_queue: asyncio.Queue, async_client: AsyncClient):
    """Motor del bot basado en eventos que reacciona a los mensajes de la cola."""
    print("-> [Motor del Bot]: Iniciado. Esperando mensajes...")

    state = BotState()
    strategy = MockStrategy() 
    order_manager = OrderManager() 

    # ---- INICIO DEL BUCLE PRINCIPAL ----
    # Todo lo que sigue está DENTRO de la función run_event_driven_bot
    while True:
        json_message = await bot_queue.get()
        message = json.loads(json_message)

        if message['type'] == 'price_update':
            current_price = float(message['price'])
            
            if strategy.should_buy(current_price, state):
                print("[Motor del Bot]: Decisión de comprar. Delegando al gestor REAL...")
                buy_price, bought_qty = await asyncio.to_thread(order_manager.place_market_buy)

                if buy_price and bought_qty > 0:
                    state.record_buy(buy_price, bought_qty)
                    sell_order_id = await asyncio.to_thread(
                        order_manager.place_limit_sell, state.last_buy_price, state.bought_quantity
                    )
                    if sell_order_id:
                        state.record_sell_order(sell_order_id)
    # ---- FIN DEL BUCLE PRINCIPAL ----