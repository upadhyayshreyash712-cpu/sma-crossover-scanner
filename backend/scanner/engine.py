import asyncio
import logging
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from backend.config import settings
from backend.database.engine import async_session
from backend.database.crud import get_processed_candle, upsert_processed_candle
from backend.exchanges.manager import exchange_manager
from backend.scanner.indicators import compute_indicators
from backend.scanner.crossover import detect_crossover
from backend.signals.store import store_and_alert
from backend.scanner.universe import get_universe
from backend.recovery.ai_fixer import ai_fixer

logger = logging.getLogger(__name__)

_last_universe_refresh = None


async def scan_coin(
    coin_symbol: str,
    timeframe: str,
):
    """
    Scan a single coin on a single timeframe for crossovers.
    Iterates through ALL unprocessed closed candles to never miss a crossover.
    """
    async with async_session() as db:
        try:
            # Fetch candles
            df = await exchange_manager.fetch_candles(
                coin_symbol, timeframe, settings.candle_limit
            )
            if df is None or df.empty:
                return  # Symbol not on any exchange, skip silently

            # Compute indicators
            df = compute_indicators(df)

            # Drop last row (live candle, not closed)
            df = df.iloc[:-1].copy()
            if df.empty:
                return

            # Get last processed state
            processed = await get_processed_candle(db, coin_symbol, timeframe)

            if processed:
                # Make naive datetime timezone-aware (UTC) for comparison
                last_ts = processed.last_processed_candle
                if last_ts.tzinfo is None:
                    last_ts = last_ts.replace(tzinfo=timezone.utc)

                if last_ts >= df.iloc[-1]["timestamp"]:
                    return  # Already up to date

                # Find ALL candles after the last processed one
                missed_df = df[df["timestamp"] > last_ts].copy()
                prev_sma50 = processed.sma50
                prev_sma200 = processed.sma200
            else:
                # First time scanning — scan the last 2 candles to detect a crossover
                missed_df = df.tail(2).copy()
                prev_sma50 = None
                prev_sma200 = None

            if missed_df.empty:
                return

            if len(missed_df) > 1:
                logger.info(
                    f"Scanning {len(missed_df)} missed candles for {coin_symbol} {timeframe}"
                )

            # Iterate through EVERY missed candle sequentially
            for _, row in missed_df.iterrows():
                curr_sma50 = row["sma50"]
                curr_sma200 = row["sma200"]

                # Skip NaN values
                if any(v != v for v in [curr_sma50, curr_sma200]):
                    prev_sma50 = curr_sma50
                    prev_sma200 = curr_sma200
                    continue

                # Detect crossover against previous state
                if prev_sma50 is not None and prev_sma200 is not None:
                    signal = detect_crossover(
                        coin=coin_symbol,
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

                # Advance previous state
                prev_sma50 = curr_sma50
                prev_sma200 = curr_sma200

            # Update processed candle to the latest closed candle
            last_row = missed_df.iloc[-1]
            await upsert_processed_candle(
                db=db,
                coin=coin_symbol,
                timeframe=timeframe,
                last_processed_candle=last_row["timestamp"],
                sma50=last_row["sma50"],
                sma200=last_row["sma200"],
            )

        except Exception as e:
            fix_result = await ai_fixer.attempt_fix(e, {"coin": coin_symbol, "timeframe": timeframe})
            if not fix_result["success"]:
                logger.error(f"Scan error {coin_symbol} {timeframe}: {e}")


async def run_scan():
    """Main scan loop. Scans all coins across all timeframes."""
    global _last_universe_refresh

    logger.info("Starting scan cycle...")

    async with async_session() as db:
        now = datetime.now(timezone.utc)
        if (
            _last_universe_refresh is None
            or (now - _last_universe_refresh).total_seconds()
            > settings.universe_refresh_hours * 3600
        ):
            coins = await get_universe(db)
            _last_universe_refresh = now
        else:
            coins = await get_universe(db)

    # Build scan tasks
    tasks = []
    for coin_data in coins:
        symbol = f"{coin_data['symbol']}USDT"
        for tf in settings.timeframes:
            tasks.append(scan_coin(symbol, tf))

    # Run scans with concurrency limit
    semaphore = asyncio.Semaphore(40)

    async def limited_scan(coro):
        async with semaphore:
            return await coro

    results = await asyncio.gather(
        *[limited_scan(t) for t in tasks],
        return_exceptions=True,
    )

    errors = [r for r in results if isinstance(r, Exception)]
    if errors:
        logger.warning(f"Scan cycle completed with {len(errors)} errors")

    from backend.api.routes import record_scan_health
    record_scan_health()

    logger.info(f"Scan cycle complete: {len(tasks)} tasks, {len(errors)} errors")
