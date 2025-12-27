from binance_sdk_spot.spot import (
    Spot,
    SPOT_REST_API_PROD_URL,
    ConfigurationRestAPI,
    SPOT_WS_STREAMS_PROD_URL, 
    ConfigurationWebSocketStreams,
    SPOT_WS_API_PROD_URL, 
    ConfigurationWebSocketAPI,
)

from dotenv import load_dotenv
import os

load_dotenv()
api_key = os.getenv("Testnet_API_Key")
api_secret = os.getenv("Testnet_Secret_Key")

SPOT_REST_API_TESTNET_URL = "https://testnet.binance.vision"
SPOT_WS_STREAMS_TESTNET_URL = "wss://stream.testnet.binance.vision"
SPOT_WS_API_TESTNET_URL = "wss://ws-api.testnet.binance.vision/ws-api/v3"

# Create configuration for the REST API
configuration_rest_api = ConfigurationRestAPI(
    api_key=api_key,
    api_secret=api_secret,
    # base_path=os.getenv("BASE_PATH", SPOT_REST_API_PROD_URL),
    base_path=SPOT_REST_API_TESTNET_URL,

)

# Create configuration for the WebSocket Streams
configuration_ws_streams = ConfigurationWebSocketStreams(
    stream_url=SPOT_WS_STREAMS_PROD_URL
    # stream_url=SPOT_WS_STREAMS_TESTNET_URL
)

# Create configuration for the WebSocket API
# configuration_ws_api = ConfigurationWebSocketAPI(
#     api_key=api_key,
#     api_secret=api_secret,
#     # stream_url=SPOT_WS_API_TESTNET_URL,
#     stream_url=SPOT_WS_API_PROD_URL,
# )

# Initialize Spot client
client = Spot(
    config_rest_api=configuration_rest_api,
    config_ws_streams=configuration_ws_streams,
    # config_ws_api=configuration_ws_api
)