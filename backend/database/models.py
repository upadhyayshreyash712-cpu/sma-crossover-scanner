from sqlalchemy import Column, Integer, String, Float, DateTime, UniqueConstraint, Index
from sqlalchemy.orm import DeclarativeBase
from datetime import datetime, timezone


class Base(DeclarativeBase):
    pass


class Signal(Base):
    __tablename__ = "signals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    coin = Column(String(20), nullable=False)
    timeframe = Column(String(5), nullable=False)
    signal_type = Column(String(4), nullable=False)  # BUY or SELL
    price = Column(Float, nullable=False)
    high = Column(Float, nullable=True)  # candle high for entry
    sma50 = Column(Float, nullable=False)
    sma200 = Column(Float, nullable=False)
    cross_time = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        UniqueConstraint("coin", "timeframe", "cross_time", name="uq_signal"),
        Index("ix_signals_coin", "coin"),
        Index("ix_signals_type", "signal_type"),
        Index("ix_signals_time", "cross_time"),
    )


class ProcessedCandle(Base):
    __tablename__ = "processed_candles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    coin = Column(String(20), nullable=False)
    timeframe = Column(String(5), nullable=False)
    last_processed_candle = Column(DateTime, nullable=False)
    last_scan_time = Column(DateTime, nullable=False)
    sma50 = Column(Float, nullable=True)
    sma200 = Column(Float, nullable=True)

    __table_args__ = (
        UniqueConstraint("coin", "timeframe", name="uq_processed"),
    )


class WatchlistCoin(Base):
    __tablename__ = "watchlist"

    id = Column(Integer, primary_key=True, autoincrement=True)
    coin_id = Column(String(50), nullable=False, unique=True)
    symbol = Column(String(20), nullable=False, unique=True)
    name = Column(String(100), nullable=False)
    market_cap_rank = Column(Integer, nullable=True)
    added_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
