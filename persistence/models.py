from dataclasses import dataclass
from decimal import Decimal

@dataclass
class LimitMakerSellOrder:
    order_id: str
    binance_order_id: str
    symbol: str
    type: str
    price: Decimal
    quantity: Decimal
    is_open_on_binance: bool

@dataclass
class StopLimitSellOrder:
    order_id: str
    binance_order_id: str
    symbol: str
    type: str
    price: Decimal
    stop_price: Decimal
    quantity: Decimal
    is_open_on_binance: bool