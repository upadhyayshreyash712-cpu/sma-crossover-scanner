import aiohttp
import logging
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from backend.config import settings
from backend.database.crud import get_watchlist, upsert_watchlist
from backend.exchanges.manager import exchange_manager

logger = logging.getLogger(__name__)

COINGECKO_TOP_URL = "https://api.coingecko.com/api/v3/coins/markets"


async def fetch_top_coins() -> list[dict]:
    """Fetch Top 100 coins from CoinGecko, excluding stablecoins."""
    params = {
        "vs_currency": "usd",
        "order": "market_cap_desc",
        "per_page": 100,
        "page": 1,
    }
    async with aiohttp.ClientSession() as session:
        async with session.get(COINGECKO_TOP_URL, params=params) as resp:
            if resp.status != 200:
                raise Exception(f"CoinGecko API error: {resp.status}")
            data = await resp.json()

    stablecoin_set = set(s.upper() for s in settings.stablecoins)
    coins = []
    for item in data:
        symbol = item.get("symbol", "").upper()
        if symbol in stablecoin_set:
            continue
        if len(coins) >= 100:
            break
        coins.append(
            {
                "coin_id": item["id"],
                "symbol": symbol,
                "name": item.get("name", ""),
                "market_cap_rank": item.get("market_cap_rank"),
            }
        )
    return coins


async def validate_universe(coins: list[dict]) -> list[dict]:
    """Filter out coins that don't exist on any exchange."""
    try:
        binance_symbols = await exchange_manager.fetch_symbols()
        valid_set = set(s.upper() for s in binance_symbols)
    except Exception:
        return coins

    validated = []
    skipped = []
    for coin in coins:
        pair = f"{coin['symbol']}USDT"
        if pair in valid_set:
            validated.append(coin)
        else:
            skipped.append(coin["symbol"])

    if skipped:
        logger.info(f"Filtered out {len(skipped)} coins not on exchanges: {', '.join(skipped[:10])}")

    return validated


async def refresh_universe(db: AsyncSession) -> list[dict]:
    """Fetch and validate the Top 100 watchlist."""
    coins = await fetch_top_coins()
    coins = await validate_universe(coins)
    await upsert_watchlist(db, coins)
    logger.info(f"Refreshed universe: {len(coins)} validated coins")
    return coins


async def get_universe(db: AsyncSession) -> list[dict]:
    """Get current watchlist. Returns dict with 'symbol' key."""
    watchlist = await get_watchlist(db)
    if not watchlist:
        coins = await refresh_universe(db)
        return coins
    return [
        {
            "coin_id": c.coin_id,
            "symbol": c.symbol,
            "name": c.name,
            "market_cap_rank": c.market_cap_rank,
        }
        for c in watchlist
    ]
