from datetime import datetime, timezone
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from backend.database.models import Signal, ProcessedCandle, WatchlistCoin


async def insert_signal(
    db: AsyncSession,
    coin: str,
    timeframe: str,
    signal_type: str,
    price: float,
    high: float,
    sma50: float,
    sma200: float,
    cross_time: datetime,
) -> bool:
    existing = await db.execute(
        select(Signal).where(
            and_(
                Signal.coin == coin,
                Signal.timeframe == timeframe,
                Signal.cross_time == cross_time,
            )
        )
    )
    if existing.scalar_one_or_none():
        return False

    signal = Signal(
        coin=coin,
        timeframe=timeframe,
        signal_type=signal_type,
        price=price,
        high=high,
        sma50=sma50,
        sma200=sma200,
        cross_time=cross_time,
        created_at=datetime.now(timezone.utc),
    )
    db.add(signal)
    await db.commit()
    return True


async def get_signals(
    db: AsyncSession,
    coin: str = None,
    timeframe: str = None,
    signal_type: str = None,
    limit: int = 100,
) -> list[Signal]:
    stmt = select(Signal).order_by(Signal.created_at.desc())
    if coin:
        stmt = stmt.where(Signal.coin == coin)
    if timeframe:
        stmt = stmt.where(Signal.timeframe == timeframe)
    if signal_type:
        stmt = stmt.where(Signal.signal_type == signal_type)
    stmt = stmt.limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_signal_count(db: AsyncSession) -> dict:
    from sqlalchemy import func

    buy_count = await db.execute(
        select(func.count()).where(Signal.signal_type == "BUY")
    )
    sell_count = await db.execute(
        select(func.count()).where(Signal.signal_type == "SELL")
    )
    total = await db.execute(select(func.count()).select_from(Signal))
    return {
        "total": total.scalar() or 0,
        "buy": buy_count.scalar() or 0,
        "sell": sell_count.scalar() or 0,
    }


async def get_processed_candle(
    db: AsyncSession, coin: str, timeframe: str
) -> ProcessedCandle | None:
    result = await db.execute(
        select(ProcessedCandle).where(
            and_(
                ProcessedCandle.coin == coin,
                ProcessedCandle.timeframe == timeframe,
            )
        )
    )
    return result.scalar_one_or_none()


async def upsert_processed_candle(
    db: AsyncSession,
    coin: str,
    timeframe: str,
    last_processed_candle: datetime,
    sma50: float,
    sma200: float,
):
    existing = await get_processed_candle(db, coin, timeframe)
    if existing:
        existing.last_processed_candle = last_processed_candle
        existing.last_scan_time = datetime.now(timezone.utc)
        existing.sma50 = sma50
        existing.sma200 = sma200
    else:
        candle = ProcessedCandle(
            coin=coin,
            timeframe=timeframe,
            last_processed_candle=last_processed_candle,
            last_scan_time=datetime.now(timezone.utc),
            sma50=sma50,
            sma200=sma200,
        )
        db.add(candle)
    await db.commit()


async def get_all_processed_candles(db: AsyncSession) -> list[ProcessedCandle]:
    result = await db.execute(select(ProcessedCandle))
    return list(result.scalars().all())


async def upsert_watchlist(
    db: AsyncSession, coins: list[dict]
):
    await db.execute(
        select(WatchlistCoin)
    )
    for coin_data in coins:
        existing = await db.execute(
            select(WatchlistCoin).where(WatchlistCoin.coin_id == coin_data["coin_id"])
        )
        record = existing.scalar_one_or_none()
        if record:
            record.symbol = coin_data["symbol"]
            record.name = coin_data["name"]
            record.market_cap_rank = coin_data.get("market_cap_rank")
        else:
            db.add(
                WatchlistCoin(
                    coin_id=coin_data["coin_id"],
                    symbol=coin_data["symbol"],
                    name=coin_data["name"],
                    market_cap_rank=coin_data.get("market_cap_rank"),
                )
            )
    await db.commit()


async def get_watchlist(db: AsyncSession) -> list[WatchlistCoin]:
    result = await db.execute(
        select(WatchlistCoin).order_by(WatchlistCoin.market_cap_rank)
    )
    return list(result.scalars().all())
