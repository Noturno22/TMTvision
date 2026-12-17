"""Previsão de 1 amostra — usado pela Fase 3 (/ai/score).

Carrega latest.json + booster LightGBM e pontua features na ordem do meta.
Sem dependência de MT5; entrada já é o dict de features canônicas.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from VisionMap.python.feature_builder import FEATURE_COLUMNS

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def load_active_model(artifacts_dir: Path | str = ARTIFACTS_DIR):
    import lightgbm as lgb

    artifacts_dir = Path(artifacts_dir)
    latest = json.loads((artifacts_dir / "latest.json").read_text(encoding="utf-8"))
    stem = latest["active"]
    meta = json.loads((artifacts_dir / f"{stem}.meta.json").read_text(encoding="utf-8"))
    booster = lgb.Booster(model_file=str(artifacts_dir / f"{stem}.txt"))
    return booster, meta, latest


def score_features(features: dict, *, booster=None, meta: dict | None = None,
                   artifacts_dir: Path | str = ARTIFACTS_DIR) -> dict:
    if booster is None or meta is None:
        booster, meta, _ = load_active_model(artifacts_dir)
    cols = meta.get("feature_columns") or FEATURE_COLUMNS
    row = {c: features.get(c) for c in cols}
    X = pd.DataFrame([row], columns=cols)
    if "session" in X.columns:
        X["session"] = X["session"].astype("category")
    raw = booster.predict(X)
    arr = np.asarray(raw)
    if arr.ndim == 1:
        p_reject = float(arr[0])
    else:
        p_reject = float(arr[0, -1])
    p_reject = min(max(p_reject, 0.0), 1.0)
    p_none = 1.0 - p_reject
    pred = "REJECT" if p_reject >= 0.5 else "NONE"
    return {
        "pred": pred,
        "p_reject": p_reject,
        "p_none": p_none,
        "p_break": None,  # decisão B: BREAK fora do alvo
        "score_setup": p_reject,
        "approve": pred == "REJECT",
        "model_version": str(meta.get("version")),
        "task": meta.get("task"),
    }
