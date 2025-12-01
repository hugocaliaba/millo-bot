from logs.logger_config import get_logger

log = get_logger()


# Close socket connection if it exists
async def close_connection(connection):
    if connection:
        try:
            await connection.close_connection(close_session=True)
        except Exception as e:
             log.warning(f"Error closing connection: {e}")
    else: 
        log.info(f"No connection to close.")