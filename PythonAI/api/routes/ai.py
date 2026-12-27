"""POST /ai/score — inferência VisionMap para a ponte MQL5."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "PythonAI") not in sys.path:
    sys.path.insert(0, str(ROOT / "PythonAI"))

from VisionMap.python import score_one, scoreboard
from VisionMap.python.backtest_compare import min_risk_usd_for_symbol
from VisionMap.python.feature_builder import FEATURE_COLUMNS, session_of
from VisionMap.python.live_features import LiveFeatureService, default_service
from VisionMap.python.resolve_outcomes import is_overdue, parse_bar_time
from VisionMap.python.schemas import ScoreRequest, ScoreResponse, TradeSignal, ZoneDecision

from api.ai_contract import AurumDecisionRequest, AurumDecisionResponse, make_decision

router = APIRouter(prefix="/ai", tags=["ai"])

ARTIFACTS = ROOT / "VisionMap" / "python" / "artifacts"
DEFAULT_DECISIONS = scoreboard.DEFAULT_DECISIONS
MODEL_MAX_AGE_DAYS = 14
DRIFT_WINDOW = 100
DRIFT_MIN_OUTCOMES = 20
MODEL_THRESHOLD = 0.5  # score_one.py:56 / sklearn predict — NÃO é o gate do EA
_MODEL_CACHE: dict[tuple[str, int], tuple[object, dict, str]] = {}
_LATEST_CACHE: dict[str, tuple[str, int]] = {}
_live: LiveFeatureService | None = None


def init_live_features(service: LiveFeatureService | None = None,
                       enabled: bool = True) -> LiveFeatureService | None:
    """Configura o serviço Opção A (features no servidor). None = legado."""
    global _live
    if not enabled:
        _live = None
        return None
    _live = service if service is not None else default_service(ROOT)
    return _live


def _active_model() -> str:
    try:
        latest = json.loads((ARTIFACTS / "latest.json").read_text(encoding="utf-8"))
        return str(latest.get("active", ""))
    except (OSError, KeyError, json.JSONDecodeError):
        return ""


def _created_at(meta: dict) -> datetime | None:
    raw = meta.get("created_at")
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)


def _bool_value(value) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _model_correct(row: dict) -> bool:
    """Acurácia do MODELO (predição crua), não da decisão pós-gate.

    `action` depende de `min_score` do EA — com o gate desligado (0.0) toda
    decisão vira REJECT e o guard dispararia ai_drift falsamente (§12).
    """
    try:
        p_reject = float(row.get("pred_reject") or 0.0)
    except (TypeError, ValueError):
        p_reject = 0.0
    pred = "REJECT" if p_reject >= MODEL_THRESHOLD else "NONE"
    outcome = str(row.get("outcome") or "").strip().upper()
    return (pred == "REJECT" and outcome == "REJECT") or (
        pred == "NONE" and outcome != "REJECT"
    )


def guard_status(
    meta: dict,
    stem: str,
    request: ScoreRequest | None = None,
    decisions_path=None,
    now: datetime | None = None,
) -> dict:
    if decisions_path is None:
        decisions_path = DEFAULT_DECISIONS   # resolvido em runtime (monkeypatch)
    now = now or datetime.now(timezone.utc)
    reasons: list[str] = []
    created = _created_at(meta)
    age_days = (now - created).total_seconds() / 86400.0 if created else None
    if age_days is not None and age_days > MODEL_MAX_AGE_DAYS:
        reasons.append("model_stale")

    active = _active_model()
    if active and stem != active:
        reasons.append("version_pin_mismatch")
    pin = (request.model_pin if request is not None else "") or ""
    if pin and pin not in {stem, active, str(meta.get("version", ""))}:
        reasons.append("version_pin_mismatch")

    rows = []
    try:
        rows = scoreboard.load_rows(decisions_path)
    except (OSError, ValueError):
        rows = []
    # tester tem lookahead (§4/§11) — não entra no cálculo de drift
    learning_rows = [
        r for r in rows
        if str(r.get("source") or "").strip().lower() != "tester"
    ]
    # elegível = tem bar_time (linhas antigas sem bar_time nunca resolvem);
    # overdue = elegível, sem outcome e já para além da janela de labels —
    # só overdue sem NENHUM resolved indica que o resolver está falhando.
    eligible = [r for r in learning_rows if str(r.get("bar_time") or "").strip()]
    resolved = [r for r in learning_rows if str(r.get("outcome") or "").strip()]
    overdue = sum(
        1 for r in eligible
        if not str(r.get("outcome") or "").strip()
        and (bt := parse_bar_time(r.get("bar_time"))) is not None
        and is_overdue(bt, now)
    )
    if not resolved and overdue >= DRIFT_MIN_OUTCOMES:
        reasons.append("no_outcomes")

    hit_rate = None
    floor = None
    if len(resolved) >= DRIFT_MIN_OUTCOMES:
        window = resolved[-DRIFT_WINDOW:]
        hit_rate = sum(1 for row in window if _model_correct(row)) / len(window)
        floor = float(meta.get("metrics", {}).get("accuracy", 0.0) or 0.0)
        if floor > 0 and hit_rate < floor:
            reasons.append("ai_drift")

    unique = list(dict.fromkeys(reasons))
    return {
        "blocked": bool(unique),
        "reasons": unique,
        "detail": unique[0] if unique else "",
        "model": stem,
        "active_model": active,
        "age_days": age_days,
        "rows": len(rows),
        "learning_rows": len(learning_rows),
        "tester_rows": len(rows) - len(learning_rows),
        "eligible": len(eligible),
        "overdue": overdue,
        "resolved": len(resolved),
        "hit_rate": hit_rate,
        "floor": floor,
    }


def _request_pause_and_retrain(status: dict) -> None:
    payload = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "reason": status.get("detail", "ai_drift"),
        "model": status.get("model", ""),
        "hit_rate": status.get("hit_rate"),
        "floor": status.get("floor"),
        "resolved": status.get("resolved", 0),
    }
    try:
        path = ARTIFACTS / "retrain_request.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError:
        pass
    try:
        from api.context import ctx
        if ctx.bridge is not None:
            ctx.bridge.write_control("pauseAI", {"aiPaused": True}, None)
    except Exception:
        pass


_GUARD_CACHE: dict | None = None
_GUARD_DRIFT_ACTED = False


def refresh_guard(*, act: bool = False) -> dict:
    """Computa o guard, cacheia e (com `act=True`) atua só em `ai_drift`.

    - `ai_drift` (hit_rate < floor com ≥20 resolved): pauseAI +
      `retrain_request.json`, uma vez por episódio de drift;
    - `no_outcomes`/`model_stale`/`version_pin_mismatch`: só reporta —
      `no_outcomes` é informativo durante a transição (resolver pode ainda
      não ter bar_time nas linhas antigas).
    `act=False` (rota GET) nunca tem efeito colateral.
    """
    global _GUARD_CACHE, _GUARD_DRIFT_ACTED
    try:
        _booster, meta, stem = _load_model("latest")
    except (FileNotFoundError, KeyError, json.JSONDecodeError, OSError):
        return _GUARD_CACHE if _GUARD_CACHE is not None else {
            "blocked": False, "reasons": ["model_not_loaded"], "detail":
            "model_not_loaded", "rows": 0, "eligible": 0, "overdue": 0,
            "resolved": 0, "hit_rate": None, "floor": None,
        }
    status = guard_status(meta, stem)
    _GUARD_CACHE = status
    drifted = "ai_drift" in status["reasons"]
    if act and drifted and not _GUARD_DRIFT_ACTED:
        _request_pause_and_retrain(status)
        _GUARD_DRIFT_ACTED = True
    elif not drifted:
        _GUARD_DRIFT_ACTED = False
    return status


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
        # Fase 2a — contexto do mapa (defaults p/ o caminho legado sem mapa)
        "node_dist_atr": float("nan"),
        "touch_h_200": 0.0,
        "touch_d_200": 0.0,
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
    if _live is None:
        init_live_features()
    if _live is not None:
        _live.prewarm()


def _live_signal(request: ScoreRequest) -> TradeSignal | None:
    """Entrada gerada pelo VisionMap (regra R1) nesta barra; None = sem setup.

    Qualquer falha do serviço vivo vira `None` (o campo é opcional no
    contrato): o gate `approve` continua funcionando sozinho.
    """
    if _live is None:
        return None
    fn = getattr(_live, "r1_signal", None)
    if fn is None:
        return None
    try:
        payload = fn(symbol=request.symbol, bar_time=request.bar_time,
                     min_risk_usd=min_risk_usd_for_symbol(request.symbol))
    except Exception:
        return None
    if not payload:
        return None
    try:
        return TradeSignal(**payload)
    except Exception:
        return None


def _resolve_gate(decisions: list[ZoneDecision],
                  signal: TradeSignal | None) -> tuple[ZoneDecision, bool]:
    """D35: o gate aprova pela ZONA DO SINAL R1, não pela 1ª do mapa.

    O EA manda `zones:[]` e lia `decisions[0]` (ordem do mapa) — 99% dos
    REJECTs eram ruído de zona errada (pass@0,5: 1,2% vs 100% na zona do
    sinal; handoff Paridade §3). Com sinal, a zona do sinal é o gate;
    sem sinal (ou zona ausente das decisões) fallback = `global_approve`
    (qualquer zona passa) — nunca mais `decisions[0]` arbitrário.
    """
    if signal is not None:
        for item in decisions:
            if item.zone_id == signal.zone_id:
                return item, item.approve
    return decisions[0], any(item.approve for item in decisions)


def _empty_response(request: ScoreRequest, meta: dict, stem: str,
                    started: float,
                    signal: TradeSignal | None = None) -> ScoreResponse:
    return ScoreResponse(
        symbol=request.symbol,
        timeframe=request.timeframe,
        bar_time=request.bar_time,
        model_version=str(meta.get("version", stem)),
        latency_ms=round((time.perf_counter() - started) * 1000.0, 3),
        decisions=[],
        global_approve=False,
        best_score=0.0,
        pred=None,
        p_reject=None,
        p_none=None,
        score_setup=None,
        approve=False,
        signal=signal,
    )


def _score_row(features: dict, zone_id: str, zone_kind: str,
               *, booster, meta: dict, stem: str, request: ScoreRequest,
               zone_price: float | None, started: float,
               now: str, bar_time: datetime | None = None,
               log_rows: list[dict] | None = None) -> ZoneDecision:
    scored = score_one.score_features(features, booster=booster, meta=meta)
    p_reject = float(scored["p_reject"])
    approve = p_reject >= request.min_score
    decision = ZoneDecision(
        zone_id=zone_id,
        zone_kind=zone_kind,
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
    if log_rows is not None:
        log_rows.append({
            "timestamp": now,
            "bar_time": bar_time.isoformat() if bar_time else "",
            "symbol": request.symbol,
            "timeframe": request.timeframe,
            "source": request.source,
            "zone_id": zone_id,
            "zone_kind": zone_kind,
            "zone_price": zone_price,
            "model_version": decision.model_version,
            "features_hash": decision.features_hash,
            "features_json": json.dumps(features, sort_keys=True, default=str),
            "pred_reject": p_reject,
            "pred_none": decision.p_none,
            "p_break": "",
            "score_setup": decision.score_setup,
            "approve": decision.approve,
            "action": decision.action,
            "latency_ms": decision.latency_ms,
            "outcome": "",
            "correct": "",
        })
    return decision


def _flush_decisions(rows: list[dict], source: str) -> None:
    """Uma escrita por request, no destino da proveniência (§11 do handoff)."""
    try:
        scoreboard.append_decisions(
            rows, scoreboard.decisions_path_for(source, base=DEFAULT_DECISIONS)
        )
    except OSError:
        pass


@router.get("/guard")
def get_guard() -> dict:
    """Guard de drift do scoreboard — somente leitura (sem efeito colateral)."""
    return refresh_guard(act=False)


@router.post("/score", response_model=ScoreResponse)
def score(request: ScoreRequest) -> ScoreResponse:
    started = time.perf_counter()

    # XAUUSDc nunca mais (§8.14): cent não tem histórico quente no terminal
    # (ATR NaN na borda) — normaliza p/ XAUUSDm antes de fetch/features/log.
    request = request.model_copy(update={
        "symbol": scoreboard.canonical_symbol(request.symbol),
    })

    try:
        booster, meta, stem = _load_model(request.model)
    except (FileNotFoundError, KeyError, json.JSONDecodeError, OSError):
        raise HTTPException(status_code=503, detail="model_not_loaded")

    bar_time = request.bar_time or datetime.now(timezone.utc)
    now = datetime.now(timezone.utc).isoformat()
    signal = _live_signal(request)          # D35: 1× por request

    #-- caminho vivo (Opção A): 25 features reais no servidor ----------------
    live_rows: list[dict] | None = None
    if _live is not None:
        zone_ids = [z.id for z in request.zones] if request.zones else None
        live_rows = _live.score_rows(
            symbol=request.symbol,
            bar_time=bar_time,
            price=request.price,
            zone_ids=zone_ids,
        )

    if live_rows is not None:
        if not live_rows:
            # mapa ativo, sem zonas acionáveis nesta barra
            return _empty_response(request, meta, stem, started, signal)
        decisions: list[ZoneDecision] = []
        log_rows: list[dict] = []
        best_score = 0.0
        for row in live_rows:
            decision = _score_row(
                row["features"], row["zone_id"], row["zone_kind"],
                booster=booster, meta=meta, stem=stem, request=request,
                zone_price=row.get("zone_price"), started=started, now=now,
                bar_time=bar_time, log_rows=log_rows,
            )
            decisions.append(decision)
            best_score = max(best_score, decision.p_reject)
        _flush_decisions(log_rows, request.source)
        top, approve = _resolve_gate(decisions, signal)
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
            approve=approve,
            signal=signal,
        )

    #-- fallback legado (servidor sem dados): snapshot do request --------------
    zones = request.zones or ([type("Zone", (), {
        "id": "signal", "kind": "signal", "price": request.price or 0.0,
        "price_at_bar": None, "ratio": None,
    })()] if request.price is not None else [])
    if not zones:
        raise HTTPException(status_code=422, detail="zones_or_price_required")

    atr14 = request.atr14 if request.atr14 and request.atr14 > 0 else 1.0
    decisions = []
    log_rows: list[dict] = []
    best_score = 0.0
    for zone in zones:
        features = _build_features(request, zone, atr14, bar_time)
        decision = _score_row(
            features, zone.id, getattr(zone, "kind", "signal"),
            booster=booster, meta=meta, stem=stem, request=request,
            zone_price=getattr(zone, "price_at_bar", None)
            or getattr(zone, "price", None),
            started=started, now=now, bar_time=bar_time,
            log_rows=log_rows,
        )
        decisions.append(decision)
        best_score = max(best_score, decision.p_reject)

    _flush_decisions(log_rows, request.source)
    top, approve = _resolve_gate(decisions, signal)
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
        approve=approve,
        signal=signal,
    )


@router.post("/decision", response_model=AurumDecisionResponse)
def decision(request: AurumDecisionRequest) -> AurumDecisionResponse:
    """AURUM brain - intencao BUY/SELL/HOLD do contexto pre-computado.

    Fail-safe: contexto invalido/incompleto retorna HOLD; Risk Engine (MQL5)
    e autoridade final de veto. C3 persiste decisao (best-effort) sem
    alterar action/autorizacao.
    """
    resp = make_decision(request)
    try:
        from api.ai_contract import persist_decision_best_effort

        err = persist_decision_best_effort(request, resp)
        if err:
            resp = resp.model_copy(update={
                "missing_fields": list(dict.fromkeys([*resp.missing_fields, err])),
                "context_complete": False,
            })
    except Exception:
        pass
    return resp
