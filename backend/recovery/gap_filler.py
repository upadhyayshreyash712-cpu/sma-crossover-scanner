import logging
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from backend.database.crud import get_all_processed_candles, upsert_processed_candle
from backend.exchanges.manager import exchange_manager
from backend.scanner.indicators import compute_indicators
from backend.scanner.crossover import detect_crossover
from backend.signals.store import store_and_alert

logger = logging.getLogger(__name__)


async def fill_gaps(
    db: AsyncSession,
    coin: str,
    timeframe: str,
):
    """Check for candle gaps and backfill missing candles."""
    from backend.database.crud import get_processed_candle

    processed = await get_processed_candle(db, coin, timeframe)
    if not processed:
        return

    last_ts = processed.last_processed_candle
    now = datetime.now(timezone.utc)

    # Determine how many candles we might have missed
    tf_minutes = {"15m": 15, "1h": 60, "4h": 240, "1d": 1440}
    minutes = tf_minutes.get(timeframe, 60)
    diff_minutes = (now - last_ts).total_seconds() / 60
    candles_missed = int(diff_minutes / minutes)

    if candles_missed <= 1:
        return

    # Fetch enough candles to cover the gap
    limit = max(candles_missed + 10, 250)
    try:
        df = await exchange_manager.fetch_candles(coin, timeframe, limit)
    except Exception as e:
        logger.error(f"Gap fill fetch failed for {coin} {timeframe}: {e}")
        return

    df = compute_indicators(df)

    # Find candles after the last processed one
    gap_df = df[df["timestamp"] > last_ts].copy()
    if gap_df.empty:
        return

    logger.info(f"Backfilling {len(gap_df)} candles for {coin} {timeframe}")

    prev_sma50 = processed.sma50
    prev_sma200 = processed.sma200

    for _, row in gap_df.iterrows():
        curr_sma50 = row["sma50"]
        curr_sma200 = row["sma200"]

        if prev_sma50 is not None and prev_sma200 is not None:
            signal = detect_crossover(
                coin=coin,
                timeframe=timeframe,
                prev_sma50=prev_sma50,
                prev_sma200=prev_sma200,
                curr_sma50=curr_sma50,
                curr_sma200=curr_sma200,
                curr_close=row["close"],
                curr_high=row["high"],
                curr_timestamp=row["timestamp"],
            )
            if signal:
                await store_and_alert(db, signal)

        prev_sma50 = curr_sma50
        prev_sma200 = curr_sma200

    # Update last processed candle
    last_row = gap_df.iloc[-1]
    await upsert_processed_candle(
        db=db,
        coin=coin,
        timeframe=timeframe,
        last_processed_candle=last_row["timestamp"],
        sma50=last_row["sma50"],
        sma200=last_row["sma200"],
    )
