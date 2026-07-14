import aiohttp
import pandas as pd
from backend.exchanges.base import BaseExchange


class BybitExchange(BaseExchange):
    name = "bybit"
    BASE_URL = "https://api.bybit.com"

    TIMEFRAME_MAP = {
        "15m": "15",
        "1h": "60",
        "4h": "240",
        "1d": "D",
    }

    async def fetch_candles(
        self, symbol: str, timeframe: str, limit: int = 250
    ) -> pd.DataFrame:
        tf = self.TIMEFRAME_MAP.get(timeframe, timeframe)
        url = f"{self.BASE_URL}/v5/market/kline"
        params = {
            "category": "linear",
            "symbol": symbol.upper(),
            "interval": tf,
            "limit": limit,
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params) as resp:
                if resp.status != 200:
                    raise Exception(f"Bybit API error: {resp.status}")
                data = await resp.json()

        items = data.get("result", {}).get("list", [])
        if not items:
            return pd.DataFrame()

        rows = []
        for item in items:
            rows.append(
                {
                    "timestamp": pd.to_datetime(int(item[0]), unit="ms", utc=True),
                    "open": float(item[1]),
                    "high": float(item[2]),
                    "low": float(item[3]),
                    "close": float(item[4]),
                    "volume": float(item[5]),
                }
            )

        df = pd.DataFrame(rows)
        df = df.sort_values("timestamp").reset_index(drop=True)
        return df

    async def fetch_symbols(self) -> list[str]:
        url = f"{self.BASE_URL}/v5/market/tickers"
        params = {"category": "linear"}
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params) as resp:
                data = await resp.json()
        return [
            t["symbol"]
            for t in data.get("result", {}).get("list", [])
        ]
