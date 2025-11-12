import time
from binance.client import Client
from dotenv import load_dotenv
import os

# Load API keys from .env
load_dotenv()

API_KEY = os.getenv("Testnet_API_Key")
SECRET_KEY = os.getenv("Testnet_Secret_Key")

# Initialize the Binance Client
client = Client(API_KEY, SECRET_KEY, testnet=True)

def get_open_orders(symbol):
    """Fetch all open orders for a specific trading pair."""
    open_orders = client.get_open_orders(symbol=symbol)
    return open_orders

def get_balance(assets):
    """Fetch balance for the specified assets."""
    balance = client.get_account()
    filtered_balance = {asset['asset']: asset for asset in balance['balances'] if asset['asset'] in assets}
    return filtered_balance

def display_data(trading_pair, assets):
    """Fetch and display open orders and balance for selected assets."""
    # Get open orders
    open_orders = get_open_orders(trading_pair)
    print(f"Open Orders for {trading_pair}:")
    if open_orders:
        for order in open_orders:
            print(order)
    else:
        print("No open orders.")
    
    # Get balance for selected assets
    balance = get_balance(assets)
    print("\nBalance:")
    for asset, details in balance.items():
        print(f"{asset}: Free = {details['free']}, Locked = {details['locked']}")
    
    print("\n--------------------------\n")

def main(trading_pair, assets, interval):
    """Run the display periodically."""
    while True:
        display_data(trading_pair, assets)
        time.sleep(interval)   # Sleep before checking again

if __name__ == "__main__":
    # Change these values as needed
    main(trading_pair="BTCUSDT", assets=("BTC", "USDT"), interval=10)