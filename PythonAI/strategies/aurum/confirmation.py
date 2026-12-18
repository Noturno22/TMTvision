import pandas as pd
from dataclasses import dataclass

from strategies.aurum.structure import Zone


@dataclass
class SignalCandidate:
    direction: str
    entry_time: pd.Timestamp
    entry_price: float


MOMENTUM_BARS = 3
MIN_BARS = 7


def _is_pin(bar, direction: str) -> bool:
    o, h, l, c = bar["open"], bar["high"], bar["low"], bar["close"]
    rng = h - l
    if rng <= 0:
        return False
    body = abs(c - o)
    uw = h - max(o, c)
    lw = min(o, c) - l
    mid = (h + l) / 2
    if direction == "long":
        return lw >= 2 * uw and body < 0.5 * rng and c > mid
    return uw >= 2 * lw and body < 0.5 * rng and c < mid


def _is_engulfing(df: pd.DataFrame, direction: str) -> bool:
    last = df.iloc[-1]
    prev = df.iloc[-2]
    if direction == "long":
        return (
            last["close"] > last["open"]
            and prev["close"] < prev["open"]
            and last["open"] <= prev["close"]
            and last["close"] >= prev["open"]
            and last["low"] > prev["low"]
        )
    return (
        last["close"] < last["open"]
        and prev["close"] > prev["open"]
        and last["open"] >= prev["close"]
        and last["close"] <= prev["open"]
        and last["high"] < prev["high"]
    )


def _in_zone(bar, zone: Zone) -> bool:
    return bar["low"] <= zone.top and bar["high"] >= zone.bottom


def confirm_signal(df: pd.DataFrame, zone: Zone, mom_ratio: float = 0.6):
    if len(df) < MIN_BARS:
        return None
    last = df.iloc[-1]
    if any(_in_zone(b, zone) for _, b in df.iloc[-3:].iterrows()) is False:
        return None
    mom_last = abs(last["close"] - df.iloc[-4]["close"])
    mom_prev = abs(df.iloc[-4]["close"] - df.iloc[-7]["close"])
    if mom_prev <= 0 or mom_last >= mom_ratio * mom_prev:
        return None
    direction = "long" if zone.direction == "bull" else "short"
    if not (_is_pin(last, direction) or _is_engulfing(df.iloc[-2:], direction)):
        return None
    return SignalCandidate(
        direction=direction,
        entry_time=df.index[-1] + pd.Timedelta(minutes=5),
        entry_price=float(last["close"]),
    )