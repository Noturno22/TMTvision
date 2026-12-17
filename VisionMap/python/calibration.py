"""Calibração de probabilidade — P1.3 (PLAN-EVOLUCAO).

Curvas de confiabilidade (reliability), ECE e calibradores Platt/isotônicos.
Regra de ouro: o calibrador é fitado SOMENTE em dados de treino (fatia de
validação do early stopping) — nunca no fold de teste
(PLAN-EVOLUCAO.md P1.3).

Uso:
    from VisionMap.python.calibration import (
        expected_calibration_error, fit_calibrator, apply_calibration,
        sweep_thresholds, recommend_threshold,
    )
"""
from __future__ import annotations

import numpy as np

ECE_BINS = 10
ECE_THRESHOLD = 0.05        # acima disso, ajustar calibração (P1.3)
MIN_VAL_SAMPLES = 50        # mínimo p/ confiar em qualquer fit
MIN_ISOTONIC_SAMPLES = 300  # isotônica exige mais dados que Platt
PROB_EPS = 1e-6


#-- curvas de confiabilidade / ECE -------------------------------------------
def reliability_bins(
    y_true, p, n_bins: int = ECE_BINS
) -> list[dict]:
    """Bins de confiabilidade: média da predição vs frequência observada."""
    y = np.asarray(y_true, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    if y.shape != p.shape:
        raise ValueError("y_true e p com tamanhos diferentes")
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    idx = np.digitize(p, edges[1:-1], right=False)
    idx = np.minimum(idx, n_bins - 1)
    out: list[dict] = []
    for b in range(n_bins):
        mask = idx == b
        n = int(mask.sum())
        out.append(
            {
                "lo": float(edges[b]),
                "hi": float(edges[b + 1]),
                "count": n,
                "mean_pred": float(p[mask].mean()) if n else None,
                "frac_pos": float(y[mask].mean()) if n else None,
            }
        )
    return out


def expected_calibration_error(
    y_true, p, n_bins: int = ECE_BINS
) -> float:
    """ECE = Σ (n_i/N) · |mean_pred_i − frac_pos_i|."""
    bins = reliability_bins(y_true, p, n_bins=n_bins)
    total = sum(b["count"] for b in bins)
    if total == 0:
        return 0.0
    ece = 0.0
    for b in bins:
        if b["count"] == 0:
            continue
        ece += (b["count"] / total) * abs(b["mean_pred"] - b["frac_pos"])
    return float(ece)


#-- calibradores --------------------------------------------------------------
def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, PROB_EPS, 1.0 - PROB_EPS)
    return np.log(p / (1.0 - p))


def _fit_platt(y: np.ndarray, p: np.ndarray) -> dict:
    """Platt: sigmoid(a·logit(p) + b) ajustado por regressão logística."""
    from sklearn.linear_model import LogisticRegression

    X = _logit(p).reshape(-1, 1)
    clf = LogisticRegression(max_iter=1000)
    clf.fit(X, y.astype(int))
    return {
        "method": "platt",
        "a": float(clf.coef_[0][0]),
        "b": float(clf.intercept_[0]),
    }


def _fit_isotonic(y: np.ndarray, p: np.ndarray) -> dict:
    """Isotônica: mapeia p → frequência observada (monótona, sem extrapolar)."""
    from sklearn.isotonic import IsotonicRegression

    ir = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
    ir.fit(p, y.astype(float))
    # sklearn ≥1.10: X_thresholds_; antigo: x_thresholds_
    x_thr = getattr(ir, "X_thresholds_", None)
    if x_thr is None:
        x_thr = ir.x_thresholds_
    return {
        "method": "isotonic",
        "x": [float(v) for v in x_thr],
        "y": [float(v) for v in ir.y_thresholds_],
    }


def fit_calibrator(
    y_val,
    p_val,
    *,
    ece_threshold: float = ECE_THRESHOLD,
    min_samples: int = MIN_VAL_SAMPLES,
    min_isotonic: int = MIN_ISOTONIC_SAMPLES,
) -> dict:
    """Fit do calibrator na FATIA DE TREINO (validação do early stopping).

    - ECE ≤ ece_threshold → `{"method": "none"}` (já calibrado);
    - senão fita Platt (e isotônica se houver amostra) numa divisão
      temporal 70/30 da fatia: candidatos são escolhidos pelo ECE na
      porção final (holdout) — só entram se melhorarem ali — e depois
      refitados na fatia completa;
    - se nenhum melhorar no holdout → `none` (nunca piora).
    """
    y = np.asarray(y_val, dtype=float)
    p = np.clip(np.asarray(p_val, dtype=float), 0.0, 1.0)
    if y.shape != p.shape:
        raise ValueError("y_val e p_val com tamanhos diferentes")

    base = {
        "method": "none",
        "ece_val_raw": 0.0,
        "ece_val": 0.0,
        "n_val": int(y.size),
        "reason": "",
    }
    if y.size < min_samples:
        base["reason"] = "insufficient_val_samples"
        return base
    if np.unique(y).size < 2:
        base["reason"] = "single_class_val"
        return base
    if float(p.std()) < 1e-9:
        base["reason"] = "constant_probs"
        return base

    ece_raw = expected_calibration_error(y, p)
    base["ece_val_raw"] = ece_raw
    if ece_raw <= ece_threshold:
        base["reason"] = "within_threshold"
        base["ece_val"] = ece_raw
        return base

    # divisão temporal: fit (70%) → escolha no holdout final (30%)
    cut = int(y.size * 0.7)
    if cut < min_samples or (y.size - cut) < 50:
        cut = y.size  # sem holdout suficiente → fit direto (melhor esforço)
    y_fit, p_fit = y[:cut], p[:cut]
    y_chk, p_chk = y[cut:], p[cut:]

    def _candidates(yy: np.ndarray, pp: np.ndarray) -> list[dict]:
        out: list[dict] = []
        try:
            out.append(_fit_platt(yy, pp))
        except (ValueError, RuntimeError):
            pass
        if yy.size >= min_isotonic:
            try:
                out.append(_fit_isotonic(yy, pp))
            except (ValueError, RuntimeError):
                pass
        return out

    fitted = _candidates(y_fit, p_fit)
    if not fitted:
        base["reason"] = "fit_failed"
        base["ece_val"] = ece_raw
        return base

    if cut < y.size:
        # escolha honesta: melhora no holdout, não no próprio fit
        ece_chk_raw = expected_calibration_error(y_chk, p_chk)
        scored = [
            (
                expected_calibration_error(
                    y_chk, apply_calibration(p_chk, c)
                ),
                c,
            )
            for c in fitted
        ]
        improving = [(e, c) for e, c in scored if e < ece_chk_raw]
        if not improving:
            base["reason"] = "no_improvement_holdout"
            base["ece_val"] = ece_raw
            return base
        winner_method = min(improving, key=lambda kv: kv[0])[1]["method"]
    else:
        winner_method = fitted[0]["method"]

    # refit do vencedor na fatia completa
    try:
        best = (
            _fit_platt(y, p)
            if winner_method == "platt"
            else _fit_isotonic(y, p)
        )
    except (ValueError, RuntimeError):
        base["reason"] = "fit_failed"
        base["ece_val"] = ece_raw
        return base
    ece_best = expected_calibration_error(y, apply_calibration(p, best))
    if ece_best >= ece_raw:
        base["reason"] = "no_improvement"
        base["ece_val"] = ece_raw
        return base
    best = dict(best)
    best.update(
        {
            "ece_val_raw": ece_raw,
            "ece_val": float(ece_best),
            "n_val": int(y.size),
            "reason": "",
        }
    )
    return best


def apply_calibration(p, calib: dict | None):
    """Aplica o calibrator serializado; `none`/ausente = identidade."""
    if not calib or str(calib.get("method", "none")) in ("none", "", "None"):
        return p
    method = str(calib["method"])
    if method == "platt":
        a = float(calib["a"])
        b = float(calib["b"])
        return 1.0 / (1.0 + np.exp(-(a * _logit(np.asarray(p, dtype=float)) + b)))
    if method == "isotonic":
        x = np.asarray(calib["x"], dtype=float)
        y = np.asarray(calib["y"], dtype=float)
        return np.interp(np.asarray(p, dtype=float), x, y)
    return p


#-- varredura de limiar (InpAIScoreMin) ---------------------------------------
def sweep_thresholds(
    y_true,
    p,
    thresholds: list[float] | None = None,
) -> list[dict]:
    """Precision/recall/F1(REJECT) por limiar — P1.3 freeze do InpAIScoreMin."""
    if thresholds is None:
        thresholds = [round(0.30 + 0.02 * i, 2) for i in range(21)]  # 0.30..0.70
    y = np.asarray(y_true, dtype=int)
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    rows: list[dict] = []
    for t in thresholds:
        pred = (p >= t).astype(int)
        tp = int(((pred == 1) & (y == 1)).sum())
        fp = int(((pred == 1) & (y == 0)).sum())
        fn = int(((pred == 0) & (y == 1)).sum())
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (
            2.0 * precision * recall / (precision + recall)
            if (precision + recall)
            else 0.0
        )
        rows.append(
            {
                "threshold": float(t),
                "precision": float(precision),
                "recall": float(recall),
                "f1_reject": float(f1),
                "n_predicted": int(pred.sum()),
                "approve_rate": float(pred.mean()),
            }
        )
    return rows


def recommend_threshold(sweep: list[dict]) -> float | None:
    """Maior F1(REJECT); empate → maior precision (mais conservador)."""
    if not sweep:
        return None
    best = max(sweep, key=lambda r: (r["f1_reject"], r["precision"]))
    return float(best["threshold"])
