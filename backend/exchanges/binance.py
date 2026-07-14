import aiohttp
import pandas as pd
from datetime import datetime, timezone
from backend.exchanges.base import BaseExchange


class BinanceExchange(BaseExchange):
    name = "binance"
    BASE_URL = "https://api.binance.com/api/v3"

    TIMEFRAME_MAP = {
        "15m": "15m",
        "1h": "1h",
        "4h": "4h",
        "1d": "1d",
    }

    async def fetch_candles(
        self, symbol: str, timeframe: str, limit: int = 250
    ) -> pd.DataFrame:
        tf = self.TIMEFRAME_MAP.get(timeframe, timeframe)
        url = f"{self.BASE_URL}/klines"
        params = {"symbol": symbol.upper(), "interval": tf, "limit": limit}

        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params) as resp:
                if resp.status == 400:
                    return pd.DataFrame()
                if resp.status != 200:
                    raise Exception(f"Binance API error: {resp.status}")
                data = await resp.json()

        if not data:
            return pd.DataFrame()

        df = pd.DataFrame(
            data,
            columns=[
                "open_time", "open", "high", "low", "close", "volume",
                "close_time", "quote_volume", "trades", "taker_buy_base",
                "taker_buy_quote", "ignore",
            ],
        )
        df["timestamp"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
        for col in ["open", "high", "low", "close", "volume"]:
            df[col] = df[col].astype(float)
        return df[["timestamp", "open", "high", "low", "close", "volume"]]

    async def fetch_symbols(self) -> list[str]:
        url = f"{self.BASE_URL}/exchangeInfo"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                data = await resp.json()
        return [
            s["symbol"]
            for s in data.get("symbols", [])
            if s.get("status") == "TRADING"
        ]
