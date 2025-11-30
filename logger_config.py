import logging
from logging.handlers import RotatingFileHandler
import os

# Ensure logs directory exists
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

LOG_FILE_PATH = os.path.join(LOG_DIR, "trade_bot.log")

COLOR_CIAN = '\033[96m'
COLOR_FIN = '\033[0m'

def get_logger(name: str = "trade_bot"):
    """
    Returns a reusable logger instance.
    All modules can import and use this.
    """
    logger = logging.getLogger(name)
    logger.propagate = False

    # Prevent adding handlers multiple times
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)

    # File handler (rotating)
    file_handler = RotatingFileHandler(
        LOG_FILE_PATH,
        maxBytes=500 * 1024 * 1024,  # 500 MB
        backupCount=5
    )

    file_formatter = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(name)s - %(message)s"
    )
    file_handler.setFormatter(file_formatter)

    # Console handler
    console_handler = logging.StreamHandler()
    console_formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
    console_handler.setFormatter(console_formatter)

    # Add handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger