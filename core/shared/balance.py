from binance.exceptions import BinanceAPIException


# Get balance for the specified asset
def get_balance(client, asset):
    try:
        balance = float(client.get_asset_balance(asset=asset)["free"])
        return balance
    
    except BinanceAPIException as e:
        print(f"Error in get_balance(). Binance API error: {e}")
        return None

    except Exception as e:
        print(f"Error in get_balance(). Unexpected error: {e}")
        return None