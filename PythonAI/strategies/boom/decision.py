"""BOOM decision helpers — indicators and pure decision primitives.

Mirror of the MQL5 helpers inside MQL5/Engines/BoomManager.mqh and the
CLOCK.md-based BOOM strategy. All functions are pure so they can be
unit-tested and ported 1:1 to MQL5.
"""


from enum import Enum


class BoomAction(Enum):
    WAIT = "wait"
    CONTINUE = "continue"
    RETREAT = "retreat"


def rsi(closes, period=14) -> float:
    """Wilder RSI evaluated at the end of `closes` (chronological)."""
    if len(closes) < period + 1:
        return 50.0
    avg_gain = 0.0
    avg_loss = 0.0
    for i in range(1, period + 1):
        delta = closes[i] - closes[i - 1]
        if delta > 0:
            avg_gain += delta
        else:
            avg_loss -= delta
    avg_gain /= period
    avg_loss /= period
    for i in range(period + 1, len(closes)):
        delta = closes[i] - closes[i - 1]
        gain = delta if delta > 0 else 0.0
        loss = -delta if delta < 0 else 0.0
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
    if avg_loss == 0.0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def ema(closes, period) -> float:
    """EMA of `closes` (chronological), seeded with SMA of first `period`."""
    if len(closes) < period:
        return float(closes[-1])
    alpha = 2.0 / (period + 1.0)
    ema_val = sum(closes[:period]) / period
    for c in closes[period:]:
        ema_val = alpha * c + (1.0 - alpha) * ema_val
    return ema_val


def fvg_mitigated(lows, highs, zone_bottom, zone_top, direction: str) -> bool:
    """True when any bar traded across the full FVG gap (opposite side)."""
    if direction == "long":
        return any(lo <= zone_bottom for lo in lows)
    return any(hi >= zone_top for hi in highs)


def weighted_avg(entries, lots) -> float:
    """Volume-weighted average entry price of the series."""
    return sum(e * l for e, l in zip(entries, lots)) / sum(lots)


def decide(direction, mitigated, rsi14, ema9, ema21, ema50, ema210, close) -> BoomAction:
    """Post-boom decision: CONTINUE / RETREAT / WAIT.

    long:  CONTINUE when not mitigated and rsi14>=50 and close>ema9 and
           close>ema21 and ema50>ema210; RETREAT when mitigated and rsi14<50
           and close<ema9; else WAIT.
    short: CONTINUE when not mitigated and rsi14<=50 and close<ema9 and
           close<ema21 and ema50<ema210; RETREAT when mitigated and rsi14>50
           and close>ema9; else WAIT.
    """
    if direction == "long":
        if (not mitigated and rsi14 >= 50.0 and close > ema9
                and close > ema21 and ema50 > ema210):
            return BoomAction.CONTINUE
        if mitigated and rsi14 < 50.0 and close < ema9:
            return BoomAction.RETREAT
    else:
        if (not mitigated and rsi14 <= 50.0 and close < ema9
                and close < ema21 and ema50 < ema210):
            return BoomAction.CONTINUE
        if mitigated and rsi14 > 50.0 and close > ema9:
            return BoomAction.RETREAT
    return BoomAction.WAIT
