# 🧾 Explanation of Each Field in BUY ORDERS

🔹 symbol

    Meaning: The trading pair used for the order (e.g., BTCUSDT).
    Why it matters: Shows which market the trade happened in. Useful when you trade multiple symbols.

🔹 side

    Meaning: Whether the order is a BUY or SELL.
    Why it matters: Indicates trade direction. Critical for PnL (Profit and Loss) and inventory management.

🔹 type

    Meaning: The order type (e.g., MARKET, LIMIT, STOP_LOSS, etc.).
    Why it matters: Tells how the order was executed.

        MARKET = executed instantly at current market price
        LIMIT = executed only at or better than your set price

🔹 status

    Meaning: The current state of the order.
    Common values:

        NEW – just created
        PARTIALLY_FILLED – some of it executed
        FILLED – fully executed
        CANCELED – manually or automatically canceled

    Why it matters: Lets you know whether the order completed successfully or needs follow-up.

🔹 timestamp

    Meaning: The time (converted from transactTime) when the order was executed, in human-readable format.
    Why it matters: For logging, trade history, and debugging delays or order timing.

🔹 origQty

    Meaning: The original quantity of the base asset you intended to trade.
    Example: buying 0.00133 BTC.
    Why it matters: Lets you verify that your trading bot placed the correct order size.

🔹 executedQty

    Meaning: The actual amount of the order that was filled.
    Sometimes slightly less than origQty if partial fills occur.
    Why it matters: Shows how much you actually bought or sold.

🔹 cummulativeQuoteQty

    Meaning: The total amount of the quote asset (USDT in this case) spent to fill the order.
    Why it matters: This tells you exactly how much you paid in quote currency.

    ✅ Example:
    If you buy 0.00133 BTC at 98,849.57 →
    0.00133 × 98,849.57 = 131.47 USDT (matches this field)

🔹 fill['price']

    Meaning: The actual price per unit (e.g. per 1 BTC) at which that specific trade execution (fill) occurred.
    Why it matters: When you place an order (especially a market or large limit order), your trade can be matched against multiple counterparties in the order book — possibly at different prices.

    💡 Example Scenario

        Suppose you place a market buy order for 0.01 BTC. At that moment, the Binance order book looks like this:

        | Ask Price (USDT) | Quantity (BTC) |
        | ---------------- | -------------- |
        | 98,800.00        | 0.005          |
        | 98,850.00        | 0.004          |
        | 98,900.00        | 0.001          |

        Your single market order will get 3 fills as it buys through these price levels:

        "fills": [
            {"price": "98800.00", "qty": "0.005", "commission": "0.00000000", "commissionAsset": "BTC"},
            {"price": "98850.00", "qty": "0.004", "commission": "0.00000000", "commissionAsset": "BTC"},
            {"price": "98900.00", "qty": "0.001", "commission": "0.00000000", "commissionAsset": "BTC"}
        ]

        So:
            The first part (0.005 BTC) was filled at $98,800
            The second (0.004 BTC) at $98,850
            The last (0.001 BTC) at $98,900

            Each fill['price'] tells you the exact market price for that specific slice of your order.        

🔹 fill['commission']

    Meaning: The fee charged by Binance for the trade.
    Why it matters: Impacts your net cost or net proceeds.

    Fees are often paid in the traded asset (BTC) or BNB if you enabled “Pay fees in BNB” (for a discount)

🔹 fill['commissionAsset']

    Meaning: The asset used to pay the fee.
    Why it matters: Needed for accurate accounting.
    Example: commissionAsset = 'BNB' means the fee was taken from your BNB balance.

🔹 fill['tradeId']

    Meaning: Binance’s unique ID for this specific trade fill.
    Why it matters: Helpful for reconciling trades in Binance history or debugging API responses.


🧩 Example Summary in Plain English

You bought (side) 0.00133 BTC (executedQty) in the BTCUSDT market (symbol) using a market order (type).
The order was fully filled (status) at an average price of 98,849.57 USDT per BTC (fill['price']), costing a total of 131.47 USDT (cummulativeQuoteQty).
Binance charged 0.00000000 BTC (commission) as the trading fee, and the trade was completed at timestamp (time).