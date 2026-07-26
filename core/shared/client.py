import os

from binance_sdk_spot.spot import (
    ConfigurationRestAPI,
    ConfigurationWebSocketAPI,
    ConfigurationWebSocketStreams,
    Spot,
)
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("TESTNET_API_KEY")
api_secret = os.getenv("TESTNET_SECRET_KEY")

SPOT_REST_API_TESTNET_URL = "https://testnet.binance.vision"
SPOT_WS_STREAMS_TESTNET_URL = "wss://stream.testnet.binance.vision"
SPOT_WS_API_TESTNET_URL = "wss://ws-api.testnet.binance.vision/ws-api/v3"

configuration_rest_api = ConfigurationRestAPI(
    api_key=api_key,
    api_secret=api_secret,
    base_path=SPOT_REST_API_TESTNET_URL,
)

configuration_ws_streams = ConfigurationWebSocketStreams(
    stream_url=SPOT_WS_STREAMS_TESTNET_URL,
)

configuration_ws_api = ConfigurationWebSocketAPI(
    api_key=api_key,
    api_secret=api_secret,
    stream_url=SPOT_WS_API_TESTNET_URL,
)

client = Spot(
    config_rest_api=configuration_rest_api,
    config_ws_streams=configuration_ws_streams,
    config_ws_api=configuration_ws_api,
)
