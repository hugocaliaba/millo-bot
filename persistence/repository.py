from persistence.redis_client import redis_client
from .models import LimitMakerSellOrder, StopLimitSellOrder
from dataclasses import asdict
from logs.logger_config import get_logger
from decimal import Decimal

log = get_logger()


def redis_save_order(order: LimitMakerSellOrder | StopLimitSellOrder, set_key: str):
    """
    Save an order object to Redis using a hash and track it in a Redis set.

    The order is stored as a Redis hash under the key:
        order:<order_id>

    All fields of the provided order dataclass are serialized and written
    using HSET. If an order with the same order_id already exists, its
    fields will be overwritten with the new values (no existence check
    is performed).

    The order_id is also added to the given Redis set (set_key) using SADD.
    This operation is idempotent and will not create duplicate entries.
    
    """
    try:
        raw_data = asdict(order)
        redis_data = {
            k: redis_serialize(v)
            for k, v in raw_data.items()
        }

        redis_client.hset(f"order:{order.order_id}", mapping=redis_data)
        redis_client.sadd(set_key, order.order_id)

        log.info(f'[redis_save_order] Order {order.order_id} successfully saved.')
        return order

    except Exception as e:
        log.error(f'[redis_save_order] Error: {e}')
        raise
    

def redis_delete_order(order_id: str, set_key: str):
    """
    Removes single order (hash + set membership)
    """
    try:
        redis_client.delete(f"order:{order_id}")
        redis_client.srem(set_key, order_id)
        log.info(f"[redis_remove_order] Order {order_id} successfully removed.")
        return order_id
    
    except Exception as e:
        log.error(f'[redis_delete_order] Error: {e}')
        raise


def redis_get_order(order_id: str) -> dict | None:
    """
    Load an order stored as a Redis hash: order:<order_id>.
    decode_responses=True ensures all fields are already strings.
    """
    try:
        key = f"order:{order_id}"
        data = redis_client.hgetall(key)

        if not data:
            log.error(f"[redis_update_order] Error: Order {order_id} not found in Redis.")
            return None

        # Convert special fields
        if "price" in data:
            data["price"] = Decimal(data["price"])

        if "quantity" in data:
            data["quantity"] = Decimal(data["quantity"])

        if "stop_price" in data:
            data["stop_price"] = Decimal(data["stop_price"])

        if "is_open_on_binance" in data:
            data["is_open_on_binance"] = data["is_open_on_binance"] == "True"

        return data

    except Exception as e:
        log.error(f'[redis_get_order] Error: {e}')
        raise


def redis_update_order(order_id: str, field: str, value):
    """
    Update a single field in an existing order hash stored in Redis.
    """
    try:
        key = f"order:{order_id}"
        
        # Load the order hash first to ensure it exists
        data = redis_client.hgetall(key)
        if not data:
            log.error(f"[redis_update_order] Error: Order {order_id} not found in Redis.")
            return None

        # Redis stores only strings → convert the value
        redis_client.hset(key, field, str(value))

        log.info(
            f"[redis_update_order] Order {order_id} updated: "
            f"{field} → {value}"
        )

    except Exception as e:
        log.error(f'[redis_update_order] Error: {e}')
        raise


def redis_serialize(value):
    if isinstance(value, bool):
        return str(value) # "True" / "False"
    
    if value is None:
        return ""
    
    # if isinstance(value, Decimal):
    #     return str(value)

    return value




    
