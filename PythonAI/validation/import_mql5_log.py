"""Import BOOM verdict/outcome lines from the MT5 Journal into the scoreboard.

Contract (see also `MQL5/Logging/BOOM_VERDICT_LOG.md` and
`William/boom-alinhamento-wdgann.md` section 8):

    [BOOM-VERDICT]|<ts>|<mark>|<long|short>|<rr>
    [BOOM-OUTCOME]|<ts>|<mark>|<long|short>|<hit|miss|na>

Verdicts and outcomes are paired by (mark, direction) in the order they
appear. A verdict without a matching outcome is recorded as `na`.
"""

import csv
import re
from collections import defaultdict, deque
from pathlib import Path

from strategies.boom.verdict import TECHNIQUE, confidence_from_rr

VERDICT_RE = re.compile(
    r"\[BOOM-VERDICT\]\|([^|]+)\|(\d+)\|(long|short)\|([0-9]*\.?[0-9]+)"
)
OUTCOME_RE = re.compile(
    r"\[BOOM-OUTCOME\]\|([^|]+)\|(\d+)\|(long|short)\|(hit|miss|na)"
)

ASSET = "XAUUSD"
TIMEFRAME = "M5"

ROW_FIELDS = (
    "asset", "timeframe", "technique", "timestamp", "mark", "direction",
    "signal", "confidence", "postboom", "outcome", "rr", "pnl_r",
)


def parse_verdict(line: str):
    match = VERDICT_RE.search(line)
    if not match:
        return None
    rr = float(match.group(4))
    return {
        "timestamp": match.group(1).strip(),
        "mark": int(match.group(2)),
        "direction": match.group(3),
        "rr": rr,
        "confidence": confidence_from_rr(rr),
    }


def parse_outcome(line: str):
    match = OUTCOME_RE.search(line)
    if not match:
        return None
    return {
        "mark": int(match.group(2)),
        "direction": match.group(3),
        "outcome": match.group(4),
    }


def import_log(path) -> list:
    verdicts = []
    outcomes = defaultdict(deque)
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        verdict = parse_verdict(raw)
        if verdict is not None:
            verdicts.append(verdict)
            continue
        outcome = parse_outcome(raw)
        if outcome is not None:
            outcomes[(outcome["mark"], outcome["direction"])].append(outcome["outcome"])

    rows = []
    for verdict in verdicts:
        key = (verdict["mark"], verdict["direction"])
        pending = outcomes[key]
        outcome = pending.popleft() if pending else "na"
        pnl_r = ""
        if outcome == "hit":
            pnl_r = verdict["rr"]
        elif outcome == "miss":
            pnl_r = -1.0
        rows.append({
            "asset": ASSET,
            "timeframe": TIMEFRAME,
            "technique": TECHNIQUE,
            "timestamp": verdict["timestamp"],
            "mark": verdict["mark"],
            "direction": verdict["direction"],
            "signal": "bullish" if verdict["direction"] == "long" else "bearish",
            "confidence": verdict["confidence"],
            "postboom": True,
            "outcome": outcome,
            "rr": verdict["rr"],
            "pnl_r": pnl_r,
        })
    return rows


def write_rows(rows, path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(ROW_FIELDS))
        writer.writeheader()
        writer.writerows(rows)
