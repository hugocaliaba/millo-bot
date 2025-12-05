from sqlalchemy import Column, Integer, String, Float, DECIMAL
from .database import Base


class LimitSellOrder(Base):
    __tablename__ = "open_limit_sell_orders"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, nullable=False)
    binance_id = Column(String, nullable=False)
    buy_order_id = Column(String, nullable=False)
    price = Column(DECIMAL, nullable=False)
    quantity = Column(DECIMAL, nullable=False)

class StopLimitSellOrder(Base):
    __tablename__ = "open_stop_limit_sell_orders"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, nullable=False)
    binance_id = Column(String, nullable=False)
    buy_order_id = Column(String, nullable=False)
    price = Column(DECIMAL, nullable=False)
    quantity = Column(DECIMAL, nullable=False)