# We need to import the function to get the account balance
from core.shared.balance import get_balance
from bot_config import QUOTE_ASSET, BASE_ASSET

# ANSI color codes to make the log look professional
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    ENDC = '\033[0m'

async def log_trade_summary(client, sell_revenue, trade_cost):
    """
    Calculates the profit of a completed trade cycle and displays a summary
    along with the updated account balance.
    """
    try:
        # 1. Calculate the profit for this cycle
        trade_profit = sell_revenue - trade_cost
        profit_color = Colors.GREEN if trade_profit > 0 else Colors.RED

        print("\n" + "="*20 + " BENEFIT LOG: TRADE CYCLE COMPLETED " + "="*20)
        print(f"  - Cost of Purchase : {trade_cost:.4f} {QUOTE_ASSET}")
        print(f"  - Revenue from Sale: {sell_revenue:.4f} {QUOTE_ASSET}")
        print(f"  - Net Profit/Loss  : {profit_color}{trade_profit:+.4f} {QUOTE_ASSET}{Colors.ENDC}")

        # 2. Get and display the current account status
        usdt_balance = await get_balance(client, QUOTE_ASSET)
        btc_balance = await get_balance(client, BASE_ASSET)

        print("\n  --- Current Account Status ---")
        if usdt_balance is not None:
            print(f"  - {usdt_balance:.4f} {QUOTE_ASSET}")
        if btc_balance is not None:
            print(f"  - {btc_balance:.8f} {BASE_ASSET}")
            
        print("=" * 72 + "\n")

    except Exception as e:
        print(f"Error while generating trade summary log: {e}")