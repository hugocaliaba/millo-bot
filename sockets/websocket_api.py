from core.shared.client import client
from logs.logger_config import get_logger

log = get_logger()


async def connect_websocket_api():
    '''
    Initialize WebSocket API connection
    ''' 
    try:
        await client.websocket_api.create_connection()
        log.info("WebSocket API connection established")
    except Exception as e:
        log.error(f"Failed to establish WebSocket API connection: {e}")
        raise