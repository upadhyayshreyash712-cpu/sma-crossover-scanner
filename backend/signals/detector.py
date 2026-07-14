from backend.scanner.crossover import detect_crossover, CrossoverSignal
from typing import Optional


def detect_signals_from_candles(
    coin: str,
    timeframe: str,
    sma50_series,
    sma200_series,
    close_series,
    timestamps,
) -> list[CrossoverSignal]:
    """
    Scan a full series of candles for crossovers.
    Returns list of all crossover signals found.
    """
    signals = []
    for i in range(1, len(sma50_series)):
        prev_sma50 = sma50_series.iloc[i - 1] if sma50_series.iloc[i - 1] == sma50_series.iloc[i - 1] else None
        prev_sma200 = sma200_series.iloc[i - 1] if sma200_series.iloc[i - 1] == sma200_series.iloc[i - 1] else None
        curr_sma50 = sma50_series.iloc[i] if sma50_series.iloc[i] == sma50_series.iloc[i] else None
        curr_sma200 = sma200_series.iloc[i] if sma200_series.iloc[i] == sma200_series.iloc[i] else None

        signal = detect_crossover(
            coin=coin,
            timeframe=timeframe,
            prev_sma50=prev_sma50,
            prev_sma200=prev_sma200,
            curr_sma50=curr_sma50,
            curr_sma200=curr_sma200,
            curr_close=float(close_series.iloc[i]),
            curr_timestamp=timestamps.iloc[i],
        )
        if signal:
            signals.append(signal)
    return signals


def detect_latest_crossover(
    coin: str,
    timeframe: str,
    sma50_series,
    sma200_series,
    close_series,
    timestamps,
) -> Optional[CrossoverSignal]:
    """Detect if the most recent closed candle produced a crossover."""
    if len(sma50_series) < 2:
        return None

    i = len(sma50_series) - 1
    i_prev = i - 1

    prev_sma50 = sma50_series.iloc[i_prev]
    prev_sma200 = sma200_series.iloc[i_prev]
    curr_sma50 = sma50_series.iloc[i]
    curr_sma200 = sma200_series.iloc[i]

    # Skip if NaN
    if any(v != v for v in [prev_sma50, prev_sma200, curr_sma50, curr_sma200]):
        return None

    return detect_crossover(
        coin=coin,
        timeframe=timeframe,
        prev_sma50=prev_sma50,
        prev_sma200=prev_sma200,
        curr_sma50=curr_sma50,
        curr_sma200=curr_sma200,
        curr_close=float(close_series.iloc[i]),
        curr_timestamp=timestamps.iloc[i],
    )
