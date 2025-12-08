from persistence.redis_client import redis_client
from .models import LimitMakerSellOrder, StopLimitSellOrder
from dataclasses import asdict
from logs.logger_config import get_logger

log = get_logger()


def redis_save_order(order: LimitMakerSellOrder | StopLimitSellOrder, set_key: str):
    # Store order fields in Redis hash
    redis_client.hset(f"order:{order.order_id}", mapping=asdict(order))
    # Add to limit sell orders set
    redis_client.sadd(set_key, order.order_id)
    log.info('[redis_save_order] Order successfully saved.')
    return order


# def redis_get_order(order_id: str) -> LimitSellOrder | None:
#     try:
#         data = redis_client.hgetall(f"order:{order_id}")
#         if not data:
#             return None
#         return LimitSellOrder(**data)
#     except Exception as e:
#         log.error(f'[redis_get_order] Error getting order: {e}')


# def redis_get_all_limit_sell_orders() -> list[LimitSellOrder]:
#     try:
#         order_ids = redis_client.smembers(LIMIT_SELL_ORDERS_KEY)
#         return [redis_get_order(oid) for oid in order_ids if redis_get_order(oid)]
#     except Exception as e:
#         log.error(f'[redis_get_all_limit_sell_orders] Error getting all orders: {e}')


# def redis_remove_order(order_id: str):
#     try:
#         redis_client.srem(LIMIT_SELL_ORDERS_KEY, order_id)
#         redis_client.delete(f"order:{order_id}")
#         log.info('[redis_remove_order] Order successfully removed.')
#     except Exception as e:
#         log.error(f'[redis_remove_order] Error removing order: {e}')
    
