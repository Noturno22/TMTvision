"""LightGBM walk-forward — Fase 2 (fase2-model.md, decisão B).

Classificação binária REJECT vs NONE por zona×barra, com split temporal
expanding window (nunca shuffle — look-ahead temporal). BREAK é excluído do
alvo e do gate (não separável com as features atuais — ver handoff Fase 2).

Uso:
    python -m VisionMap.python.model --dataset VisionMap/python/datasets/zone_dataset_20261217.csv
    python -m VisionMap.python.model --dataset ... --version 2
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.calibration import (
    ECE_THRESHOLD,
    apply_calibration,
    expected_calibration_error,
    fit_calibrator,
    recommend_threshold,
    reliability_bins,
    sweep_thresholds,
)
from VisionMap.python.feature_builder import FEATURE_COLUMNS
from VisionMap.python.labels import (
    LABEL_BREAK,
    LABEL_NONE,
    LABEL_REJECT,
    N_LABEL_BARS,
)

#-- hiperparâmetros congelados (fase2-model.md §2, decisão B) -----------------
CLASSES = [LABEL_NONE, LABEL_REJECT]      # 0=NONE, 1=REJECT (positiva)
ANALYSIS_LABELS = [LABEL_BREAK, LABEL_NONE, LABEL_REJECT]
EXCLUDED_LABEL = LABEL_BREAK              # decisão B: fora do alvo e do gate
TASK = "binary_reject_vs_none"
SCHEMA = "visionmap.model.v2"
METRICS_SCHEMA = "visionmap.model.metrics.v2"
N_ESTIMATORS = 500
LEARNING_RATE = 0.05
EARLY_STOPPING_ROUNDS = 50
RANDOM_STATE = 42
MIN_TRAIN_MONTHS = 6
BAR_MINUTES = 15
EMBARGO_BARS = N_LABEL_BARS + 1
VAL_FRACTION = 0.10   # cauda do treino p/ early stopping (nunca o teste)
CLASS_WEIGHT = None   # decisão B: REJECT 42,6% após excluir BREAK — sem peso maximiza margin
ARTIFACTS_DIR = _ROOT / "VisionMap" / "python" / "artifacts"

# features categóricas (LightGBM nativo com pandas category)
CATEGORICAL_COLS = ("session",)


#-- carga / preparação --------------------------------------------------------
def select_task_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Decisão B: remove BREAK — rótulo não separável e fora do alvo."""
    return df[df["label"] != EXCLUDED_LABEL].copy().reset_index(drop=True)


def load_dataset(path: Path | str) -> pd.DataFrame:
    df = pd.read_csv(path)
    missing = [c for c in FEATURE_COLUMNS + ["label", "timestamp"]
               if c not in df.columns]
    if missing:
        raise SystemExit(f"dataset sem colunas: {missing}")
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    for col in CATEGORICAL_COLS:
        df[col] = df[col].astype("category")
    return df


def prepare_xy(df: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    """X na ordem congelada FEATURE_COLUMNS; y binário 1=REJECT, 0=NONE."""
    unknown = set(df["label"].unique()) - set(ANALYSIS_LABELS)
    if unknown:
        raise SystemExit(f"labels desconhecidos: {sorted(unknown)}")
    X = df[list(FEATURE_COLUMNS)].copy()
    y = (df["label"] == LABEL_REJECT).to_numpy(dtype=np.int64)
    return X, y


#-- split walk-forward (expanding, temporal) ----------------------------------
def month_keys(df: pd.DataFrame) -> pd.Series:
    return df["timestamp"].dt.to_period("M")


def walkforward_splits(
    df: pd.DataFrame,
    min_train_months: int = MIN_TRAIN_MONTHS,
    embargo_bars: int = EMBARGO_BARS,
) -> list[tuple[np.ndarray, np.ndarray, str]]:
    """Expanding window com embargo: treina m0..m(k-1), testa m_k.

    Retorna (train_idx, test_idx, test_month_str). O fim do treino fica pelo
    menos `embargo_bars` barras M15 antes do início do teste para que rótulos
    de treino não usem barras do mês de teste.
    """
    if embargo_bars < 0:
        raise ValueError("embargo_bars não pode ser negativo")
    months = month_keys(df)
    uniq = sorted(months.unique())
    if len(uniq) <= min_train_months:
        raise SystemExit(
            f"dados com {len(uniq)} meses; walk-forward exige > {min_train_months}"
        )
    stamps = pd.to_datetime(df["timestamp"])
    embargo = pd.Timedelta(minutes=BAR_MINUTES * embargo_bars)
    splits: list[tuple[np.ndarray, np.ndarray, str]] = []
    for k in range(min_train_months, len(uniq)):
        test_m = uniq[k]
        test_mask = (months == test_m).to_numpy()
        train_mask = months.isin(uniq[:k]).to_numpy()
        tr = np.flatnonzero(train_mask)
        te = np.flatnonzero(test_mask)
        if te.size == 0 or tr.size == 0:
            continue
        cutoff = stamps.iloc[te].min() - embargo
        tr = tr[stamps.iloc[tr] <= cutoff]
        if tr.size == 0:
            continue
        if stamps.iloc[te].min() <= stamps.iloc[tr].max():
            raise SystemExit(f"look-ahead no split do mês {test_m}")
        splits.append((tr, te, str(test_m)))
    return splits


#-- treino de 1 fold ----------------------------------------------------------
def _make_model(class_weight: str | None = CLASS_WEIGHT):
    from lightgbm import LGBMClassifier

    return LGBMClassifier(
        objective="binary",
        n_estimators=N_ESTIMATORS,
        learning_rate=LEARNING_RATE,
        class_weight=class_weight,
        random_state=RANDOM_STATE,
        verbose=-1,
    )


def _early_stop_slice(
    tr: np.ndarray, df: pd.DataFrame
) -> tuple[np.ndarray, np.ndarray]:
    """Cauda temporal do treino como validação p/ early stopping.

    O mês de teste NUNCA é usado para early stopping (evita vazamento
    de seleção de hiperparâmetro no teste).
    """
    if tr.size < 100:
        return tr, np.array([], dtype=int)
    timestamps = df["timestamp"].iloc[tr].to_numpy()
    order = np.argsort(timestamps, kind="stable")
    tr_sorted = tr[order]
    n_val = max(1, int(round(tr.size * VAL_FRACTION)))
    n_val = min(n_val, tr.size // 5)  # no máx 20% p/ validação
    return tr_sorted[: tr.size - n_val], tr_sorted[tr.size - n_val:]


def train_fold(
    X: pd.DataFrame,
    y: np.ndarray,
    df: pd.DataFrame,
    tr: np.ndarray,
    te: np.ndarray,
    *,
    class_weight: str | None = CLASS_WEIGHT,
) -> tuple[object, dict, dict]:
    """Treina 1 fold. Retorna (model, metrics, calib).

    `calib` = {"calibrator", "p_raw", "p_cal", "y_true"} — arrays do teste
    para o sweep de limiar e o calibrator fitado SÓ na fatia `tr_val`
    (validação do early stopping, parte do treino — nunca no teste).
    """
    from sklearn.metrics import (
        accuracy_score,
        confusion_matrix,
        f1_score,
        log_loss,
    )

    tr_fit, tr_val = _early_stop_slice(tr, df)
    model = _make_model(class_weight)
    if tr_val.size > 0:
        import lightgbm as lgb

        model.fit(
            X.iloc[tr_fit], y[tr_fit],
            eval_X=X.iloc[tr_val], eval_y=y[tr_val],
            eval_metric="binary_logloss",
            callbacks=[
                lgb.early_stopping(EARLY_STOPPING_ROUNDS, verbose=False)
            ],
        )
    else:
        model.fit(X.iloc[tr_fit], y[tr_fit])

    y_pred = model.predict(X.iloc[te])
    y_proba = model.predict_proba(X.iloc[te])
    y_true = y[te]
    raw_true = df["label"].iloc[te].to_numpy()

    #-- calibração (P1.3) ------------------------------------------------------
    # Fit SÓ em tr_val (cauda do treino usada no early stopping); o teste
    # só é avaliado. Gate (acc/F1) continua em y_pred bruto — Platt/isotônica
    # são monotônicas e o gate não pode regredir por causa da calibração.
    p_raw = np.asarray(y_proba, dtype=float)
    p_raw = p_raw[:, 1] if p_raw.ndim == 2 else p_raw
    p_val = None
    if tr_val.size > 0:
        proba_val = model.predict_proba(X.iloc[tr_val])
        proba_val = np.asarray(proba_val, dtype=float)
        p_val = proba_val[:, 1] if proba_val.ndim == 2 else proba_val
    calibrator = fit_calibrator(y[tr_val], p_val) if p_val is not None else {
        "method": "none", "reason": "no_val_slice", "ece_val_raw": 0.0,
        "ece_val": 0.0, "n_val": 0,
    }
    p_cal = np.asarray(apply_calibration(p_raw, calibrator), dtype=float)
    ece_raw = expected_calibration_error(y_true, p_raw)
    ece_cal = expected_calibration_error(y_true, p_cal)

    # baseline: sempre a classe mais frequente do TREINO (fit)
    train_labels, train_counts = np.unique(y[tr_fit], return_counts=True)
    baseline_class = int(train_labels[np.argmax(train_counts)])
    baseline_acc = float((y_true == baseline_class).mean())

    acc = float(accuracy_score(y_true, y_pred))
    f1s = f1_score(y_true, y_pred, labels=[0, 1], average=None,
                   zero_division=0)
    breakdown: dict[str, dict] = {}
    for lbl in ANALYSIS_LABELS:
        mask = raw_true == lbl
        if mask.any():
            breakdown[lbl] = {
                "n": int(mask.sum()),
                "pred_reject": int(y_pred[mask].sum()),
                "rate_reject": float(y_pred[mask].mean()),
            }
    metrics = {
        "accuracy": acc,
        "baseline": baseline_acc,
        "margin_pp": (acc - baseline_acc) * 100.0,
        "log_loss": float(log_loss(y_true, y_proba, labels=[0, 1])),
        "f1": {c: float(v) for c, v in zip(CLASSES, f1s)},
        "confusion_matrix": confusion_matrix(
            y_true, y_pred, labels=[0, 1]
        ).tolist(),
        "confusion_labels": CLASSES,
        "label_breakdown": breakdown,
        "pred_reject_rate": float(y_pred.mean()),
        "true_reject_rate": float(y_true.mean()),
        "n_train": int(tr.size),
        "n_test": int(te.size),
        "best_iteration": int(getattr(model, "best_iteration_", 0) or 0),
        "baseline_class": CLASSES[baseline_class],
        "calibration": {
            "method": calibrator.get("method", "none"),
            "reason": calibrator.get("reason", ""),
            "ece_threshold": ECE_THRESHOLD,
            "ece_val_raw": float(calibrator.get("ece_val_raw", 0.0)),
            "ece_val": float(calibrator.get("ece_val", 0.0)),
            "ece_raw": ece_raw,
            "ece_calibrated": ece_cal,
            "reliability_raw": reliability_bins(y_true, p_raw),
            "reliability_calibrated": reliability_bins(y_true, p_cal),
        },
    }
    calib = {
        "calibrator": calibrator,
        "p_raw": p_raw,
        "p_cal": p_cal,
        "y_true": y_true,
    }
    return model, metrics, calib


def feature_importance(model, top_n: int = 30) -> dict[str, float]:
    """Gain médio normalizado (LightGBM split gain)."""
    gain = np.asarray(model.booster_.feature_importance(importance_type="gain"),
                      dtype=float)
    total = gain.sum()
    if total <= 0:
        return {}
    imp = {f: float(g / total) for f, g in zip(FEATURE_COLUMNS, gain)}
    ranked = dict(sorted(imp.items(), key=lambda kv: -kv[1]))
    return dict(list(ranked.items())[:top_n])


def permutation_importance_fold(
    model, X_te: pd.DataFrame, y_te: np.ndarray, n_repeats: int = 5
) -> dict[str, float]:
    """Permutation importance (accuracy drop) no fold — mais confiável (§5)."""
    from sklearn.inspection import permutation_importance
    from sklearn.metrics import accuracy_score

    base = accuracy_score(y_te, model.predict(X_te))
    result = permutation_importance(
        model, X_te, y_te, n_repeats=n_repeats,
        random_state=RANDOM_STATE, scoring="accuracy", n_jobs=1,
    )
    imp = {
        f: float(base - r)
        for f, r in zip(X_te.columns, result.importances_mean)
    }
    return dict(sorted(imp.items(), key=lambda kv: -kv[1]))


#-- walk-forward completo -----------------------------------------------------
def run_walkforward(
    df: pd.DataFrame,
    *,
    compute_perm: bool = True,
    min_train_months: int = MIN_TRAIN_MONTHS,
    embargo_bars: int = EMBARGO_BARS,
    class_weight: str | None = CLASS_WEIGHT,
) -> dict:
    if (df["label"] == EXCLUDED_LABEL).any():
        raise SystemExit(
            f"dataset contém {EXCLUDED_LABEL}; use select_task_rows(df) "
            "(decisão B: BREAK fora do alvo)"
        )
    X, y = prepare_xy(df)
    splits = walkforward_splits(
        df,
        min_train_months=min_train_months,
        embargo_bars=embargo_bars,
    )
    if not splits:
        raise SystemExit("nenhum fold walk-forward gerado")

    folds = []
    last_model = None
    last_te: np.ndarray | None = None
    importances: list[dict[str, float]] = []
    perm_importances: list[dict[str, float]] = []
    oof_y: list[np.ndarray] = []
    oof_p: list[np.ndarray] = []
    last_calibrator: dict = {"method": "none"}

    for tr, te, month in splits:
        model, metrics, calib = train_fold(X, y, df, tr, te,
                                           class_weight=class_weight)
        imp = feature_importance(model)
        metrics["test_month"] = month
        metrics["feature_importance"] = imp
        if compute_perm:
            perm = permutation_importance_fold(
                model, X.iloc[te], y[te], n_repeats=3
            )
            metrics["permutation_importance_top"] = dict(
                list(perm.items())[:10]
            )
            perm_importances.append(perm)
        folds.append(metrics)
        importances.append(imp)
        last_model, last_te = model, te
        last_calibrator = calib["calibrator"]
        oof_y.append(calib["y_true"])
        oof_p.append(calib["p_cal"])
        cal = metrics["calibration"]
        print(
            f"fold {month}: acc={metrics['accuracy']:.3f} "
            f"base={metrics['baseline']:.3f} "
            f"margin={metrics['margin_pp']:+.1f}pp "
            f"F1(REJECT)={metrics['f1'][LABEL_REJECT]:.3f} "
            f"F1(NONE)={metrics['f1'][LABEL_NONE]:.3f} "
            f"true_REJECT={metrics['true_reject_rate']:.1%} "
            f"pred_REJECT={metrics['pred_reject_rate']:.1%} "
            f"logloss={metrics['log_loss']:.3f} "
            f"ece={cal['ece_raw']:.3f}→{cal['ece_calibrated']:.3f}"
            f"({cal['method']}) "
            f"n_test={metrics['n_test']}",
            file=sys.stderr,
        )

    #-- gate (§4 / PLAN-MASTER) ----------------------------------------------
    accs = [f["accuracy"] for f in folds]
    margins = [f["margin_pp"] for f in folds]
    gate_all_folds = all(m >= 10.0 for m in margins)
    rej_f1 = [f["f1"][LABEL_REJECT] for f in folds]
    rej_f1_mean = float(np.mean(rej_f1))
    # "±5pp entre folds" = desvio máximo da média (half-range), não max-min
    f1_max_dev = max(abs(v - rej_f1_mean) for v in rej_f1)
    f1_stable = f1_max_dev <= 0.05
    # sanity: dist_atr no topo-5 do ganho médio
    mean_imp: dict[str, float] = {}
    for imp in importances:
        for k, v in imp.items():
            mean_imp[k] = mean_imp.get(k, 0.0) + v / len(importances)
    mean_impRanked = dict(sorted(mean_imp.items(), key=lambda kv: -kv[1]))
    top5 = list(mean_impRanked)[:5]
    dist_atr_ok = "dist_atr" in top5
    # nenhuma feature isolada > 40%
    max_imp = max(mean_impRanked.values()) if mean_impRanked else 1.0
    no_dominant = max_imp <= 0.40

    #-- calibração agregada + varredura de limiar (P1.3) -----------------------
    ece_raws = [f["calibration"]["ece_raw"] for f in folds]
    ece_cals = [f["calibration"]["ece_calibrated"] for f in folds]
    cal_methods = [f["calibration"]["method"] for f in folds]
    y_oof = np.concatenate(oof_y) if oof_y else np.array([], dtype=int)
    p_oof = np.concatenate(oof_p) if oof_p else np.array([], dtype=float)
    threshold_sweep = sweep_thresholds(y_oof, p_oof) if y_oof.size else []
    score_min_rec = recommend_threshold(threshold_sweep)

    summary = {
        "task": TASK,
        "class_weight": class_weight,
        "folds": len(folds),
        "label_horizon_bars": N_LABEL_BARS,
        "embargo_bars": embargo_bars,
        "accuracy_mean": float(np.mean(accs)),
        "accuracy_min": float(np.min(accs)),
        "margin_pp_mean": float(np.mean(margins)),
        "margin_pp_min": float(np.min(margins)),
        "gate_acc_baseline_10pp_all_folds": bool(gate_all_folds),
        "f1_reject_mean": rej_f1_mean,
        "f1_reject_max_dev_pp": float(f1_max_dev * 100.0),
        "f1_reject_stable_5pp": bool(f1_stable),
        "f1_stable": bool(f1_stable),
        "dist_atr_in_top5": bool(dist_atr_ok),
        "dist_atr_top5": top5,
        "no_feature_above_40pct": bool(no_dominant),
        "max_feature_importance": float(max_imp),
        "mean_feature_importance": mean_impRanked,
        "ece_raw_mean": float(np.mean(ece_raws)),
        "ece_raw_max": float(np.max(ece_raws)),
        "ece_calibrated_mean": float(np.mean(ece_cals)),
        "ece_calibrated_max": float(np.max(ece_cals)),
        "ece_threshold": ECE_THRESHOLD,
        "calibration_methods": cal_methods,
        "threshold_sweep": threshold_sweep,
        "score_min_recommended": score_min_rec,
        "gate_pass": bool(
            gate_all_folds and f1_stable and dist_atr_ok and no_dominant
        ),
    }

    return {
        "folds": folds,
        "summary": summary,
        "model": last_model,
        "feature_order": list(FEATURE_COLUMNS),
        "classes": list(CLASSES),
        "task": TASK,
        "class_weight": class_weight,
        "embargo_bars": embargo_bars,
        "perm_importances": perm_importances,
        "calibrator": last_calibrator,
    }


#-- eval-only (D39 / opção b): ativo nos MESMOS folds do dataset novo ----------
def evaluate_booster_on_folds(
    booster,
    df: pd.DataFrame,
    *,
    min_train_months: int = MIN_TRAIN_MONTHS,
    embargo_bars: int = EMBARGO_BARS,
    feature_columns: list[str] | None = None,
) -> dict:
    """Avalia um booster já treinado nos MESMOS folds walk-forward do dataset.

    Sem retreino (decisão D39, opção b do `promotion_check`): o modelo
    ativo é aplicado aos folds gerados para o dataset que está sendo
    avaliado, com as MESMAS métricas por fold do candidato (accuracy,
    F1(REJECT), baseline = classe mais frequente do treino do fold) —
    comparação apples-to-apples. O gate de treino (feature importance,
    estabilidade etc.) NÃO é recalculado aqui: pertence ao candidato.

    `feature_columns` = ordem com que o booster foi treinado (meta
    `feature_columns` do ativo); default = FEATURE_COLUMNS congelado.
    """
    if (df["label"] == EXCLUDED_LABEL).any():
        raise SystemExit(
            f"dataset contém {EXCLUDED_LABEL}; use select_task_rows(df) "
            "(decisão B: BREAK fora do alvo)"
        )
    unknown = set(df["label"].unique()) - set(ANALYSIS_LABELS)
    if unknown:
        raise SystemExit(f"labels desconhecidos: {sorted(unknown)}")
    cols = list(feature_columns or FEATURE_COLUMNS)
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise SystemExit(f"dataset sem colunas do modelo ativo: {missing}")
    splits = walkforward_splits(
        df,
        min_train_months=min_train_months,
        embargo_bars=embargo_bars,
    )
    if not splits:
        raise SystemExit("nenhum fold walk-forward gerado")

    from sklearn.metrics import f1_score

    X = df[cols].copy()
    if "session" in X.columns:
        X["session"] = X["session"].astype("category")
    y = (df["label"] == LABEL_REJECT).to_numpy(dtype=np.int64)

    folds: list[dict] = []
    for tr, te, month in splits:
        # gate do candidato usa y_pred bruto (limiar 0.5) — espelhar aqui
        p = np.asarray(booster.predict(X.iloc[te]), dtype=float)
        if p.ndim > 1:
            p = p[:, -1]
        y_pred = (p >= 0.5).astype(np.int64)
        y_true = y[te]
        # mesmo baseline do candidato: classe majoritária de tr_fit
        # (fatia usada no treino/early stopping — train_fold espelhado)
        tr_fit, _ = _early_stop_slice(tr, df)
        tr_labels, tr_counts = np.unique(y[tr_fit], return_counts=True)
        baseline_class = int(tr_labels[np.argmax(tr_counts)])
        acc = float((y_pred == y_true).mean())
        baseline = float((y_true == baseline_class).mean())
        f1s = f1_score(y_true, y_pred, labels=[0, 1], average=None,
                       zero_division=0)
        folds.append({
            "test_month": month,
            "accuracy": acc,
            "baseline": baseline,
            "margin_pp": (acc - baseline) * 100.0,
            "f1": {c: float(v) for c, v in zip(CLASSES, f1s)},
            "n_test": int(te.size),
        })

    accs = [f["accuracy"] for f in folds]
    rej_f1 = [f["f1"][LABEL_REJECT] for f in folds]
    margins = [f["margin_pp"] for f in folds]
    summary = {
        "task": TASK,
        "eval_only": True,
        "folds": len(folds),
        "accuracy_mean": float(np.mean(accs)),
        "accuracy_min": float(np.min(accs)),
        "margin_pp_mean": float(np.mean(margins)),
        "margin_pp_min": float(np.min(margins)),
        "f1_reject_mean": float(np.mean(rej_f1)),
    }
    return {"summary": summary, "folds": folds, "eval_only": True}


#-- artifacts -----------------------------------------------------------------
def save_artifacts(
    result: dict,
    df: pd.DataFrame,
    version: int,
    dataset_path: Path | str,
) -> Path:
    from lightgbm import LGBMClassifier  # noqa: F401  (garante booster API)

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    stem = f"zone_model_v{version}"
    booster_path = ARTIFACTS_DIR / f"{stem}.txt"
    meta_path = ARTIFACTS_DIR / f"{stem}.meta.json"
    metrics_path = ARTIFACTS_DIR / f"{stem}.metrics.json"
    latest_path = ARTIFACTS_DIR / "latest.json"

    model = result["model"]
    model.booster_.save_model(str(booster_path))

    ts = df["timestamp"]
    summary = result["summary"]
    metrics_doc = {
        "schema": METRICS_SCHEMA,
        "task": TASK,
        "version": version,
        "folds": result["folds"],
        "summary": summary,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    metrics_path.write_text(
        json.dumps(metrics_doc, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    meta = {
        "schema": SCHEMA,
        "task": TASK,
        "version": version,
        "algorithm": "lightgbm",
        "classes": result["classes"],
        "classes_meaning": {
            LABEL_NONE: "NONE",
            LABEL_REJECT: "REJECT",
        },
        "positive_label": LABEL_REJECT,
        "negative_label": LABEL_NONE,
        "excluded_label": EXCLUDED_LABEL,
        "target_definition": "REJECT=1; NONE=0; BREAK excluído (decisão B)",
        "feature_columns": result["feature_order"],
        "feature_order": "exact_as_dataset",
        "train_period": {
            "start": str(ts.min()),
            "end": str(ts.max()),
        },
        "dataset": str(dataset_path),
        "metrics": {
            "accuracy": summary["accuracy_mean"],
            "baseline": float(
                np.mean([f["baseline"] for f in result["folds"]])
            ),
            "f1": {
                c: float(
                    np.mean([f["f1"][c] for f in result["folds"]])
                )
                for c in result["classes"]
            },
            "walkforward_folds": summary["folds"],
            "gate_pass": summary["gate_pass"],
            "ece_raw_mean": summary.get("ece_raw_mean"),
            "ece_calibrated_mean": summary.get("ece_calibrated_mean"),
            "ece_calibrated_max": summary.get("ece_calibrated_max"),
        },
        # calibrator do ÚLTIMO fold (= modelo salvo); fit só em tr_val.
        "calibration": dict(result.get("calibrator") or {"method": "none"}),
        # freeze do InpAIScoreMin (P1.3) — varredura OOF de todos os folds
        "score_min_recommended": summary.get("score_min_recommended"),
        "threshold_sweep": summary.get("threshold_sweep"),
        "hyperparams": {
            "n_estimators": N_ESTIMATORS,
            "learning_rate": LEARNING_RATE,
            "early_stopping_rounds": EARLY_STOPPING_ROUNDS,
            "class_weight": result.get("class_weight") or "none",
            "random_state": RANDOM_STATE,
            "min_train_months": MIN_TRAIN_MONTHS,
        },
        "split": {
            "min_train_months": MIN_TRAIN_MONTHS,
            "label_horizon_bars": N_LABEL_BARS,
            "embargo_bars": result.get("embargo_bars", EMBARGO_BARS),
        },
        "zonemap_schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    meta_path.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    prev = None
    if latest_path.exists():
        try:
            prev = json.loads(latest_path.read_text(encoding="utf-8")).get(
                "active"
            )
        except (json.JSONDecodeError, OSError):
            prev = None
    latest_path.write_text(
        json.dumps(
            {
                "active": stem,
                "promoted_at": datetime.now(timezone.utc).isoformat(),
                "previous": prev,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return booster_path


#-- CLI -----------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--dataset",
        default=str(
            _ROOT / "VisionMap/python/datasets/zone_dataset_20261217.csv"
        ),
    )
    ap.add_argument("--version", type=int, default=2)
    ap.add_argument("--min-train-months", type=int,
                    default=MIN_TRAIN_MONTHS)
    ap.add_argument("--embargo-bars", type=int, default=EMBARGO_BARS)
    ap.add_argument("--class-weight", choices=("none", "balanced"),
                    default="none" if CLASS_WEIGHT is None else "balanced",
                    help="decisão B: default sem peso (maximiza margin)")
    ap.add_argument("--no-perm", action="store_true",
                    help="pula permutation importance (mais rápido)")
    ap.add_argument("--no-save", action="store_true")
    args = ap.parse_args(argv)
    class_weight = None if args.class_weight == "none" else "balanced"

    raw = load_dataset(args.dataset)
    n_excluded = int((raw["label"] == EXCLUDED_LABEL).sum())
    df = select_task_rows(raw)
    print(f"dataset: {len(df)} linhas "
          f"({n_excluded} BREAK excluídos) · "
          f"{df['timestamp'].min()} → {df['timestamp'].max()} · "
          f"embargo={args.embargo_bars} barras",
          file=sys.stderr)

    result = run_walkforward(
        df,
        compute_perm=not args.no_perm,
        min_train_months=args.min_train_months,
        embargo_bars=args.embargo_bars,
        class_weight=class_weight,
    )
    s = result["summary"]
    print(
        f"\n=== task: {TASK} (REJECT=1 vs NONE=0; BREAK excluído) ===\n"
        f"=== gate ===\n"
        f"acc base+10pp em TODOS os folds: "
        f"{'PASS' if s['gate_acc_baseline_10pp_all_folds'] else 'FAIL'} "
        f"(margin min={s['margin_pp_min']:+.1f}pp)\n"
        f"F1(REJECT) estável (±5pp da média): "
        f"{'PASS' if s['f1_reject_stable_5pp'] else 'FAIL'} "
        f"(desvio máx={s['f1_reject_max_dev_pp']:.1f}pp)\n"
        f"dist_atr no top-5: {'PASS' if s['dist_atr_in_top5'] else 'FAIL'} "
        f"{s['dist_atr_top5']}\n"
        f"nenhuma feature >40%: {'PASS' if s['no_feature_above_40pct'] else 'FAIL'} "
        f"(max={s['max_feature_importance']:.1%})\n"
        f"GATE GERAL: {'PASS' if s['gate_pass'] else 'FAIL'}"
    )
    print(
        f"\n=== calibração (P1.3) ===\n"
        f"ECE bruto: média={s['ece_raw_mean']:.4f} máx={s['ece_raw_max']:.4f}\n"
        f"ECE calibrado: média={s['ece_calibrated_mean']:.4f} "
        f"máx={s['ece_calibrated_max']:.4f} (limiar={s['ece_threshold']})\n"
        f"métodos por fold: {s['calibration_methods']}\n"
        f"score_min recomendado (InpAIScoreMin): "
        f"{s['score_min_recommended']}"
    )
    if s["threshold_sweep"]:
        print("sweep: thr  precision  recall  f1  n_pred")
        for row in s["threshold_sweep"]:
            print(
                f"  {row['threshold']:.2f}  {row['precision']:.3f}  "
                f"{row['recall']:.3f}  {row['f1_reject']:.3f}  "
                f"{row['n_predicted']}"
            )
    print("\nimportância média (gain):")
    for k, v in list(s["mean_feature_importance"].items())[:10]:
        print(f"  {k:24s} {v:6.1%}")

    if not args.no_save:
        path = save_artifacts(result, df, args.version, args.dataset)
        print(f"\nartifacts: {path.parent} "
              f"(zone_model_v{args.version} + latest.json)")

    return 0 if s["gate_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
