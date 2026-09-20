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