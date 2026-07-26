from decimal import Decimal

from core.shared.client import client  # Your new Spot client instance
from logs.logger_config import get_logger

log = get_logger()

def get_balance(asset: str) -> Decimal | None:
    try:
        response = client.rest_api.get_account()
        account_info = response.data()  # This is already an object

        # Access balances attribute directly
        for b in account_info.balances:  # <- not account_info.get("balances")
            if b.asset == asset:          # <- b.asset instead of b["asset"]
                return Decimal(b.free)    # <- b.free instead of b["free"]

        log.warning(f"[get_balance] Asset {asset} not found in account.")
        return None

    except Exception as e:
        log.error(f"[get_balance] Unexpected error: {e}")
        return None
