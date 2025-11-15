import math
from binance.client import Client as SyncClient
from binance.exceptions import BinanceAPIException
from app.common.config import API_KEY, SECRET_KEY, TRADE_SYMBOL, BALANCE_SYMBOL, TRADE_SIZE_PERCENTAGE, SELL_MARGIN

class OrderManager:
    """
    Gestiona toda la interacción de ejecución con la API de Binance:
    - Obtener balance y reglas de trading.
    - Calcular cantidades.
    - Colocar órdenes de compra y venta reales.
    """
    def __init__(self):
        self.client = SyncClient(API_KEY, SECRET_KEY, testnet=True)
        print("[GESTOR DE ÓRDENES - REAL]: Gestor inicializado y conectado a Binance.")

    def get_balance(self):
        """Obtiene el balance disponible de la moneda de cotización (ej. USDT)."""
        return float(self.client.get_asset_balance(asset=BALANCE_SYMBOL)["free"])

    def get_trade_rules(self):
        """Obtiene el tamaño mínimo y el 'step size' para una moneda."""
        try:
            info = self.client.get_symbol_info(TRADE_SYMBOL)
            for f in info["filters"]:
                if f["filterType"] == "LOT_SIZE":
                    return float(f["minQty"]), float(f["stepSize"])
        except Exception as e:
            print(f"Error al obtener reglas del trade: {e}")
        return None, None

    def calculate_buy_amount(self):
        """Calcula la cantidad a comprar ajustada a las reglas de precisión de Binance."""
        try:
            balance = self.get_balance()
            price = float(self.client.get_symbol_ticker(symbol=TRADE_SYMBOL)["price"])
            amount_to_buy = (balance * TRADE_SIZE_PERCENTAGE) / price
            
            min_qty, step_size = self.get_trade_rules()
            if not step_size: return None

            # Ajustar la cantidad al step_size (precisión de decimales)
            precision = abs(int(math.log10(step_size)))
            amount_to_buy = math.floor(amount_to_buy / step_size) * step_size
            
            if amount_to_buy < min_qty:
                print(f"La cantidad calculada {amount_to_buy} es menor que el mínimo {min_qty}. No se comprará.")
                return None
                
            return round(amount_to_buy, precision)
        except Exception as e:
            print(f"Error al calcular la cantidad a comprar: {e}")
        return None

    def place_market_buy(self):
        """Coloca una orden de compra a mercado real."""
        amount = self.calculate_buy_amount()
        if not amount:
            return None, 0

        try:
            print(f"[GESTOR DE ÓRDENES - REAL]: Intentando comprar {amount} {TRADE_SYMBOL}...")
            order = self.client.order_market_buy(symbol=TRADE_SYMBOL, quantity=amount)
            
            # Calcular el precio promedio de la compra
            executed_qty = float(order.get('executedQty', 0))
            cummulative_quote_qty = float(order.get('cummulativeQuoteQty', 0))
            
            if executed_qty > 0:
                avg_price = cummulative_quote_qty / executed_qty
                print(f"¡COMPRA REALIZADA! Cantidad: {executed_qty}, Precio Promedio: {avg_price:.2f}")
                return avg_price, executed_qty
            else:
                print("La orden de compra no se ejecutó.")
                return None, 0
                
        except BinanceAPIException as e:
            print(f"!! ERROR DE API AL COMPRAR: {e} !!")
            return None, 0

    def place_limit_sell(self, buy_price: float, quantity: float):
        """Coloca una orden de venta límite real."""
        if not buy_price or not quantity: return None
            
        sell_price = round(buy_price * (1 + SELL_MARGIN), 2)
        try:
            print(f"[GESTOR DE ÓRDENES - REAL]: Intentando vender {quantity} a {sell_price}...")
            order = self.client.order_limit_sell(symbol=TRADE_SYMBOL, quantity=quantity, price=str(sell_price))
            print(f"¡ORDEN DE VENTA CREADA! ID: {order['orderId']}")
            return order['orderId']
        except BinanceAPIException as e:
            print(f"!! ERROR DE API AL VENDER: {e} !!")
            return None