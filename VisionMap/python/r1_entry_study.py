"""Fase 1.4: populacao REAL de entradas R1 + features causais (PLANO-APRENDIZADO-DIRECAO-SAIDA-R1-20261228 §Fase 1.4).

Gera um dataset de sinais de `gen_mode_heuristic` (mesma regra/heuristica do
backtest B-heur) com os gates D36 (`ma_cross ∧ ltf`) e o piso de risco D50/D51
(`filter_min_risk`, 6.0 no XAUUSD) — corrige o gap de `ANALISE-DIAGONAIS` §7.3
("toques ≈ mas ≠ entradas R1"): a escala de episódios (diag_leg_study) mede
TOQUES; este estudo mede as ENTRADAS que o sistema realmente geraria.

Colunas aditivas causais na barra `i` (espelho do estudo de toques, §Fase 1.3):
confluencia, touch_stats, inclinacao (`angle_deg`/`price_rising`/`ratio`),
geometria da proxima linha (`_next_line` via `zones_at(i)`), snapshot
`lines_ahead` (linhas a frente p/ os candidatos de alvo da Fase 2),
primitivas de saida (`tgt_p50_atr`/`stp_p50_atr`/`stp_linha_atr`/`stp_min_atr`)
e o desfecho baseline first-touch 96 (`_first_touch` com o proprio sl/tp do
sinal) + pernas 40 barras (`_leg_metrics`, paridade com a escala de toques).

Sem lookahead: tudo derivado de `zones_at(i)`/features ate `i`; o first-touch
caminha a partir de `i+1`. Nao altera regra de producao (script aditivo).

Modo ``--candidates`` (Fase 3 — ANALISE-MODELO-DIRECAO-FASE3 §2, dataset B):
emite TODOS os candidatos elegiveis (melhor por LADO por barra, pos
filtros R1 + reacao + gates D36 + piso D50) em vez de so o vencedor da
regra — inclui o contrafactual do outro lado, que e o que o modelo de
direcao pontua (``P x RR`` entre below/above). Colunas novas:
``rule_pick`` (escolha pre-gates da regra: buy se houver, senao sell), ``gates_ok``,
``min_risk_ok``, ``eligible`` (= gates_ok e min_risk_ok), ``n_lines_ahead``
e ``v2_*`` (as 25 FEATURE_COLUMNS do classificador de zona, baseline (c);
``v2_h1_bias`` fica 0=neutro sem ``--h1``). O conjunto ``rule_pick & eligible`` e
por construcao identico ao modo vencedor (teste de paridade).

Uso:
    python -m VisionMap.python.r1_entry_study --m15 <merged M15> --m5 <merged M5> \
        --zonemaps <json...> --out VisionMap/output/r1_entries_20261228.csv
    ... --candidates --out VisionMap/output/r1_candidates_20261228.csv
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.backtest_compare import (
    DEFAULT_EXIT_MODE,
    DEFAULT_EXIT_VARIANT,
    DEFAULT_WARMUP,
    HEUR_MAX_BARS_SINCE,
    HEUR_MAX_DIST_ATR,
    _dist_exit,
    _make_signal,
    _reaction,
    filter_min_risk,
    gen_mode_heuristic,
)
from VisionMap.python.diag_confluence import confluence_score
from VisionMap.python.diag_exit import exit_for
from VisionMap.python.diag_leg_study import _first_touch, _leg_metrics, _next_line
from VisionMap.python.feature_builder import (
    FEATURE_COLUMNS,
    FeatureBuilder,
    map_context,
)
from VisionMap.python.heur_gates import (
    DEFAULT_HEUR_GATES,
    apply_gates,
    build_gate_contexts,
)
from VisionMap.python.labels import TOL_ATR_MULT
from VisionMap.python.market_data import atr as atr_series
from VisionMap.python.zone_sources import build_source
from VisionMap.python.zone_walker import _load_ohlcv

COLUMNS = [
    "timestamp", "bar_index", "zonemap", "zone_id", "zone_kind", "direcao",
    "level", "entry", "sl", "tp", "tp2", "rr", "atr14",
    "conf_score", "rsi_ok", "fvd_ok", "poc_ok", "sweep_ok",
    "touch_count_50", "touch_count_200", "bars_since_touch",
    "angle_deg", "price_rising", "ratio", "dist_entry_atr",
    "next_diag_id", "next_diag_dist_atr", "next_diag_price_at_i",
    "next_horiz_id", "next_horiz_dist_atr", "next_horiz_price_at_i",
    "lines_ahead",
    "tgt_p50_atr", "stp_p50_atr", "stp_linha_atr", "stp_min_atr",
    "tt_target_bars", "tt_stop_bars", "outcome_96",
    "horizon", "mfe_atr", "mae_atr", "ret_atr", "mfe_bar", "mae_bar",
]

#: horizonte do first-touch: espelho do MAX_HOLD_BARS do backtest (96)
WALK_BARS = 96
#: maximo de linhas a frente no snapshot `lines_ahead` (candidatos Fase 2)
MAX_LINES_AHEAD = 20

#: colunas do modo --candidates (Fase 3): flags de elegibilidade + baseline (c)
CANDIDATE_COLUMNS = (
    COLUMNS
    + ["rule_pick", "gates_ok", "min_risk_ok", "eligible", "n_lines_ahead"]
    + [f"v2_{c}" for c in FEATURE_COLUMNS]
)


def _zlabel(zonemap: str) -> str:
    """Label da fonte: `zonemap_ref.json` -> `ref`; `zonemap_auto_20260515` -> `auto_20260515`."""
    stem = Path(zonemap).stem
    return stem[len("zonemap_"):] if stem.startswith("zonemap_") else stem


def _lines_ahead(zones, i: int, entry: float, direction: int,
                 atr_i: float) -> str:
    """Snapshot causal das linhas a frente da entrada (ordem crescente de distancia).

    Formato `kind:id:dist_atr:price|...` (max `MAX_LINES_AHEAD`); a Fase 2
    reconstroi os alvos candidatos (1a linha / 1a diagonal alem de MIN_RR*risk)
    sem precisar do zonemap de novo. Distancia > 0 = a frente no sentido do
    trade (mesma convencao de `_next_line`).
    """
    ahead: list[tuple[float, str, str, float]] = []
    for z in zones:
        pz = float(z.price_at(i))
        d = direction * (pz - entry)
        if d <= 0:
            continue
        ahead.append((d, str(getattr(z, "kind", "")), str(z.id), pz))
    ahead.sort()
    parts = [
        f"{kind}:{zid}:{d / atr_i:.5f}:{pz:.5f}"
        for d, kind, zid, pz in ahead[:MAX_LINES_AHEAD]
    ]
    return "|".join(parts)


def _row_from_signal(sig, z, zones, *, m15: pd.DataFrame, atr: np.ndarray,
                     builder: FeatureBuilder, zonemap: str,
                     horizon: int = 40) -> dict | None:
    """Linha (uma por sinal) com features causais da barra `i` — bloco unico
    do modo vencedor e do modo --candidates (paridade por construcao)."""
    i = int(sig.entry_bar)
    atr_i = float(atr[i])
    if not (atr_i > 0):
        return None
    direction = int(sig.direction)
    direcao = "buy" if direction > 0 else "sell"
    entry = float(sig.entry)
    conf = confluence_score(builder, atr, i, direction)
    tol = TOL_ATR_MULT * atr_i
    stats = builder.touch_stats(i, z, tol) if z is not None else {}
    #-- geometria causal da barra i --------------------------------------
    ang = getattr(z, "angle_deg", None) if z is not None else None
    ratio = getattr(z, "ratio", None) if z is not None else None
    zone_kind = str(getattr(z, "kind", "")) if z is not None else ""
    nd = _next_line(zones, i, entry, direction, "diagonal")
    nh = _next_line(zones, i, entry, direction, "horizontal")
    atr_den = atr_i
    dist_entry_atr = (entry - float(sig.level)) / atr_den
    nd_atr = (nd["dist"] / atr_den) if nd["dist"] != "" else ""
    nh_atr = (nh["dist"] / atr_den) if nh["dist"] != "" else ""
    #-- primitivas de saida (candidatos da Fase 2) ------------------------
    stp_linha = abs(entry - float(sig.sl)) / atr_den
    spec = exit_for(direcao, int(conf["conf_score"]), "p50")
    tgt_p50 = float(spec.target_atr) if spec is not None else ""
    stp_p50 = float(spec.stop_atr) if spec is not None else ""
    stp_min = (min(stp_linha, float(spec.stop_atr))
               if spec is not None else "")
    #-- desfechos: first-touch 96 com o sl/tp proprio do sinal -----------
    tgt_atr = abs(float(sig.tp) - entry) / atr_den
    ft = _first_touch(builder.close, builder.high, builder.low, i, direction,
                      tgt_atr, stp_linha, atr_i, walk=WALK_BARS)
    m = _leg_metrics(builder.close, builder.high, builder.low, atr, i,
                     direction, horizon)
    return {
        "timestamp": str(m15.index[i]), "bar_index": i,
        "zonemap": zonemap, "zone_id": sig.zone_id,
        "zone_kind": zone_kind, "direcao": direcao,
        "level": float(sig.level), "entry": entry, "sl": float(sig.sl),
        "tp": float(sig.tp), "tp2": float(sig.tp2), "rr": float(sig.rr),
        "atr14": atr_i,
        "conf_score": conf["conf_score"], "rsi_ok": conf["rsi_ok"],
        "fvd_ok": conf["fvd_ok"], "poc_ok": conf["poc_ok"],
        "sweep_ok": conf["sweep_ok"],
        "touch_count_50": stats.get("touch_count_50", ""),
        "touch_count_200": stats.get("touch_count_200", ""),
        "bars_since_touch": stats.get("bars_since_touch", ""),
        "angle_deg": "" if ang is None else float(ang),
        "price_rising": "" if ang is None else bool(ang < 0),
        "ratio": "" if ratio is None else float(ratio),
        "dist_entry_atr": dist_entry_atr,
        "next_diag_id": nd["id"], "next_diag_dist_atr": nd_atr,
        "next_diag_price_at_i": nd["price"],
        "next_horiz_id": nh["id"], "next_horiz_dist_atr": nh_atr,
        "next_horiz_price_at_i": nh["price"],
        "lines_ahead": _lines_ahead(zones, i, entry, direction, atr_den),
        "tgt_p50_atr": tgt_p50, "stp_p50_atr": stp_p50,
        "stp_linha_atr": stp_linha, "stp_min_atr": stp_min,
        **ft, **m,
    }


def entry_rows(m15: pd.DataFrame, source, *, zonemap: str,
               atr: np.ndarray, builder: FeatureBuilder,
               gate_ctxs: dict | None = None,
               gates: tuple[str, ...] = DEFAULT_HEUR_GATES,
               exit_variant: str | None = DEFAULT_EXIT_VARIANT,
               exit_mode: str = DEFAULT_EXIT_MODE,
               min_risk_usd: float = 6.0,
               horizon: int = 40) -> list[dict]:
    """Linhas (uma por sinal R1 pos-gates/pos-piso) com features causais da barra i.

    `gates=()` + `gate_ctxs=None` = R1 pura (sem D36) — usado nos testes.
    `min_risk_usd=0` desliga o piso D50 (nos testes o fixture tem risco < 6).
    """
    sigs = gen_mode_heuristic(m15, source, atr, builder, gates=gates,
                              gate_ctxs=gate_ctxs, exit_variant=exit_variant,
                              exit_mode=exit_mode)
    if min_risk_usd > 0.0:
        sigs = filter_min_risk(sigs, min_risk_usd)
    rows: list[dict] = []
    zones_cache: dict[int, list] = {}
    for sig in sigs:
        i = int(sig.entry_bar)
        if i not in zones_cache:
            zones_cache[i] = source.zones_at(i)
        zones = zones_cache[i]
        z = next((zz for zz in zones if str(zz.id) == str(sig.zone_id)), None)
        row = _row_from_signal(sig, z, zones, m15=m15, atr=atr,
                               builder=builder, zonemap=zonemap,
                               horizon=horizon)
        if row is not None:
            rows.append(row)
    return rows


def _v2_features(builder: FeatureBuilder, source, i: int, z, lines4,
                 cache: dict) -> dict:
    """As 25 FEATURE_COLUMNS do classificador de zona (baseline (c) Fase 3).

    Espelho do `zone_walker.iter_rows` (bar_feats + map_context + confluence
    + `build_row`); chaves prefixadas `v2_` para nao colidir com as colunas
    proprias do dataset de entradas. `h1_bias` e 0 (neutro) quando sem `--h1`.
    """
    step = source.step_at(i)
    bar_feats = builder.bar_features(i)
    bar_feats.update(map_context(source, builder, i))
    conf_feats = builder.confluence_features(i, lines4)
    zstep = getattr(z, "step", float("nan"))
    use_step = zstep if (zstep is not None and math.isfinite(zstep)) else step
    feats = builder.build_row(i, z, lines4, use_step, cache,
                              bar_feats=bar_feats, confluence=conf_feats)
    out: dict = {}
    for k in FEATURE_COLUMNS:
        v = feats.get(k, "")
        if isinstance(v, np.floating):
            v = float(v)
        elif isinstance(v, np.integer):
            v = int(v)
        out[f"v2_{k}"] = v
    return out


def candidate_rows(m15: pd.DataFrame, source, *, zonemap: str,
                   atr: np.ndarray, builder: FeatureBuilder,
                   gate_ctxs: dict | None = None,
                   gates: tuple[str, ...] = DEFAULT_HEUR_GATES,
                   exit_variant: str | None = DEFAULT_EXIT_VARIANT,
                   exit_mode: str = DEFAULT_EXIT_MODE,
                   min_risk_usd: float = 6.0,
                   horizon: int = 40) -> list[dict]:
    """Dataset B da Fase 3: TODOS os candidatos elegiveis (1 por lado/barra).

    Espelho exato de `gen_mode_heuristic` na selecao do candidato por lado
    (mesmo tie-break `(conf, d)`, mesmos filtros, `_reaction`, `_make_signal`
    com a mesma saida) + avaliacao independente dos gates D36 e do piso D50
    por candidato → colunas `gates_ok`/`min_risk_ok`/`eligible`.
    `rule_pick` = escolha PRE-gates da regra R1 (below-first: a linha `buy`
    emitida na barra, ou `sell` se so houver `sell`; `gen_mode_heuristic`
    so tenta `above` quando o melhor `below` nao forma sinal antes dos
    gates). Assim `rule_pick` existe em toda barra com candidato emitido,
    inclusive quando o lado da regra reprova no gate (e o outro passa), e
    ``rule_pick ∧ eligible`` ≡ `entry_rows` (teste de paridade).
    O lado contrafactual (que a regra nao escolheria) tambem e emitido — e
    ele que permite treinar/pontuar `P(direcao correta) x RR` (Fase 3).
    """
    if gates and gate_ctxs is None:
        gate_ctxs = build_gate_contexts(m15, atr, gates, builder=builder)
    n = len(m15)
    closes = builder.close
    opens = m15["open"].to_numpy(float)
    highs = m15["high"].to_numpy(float)
    lows = m15["low"].to_numpy(float)
    v2_cache: dict = {}
    rows: list[dict] = []
    for i in range(DEFAULT_WARMUP, n):
        atr_i = float(atr[i])
        if not (atr_i > 0):
            continue
        zones = source.zones_at(i)
        if not zones:
            continue
        lines_px = [z.price_at(i) for z in zones]
        lines4 = [(str(z.id), float(z.price_at(i)), str(getattr(z, "kind", "")),
                   getattr(z, "ratio", None)) for z in zones]
        close = float(closes[i])
        tol = TOL_ATR_MULT * atr_i
        o, h, l, c = float(opens[i]), float(highs[i]), float(lows[i]), close

        cands = []
        for z, lv in zip(zones, lines_px):
            d = (close - lv) / atr_i
            if abs(d) > HEUR_MAX_DIST_ATR or d == 0.0:
                continue
            stats = builder.touch_stats(i, z, tol)
            recent_touch = (stats["touch_count_50"] >= 1
                            and stats["bars_since_touch"] <= HEUR_MAX_BARS_SINCE)
            is_diag = getattr(z, "kind", "") == "diagonal"
            if not is_diag and not recent_touch:
                continue
            touch_conf = int(stats["touch_count_200"]) + (10 if recent_touch else 0)
            conf = touch_conf
            cscore: int | None = None
            if is_diag:
                extra = confluence_score(builder, atr, i, +1 if d > 0 else -1)
                cscore = int(extra["conf_score"])
                conf += 20 * cscore
            cands.append((d, lv, z, conf, cscore))

        below = [t for t in cands if t[0] > 0]
        above = [t for t in cands if t[0] < 0]
        picks: list[tuple[int, tuple]] = []
        if below:
            picks.append((+1, max(below, key=lambda t: (t[3], t[0]))))
        if above:
            picks.append((-1, min(above, key=lambda t: (-t[3], t[0]))))

        bar_start = len(rows)
        for side, (_d, lv, z, _conf, cs) in picks:
            if not _reaction(o, h, l, c, lv, side, tol):
                continue
            sig = _make_signal(i, side, lv, close, atr_i, lines_px, z.id,
                               exit_atr=_dist_exit(exit_variant, side, z, cs),
                               exit_mode=exit_mode)
            if sig is None:
                continue
            sig.source = z.source
            gates_ok = (not gates) or bool(apply_gates(
                gates, gate_ctxs, i, side, zone=z, level=sig.level))
            floor_ok = (min_risk_usd <= 0.0) or bool(
                filter_min_risk([sig], min_risk_usd))
            row = _row_from_signal(sig, z, zones, m15=m15, atr=atr,
                                   builder=builder, zonemap=zonemap,
                                   horizon=horizon)
            if row is None:
                continue
            row["rule_pick"] = False
            row["gates_ok"] = gates_ok
            row["min_risk_ok"] = floor_ok
            row["eligible"] = bool(gates_ok and floor_ok)
            la = row.get("lines_ahead") or ""
            row["n_lines_ahead"] = len(la.split("|")) if la else 0
            row.update(_v2_features(builder, source, i, z, lines4, v2_cache))
            rows.append(row)
        bar_rows = rows[bar_start:]
        if bar_rows:
            chosen = next((k for k, r in enumerate(bar_rows)
                           if r["direcao"] == "buy"), 0)
            bar_rows[chosen]["rule_pick"] = True
    return rows


def main(argv=None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        description="Fase 1.4 - populacao real de entradas R1 + gates D36")
    ap.add_argument("--m15", required=True)
    ap.add_argument("--m5", required=True,
                    help="dataset M5 (gate ltf, D29; obrigatorio nos gates D36)")
    ap.add_argument("--h1", default=None,
                    help="dataset H1 (features do builder; opcional)")
    ap.add_argument("--zonemaps", nargs="+", required=True)
    ap.add_argument("--since", default=None)
    ap.add_argument("--out", default="VisionMap/output/r1_entries.csv")
    ap.add_argument("--min-risk-usd", type=float, default=6.0,
                    help="piso D50/D51 |entry-sl| (6.0 no XAUUSD; 0 = off)")
    ap.add_argument("--exit", default=DEFAULT_EXIT_MODE,
                    help="saida da R1 (default D38: hmin)")
    ap.add_argument("--exit-variant", default=DEFAULT_EXIT_VARIANT,
                    help="variante D37 (default p50)")
    ap.add_argument("--heur-gate", default=",".join(DEFAULT_HEUR_GATES),
                    help="gates AND (default D36: ma_cross,ltf; vazio = R1 pura)")
    ap.add_argument("--candidates", action="store_true",
                    help="modo dataset B da Fase 3: todos os candidatos "
                         "elegiveis por lado (colunas CANDIDATE_COLUMNS)")
    a = ap.parse_args(argv)
    gates = tuple(g.strip() for g in a.heur_gate.split(",") if g.strip())

    m15 = _load_ohlcv(a.m15)
    if a.since:
        m15 = m15.loc[pd.Timestamp(a.since):]
    needs_m5 = any(g == "ltf" or g.startswith("wyckoff_") for g in gates)
    m5 = _load_ohlcv(a.m5) if needs_m5 and a.m5 else None
    h1 = _load_ohlcv(a.h1) if a.h1 else None
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1)
    gate_ctxs = build_gate_contexts(m15, atr, gates, builder=builder, m5=m5)

    print(f"M15: {len(m15)} barras {m15.index[0]} -> {m15.index[-1]}",
          file=sys.stderr)
    if h1 is None and a.candidates:
        print("AVISO: sem --h1 → v2_h1_bias=0 neutro (baseline (c) degradada)",
              file=sys.stderr)
    gen = candidate_rows if a.candidates else entry_rows
    all_rows: list[dict] = []
    for zm in a.zonemaps:
        label = _zlabel(zm)
        rows = gen(m15, build_source(zm, m15), zonemap=label,
                   atr=atr, builder=builder, gate_ctxs=gate_ctxs,
                   gates=gates, exit_variant=a.exit_variant,
                   exit_mode=a.exit, min_risk_usd=a.min_risk_usd)
        all_rows.extend(rows)
        print(f"  {label}: {len(rows)} "
              f"{'candidatos' if a.candidates else 'entradas'}",
              file=sys.stderr)

    out = Path(a.out)
    if a.candidates and out.name == "r1_entries.csv":
        out = out.with_name("r1_candidates.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    cols = CANDIDATE_COLUMNS if a.candidates else COLUMNS
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in all_rows:
            w.writerow({k: r.get(k, "") for k in cols})
    if all_rows:
        outcomes = pd.Series([r["outcome_96"] for r in all_rows]
                             ).value_counts().to_dict()
        print(f"outcome_96: {outcomes}", file=sys.stderr)
        if a.candidates:
            elig = sum(1 for r in all_rows if r.get("eligible"))
            picks = sum(1 for r in all_rows if r.get("rule_pick"))
            sides: dict[int, set] = {}
            for r in all_rows:
                if r.get("eligible"):
                    sides.setdefault(int(r["bar_index"]), set()).add(
                        r["direcao"])
            contested = sum(1 for s in sides.values() if len(s) == 2)
            print(f"eligible: {elig} | rule_pick: {picks} | "
                  f"barras com os 2 lados elegiveis: {contested}",
                  file=sys.stderr)
    label_out = "candidatos" if a.candidates else "entradas"
    print(f"r1_entry_study: {len(all_rows)} {label_out} -> {out}",
          file=sys.stderr)


if __name__ == "__main__":
    main()
