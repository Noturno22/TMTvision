"""Performance metrics used by the WD-GANN scoreboard.

Pure functions over R-multiples / outcomes. No I/O, no DB — the scoreboard
(`validation/scoreboard.py`) decides where the numbers are stored.
"""

import math


def profit_factor(r_multiples) -> float:
    """Gross profit / gross loss, in R multiples.

    Returns `float("inf")` when there are wins and no losses, and `0.0`
    when there is nothing to measure.
    """
    gross_profit = sum(r for r in r_multiples if r > 0)
    gross_loss = -sum(r for r in r_multiples if r < 0)
    if gross_loss > 0:
        return gross_profit / gross_loss
    if gross_profit > 0:
        return float("inf")
    return 0.0


def win_rate(outcomes) -> float:
    """Hits / resolved (ignores `na`, which was never a real signal)."""
    resolved = [o for o in outcomes if o in ("hit", "miss")]
    if not resolved:
        return 0.0
    return sum(1 for o in resolved if o == "hit") / len(resolved)


def sharpe_ratio(r_multiples) -> float:
    """Mean / population standard deviation of the R multiples."""
    if len(r_multiples) < 2:
        return 0.0
    mean = sum(r_multiples) / len(r_multiples)
    variance = sum((r - mean) ** 2 for r in r_multiples) / len(r_multiples)
    std = math.sqrt(variance)
    if std == 0.0:
        return 0.0
    return mean / std
