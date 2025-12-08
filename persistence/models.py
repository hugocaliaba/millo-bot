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

@dataclass
class StopLimitSellOrder:
    order_id: str
    binance_order_id: str
    symbol: str
    type: str
    price: Decimal
    stop_price: Decimal
    quantity: Decimal