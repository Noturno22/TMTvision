"""BOOM verdict contract — the technique's output for WD-GANN governance.

Mirror of the `MasterVerdict` subset described in
`William/boom-alinhamento-wdgann.md` (section 3). Every signal the BOOM
technique emits is recorded, weighed and scored — including the
`no_signal` cases, because knowing when the technique did NOT fire
matters as much as knowing when it did.

All functions are pure so the scoreboard and the walk-forward can treat
them as deterministic building blocks (v2: calculation != judgement).
"""

from dataclasses import asdict, dataclass

TECHNIQUE = "boom_clock_marks"

RR_CONFIDENCE_CAP = 3.0


@dataclass
class BoomVerdict:
    asset: str
    timeframe: str
    technique: str
    timestamp: str
    mark: int
    direction: str
    signal: str
    confidence: float
    postboom: bool

    def to_row(self) -> dict:
        """Flat dict (snake_case) ready for CSV / DB insert."""
        return asdict(self)


def confidence_from_rr(rr: float) -> float:
    """Deterministic confidence derived from risk:reward, clamped to [0, 1].

    No LLM is ever involved in this value (v2 section 1: separate
    calculation from judgement). A 3:1 setup is treated as fully confident.
    """
    if rr is None or rr <= 0.0:
        return 0.0
    return min(rr / RR_CONFIDENCE_CAP, 1.0)


def outcome_of(direction, entry, sl, tp, highs, lows) -> str:
    """Classify the post-boom outcome as 'hit' / 'miss' / 'na'.

    Bars are walked chronologically. When both levels are touched inside the
    same bar we assume the worst case (stop-loss first) — the scoreboard must
    never overstate an edge.
    """
    if direction not in ("long", "short"):
        return "na"
    if entry <= 0.0 or sl <= 0.0 or tp <= 0.0:
        return "na"
    if not highs or not lows or len(highs) != len(lows):
        return "na"

    for high, low in zip(highs, lows):
        if direction == "long":
            if low <= sl:
                return "miss"
            if high >= tp:
                return "hit"
        else:
            if high >= sl:
                return "miss"
            if low <= tp:
                return "hit"
    return "na"
