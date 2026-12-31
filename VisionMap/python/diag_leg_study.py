"""Estudo das pernas apos reacao em diagonais (D34).

Para cada episodio de toque em diagonal (touch_audit.iter_touches), mede
MFE/MAE/retorno em ATR nas N barras seguintes, no lado da reacao
(REJECT = segura a linha; BREAK = rompe) e segmenta por conf_score.

Colunas de inclinacao (ANALISE-INCLINACAO-PERNAS-20261220 §5.1): `angle_deg`
+ `price_rising` + `ratio` copiados do catálogo de toques. Colunas de
first-touch (mesma §5.1, estudo (b)): caminhada de `WALK_BARS` barras com
alvo/stop da célula p50 (`diag_exit.exit_for`), primeiro toque vence —
`tt_target_bars`/`tt_stop_bars` (vazio = nunca tocou) e `outcome_96`
(`target|stop|both_bar|timeout|""`). O `mfe_bar` continua sendo a barra do
EXTREMO (métrica antiga), não a do primeiro toque.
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
from VisionMap.python.diag_exit import exit_for
from VisionMap.python.feature_builder import FeatureBuilder
from VisionMap.python.labels import LABEL_BREAK, LABEL_NONE, LABEL_REJECT
from VisionMap.python.market_data import atr as atr_series
from VisionMap.python.touch_audit import iter_touches, parse_kinds
from VisionMap.python.zone_sources import build_source
from VisionMap.python.zone_walker import _load_ohlcv

COLUMNS = [
    "timestamp", "bar_index", "zone_id", "zone_kind", "label", "direcao", "conf_score",
    "rsi_ok", "fvd_ok", "poc_ok", "sweep_ok", "horizon", "mfe_atr", "mae_atr",
    "ret_atr", "mfe_bar", "mae_bar",
    "angle_deg", "price_rising", "ratio",
    "tt_target_bars", "tt_stop_bars", "outcome_96",
    # causal next-line geometry (Fase 1 plano 2026-12-28, barra i / zones_at(i))
    "dist_entry_atr", "next_diag_id", "next_diag_dist_atr", "next_diag_price_at_i",
    "next_horiz_id", "next_horiz_dist_atr", "next_horiz_price_at_i",
]

#: horizonte do first-touch: espelho do MAX_HOLD_BARS do backtest (96)
WALK_BARS = 96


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


def _first_touch(close: np.ndarray, high: np.ndarray, low: np.ndarray,
                 i: int, direction: int, target_atr: float, stop_atr: float,
                 atr_i: float, walk: int = WALK_BARS) -> dict:
    """Primeiro toque de alvo/stop em `walk` barras (estudo (b), §5.1).

    Entrada = `close[i]`, alvo/stop em `close[i] ± dir*spec*ATR[i]` — mesma
    convenção do script `estudo56_walk96` que validou a perna. Empate
    intra-barra (alvo e stop tocados na mesma barra) = `both_bar` e as duas
    pernas recebem a barra (nenhuma creditada como vencedora isolada). Sem
    spec ou direção 0 → colunas vazias (`outcome_96 = ""`).
    """
    out = {"tt_target_bars": "", "tt_stop_bars": "", "outcome_96": ""}
    if direction == 0 or not (target_atr > 0 and stop_atr > 0):
        return out
    if not (atr_i > 0) or not np.isfinite(atr_i):
        return out
    entry = float(close[i])
    tgt = entry + direction * target_atr * float(atr_i)
    stop = entry - direction * stop_atr * float(atr_i)
    j1 = min(i + walk, len(close) - 1)
    tt_t: int | str = ""
    tt_s: int | str = ""
    outcome = "timeout"
    for j in range(i + 1, j1 + 1):
        hit_t = high[j] >= tgt if direction > 0 else low[j] <= tgt
        hit_s = low[j] <= stop if direction > 0 else high[j] >= stop
        if hit_t and hit_s:
            outcome = "both_bar"
            tt_t = j - i
            tt_s = j - i
            break
        if hit_t:
            outcome = "target"
            tt_t = j - i
            break
        if hit_s:
            outcome = "stop"
            tt_s = j - i
            break
    return {"tt_target_bars": tt_t, "tt_stop_bars": tt_s,
            "outcome_96": outcome}


def _next_line(zones, i: int, entry: float, direction: int, kind: str) -> dict:
    """Proxima linha de `kind` a frente de `entry` na direcao do trade (causal).

    Usa `zones_at(i)` (zonemap valido na barra i) e `z.price_at(i)` �?" sem
    pivô futuro. Distancia em preco (nao-ATR; o chamador normaliza por ATR_i).
    Retorna ids/precos vazios quando nao ha linha a frente (ex.: topo sem diag).
    """
    best = None  # (dist, zid, pz)
    for z in zones:
        if getattr(z, "kind", "") != kind:
            continue
        pz = float(z.price_at(i))
        dist = direction * (pz - entry)
        if dist <= 0:
            continue
        cand = (dist, str(z.id), pz)
        if best is None or cand[0] < best[0]:
            best = cand
    if best is None:
        return {"id": "", "dist": "", "price": ""}
    return {"id": best[1], "dist": float(best[0]), "price": float(best[2])}


def study_rows(m15: pd.DataFrame, zonemap: str, horizon: int = 40, *,
               kinds: tuple[str, ...] | list[str] = ("diagonal",),
               warmup: int = 0) -> list[dict]:
    source = build_source(zonemap, m15)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, None)
    close = builder.close; high = builder.high; low = builder.low
    rows = []
    for t in iter_touches(m15, source, n_label=horizon,
                          kinds=kinds, warmup=warmup):
        i = int(t["bar_index"])
        side = 1.0 if t["lado"] == "acima" else -1.0
        direction = _direcao(t["label"], side)
        conf = confluence_score(builder, atr, i, direction if direction else 1)
        m = _leg_metrics(close, high, low, atr, i, direction, horizon)
        # first-touch (��5.1): alvo/stop p50 da cǸlula (mesma spec do D38)
        direcao = ("buy" if direction > 0
                   else ("sell" if direction < 0 else "none"))
        spec = exit_for(direcao, int(conf["conf_score"]), "p50")
        atr_i = float(atr[i])
        if spec is None:
            ft = {"tt_target_bars": "", "tt_stop_bars": "", "outcome_96": ""}
        else:
            ft = _first_touch(close, high, low, i, direction,
                              spec.target_atr, spec.stop_atr, atr_i)
        entry = float(close[i])
        # geometria causal da proxima linha (Fase 1 plano 2026-12-28)
        zones = source.zones_at(i)
        if direction == 0:
            nd = nh = {"id": "", "dist": "", "price": ""}
        else:
            nd = _next_line(zones, i, entry, direction, "diagonal")
            nh = _next_line(zones, i, entry, direction, "horizontal")
        dist_entry_atr = ((entry - float(t["zone_price"])) / atr_i
                          if (atr_i > 0 and np.isfinite(atr_i)) else "")
        nd_atr = (nd["dist"] / atr_i) if (nd["dist"] != "" and atr_i > 0) else ""
        nh_atr = (nh["dist"] / atr_i) if (nh["dist"] != "" and atr_i > 0) else ""
        rows.append({
            "timestamp": t["timestamp"], "bar_index": i,
            "zone_id": t["zone_id"], "zone_kind": t.get("zone_kind", ""),
            "label": t["label"],
            "direcao": direcao,
            "conf_score": conf["conf_score"],
            "rsi_ok": conf["rsi_ok"], "fvd_ok": conf["fvd_ok"],
            "poc_ok": conf["poc_ok"], "sweep_ok": conf["sweep_ok"],
            "angle_deg": t.get("angle_deg", ""),
            "price_rising": t.get("price_rising", ""),
            "ratio": t.get("ratio", ""),
            **m,
            **ft,
            "dist_entry_atr": dist_entry_atr,
            "next_diag_id": nd["id"], "next_diag_dist_atr": nd_atr,
            "next_diag_price_at_i": nd["price"],
            "next_horiz_id": nh["id"], "next_horiz_dist_atr": nh_atr,
            "next_horiz_price_at_i": nh["price"],
        })
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description="Estudo pernas pos-reacao em diagonais")
    ap.add_argument("--zonemap", required=True)
    ap.add_argument("--m15", required=True)
    ap.add_argument("--since", default=None)
    ap.add_argument("--horizon", type=int, default=40)
    ap.add_argument("--kinds", default=None,
                    help="csv de TOUCH_KINDS (default: diagonal); "
                         "ex.: diagonal,horizontal")
    ap.add_argument("--warmup", type=int, default=0,
                    help="descarta toques com âncora antes desta barra "
                         "(dataset usou 850)")
    ap.add_argument("--out", default="VisionMap/output/diag_leg_study.csv")
    a = ap.parse_args()
    m15 = _load_ohlcv(a.m15)
    if a.since:
        m15 = m15.loc[pd.Timestamp(a.since):]
    rows = study_rows(m15, a.zonemap, a.horizon,
                      kinds=parse_kinds(a.kinds), warmup=a.warmup)
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in COLUMNS})
    print(f"diag_leg_study: {len(rows)} linhas -> {out}")


if __name__ == "__main__":
    main()
