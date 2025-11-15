## Carga las variables de entorno y define los parámetros de configuración globales para toda la aplicación.
import os
from dotenv import load_dotenv

# Cargar variables desde el archivo .env
load_dotenv()

# Claves de API para Binance
API_KEY = os.getenv("Testnet_API_Key")
SECRET_KEY = os.getenv("Testnet_Secret_Key")

# PARAMETROS DEL MILLO-BOT
BALANCE_SYMBOL = "USDT"
TRADE_SYMBOL = "BTCUSDT"
SELL_MARGIN = 0.001  # 0.1% por encima del precio de compra
TRADE_SIZE_PERCENTAGE = 0.02  # 2% del balance por operación
PRICE_CHANGE_THRESHOLD = 0.003  # 0.3% de movimiento para reconsiderar compra