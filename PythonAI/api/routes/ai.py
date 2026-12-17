"""POST /ai/score — inferência VisionMap para a ponte MQL5."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "PythonAI") not in sys.path:
    sys.path.insert(0, str(ROOT / "PythonAI"))

from VisionMap.python import score_one, scoreboard
from VisionMap.python.feature_builder import FEATURE_COLUMNS, session_of
from VisionMap.python.schemas import ScoreRequest, ScoreResponse, ZoneDecision

router = APIRouter(prefix="/ai", tags=["ai"])

ARTIFACTS = ROOT / "VisionMap" / "python" / "artifacts"
DEFAULT_DECISIONS = scoreboard.DEFAULT_DECISIONS
_MODEL_CACHE: dict[tuple[str, int], tuple[object, dict, str]] = {}
_LATEST_CACHE: dict[str, tuple[str, int]] = {}


def _feature_hash(features: dict) -> str:
    blob = json.dumps(features, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def _resolve_model(requested: str) -> tuple[str, Path]:
    latest_path = ARTIFACTS / "latest.json"
    latest = json.loads(latest_path.read_text(encoding="utf-8"))
    stem = latest["active"] if requested in ("latest", "", "active") else requested
    meta_path = ARTIFACTS / f"{stem}.meta.json"
    model_path = ARTIFACTS / f"{stem}.txt"
    if not meta_path.is_file() or not model_path.is_file():
        raise FileNotFoundError(stem)
    key = f"{latest_path.stat().st_mtime_ns}:{meta_path.stat().st_mtime_ns}:{model_path.stat().st_mtime_ns}"
    _LATEST_CACHE[stem] = (latest.get("active", stem), latest_path.stat().st_mtime_ns)
    return stem, meta_path


def _load_model(requested: str) -> tuple[object, dict, str]:
    stem, meta_path = _resolve_model(requested)
    cache_key = (stem, meta_path.stat().st_mtime_ns)
    cached = _MODEL_CACHE.get(cache_key)
    if cached is not None:
        return cached
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    booster, loaded_meta, _ = score_one.load_active_model(ARTIFACTS) if requested in (
        "latest", "", "active") else (None, None, None)
    if booster is None:
        import lightgbm as lgb
        booster = lgb.Booster(model_file=str(ARTIFACTS / f"{stem}.txt"))
        loaded_meta = meta
    result = (booster, loaded_meta, stem)
    _MODEL_CACHE.clear()
    _MODEL_CACHE[cache_key] = result
    return result


def _build_features(request: ScoreRequest, zone, atr14: float, bar_time: datetime) -> dict:
    price = request.price if request.price is not None else zone.price
    zone_price = zone.price_at_bar if zone.price_at_bar is not None else zone.price
    features = {
        "dist_atr": 0.0,
        "dist_step": 0.0,
        "dir_to_zone": 0.0,
        "touch_count_200": 0.0,
        "touch_count_50": 0.0,
        "bars_since_touch": 9999.0,
        "touch_rejected_before": 0.0,
        "touch_broken_before": 0.0,
        "h1_bias": 0.0,
        "session": session_of(bar_time.hour),
        "hour": float(bar_time.hour),
        "atr14": atr14,
        "vol_ratio": 1.0,
        "bar_range_atr": 0.0,
        "confluence_count": 0.0,
        "nearest_line_dist": 9999.0,
        "diagonal_nearby": 0.0,
        "angle_ratio": 0.0,
        "ema9_21_state": 0.0,
        "swing_high_dist": 9999.0,
        "swing_low_dist": 9999.0,
        "in_range": 0.0,
    }
    if atr14 > 0:
        features["dist_atr"] = (price - zone_price) / atr14
        features["nearest_line_dist"] = abs(features["dist_atr"])
    features["dir_to_zone"] = 1.0 if price > zone_price else (-1.0 if price < zone_price else 0.0)
    for key, value in request.features.items():
        if key in FEATURE_COLUMNS:
            features[key] = value
    return features


def warmup() -> None:
    try:
        _load_model("latest")
    except (FileNotFoundError, KeyError, json.JSONDecodeError, OSError):
        pass


@router.post("/score", response_model=ScoreResponse)
def score(request: ScoreRequest) -> ScoreResponse:
    started = time.perf_counter()
    zones = request.zones or ([type("Zone", (), {
        "id": "signal", "kind": "signal", "price": request.price or 0.0,
        "price_at_bar": None, "ratio": None,
    })()] if request.price is not None else [])
    if not zones:
        raise HTTPException(status_code=422, detail="zones_or_price_required")

    try:
        booster, meta, stem = _load_model(request.model)
    except (FileNotFoundError, KeyError, json.JSONDecodeError, OSError):
        raise HTTPException(status_code=503, detail="model_not_loaded")

    bar_time = request.bar_time or datetime.now(timezone.utc)
    atr14 = request.atr14 if request.atr14 and request.atr14 > 0 else 1.0
    decisions: list[ZoneDecision] = []
    best_score = 0.0
    now = datetime.now(timezone.utc).isoformat()
    for zone in zones:
        features = _build_features(request, zone, atr14, bar_time)
        scored = score_one.score_features(features, booster=booster, meta=meta)
        p_reject = float(scored["p_reject"])
        approve = p_reject >= request.min_score
        decision = ZoneDecision(
            zone_id=zone.id,
            zone_kind=zone.kind,
            pred="REJECT" if approve else "NONE",
            p_reject=p_reject,
            p_none=float(scored["p_none"]),
            p_break=None,
            score_setup=p_reject,
            approve=approve,
            action="REJECT" if approve else "NONE",
            model_version=str(meta.get("version", stem)),
            task=meta.get("task"),
            features_hash=_feature_hash(features),
            latency_ms=round((time.perf_counter() - started) * 1000.0, 3),
        )
        decisions.append(decision)
        best_score = max(best_score, p_reject)
        try:
            scoreboard.append_decision({
                "timestamp": now,
                "symbol": request.symbol,
                "zone_id": zone.id,
                "zone_kind": zone.kind,
                "zone_price": zone.price_at_bar or zone.price,
                "model_version": decision.model_version,
                "features_hash": decision.features_hash,
                "pred_reject": p_reject,
                "pred_none": decision.p_none,
                "action": decision.action,
                "outcome": "",
                "correct": "",
            }, DEFAULT_DECISIONS)
        except OSError:
            pass

    top = decisions[0]
    return ScoreResponse(
        symbol=request.symbol,
        timeframe=request.timeframe,
        bar_time=request.bar_time,
        model_version=str(meta.get("version", stem)),
        latency_ms=round((time.perf_counter() - started) * 1000.0, 3),
        decisions=decisions,
        global_approve=any(item.approve for item in decisions),
        best_score=best_score,
        pred=top.pred,
        p_reject=top.p_reject,
        p_none=top.p_none,
        score_setup=top.score_setup,
        approve=top.approve,
    )
