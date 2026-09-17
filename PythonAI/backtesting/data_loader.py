import numpy as np
import pandas as pd


def load_mt5_csv(path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [str(c).lower().strip() for c in df.columns]

    parsed = pd.Series(dtype="datetime64[ns]")
    drop = []
    if "date" in df.columns and "time" in df.columns:
        dts = df["date"].astype(str) + " " + df["time"].astype(str)
        parsed = pd.to_datetime(dts, format="%Y.%m.%d %H:%M", errors="coerce")
        if parsed.isna().any():
            parsed = pd.to_datetime(dts, errors="coerce")
        drop = ["date", "time"]
    else:
        for c in df.columns:
            candidate = pd.to_datetime(df[c], errors="coerce")
            if candidate.notna().mean() > 0.9:
                parsed, drop = candidate, [c]
                break
        if not drop:
            raise ValueError(f"no datetime column found in {path}; columns={list(df.columns)}")

    df = df.drop(columns=drop)
    if "vol" in df.columns and "volume" not in df.columns:
        df = df.rename(columns={"vol": "volume"})
    keep = ["open", "high", "low", "close", "volume"]
    df = df[[c for c in keep if c in df.columns]].copy()
    if "volume" not in df.columns:
        df["volume"] = np.nan
    df.index = pd.DatetimeIndex(parsed).rename(None)
    return df.sort_index()


def synthetic_ohlc(
    start: str = "2024-01-01 00:00",
    bars: int = 1000,
    frequency: str = "5min",
    trend: float = 0.0002,
    vol: float = 0.0008,
    seed: int = 1,
    base: float = 2000.0,
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = base
    rows = []
    for step in range(bars):
        shock = trend + rng.normal(0.0, vol)
        o = close
        c = close * (1.0 + shock)
        hi = max(o, c) * (1.0 + abs(rng.normal(0.0, vol * 0.5)))
        lo = min(o, c) * (1.0 - abs(rng.normal(0.0, vol * 0.5)))
        rows.append((o, hi, lo, c, 100.0))
        close = c
    index = pd.date_range(start, periods=bars, freq=frequency)
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=index)
    return df