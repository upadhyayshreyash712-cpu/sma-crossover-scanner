from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # Telegram
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # Scanner
    scan_interval_seconds: int = 15
    timeframes: List[str] = ["15m", "1h", "4h", "1d"]
    universe_refresh_hours: int = 24

    # Stablecoins to exclude
    stablecoins: List[str] = ["USDT", "USDC", "BUSD", "DAI", "FDUSD", "TUSD"]

    # Exchange priority order (fallback chain)
    exchange_priority: List[str] = ["binance", "bybit", "coindcx"]

    # Candle fetch
    candle_limit: int = 250  # enough for SMA200 + buffer

    # Database
    database_url: str = "sqlite+aiosqlite:///data/scanner.db"

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
