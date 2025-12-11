from persistence.redis_client import redis_client
from .models import LimitMakerSellOrder, StopLimitSellOrder
from dataclasses import asdict
from logs.logger_config import get_logger

log = get_logger()


def redis_save_order(order: LimitMakerSellOrder | StopLimitSellOrder, set_key: str):
    """
    Save an order to Redis.
    Stores all fields of the given order in a Redis hash
    and adds the order ID to the specified Redis set. 
    """
    redis_client.hset(f"order:{order.order_id}", mapping=asdict(order))
    redis_client.sadd(set_key, order.order_id)
    log.info('[redis_save_order] Order successfully saved.')
    return order


def redis_delete_order(order_id: str, set_key: str):
    """
    Removes single order (hash + set membership)
    """
    redis_client.delete(f"order:{order_id}")
    redis_client.srem(set_key, order_id)
    log.info(f"[redis_remove_order] Order {order_id} successfully removed.")
    return order_id


def redis_get_order(order_id: str) -> dict | None:
    """
    Load an order stored as a Redis hash: order:<order_id>.
    decode_responses=True ensures all fields are already strings.
    """
    key = f"order:{order_id}"
    data = redis_client.hgetall(key)
    return data if data else None



    
