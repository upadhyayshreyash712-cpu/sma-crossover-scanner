import pandas as pd
from datetime import datetime
from backend.exchanges.manager import exchange_manager
from backend.scanner.indicators import compute_indicators
from backend.scanner.crossover import detect_crossover


async def run_backtest(
    symbol: str,
    timeframe: str,
    limit: int = 1000,
) -> dict:
    """Run backtest on historical data. Returns all crossover signals."""
    df = await exchange_manager.fetch_candles(symbol, timeframe, limit)
    if df is None or df.empty:
        return {"error": "No data available"}

    df = compute_indicators(df)

    signals = []
    for i in range(1, len(df)):
        prev_sma50 = df["sma50"].iloc[i - 1]
        prev_sma200 = df["sma200"].iloc[i - 1]
        curr_sma50 = df["sma50"].iloc[i]
        curr_sma200 = df["sma200"].iloc[i]

        if any(v != v for v in [prev_sma50, prev_sma200, curr_sma50, curr_sma200]):
            continue

        signal = detect_crossover(
            coin=symbol,
            timeframe=timeframe,
            prev_sma50=prev_sma50,
            prev_sma200=prev_sma200,
            curr_sma50=curr_sma50,
            curr_sma200=curr_sma200,
            curr_close=float(df["close"].iloc[i]),
            curr_high=float(df["high"].iloc[i]),
            curr_timestamp=df["timestamp"].iloc[i],
        )
        if signal:
            signals.append(
                {
                    "signal_type": signal.signal_type,
                    "price": signal.price,
                    "high": signal.high,
                    "sma50": signal.sma50,
                    "sma200": signal.sma200,
                    "cross_time": signal.cross_time.isoformat(),
                }
            )

    # Compute equity curve (simple: start with $1000, go long on BUY, close on SELL)
    equity = 1000.0
    position = None
    equity_curve = [{"time": df["timestamp"].iloc[0].isoformat(), "equity": equity}]

    signal_idx = 0
    for i in range(len(df)):
        ts = df["timestamp"].iloc[i]
        price = float(df["close"].iloc[i])

        if signal_idx < len(signals) and signals[signal_idx]["cross_time"] == ts.isoformat():
            sig = signals[signal_idx]
            if sig["signal_type"] == "BUY" and position is None:
                position = equity / price
                equity = 0
            elif sig["signal_type"] == "SELL" and position is not None:
                equity = position * price
                position = None
            signal_idx += 1

        current_equity = equity if position is None else position * price
        equity_curve.append({"time": ts.isoformat(), "equity": current_equity})

    golden = sum(1 for s in signals if s["signal_type"] == "BUY")
    death = sum(1 for s in signals if s["signal_type"] == "SELL")

    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "total_candles": len(df),
        "total_signals": len(signals),
        "golden_crosses": golden,
        "death_crosses": death,
        "signals": signals,
        "equity_curve": equity_curve,
    }
