import asyncio
import logging
import pandas as pd
from backend.exchanges.binance import BinanceExchange
from backend.exchanges.bybit import BybitExchange
from backend.exchanges.coindcx import CoinDCXExchange
from backend.exchanges.base import BaseExchange
from backend.config import settings

logger = logging.getLogger(__name__)

EXCHANGE_MAP = {
    "binance": BinanceExchange,
    "bybit": BybitExchange,
    "coindcx": CoinDCXExchange,
}


class ExchangeManager:
    def __init__(self):
        self.exchanges: list[BaseExchange] = []
        for name in settings.exchange_priority:
            cls = EXCHANGE_MAP.get(name)
            if cls:
                self.exchanges.append(cls())
        if not self.exchanges:
            self.exchanges = [BinanceExchange()]

    async def fetch_candles(
        self, symbol: str, timeframe: str, limit: int = 250
    ) -> pd.DataFrame:
        last_error = None
        for exchange in self.exchanges:
            try:
                df = await exchange.fetch_candles(symbol, timeframe, limit)
                if df is not None and not df.empty:
                    return df
            except Exception as e:
                last_error = e
                logger.debug(f"{exchange.name} failed for {symbol}: {e}")
                await asyncio.sleep(0.3)
        return pd.DataFrame()

    async def fetch_symbols(self) -> list[str]:
        for exchange in self.exchanges:
            try:
                symbols = await exchange.fetch_symbols()
                if symbols:
                    return symbols
            except Exception as e:
                logger.warning(f"{exchange.name} symbol fetch failed: {e}")
        return []


exchange_manager = ExchangeManager()
