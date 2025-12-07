from dataclasses import dataclass
from decimal import Decimal

@dataclass
class LimitSellOrder:
    order_id: str
    binance_order_id: str
    symbol: str
    type: str
    price: Decimal
    quantity: Decimal
