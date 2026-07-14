import aiohttp
import pandas as pd
from backend.exchanges.base import BaseExchange


class CoinDCXExchange(BaseExchange):
    name = "coindcx"
    BASE_URL = "https://api.coindcx.com"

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
        url = f"{self.BASE_URL}/exchange/v1/markets/candles"
        pair = f"B-{symbol.upper()}_USDT"
        params = {"pair": pair, "interval": tf, "limit": limit}

        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params) as resp:
                if resp.status in (400, 404):
                    return pd.DataFrame()
                if resp.status != 200:
                    raise Exception(f"CoinDCX API error: {resp.status}")
                data = await resp.json()

        candles = data.get("candles", data) if isinstance(data, dict) else data
        if not candles:
            return pd.DataFrame()

        rows = []
        for c in candles:
            rows.append(
                {
                    "timestamp": pd.to_datetime(c.get("time", c.get("t")), unit="ms", utc=True),
                    "open": float(c.get("open", c.get("o", 0))),
                    "high": float(c.get("high", c.get("h", 0))),
                    "low": float(c.get("low", c.get("l", 0))),
                    "close": float(c.get("close", c.get("c", 0))),
                    "volume": float(c.get("volume", c.get("v", 0))),
                }
            )

        df = pd.DataFrame(rows)
        df = df.sort_values("timestamp").reset_index(drop=True)
        return df

    async def fetch_symbols(self) -> list[str]:
        url = f"{self.BASE_URL}/exchange/v1/markets"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                data = await resp.json()
        return [
            m["symbol"]
            for m in data.get("markets", [])
            if m.get("quote_currency") == "USDT"
        ]
