from enum import Enum

class BuyOrderStatus(Enum):
    """
    Enum representing possible statuses of a market buy order
    """
    FILLED = "FILLED"  
    # Order was fully executed immediately.

    PARTIALLY_FILLED = "PARTIALLY_FILLED"  
    # Order was partially executed. Market orders are not retried; remaining quantity is canceled automatically.

    CANCELED = "CANCELED"  
    # Order was canceled before being filled. For market orders, this can occur due to insufficient balance or API/network issues.

    REJECTED = "REJECTED"  
    # Order was rejected by Binance, e.g., invalid symbol, below minimum quantity, or other validation errors.

    EXPIRED = "EXPIRED"  
    # Rare. Usually occurs for some special conditional orders, not standard market orders.
