from decimal import Decimal
from logs.logger_config import get_logger
from core.shared.client import client
from utils.api_response import get_result_or_raise

log = get_logger()

async def get_balance(assets: list[str]) -> Decimal | dict[str, Decimal] | None:
    """
    Get balance for one or more assets in a single API call.
    """
    try:
        # Single API call to get all balances
        response = await client.websocket_api.account_status()
        account_info = get_result_or_raise(response)

        # WebSocket API has nested structure: response -> result -> balances
        if not account_info.balances:
            log.error(f"[get_balance] No balances returned from API")
            return None

        # Handle multiple assets (new functionality)
        result = {}
        for asset in assets:
            found = False
            for b in account_info.balances:
                if b.asset == asset:
                    result[asset] = Decimal(b.free)
                    found = True
                    break
            if not found:
                log.warning(f"[get_balance] Asset {asset} not found in account.")
                result[asset] = None
        return result

    except Exception as e:
        log.error(f"[get_balance] Unexpected error: {e}")
        return None
