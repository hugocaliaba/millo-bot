# millo-bot

An automated cryptocurrency trading bot for Binance that implements a market-making strategy on the Spot testnet.

## Strategy

The bot monitors the given pair order book in real time via WebSocket. When the market price moves more than `PRICE_CHANGE_THRESHOLD` percent from the last buy price, it places a `LIMIT_MAKER` buy order (zero taker fees). Once the buy fills, it immediately places a `LIMIT_MAKER` sell order at `SELL_MARGIN` percent above the buy price. If the exchange's open-order limit is reached, the sell order farthest from the current price is cancelled and saved to disk so it can be restored later.

## Requirements

- Python 3.11+
- A [Binance Testnet](https://testnet.binance.vision) account with API credentials

## Setup

### 1. Clone the repository

```bash
git clone <repo-url>
cd millo-bot
```

### 2. Create and activate a virtual environment

**macOS / Linux**
```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows (PowerShell)**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

> If PowerShell blocks script execution, run this first:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy the example file and fill in your Binance Testnet credentials:

```bash
cp .env.example .env
```

Edit `.env`:
```
Testnet_API_Key=your_testnet_api_key_here
Testnet_Secret_Key=your_testnet_api_secret_here
```

### 5. Run the bot

**macOS / Linux**
```bash
python3 main.py
```

**Windows**
```powershell
.\venv\Scripts\python.exe main.py
```

## Configuration

All trading parameters are in `config.py`:

| Setting | Default | Description |
|---|---|---|
| `BASE_ASSET` | `"SOL"` | Asset being traded |
| `QUOTE_ASSET` | `"USDT"` | Pricing currency |
| `TRADE_SIZE` | `167` | Portfolio divisor (balance ÷ TRADE_SIZE = order size) |
| `SELL_MARGIN` | `0.15` | Target profit per trade (%) |
| `PRICE_CHANGE_THRESHOLD` | `0.15` | Price movement required to trigger a new buy (%) |
| `SELL_PRICE_INCREMENT` | `0.10` | Price bump per retry when sell is rejected as taker (%) |
| `STOP_LOSS` | `False` | Enable stop-loss (uses OCO orders) |
| `STOP_LOSS_PERCENT` | `25` | Stop-loss distance from buy price (%) |
| `MAX_WAIT_SECONDS` | `45` | Timeout for a buy order to fill |
| `HEALTH_CHECKS` | `False` | Enable periodic sell-order consistency checks |

## Development

Install dev tools:

```bash
pip install -r requirements-dev.txt
```

Run the linter:

```bash
ruff check .
```

Run the formatter:

```bash
ruff format .
```

Run type checks:

```bash
mypy .
```

Install pre-commit hooks (runs ruff automatically before each commit):

```bash
pre-commit install
```

## Project Structure

```
millo-bot/
├── main.py                          # Entry point
├── config.py                        # Trading parameters
├── core/
│   ├── buy/
│   │   └── limit_buy_order.py       # Buy order logic
│   ├── sell/
│   │   ├── limit_sell_order.py      # Sell order logic
│   │   ├── oco_sell_order.py        # OCO (stop-loss) sell logic
│   │   └── cancel_orders/
│   │       ├── state.py             # In-memory cancelled order list
│   │       ├── file.py              # JSON persistence for cancelled orders
│   │       ├── restore.py           # Re-place cancelled sell orders
│   │       └── slot_available.py    # Binance open-order limit management
│   └── shared/
│       ├── client.py                # Binance SDK client
│       ├── balance.py               # Account balance queries
│       ├── orders.py                # Order utilities
│       └── price.py                 # Current market price
├── sockets/
│   ├── connect.py                   # WebSocket connection with auto-reconnect
│   └── message_handler.py           # Book ticker handler and trade logic
├── health_checks/
│   └── ensure_sell_orders.py        # Periodic buy/sell consistency check
├── logs/
│   └── logger_config.py             # Rotating file + console logger
└── utils/
    └── format/
        └── binance_format.py        # Price/quantity formatting for Binance filters
```
