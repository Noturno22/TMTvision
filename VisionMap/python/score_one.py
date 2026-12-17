"""Previsão de 1 amostra — usado pela Fase 3 (/ai/score).

Carrega latest.json + booster LightGBM e pontua features na ordem do meta.
Sem dependência de MT5; entrada já é o dict de features canônicas.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from VisionMap.python.calibration import apply_calibration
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


def _postprocess(raw, meta: dict | None) -> np.ndarray:
    """raw -> p_reject em [0,1] com a calibração do meta (P1.3)."""
    arr = np.asarray(raw, dtype=float)
    if arr.ndim > 1:
        arr = arr[:, -1]
    calib = (meta or {}).get("calibration")
    if calib:
        arr = np.array([
            apply_calibration(min(max(float(v), 0.0), 1.0), calib)
            for v in arr
        ])
    return np.clip(arr, 0.0, 1.0)


def score_features(features: dict, *, booster=None, meta: dict | None = None,
                   artifacts_dir: Path | str = ARTIFACTS_DIR) -> dict:
    if booster is None or meta is None:
        booster, meta, _ = load_active_model(artifacts_dir)
    cols = meta.get("feature_columns") or FEATURE_COLUMNS
    row = {c: features.get(c) for c in cols}
    X = pd.DataFrame([row], columns=cols)
    if "session" in X.columns:
        X["session"] = X["session"].astype("category")
    p_reject = float(_postprocess(booster.predict(X), meta)[0])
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


def score_features_batch(rows, columns=None, *, booster=None,
                         meta: dict | None = None,
                         artifacts_dir: Path | str = ARTIFACTS_DIR) -> np.ndarray:
    """p_reject de N linhas em UMA chamada de predict.

    `rows`: sequências (tuple/list) alinhadas a `columns` (ou às
    feature_columns do meta). Usado pelo backtest — o predict linha-a-lina
    custava ~90% do tempo do modo C.
    """
    if booster is None or meta is None:
        booster, meta, _ = load_active_model(artifacts_dir)
    cols = list(columns or meta.get("feature_columns") or FEATURE_COLUMNS)
    if not len(rows):
        return np.array([], dtype=float)
    X = pd.DataFrame(list(rows), columns=cols)
    if "session" in X.columns:
        X["session"] = X["session"].astype("category")
    return _postprocess(booster.predict(X), meta)
