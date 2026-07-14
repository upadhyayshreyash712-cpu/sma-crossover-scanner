import pandas as pd


def compute_sma(df: pd.DataFrame, period: int) -> pd.Series:
    """Compute Simple Moving Average on the 'close' column."""
    return df["close"].rolling(window=period, min_periods=period).mean()


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add SMA50 and SMA200 columns to the dataframe."""
    df = df.copy()
    df["sma50"] = compute_sma(df, 50)
    df["sma200"] = compute_sma(df, 200)
    return df
