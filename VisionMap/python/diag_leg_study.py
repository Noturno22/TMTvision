"""Estudo das pernas apos reacao em diagonais (D34).

Para cada episodio de toque em diagonal (touch_audit.iter_touches), mede
MFE/MAE/retorno em ATR nas N barras seguintes, no lado da reacao
(REJECT = segura a linha; BREAK = rompe) e segmenta por conf_score.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.diag_confluence import confluence_score
from VisionMap.python.feature_builder import FeatureBuilder
from VisionMap.python.labels import LABEL_BREAK, LABEL_NONE, LABEL_REJECT
from VisionMap.python.market_data import atr as atr_series
from VisionMap.python.touch_audit import iter_touches
from VisionMap.python.zone_sources import build_source
from VisionMap.python.zone_walker import _load_ohlcv

COLUMNS = [
    "timestamp", "bar_index", "zone_id", "label", "direcao", "conf_score",
    "rsi_ok", "fvd_ok", "poc_ok", "sweep_ok", "horizon", "mfe_atr", "mae_atr",
    "ret_atr", "mfe_bar", "mae_bar",
]


def _direcao(label: str, side: float) -> int:
    if label == LABEL_REJECT:
        return 1 if side > 0 else -1
    if label == LABEL_BREAK:
        return 1 if side < 0 else -1
    return 0


def _leg_metrics(close: np.ndarray, high: np.ndarray, low: np.ndarray,
                 atr: np.ndarray, i: int, direction: int, horizon: int) -> dict:
    out = {"horizon": 0, "mfe_atr": float("nan"), "mae_atr": float("nan"),
           "ret_atr": float("nan"), "mfe_bar": -1, "mae_bar": -1}
    a = float(atr[i])
    if direction == 0 or not np.isfinite(a) or a <= 0:
        return out
    j0 = i + 1
    j1 = min(i + horizon, len(close) - 1)
    if j1 < j0:
        return out
    # extremos por lado: buy fav=high/adv=low; sell fav=low/adv=high
    if direction > 0:
        fav = (high[j0:j1 + 1] - close[i]) / a
        adv = (close[i] - low[j0:j1 + 1]) / a
    else:
        fav = (close[i] - low[j0:j1 + 1]) / a
        adv = (high[j0:j1 + 1] - close[i]) / a
    kf = int(np.argmax(fav)); ka = int(np.argmax(adv))
    return {
        "horizon": int(j1 - j0 + 1),
        "mfe_atr": float(fav[kf]), "mae_atr": float(adv[ka]),
        "ret_atr": float(direction * (close[j1] - close[i]) / a),
        "mfe_bar": kf + 1, "mae_bar": ka + 1,
    }


def study_rows(m15: pd.DataFrame, zonemap: str, horizon: int = 40) -> list[dict]:
    source = build_source(zonemap, m15)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, None)
    close = builder.close; high = builder.high; low = builder.low
    rows = []
    for t in iter_touches(m15, source, n_label=horizon):
        i = int(t["bar_index"])
        side = 1.0 if t["lado"] == "acima" else -1.0
        direction = _direcao(t["label"], side)
        conf = confluence_score(builder, atr, i, direction if direction else 1)
        m = _leg_metrics(close, high, low, atr, i, direction, horizon)
        rows.append({
            "timestamp": t["timestamp"], "bar_index": i,
            "zone_id": t["zone_id"], "label": t["label"],
            "direcao": "buy" if direction > 0 else ("sell" if direction < 0 else "none"),
            "conf_score": conf["conf_score"],
            "rsi_ok": conf["rsi_ok"], "fvd_ok": conf["fvd_ok"],
            "poc_ok": conf["poc_ok"], "sweep_ok": conf["sweep_ok"],
            **m,
        })
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description="Estudo pernas pos-reacao em diagonais")
    ap.add_argument("--zonemap", required=True)
    ap.add_argument("--m15", required=True)
    ap.add_argument("--since", default=None)
    ap.add_argument("--horizon", type=int, default=40)
    ap.add_argument("--out", default="VisionMap/output/diag_leg_study.csv")
    a = ap.parse_args()
    m15 = _load_ohlcv(a.m15)
    if a.since:
        m15 = m15.loc[pd.Timestamp(a.since):]
    rows = study_rows(m15, a.zonemap, a.horizon)
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in COLUMNS})
    print(f"diag_leg_study: {len(rows)} linhas -> {out}")


if __name__ == "__main__":
    main()
