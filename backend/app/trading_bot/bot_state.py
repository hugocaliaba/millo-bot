# backend/app/trading_bot/bot_state.py

class BotState:
    """
    Almacena el estado y la "memoria" del bot de forma segura y centralizada,
    evitando el uso de variables globales.
    """
    def __init__(self):
        """
        Inicializa todas las variables de estado del bot.
        Este método se llama una sola vez al crear el objeto BotState.
        """
        self.last_buy_price: float | None = None
        self.open_sell_order_id: int | None = None
        self.bought_quantity: float = 0.0
        print("[Estado del Bot]: Memoria inicializada correctamente.")

    def record_buy(self, price: float, quantity: float):
        """Registra una compra exitosa y resetea la orden de venta."""
        self.last_buy_price = price
        self.bought_quantity = quantity
        self.open_sell_order_id = None
        print(f"[Estado del Bot]: Compra registrada. Precio: {price}, Cantidad: {quantity}")

    def record_sell_order(self, order_id: int):
        """Registra que se ha colocado una orden de venta."""
        self.open_sell_order_id = order_id
        print(f"[Estado del Bot]: Orden de venta colocada. ID: {order_id}")