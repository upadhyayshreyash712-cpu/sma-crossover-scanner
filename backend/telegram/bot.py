import logging
from datetime import timezone
from backend.config import settings

logger = logging.getLogger(__name__)

_alert_bot = None


def _get_telegram_bot():
    global _alert_bot
    if _alert_bot is None and settings.telegram_bot_token:
        try:
            from telegram import Bot
            _alert_bot = Bot(token=settings.telegram_bot_token)
        except Exception as e:
            logger.error(f"Failed to init Telegram bot: {e}")
    return _alert_bot


def format_time_12h(dt) -> str:
    utc_dt = dt.astimezone(timezone.utc)
    return utc_dt.strftime("%I:%M:%S %p UTC")


def format_alert_message(signal) -> str:
    crossover = "Golden" if signal.signal_type == "BUY" else "Death"
    entry = signal.high
    sl = entry * 0.98 if signal.signal_type == "BUY" else entry * 1.02
    tp = entry * 1.05 if signal.signal_type == "BUY" else entry * 0.95
    trailing_sl = entry * 0.001

    return (
        f"Crossover : {crossover}\n"
        f"Asset : {signal.coin.replace('USDT', '')}\n"
        f"Time frame : {signal.timeframe.upper()}\n"
        f"Entry : {entry:.4f} (Candles high on crossover)\n"
        f"Sl - 2% : {sl:.4f}\n"
        f"Tp - 5% : {tp:.4f}\n"
        f"Trailing SL - 0.1% : {trailing_sl:.4f}\n"
        f"Time : {format_time_12h(signal.cross_time)}"
    )


async def send_alert(signal) -> bool:
    bot = _get_telegram_bot()
    if not bot or not settings.telegram_chat_id:
        return False

    try:
        message = format_alert_message(signal)
        await bot.send_message(
            chat_id=settings.telegram_chat_id,
            text=message,
        )
        logger.info(f"Telegram alert sent: {signal.signal_type} {signal.coin}")
        return True
    except Exception as e:
        logger.error(f"Telegram alert failed: {e}")
        return False


async def send_startup_message() -> bool:
    bot = _get_telegram_bot()
    if not bot or not settings.telegram_chat_id:
        logger.info("Telegram not configured, skipping startup message")
        return False

    try:
        from backend.config import settings as cfg
        timeframes = ", ".join(t.upper() for t in cfg.timeframes)
        exchanges = ", ".join(cfg.exchange_priority)
        message = (
            "SMA Crossover Scanner Started\n\n"
            f"Monitoring: Top 50 Cryptos\n"
            f"Timeframes: {timeframes}\n"
            f"Exchanges: {exchanges}\n"
            f"Scan Interval: {cfg.scan_interval_seconds}s\n"
            f"Running: 24/7\n\n"
            f"Alert Format:\n"
            f"Crossover type\n"
            f"Asset\n"
            f"Timeframe\n"
            f"Entry (candle high)\n"
            f"SL - 2%\n"
            f"TP - 5%\n"
            f"Trailing SL - 0.1%"
        )
        await bot.send_message(
            chat_id=settings.telegram_chat_id,
            text=message,
        )
        logger.info("Telegram startup message sent")
        return True
    except Exception as e:
        logger.error(f"Telegram startup message failed: {e}")
        return False
