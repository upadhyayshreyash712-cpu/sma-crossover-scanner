from abc import ABC, abstractmethod
import pandas as pd


class BaseExchange(ABC):
    name: str = "base"

    @abstractmethod
    async def fetch_candles(
        self, symbol: str, timeframe: str, limit: int = 250
    ) -> pd.DataFrame:
        """
        Fetch OHLCV candles. Returns DataFrame with columns:
        [timestamp, open, high, low, close, volume]
        timestamp is a datetime (UTC).
        """
        ...

    @abstractmethod
    async def fetch_symbols(self) -> list[str]:
        """Fetch all available trading symbols."""
        ...

    def _normalize_timeframe(self, timeframe: str) -> str:
        mapping = {
            "1h": "1h",
            "4h": "4h",
            "1d": "1d",
        }
        return mapping.get(timeframe, timeframe)
