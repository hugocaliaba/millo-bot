from decimal import Decimal
from logs.logger_config import get_logger
from core.shared.client import client  # Your new Spot client instance

log = get_logger()

async def get_balance(asset: str) -> Decimal | None:
    try:
        response = await client.websocket_api.account_status()
        account_info = response.data()

        # WebSocket API has nested structure: response -> result -> balances
        if not account_info.result or not account_info.result.balances:
            log.error(f"[get_balance] No balances returned from API")
            return None

        # Access balances attribute from result
        for b in account_info.result.balances:
            if b.asset == asset:
                return Decimal(b.free)

        log.warning(f"[get_balance] Asset {asset} not found in account.")
        return None

    except Exception as e:
        log.error(f"[get_balance] Unexpected error: {e}")
        return None
