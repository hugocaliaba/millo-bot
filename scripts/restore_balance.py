from binance.client import Client
import os
from binance.client import Client
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("Testnet_API_Key")
SECRET_KEY = os.getenv("Testnet_Secret_Key")

# Connect to Spot Testnet
client = Client(API_KEY, SECRET_KEY, testnet=True)

# Hardcoded market sell order
order = client.create_order(
    symbol='SOLFDUSD',
    side='SELL',
    type='MARKET',
    quantity='27.49100000'  # hardcoded amount of BTC to sell
)

print("Sell order placed:")
print(order)
