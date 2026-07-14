import asyncio
import json
import os
from datetime import datetime, timezone
from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from backend.database.engine import async_session
from backend.database.crud import get_signals, get_signal_count, get_watchlist
from backend.config import settings

router = APIRouter(prefix="/api")

# SSE connection manager
_sse_clients: list[asyncio.Queue] = []


async def broadcast_signal(signal_data: dict):
    """Broadcast a new signal to all SSE clients."""
    msg = json.dumps(signal_data)
    dead = []
    for queue in _sse_clients:
        try:
            queue.put_nowait(msg)
        except asyncio.QueueFull:
            dead.append(queue)
    for q in dead:
        _sse_clients.remove(q)


@router.get("/signals")
async def list_signals(
    coin: str = Query(None),
    timeframe: str = Query(None),
    signal_type: str = Query(None),
    limit: int = Query(100, ge=1, le=500),
):
    async with async_session() as db:
        signals = await get_signals(db, coin, timeframe, signal_type, limit)
        return [
            {
                "id": s.id,
                "coin": s.coin,
                "timeframe": s.timeframe,
                "signal_type": s.signal_type,
                "price": s.price,
                "high": s.high,
                "sma50": s.sma50,
                "sma200": s.sma200,
                "cross_time": s.cross_time.isoformat(),
                "created_at": s.created_at.isoformat(),
            }
            for s in signals
        ]


@router.get("/signals/stream")
async def signal_stream(request: Request):
    queue: asyncio.Queue = asyncio.Queue(maxsize=100)
    _sse_clients.append(queue)

    async def event_generator():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=30)
                    yield f"data: {msg}\n\n"
                except asyncio.TimeoutError:
                    yield f": keepalive\n\n"
        finally:
            if queue in _sse_clients:
                _sse_clients.remove(queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/watchlist")
async def list_watchlist():
    async with async_session() as db:
        coins = await get_watchlist(db)
        return [
            {
                "symbol": c.symbol,
                "name": c.name,
                "market_cap_rank": c.market_cap_rank,
            }
            for c in coins
        ]


@router.get("/stats")
async def get_stats():
    async with async_session() as db:
        counts = await get_signal_count(db)
        return counts


@router.get("/config")
async def get_config():
    return {
        "timeframes": settings.timeframes,
        "scan_interval": settings.scan_interval_seconds,
        "exchange_priority": settings.exchange_priority,
    }


class TelegramSettings(BaseModel):
    bot_token: str
    chat_id: str


@router.get("/settings/telegram")
async def get_telegram_settings():
    return {
        "bot_token": settings.telegram_bot_token,
        "chat_id": settings.telegram_chat_id,
        "configured": bool(settings.telegram_bot_token and settings.telegram_chat_id),
    }


@router.post("/settings/telegram")
async def save_telegram_settings(data: TelegramSettings):
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env")
    lines = []
    if os.path.exists(env_path):
        with open(env_path) as f:
            lines = f.readlines()

    updated = {"TELEGRAM_BOT_TOKEN": False, "TELEGRAM_CHAT_ID": False}
    new_lines = []
    for line in lines:
        if line.startswith("TELEGRAM_BOT_TOKEN="):
            new_lines.append(f"TELEGRAM_BOT_TOKEN={data.bot_token}\n")
            updated["TELEGRAM_BOT_TOKEN"] = True
        elif line.startswith("TELEGRAM_CHAT_ID="):
            new_lines.append(f"TELEGRAM_CHAT_ID={data.chat_id}\n")
            updated["TELEGRAM_CHAT_ID"] = True
        else:
            new_lines.append(line)

    if not updated["TELEGRAM_BOT_TOKEN"]:
        new_lines.append(f"TELEGRAM_BOT_TOKEN={data.bot_token}\n")
    if not updated["TELEGRAM_CHAT_ID"]:
        new_lines.append(f"TELEGRAM_CHAT_ID={data.chat_id}\n")

    with open(env_path, "w") as f:
        f.writelines(new_lines)

    settings.telegram_bot_token = data.bot_token
    settings.telegram_chat_id = data.chat_id

    from backend.telegram.bot import _get_telegram_bot, send_startup_message
    global _alert_bot
    from backend.telegram import bot as tg_bot
    tg_bot._alert_bot = None
    _get_telegram_bot = tg_bot._get_telegram_bot

    test_ok = await send_startup_message()

    return {
        "success": True,
        "test_sent": test_ok,
    }


_scan_health = {
    "last_scan_time": None,
    "errors_fixed": 0,
    "recent_errors": [],
}


def record_scan_health():
    _scan_health["last_scan_time"] = datetime.now(timezone.utc).isoformat()


def record_error_fixed(error_msg: str, fix_msg: str):
    _scan_health["errors_fixed"] += 1
    _scan_health["recent_errors"].insert(0, {
        "time": datetime.now(timezone.utc).strftime("%I:%M:%S %p UTC"),
        "error": error_msg,
        "fix": fix_msg,
    })
    _scan_health["recent_errors"] = _scan_health["recent_errors"][:20]


@router.get("/health")
async def get_health():
    return {
        "scanner": "running",
        "telegram_configured": bool(settings.telegram_bot_token and settings.telegram_chat_id),
        "last_scan": _scan_health["last_scan_time"],
        "errors_fixed": _scan_health["errors_fixed"],
        "recent_errors": _scan_health["recent_errors"],
    }


_scan_running = False


@router.post("/scan")
async def trigger_manual_scan():
    global _scan_running
    if _scan_running:
        return {"status": "already_running"}

    _scan_running = True

    async def run_and_unlock():
        global _scan_running
        try:
            from backend.scanner.engine import run_scan
            await run_scan()
        finally:
            _scan_running = False

    asyncio.create_task(run_and_unlock())
    return {"status": "started"}


@router.get("/scan/status")
async def scan_status():
    return {"running": _scan_running}


class AddCoinRequest(BaseModel):
    symbol: str


@router.post("/watchlist/add")
async def add_coin_to_watchlist(data: AddCoinRequest):
    symbol = data.symbol.upper().replace("USDT", "").strip()
    if not symbol:
        return {"success": False, "error": "Invalid symbol"}

    async with async_session() as db:
        from sqlalchemy import select
        from backend.database.models import WatchlistCoin

        existing = await db.execute(
            select(WatchlistCoin).where(WatchlistCoin.symbol == symbol)
        )
        if existing.scalar_one_or_none():
            return {"success": False, "error": "Already in watchlist"}

        coin = WatchlistCoin(
            coin_id=symbol.lower(),
            symbol=symbol,
            name=symbol,
            market_cap_rank=999,
        )
        db.add(coin)
        await db.commit()

        from backend.scanner.universe import refresh_universe
        await refresh_universe(db)

        return {"success": True, "symbol": symbol}


@router.delete("/watchlist/{symbol}")
async def remove_coin_from_watchlist(symbol: str):
    symbol = symbol.upper().replace("USDT", "").strip()

    async with async_session() as db:
        from sqlalchemy import select, delete
        from backend.database.models import WatchlistCoin

        result = await db.execute(
            delete(WatchlistCoin).where(WatchlistCoin.symbol == symbol)
        )
        await db.commit()

        return {"success": result.rowcount > 0, "symbol": symbol}
