def extract_buy_order_id(order_id: str):
    """
    Extracts the buy_order_id from TP--123 or SL--123
    """
    try:
        return order_id.split("--")[1]
    except Exception:
        return None


def build_tp_id(buy_order_id: str):
    return f"TP--{buy_order_id}"


def build_sl_id(buy_order_id: str):
    return f"SL--{buy_order_id}"