from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class CrossoverSignal:
    coin: str
    timeframe: str
    signal_type: str  # "BUY" or "SELL"
    price: float
    high: float  # candle high for entry
    sma50: float
    sma200: float
    cross_time: datetime


def detect_crossover(
    coin: str,
    timeframe: str,
    prev_sma50: float,
    prev_sma200: float,
    curr_sma50: float,
    curr_sma200: float,
    curr_close: float,
    curr_high: float,
    curr_timestamp: datetime,
) -> Optional[CrossoverSignal]:
    """
    Detect SMA50/SMA200 crossover between two consecutive closed candles.

    BUY (Golden Cross): prev SMA50 < SMA200 AND curr SMA50 > SMA200
    SELL (Death Cross):  prev SMA50 > SMA200 AND curr SMA50 < SMA200

    Returns CrossoverSignal or None.
    """
    if None in (prev_sma50, prev_sma200, curr_sma50, curr_sma200):
        return None

    # Golden Cross
    if prev_sma50 < prev_sma200 and curr_sma50 > curr_sma200:
        return CrossoverSignal(
            coin=coin,
            timeframe=timeframe,
            signal_type="BUY",
            price=curr_close,
            high=curr_high,
            sma50=curr_sma50,
            sma200=curr_sma200,
            cross_time=curr_timestamp,
        )

    # Death Cross
    if prev_sma50 > prev_sma200 and curr_sma50 < curr_sma200:
        return CrossoverSignal(
            coin=coin,
            timeframe=timeframe,
            signal_type="SELL",
            price=curr_close,
            high=curr_high,
            sma50=curr_sma50,
            sma200=curr_sma200,
            cross_time=curr_timestamp,
        )

    return None
