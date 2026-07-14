import logging
import json
from sqlalchemy.ext.asyncio import AsyncSession
from backend.database.crud import insert_signal
from backend.scanner.crossover import CrossoverSignal
from backend.telegram.bot import send_alert

logger = logging.getLogger(__name__)


async def store_and_alert(
    db: AsyncSession,
    signal: CrossoverSignal,
) -> bool:
    """Store a signal, send Telegram alert, and broadcast to SSE clients."""
    inserted = await insert_signal(
        db=db,
        coin=signal.coin,
        timeframe=signal.timeframe,
        signal_type=signal.signal_type,
        price=signal.price,
        high=signal.high,
        sma50=signal.sma50,
        sma200=signal.sma200,
        cross_time=signal.cross_time,
    )
    if inserted:
        logger.info(
            f"Signal: {signal.signal_type} {signal.coin} {signal.timeframe} "
            f"@ {signal.price:.4f} ({signal.cross_time})"
        )
        # Broadcast to SSE clients instantly
        try:
            from backend.api.routes import broadcast_signal
            await broadcast_signal({
                "coin": signal.coin,
                "timeframe": signal.timeframe,
                "signal_type": signal.signal_type,
                "price": signal.price,
                "high": signal.high,
                "sma50": signal.sma50,
                "sma200": signal.sma200,
                "cross_time": signal.cross_time.isoformat(),
            })
        except Exception as e:
            logger.warning(f"SSE broadcast failed: {e}")
        # Send Telegram alert
        await send_alert(signal)
        return True
    return False
