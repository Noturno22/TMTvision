import pandas as pd
from dataclasses import dataclass

PIVOT_LEFT = 2
PIVOT_RIGHT = 2
MAX_ZONE_AGE_BARS = 48


@dataclass
class Zone:
    direction: str
    bottom: float
    top: float
    sl_level: float
    created: pd.Timestamp
    age: int = 1


@dataclass
class Sweep:
    time: pd.Timestamp
    side: str
    level: float


def _pivots(df: pd.DataFrame):
    n = len(df)
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    times = df.index.to_numpy()
    p_high = []
    p_low = []
    for i in range(PIVOT_LEFT, n - PIVOT_RIGHT):
        hi = float(highs[i])
        lo = float(lows[i])
        if hi == max(highs[i - PIVOT_LEFT : i + PIVOT_RIGHT + 1]) and highs[i - 1] < hi and highs[i + 1] < hi:
            p_high.append((times[i], hi, i))
        if lo == min(lows[i - PIVOT_LEFT : i + PIVOT_RIGHT + 1]) and lows[i - 1] > lo and lows[i + 1] > lo:
            p_low.append((times[i], lo, i))
    return p_high, p_low


def find_sweeps(df: pd.DataFrame, lookback: int = 20) -> list:
    n = len(df)
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    closes = df["close"].to_numpy()
    p_high, p_low = _pivots(df)
    min_pos = n - lookback
    res = []
    for time_ts, level, pos in p_high:
        if pos < min_pos:
            continue
        for j in range(pos + 1, n):
            if highs[j] > level and closes[j] < level:
                res.append(Sweep(df.index[j], "high", level))
                break
    for time_ts, level, pos in p_low:
        if pos < min_pos:
            continue
        for j in range(pos + 1, n):
            if lows[j] < level and closes[j] > level:
                res.append(Sweep(df.index[j], "low", level))
                break
    return res


def bos_breaks(df: pd.DataFrame, direction: str, lookback: int = 20) -> list:
    n = len(df)
    closes = df["close"].to_numpy()
    p_high, p_low = _pivots(df)
    min_pos = n - lookback
    res = []
    if direction == "bull":
        for _time_ts, level, pos in reversed(p_high):
            if pos < min_pos:
                continue
            k = pos + 1
            while k < n and closes[k] <= level:
                k += 1
            if k < n:
                res.append((df.index[k], level))
                break
    else:
        for _time_ts, level, pos in reversed(p_low):
            if pos < min_pos:
                continue
            k = pos + 1
            while k < n and closes[k] >= level:
                k += 1
            if k < n:
                res.append((df.index[k], level))
                break
    return res


def find_fvgs(df: pd.DataFrame) -> list:
    n = len(df)
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    zones = []
    for i in range(n - 2):
        if lows[i + 2] > highs[i]:
            gap = lows[i + 2] - highs[i]
            zl = min(lows[i], lows[i + 1], lows[i + 2]) - gap
            zones.append(
                Zone(
                    direction="bull",
                    bottom=float(highs[i]),
                    top=float(lows[i + 2]),
                    sl_level=float(zl),
                    created=df.index[i + 2] + pd.Timedelta(minutes=15),
                )
            )
        elif highs[i + 2] < lows[i]:
            gap = lows[i] - highs[i + 2]
            zl = max(highs[i], highs[i + 1], highs[i + 2]) + gap
            zones.append(
                Zone(
                    direction="bear",
                    bottom=float(highs[i + 2]),
                    top=float(lows[i]),
                    sl_level=float(zl),
                    created=df.index[i + 2] + pd.Timedelta(minutes=15),
                )
            )
    return zones


def choose_zone(zones: list, direction: str, prev_close: float, now=None, max_age_bars: int = MAX_ZONE_AGE_BARS):
    valid = []
    span = pd.Timedelta(minutes=15 * max_age_bars)
    for z in zones:
        if z.direction != direction:
            continue
        if now is not None:
            if z.created > now:
                continue
            if now - z.created > span:
                continue
        valid.append(z)
    if not valid:
        return None

    def dist(z):
        if z.bottom <= prev_close <= z.top:
            return 0.0
        return min(abs(prev_close - z.bottom), abs(prev_close - z.top))

    return min(valid, key=dist)