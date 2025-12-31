from decimal import Decimal
from logs.logger_config import get_logger
from core.shared.client import client
from utils.api_response import get_result_or_raise

log = get_logger()

async def get_balance(asset: str) -> Decimal | None:
    try:
        response = await client.websocket_api.account_status()
        account_info = get_result_or_raise(response)

        # WebSocket API has nested structure: response -> result -> balances
        if not account_info.balances:
            log.error(f"[get_balance] No balances returned from API")
            return None

        # Access balances attribute from result
        for b in account_info.balances:
            if b.asset == asset:
                return Decimal(b.free)

        log.warning(f"[get_balance] Asset {asset} not found in account.")
        return None

    except Exception as e:
        log.error(f"[get_balance] Unexpected error: {e}")
        return None
