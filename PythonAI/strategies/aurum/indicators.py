import pandas as pd


def ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def atr(df: pd.DataFrame, period: int) -> pd.Series:
    high = df["high"]
    low = df["low"]
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()


def vwap_session(df: pd.DataFrame) -> pd.Series:
    tp = (df["high"] + df["low"] + df["close"]) / 3.0
    pv = tp * df["volume"]
    day = df.index.normalize()
    packed = pd.DataFrame({"pv": pv, "vol": df["volume"]}, index=df.index)
    grp = packed.groupby(day)
    cum_pv = grp["pv"].cumsum()
    cum_vol = grp["vol"].cumsum()
    return cum_pv / cum_vol.replace(0.0, pd.NA)