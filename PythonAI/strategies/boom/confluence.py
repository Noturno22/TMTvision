"""Post-boom entry filter — confluence signals (Python mirror)."""
import pandas as pd

from strategies.aurum.structure import find_sweeps

DETECT_BARS = 40  # tail bars searched for pivots + sweep; event time decides window


def sweep_recent(df: pd.DataFrame, now, lookback_minutes: int = 15) -> bool:
    """True if a liquidity sweep event occurred within [now - lookback, now] on M5.

    Detection runs over a generous 40-bar tail so pivots near the window edge
    survive slicing; the *event* timestamp (not the pivot) decides the window.
    """
    if df.empty:
        return False
    span = pd.Timedelta(minutes=lookback_minutes)
    sweeps = find_sweeps(df.iloc[-DETECT_BARS:], lookback=DETECT_BARS)
    return any((now - s.time) <= span for s in sweeps)


_POC_BUCKET = 0.25  # price bucket width in session $


def _poc_from_df(df: pd.DataFrame) -> float:
    if "volume" not in df.columns or df["volume"].sum() <= 0:
        return float("nan")
    buckets = {}
    for lo, hi, vol in zip(df["high"], df["low"], df["volume"]):
        mid = (hi + lo) / 2.0
        b = round(mid / _POC_BUCKET)
        buckets[b] = buckets.get(b, 0.0) + float(vol)
    if not buckets:
        return float("nan")
    return max(buckets, key=buckets.get) * _POC_BUCKET


def poc_mitigated(df: pd.DataFrame, now) -> str:
    """'long' if price closed above session POC, 'short' below, None otherwise."""
    if df.empty:
        return None
    day = pd.Timestamp(now).normalize()
    session = df[df.index >= day] if (df.index >= day).any() else df
    poc = _poc_from_df(session)
    if pd.isna(poc):
        return None
    close = session.iloc[-1]["close"]
    if close > poc:
        return "long"
    if close < poc:
        return "short"
    return None


def _atr5(df: pd.DataFrame) -> float:
    if len(df) < 6:
        return 0.0
    trs = []
    prev_close = df["close"].iloc[0]
    for i in range(1, len(df)):
        h, l, c = df["high"].iloc[i], df["low"].iloc[i], df["close"].iloc[i]
        prevc = df["close"].iloc[i - 1]
        trs.append(max(h - l, abs(h - prevc), abs(l - prevc)))
    if len(trs) >= 5:
        return float(sum(trs[:5])) / 5.0
    return float(sum(trs)) / max(1, len(trs))


def volatility_moment(df: pd.DataFrame, now, expansion_mult: float = 1.5) -> str:
    """'long'/'short' if last bar range >= mult * pre-boom ATR5."""
    if len(df) < 7:
        return None
    atr5 = _atr5(df.iloc[-7:-1])
    if atr5 <= 0.0:
        return None
    last, boom = df.iloc[-1], df.iloc[-2]
    rng = last["high"] - last["low"]
    if rng < expansion_mult * atr5:
        return None
    mid = (boom["high"] + boom["low"]) / 2.0
    return "long" if last["close"] > mid else "short"