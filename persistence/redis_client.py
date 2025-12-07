import redis
from dotenv import load_dotenv
import os
from logs.logger_config import get_logger

log = get_logger()
load_dotenv()

host = os.getenv("REDIS_HOST")
port = os.getenv("REDIS_PORT")

# Create one global Redis connection
redis_client = redis.Redis(
    host=host,
    port=port,
    decode_responses=True  # return strings instead of bytes
)

# Test connection
log.info(f"Redis connection test: {redis_client.ping()}")
