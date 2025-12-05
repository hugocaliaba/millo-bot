from .database import SessionLocal
from .models import LimitSellOrder, StopLimitSellOrder
from sqlalchemy.exc import SQLAlchemyError
from decimal import Decimal
from logs.logger_config import get_logger

log = get_logger()


def db_create_limit_sell(binance_id: str, symbol: str, buy_order_id: str, price: Decimal, quantity: Decimal) -> LimitSellOrder:
    """
    Insert a new limit sell order into the database.
    """
    session = SessionLocal()
    try:
        order = LimitSellOrder(binance_id=binance_id, symbol=symbol, buy_order_id=buy_order_id, price=price, quantity=quantity)
        session.add(order)
        session.commit()
        session.refresh(order)
        log.info(f"[db_create_limit_sell] Successfully saved order {binance_id} into database.")
    except SQLAlchemyError as e:
        session.rollback()
        log.error(f"[db_create_limit_sell] Error inserting order: {e}")
    finally:
        session.close()


def db_create_stop_limit_sell(binance_id: str, symbol: str, buy_order_id: str, price: Decimal, quantity: Decimal) -> StopLimitSellOrder:
    """
    Insert a new stop-limit sell order into the database.
    """
    session = SessionLocal()
    try:
        order = StopLimitSellOrder(binance_id=binance_id, symbol=symbol, buy_order_id=buy_order_id, price=price, quantity=quantity)
        session.add(order)
        session.commit()
        session.refresh(order)
        log.info(f"[db_create_stop_limit_sell] Successfully saved order {binance_id} into database.")
    except SQLAlchemyError as e:
        session.rollback()
        log.error(f"[db_create_stop_limit_sell] Error inserting order: {e}")
    finally:
        session.close()
