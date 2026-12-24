from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_HERE = Path(__file__).resolve()
_ROOT = _HERE.parents[3]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.labels import N_LABEL_BARS, TOL_ATR_MULT
from VisionMap.python.market_data import load_mt5_csv

COLS = [
    "timestamp",
    "bar_index",
    "zone_id",
    "zone_kind",
    "touch_n",
    "bars_since_prev_touch",
    "origem",
    "touch_price",
    "close",
    "dist_atr",
    "atr14",
    "tol_atr",
    "wick_only",
    "label",
    "event_bar",
    "latency_bars",
    "reaction_atr",
    "touch_rejected_before",
    "touch_broken_before",
    "confluence_count",
    "diagonal_nearby",
    "session",
    "hour",
]


def load_rows(dataset: Path) -> pd.DataFrame:
    return pd.read_csv(dataset)


def build_catalog(rows: pd.DataFrame, m15: pd.DataFrame, since: str) -> pd.DataFrame:
    m15 = m15[m15.index >= pd.Timestamp(since)]
    close = m15["close"].to_numpy(dtype=float)
    high = m15["high"].to_numpy(dtype=float)
    low = m15["low"].to_numpy(dtype=float)
    n = len(close)

    touches = rows[rows["bars_since_touch"] == 0].copy()
    touches = touches.sort_values(["zone_id", "bar_index"])
    out = []
    counters: dict[str, int] = {}
    last_bar: dict[str, int] = {}

    for row in touches.itertuples(index=False):
        i = int(row.bar_index)
        zid = str(row.zone_id)
        gap = i - last_bar[zid] if zid in last_bar else 0
        if 0 < gap <= 1:
            continue
        counters[zid] = counters.get(zid, 0) + 1
        last_bar[zid] = i
        z = float(row.zone_price)
        atr = float(row.atr14)
        tol = TOL_ATR_MULT * atr
        prev = close[i - 1] if i > 0 else close[i]
        side = 1 if close[i] > z or (close[i] == z and prev >= z) else -1
        wick = bool(high[i] >= z - tol and low[i] <= z + tol
                    and abs(close[i] - z) > tol)
        label = str(row.label)
        ev = int(row.label_event_bar)
        j_hi = min(i + N_LABEL_BARS, n - 1)
        if label == "REJECT":
            move_up = side > 0
        elif label == "BREAK":
            move_up = side < 0
        else:
            move_up = False
        excursion = (float(np.max(high[i:j_hi + 1])) - z if move_up
                     else z - float(np.min(low[i:j_hi + 1])))
        excursion = max(0.0, excursion)
        out.append({
            "timestamp": str(row.timestamp),
            "bar_index": i,
            "zone_id": zid,
            "zone_kind": str(row.zone_kind),
            "touch_n": counters[zid],
            "bars_since_prev_touch": gap,
            "origem": "acima" if side > 0 else "abaixo",
            "touch_price": round(z, 4),
            "close": round(float(close[i]), 4),
            "dist_atr": round(float(row.dist_atr), 4),
            "atr14": round(atr, 4),
            "tol_atr": round(tol, 4),
            "wick_only": wick,
            "label": label,
            "event_bar": ev,
            "latency_bars": ev - i if ev >= 0 else -1,
            "reaction_atr": round(excursion / atr, 4) if atr > 0 else 0.0,
            "touch_rejected_before": round(
                float(row.touch_rejected_before), 4),
            "touch_broken_before": round(float(row.touch_broken_before), 4),
            "confluence_count": int(row.confluence_count),
            "diagonal_nearby": int(row.diagonal_nearby),
            "session": str(row.session),
            "hour": int(row.hour),
        })

    catalog = pd.DataFrame(out, columns=COLS)
    return catalog.sort_values(["bar_index", "zone_id"]).reset_index(drop=True)


def summarize(catalog: pd.DataFrame, dataset: pd.DataFrame) -> dict:
    diag = catalog[catalog["zone_kind"] == "diagonal"]
    resolved = diag[diag["label"] != "NONE"]
    return {
        "dataset_rows": int(len(dataset)),
        "touch_events_total": int(len(catalog)),
        "touch_events_diagonal": int(len(diag)),
        "touch_events_horizontal": int(len(catalog) - len(diag)),
        "diagonal_by_label": {
            k: int(v) for k, v in diag["label"].value_counts().items()
        },
        "diagonal_reaction_rate": (
            round(len(resolved) / len(diag), 4) if len(diag) else 0.0
        ),
        "diagonal_wick_only_rate": (
            round(float(diag["wick_only"].mean()), 4) if len(diag) else 0.0
        ),
        "diagonal_median_latency": {
            k: float(v["latency_bars"].median())
            for k, v in resolved.groupby("label")
        },
        "diagonal_median_reaction_atr": {
            k: round(float(v["reaction_atr"].median()), 4)
            for k, v in resolved.groupby("label")
        },
        "diagonal_by_zone": {
            k: int(v) for k, v in diag["zone_id"].value_counts().items()
        },
        "first_touch_vs_repeat_reject": {
            "first": round(float(
                diag[diag["touch_n"] == 1]["label"].eq("REJECT").mean()), 4),
            "repeat": round(float(
                diag[diag["touch_n"] > 1]["label"].eq("REJECT").mean()), 4),
        },
    }


def write_svg(catalog: pd.DataFrame, image: Path, target: Path) -> None:
    import struct

    head = image.read_bytes()[:24]
    width, height = struct.unpack(">II", head[16:24])
    a, b = -1.158512, 4131.7604
    x0, px_per_h1 = 141.7, 3.914
    t0 = pd.Timestamp("2026-11-10T00:00:00")
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">',
        f'<image href="{image.name}" width="{width}" height="{height}"/>',
    ]
    for row in catalog[catalog["zone_kind"] == "diagonal"].itertuples(
            index=False):
        t = pd.Timestamp(str(row.timestamp))
        x = x0 + (t - t0).total_seconds() / 3600.0 * px_per_h1
        y = (float(row.touch_price) - b) / a
        if not (0 <= x <= width and 0 <= y <= height):
            continue
        color = {"REJECT": "#00e676", "BREAK": "#ff5252",
                 "NONE": "#ffd740"}.get(row.label, "#ffffff")
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="none" '
            f'stroke="{color}" stroke-width="1.5"/>'
        )
    parts.append("</svg>")
    target.write_text("\n".join(parts), encoding="utf-8")


def write_audit_sample(catalog: pd.DataFrame, target: Path) -> None:
    diag = catalog[catalog["zone_kind"] == "diagonal"].reset_index(drop=True)
    if diag.empty:
        return
    idx = np.unique(np.linspace(0, len(diag) - 1, min(20, len(diag))).astype(int))
    a, b = -1.158512, 4131.7604
    x0, px_per_h1 = 141.7, 3.914
    t0 = pd.Timestamp("2026-11-10T00:00:00")
    rows = []
    for k in idx:
        row = diag.iloc[k]
        t = pd.Timestamp(str(row["timestamp"]))
        rows.append({
            "sample": len(rows) + 1,
            "timestamp": row["timestamp"],
            "zone_id": row["zone_id"],
            "label": row["label"],
            "x_px": round(x0 + (t - t0).total_seconds() / 3600.0
                          * px_per_h1, 1),
            "y_px": round((float(row["touch_price"]) - b) / a, 1),
        })
    pd.DataFrame(rows).to_csv(target, index=False)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", type=Path, default=_ROOT / "VisionMap"
                    / "python" / "datasets" / "aula_xuusd"
                    / "zone_dataset_20261218.csv")
    ap.add_argument("--m15", type=Path,
                    default=_ROOT / "dataset" / "XAUUSD_M15.csv")
    ap.add_argument("--image", type=Path, default=_HERE.parent
                    / "1. XUUSD h1 - O melhor exemplo e aula para se treinar "
                      "e mostar o quanto lucrativa is .png")
    ap.add_argument("--since", default="2026-10-20")
    ap.add_argument("--out", type=Path, default=_HERE.parent)
    args = ap.parse_args()

    rows = load_rows(args.dataset)
    m15 = load_mt5_csv(args.m15)
    catalog = build_catalog(rows, m15, args.since)
    summary = summarize(catalog, rows)
    args.out.mkdir(parents=True, exist_ok=True)
    catalog.to_csv(args.out / "touch_catalog.csv", index=False)
    (args.out / "touch_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    write_audit_sample(catalog, args.out / "audit_sample_20.csv")
    if args.image.exists():
        write_svg(catalog, args.image, args.out / "touch_overlay.svg")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
