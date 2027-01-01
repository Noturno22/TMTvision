"""Varredura de gates de confluência: R1 pura vs R1+gate, MESMO harness
com custos (HANDOFF-HEUR-GATES-2026-12-17 §5–§7).

Protocolo: 1 gate por vez na avaliação individual; **fase 2** (liberada
após os 7 avaliados isolados) aceita lista `--gate a,b` para o AND
combinado (ex.: `ma_cross,ltf` — HEUR-GATES §próxima ação). Veredito:

- **KEEP**: `netR >= baseline` E `PF >= baseline`, `n_trades >= 50` e
  `maxDD <= 1.2 x baseline`;
- **INCONCLUSIVO**: `n_trades < 50` (NÃO é DROP — calibrar janela/sep.
  antes de concluir; §8 do handoff);
- **DROP**: qualquer critério de KEEP falhando com `n_trades >= 50`.

Frase-guia: acurácia não é lucro — gate só fica se sobreviver à
comparação com custos contra a baseline R1 no mesmo run.

Uso:
    python -m VisionMap.python.sweep_gates --gate liq_sweep --spread 0.20
    python -m VisionMap.python.sweep_gates --gate ma_cross,ltf --spread 0.20
    python -m VisionMap.python.sweep_gates --gate liq_sweep --source zonemap
    python -m VisionMap.python.sweep_gates --gate diag_reject \
        --m15 dataset/XAUUSD_M5.csv --zonemap <bigmap> \
        --diag-reject-min 0.8 --spread 0.20
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from VisionMap.python.backtest_compare import (  # noqa: E402
    MODE_B_HEUR,
    _model_candidates,
    filter_source,
    gen_mode_heuristic,
    simulate,
)
from VisionMap.python.feature_builder import FeatureBuilder  # noqa: E402
from VisionMap.python.heur_gates import (  # noqa: E402
    ANGLE_MIN_DEG,
    DIAG_REJECT_MIN,
    GATES,
    LIQ_MIN_SEP_ATR,
    LIQ_WINDOW_BARS,
    OTE_MAX_RETR,
    OTE_MIN_LEG_ATR,
    OTE_MIN_RETR,
    TOP_DOWN_FAST,
    TOP_DOWN_SLOW,
    build_gate_contexts,
)
from VisionMap.python.market_data import atr as atr_series  # noqa: E402
from VisionMap.python.wyckoff import (  # noqa: E402
    RANGE_ATR_MULT,
    SLOPE_FLAT_ATR_MULT,
    TOUCH_TOL_ATR_MULT,
)
from VisionMap.python.zone_sources import build_source  # noqa: E402
from VisionMap.python.zone_walker import (  # noqa: E402
    DEFAULT_WARMUP,
    _load_ohlcv,
)

MIN_TRADES_GATE = 50        # abaixo = inconclusivo (não DROP)
MAX_DD_TOLERANCE = 1.2      # maxDD não piora > 20%
SPREAD_DEFAULT = 0.20       # spread de teste congelado neste plano


def evaluate_gate(base, gated) -> tuple[str, list[str]]:
    """Veredito por gate (critérios congelados §2 do handoff)."""
    if gated.n_trades < MIN_TRADES_GATE:
        return "INCONCLUSIVO", [
            f"n_trades={gated.n_trades} < {MIN_TRADES_GATE} "
            f"(calibrar janela/sep. antes de DROP; §8)"]
    reasons: list[str] = []
    if gated.total_r < base.total_r:
        reasons.append(
            f"netR {gated.total_r:.2f} < baseline {base.total_r:.2f}")
    if gated.profit_factor < base.profit_factor:
        reasons.append(
            f"PF {gated.profit_factor:.2f} < baseline {base.profit_factor:.2f}")
    if gated.max_drawdown_r > MAX_DD_TOLERANCE * base.max_drawdown_r:
        reasons.append(
            f"maxDD {gated.max_drawdown_r:.2f} > "
            f"{MAX_DD_TOLERANCE}x baseline {base.max_drawdown_r:.2f}")
    return ("KEEP" if not reasons else "DROP"), reasons


def render_report(gate: str, base, gated, verdict: str, reasons: list[str],
                  meta: dict) -> str:
    lines = [
        f"# SWEEP DE GATE — `{gate}` vs R1 pura (custos)",
        "",
        f"> Gerado: {meta['created_at']} | periodo {meta['period_start']} -> "
        f"{meta['period_end']} | {meta['bars']} barras M15 | "
        f"warmup={DEFAULT_WARMUP} | fonte={meta['source']} | "
        f"spread={meta['spread']}",
        "> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline "
        "intacta), MESMO harness/simulador nos dois lados.",
        "",
        "| Metrica | R1 pura (baseline) | R1+gate |",
        "|---|---|---|",
        f"| N trades | {base.n_trades} | {gated.n_trades} |",
        f"| Win rate | {base.win_rate * 100:.1f}% | "
        f"{gated.win_rate * 100:.1f}% |",
        f"| PF (R) | {base.profit_factor:.2f} | "
        f"{gated.profit_factor:.2f} |",
        f"| netR (liquido) | {base.total_r:.2f} | {gated.total_r:.2f} |",
        f"| Total R bruto | {base.total_r_gross:.2f} | "
        f"{gated.total_r_gross:.2f} |",
        f"| Custos (R) | {base.cost_total_r:.2f} | "
        f"{gated.cost_total_r:.2f} |",
        f"| Max drawdown (R) | {base.max_drawdown_r:.2f} | "
        f"{gated.max_drawdown_r:.2f} |",
        f"| Expectativa (R/trade) | {base.expectancy_r:.3f} | "
        f"{gated.expectancy_r:.3f} |",
        "",
        f"**Veredito: {verdict}**"
        + ("" if not reasons else " — " + "; ".join(reasons)),
        "",
        "Criterio KEEP (congelado): netR >= baseline E PF >= baseline, "
        f"n_trades >= {MIN_TRADES_GATE}, maxDD <= {MAX_DD_TOLERANCE}x "
        "baseline; spread de teste 0.20.",
    ]
    if meta.get("diag_angle") is not None:
        lines.insert(3, f"> Parametros diag_angle: {meta['diag_angle']}")
    if meta.get("diag_reject") is not None:
        lines.insert(3, f"> Parametros diag_reject: {meta['diag_reject']}")
    if meta.get("ote") is not None:
        lines.insert(3, f"> Parametros ote: {meta['ote']}")
    if meta.get("rsi_div") is not None:
        lines.insert(3, f"> Parametros rsi_div: {meta['rsi_div']}")
    if meta.get("top_down") is not None:
        lines.insert(3, f"> Parametros top_down: {meta['top_down']}")
    return "\n".join(lines) + "\n"


def _key(s):
    return (s.entry_bar, s.zone_id, s.direction)


def render_calibration(gate: str, base, rows: list[dict], verdict: str,
                       reasons: list[str], meta: dict) -> str:
    """Grade de calibração (§8): janela 2–6 × sep 0.5/0.25 antes de concluir."""
    lines = [
        f"# CALIBRACAO DE GATE — `{gate}` vs R1 pura (custos)",
        "",
        f"> Gerado: {meta['created_at']} | periodo {meta['period_start']} -> "
        f"{meta['period_end']} | {meta['bars']} barras M15 | "
        f"warmup={DEFAULT_WARMUP} | fonte={meta['source']} | "
        f"spread={meta['spread']}",
        "> §8 do handoff: com n_trades < 50 no default, calibrar janela "
        "(2–6 barras) e sep. mínima (0.5→0.25·ATR) ANTES de concluir. "
        "Mesmo harness nos dois lados; baseline R1 pura única p/ toda a grade.",
        "",
        "| janela | sep (ATR) | N trades | WR | PF (R) | netR | maxDD (R) "
        "| Veredito |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['window']} | {r['sep']} | {r['n_trades']} | "
            f"{r['win_rate'] * 100:.1f}% | {r['pf']:.2f} | "
            f"{r['net_r']:.2f} | {r['maxdd']:.2f} | {r['verdict']} |")
    lines += [
        "",
        f"**Veredito final: {verdict}**"
        + ("" if not reasons else " — " + "; ".join(reasons)),
        "",
        f"Baseline R1 pura (única): n={base.n_trades}, "
        f"PF {base.profit_factor:.2f}, netR {base.total_r:.2f}, "
        f"maxDD {base.max_drawdown_r:.2f}.",
        "",
        "Regra de escolha quando o default é INCONCLUSIVO: entre as "
        "configurações conclusivas (n >= "
        f"{MIN_TRADES_GATE}), vale a MAIS CONSERVADORA (menor alívio em "
        "relação ao default). Se nenhuma conclusiva -> INCONCLUSIVO final.",
    ]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        description="R1 pura vs R1+gate com custos (1 gate ou lista AND)")
    ap.add_argument("--gate", required=True,
                    help="gate(s): nome único (liq_sweep) ou lista AND "
                         "separada por vírgula (ma_cross,ltf)")
    ap.add_argument("--spread", type=float, default=SPREAD_DEFAULT,
                    help="spread em preco (default 0.20, congelado no plano)")
    ap.add_argument("--commission-r", type=float, default=0.0)
    ap.add_argument("--source", choices=("zonemap", "all"), default="all",
                    help="restringe a uma fonte de zonas (recorte zonemap)")
    ap.add_argument("--window", type=int, default=LIQ_WINDOW_BARS,
                    help="janela do liq_sweep em barras M15 (default 3)")
    ap.add_argument("--min-sep", type=float, default=LIQ_MIN_SEP_ATR,
                    help="separacao minima do vizinho em ATR (default 0.5)")
    ap.add_argument("--angle-min", type=float, default=ANGLE_MIN_DEG,
                    help="gate diag_angle: |angle| minimo em graus "
                         f"(default {ANGLE_MIN_DEG})")
    ap.add_argument("--diag-exclude", default="",
                    help="gate diag_angle: ids de diagonal a excluir "
                         "(separados por virgula, ex.: D2)")
    ap.add_argument("--diag-reject-min", type=float,
                    default=DIAG_REJECT_MIN,
                    help="gate diag_reject: limiar minimo de P(REJECT) "
                         f"(default {DIAG_REJECT_MIN}; grade 0.5/0.65/0.8)")
    ap.add_argument("--ote-band", default=None,
                    help="gate ote: banda OTE 'min,max' (default D25 "
                         "0.618,0.79; grade D45 usa 0.5,0.79 / 0.5,0.886)")
    ap.add_argument("--ote-leg", type=float, default=None,
                    help="gate ote: perna minima em ATR (default D25 1.0; "
                         "grade D45 testa 0.75)")
    ap.add_argument("--rsi-age", type=int, default=None,
                    help="gate rsi_div: janela de idade do par em barras "
                         "M15 (default D27 = so o par mais recente; "
                         "grade D48 usa 48/96/192)")
    ap.add_argument("--top-down-fast", type=int, default=TOP_DOWN_FAST,
                    help="gate top_down: SMA rapida do viés D1 em dias "
                         f"(default D58 {TOP_DOWN_FAST})")
    ap.add_argument("--top-down-slow", type=int, default=TOP_DOWN_SLOW,
                    help="gate top_down: SMA lenta do viés D1 em dias "
                         f"(default D58 {TOP_DOWN_SLOW}; grade so se "
                         "INCONCLUSIVO)")
    ap.add_argument("--wyckoff-flat", type=float, default=None,
                    help="gate wyckoff_*: slope flat |slope|<=mult*ATR "
                         f"(default {SLOPE_FLAT_ATR_MULT}; diagnostico "
                         "2026-12-23: grade 0.10/0.20)")
    ap.add_argument("--wyckoff-tol", type=float, default=None,
                    help="gate wyckoff_*: tolerancia de toque em ATR "
                         f"(default {TOUCH_TOL_ATR_MULT}; grade 0.50/1.00)")
    ap.add_argument("--wyckoff-min-touches", type=int, default=None,
                    help="gate wyckoff_*: min de toques por linha "
                         "(default 2; grade 1)")
    ap.add_argument("--wyckoff-range", type=float, default=None,
                    help="gate wyckoff_*: largura max da faixa em ATR "
                         f"(default {RANGE_ATR_MULT}; grade 2.0)")
    ap.add_argument("--calibrate", action="store_true",
                    help="grade §8: janela 2..6 x sep {0.5,0.25} no mesmo run")
    ap.add_argument("--m15", default=str(_ROOT / "dataset" / "XAUUSD_M15.csv"))
    ap.add_argument("--h1", default=str(_ROOT / "dataset" / "XAUUSD_H1.csv"))
    ap.add_argument("--m5", default=str(_ROOT / "dataset" / "XAUUSD_M5.csv"),
                    help="dataset M5 (gate ltf, D29; só carregado no gate)")
    ap.add_argument("--zonemap", default=str(
        Path(__file__).resolve().parent / "zones" / "zonemap_ref.json"))
    ap.add_argument("--since", default=None)
    ap.add_argument("--symbol", default="XAUUSDm")
    ap.add_argument("--report", default=None,
                    help="caminho do .md (default: "
                         "Docs/status/SWEEP-GATES-<gate>-<data>.md)")
    args = ap.parse_args(argv)

    gates = tuple(g.strip() for g in args.gate.split(",") if g.strip())
    if not gates:
        ap.error("--gate vazio")
    unknown = [g for g in gates if g not in GATES]
    if unknown:
        ap.error(f"gate desconhecido: {', '.join(unknown)} "
                 f"(disponíveis: {', '.join(sorted(GATES))})")
    gate_label = "_".join(gates)          # nome p/ relatório/arquivo
    diag_exclude = tuple(
        p.strip() for p in args.diag_exclude.split(",") if p.strip())
    if diag_exclude and "diag_angle" not in gates:
        ap.error("--diag-exclude so faz sentido com --gate diag_angle")
    if args.calibrate and "liq_sweep" not in gates:
        ap.error("--calibrate só existe p/ runs com liq_sweep "
                 "(grade janela×sep do §8); avalie os demais gates no default")
    # grade banda × perna do `ote` (D45): params do OteCtx já existentes,
    # expostos aqui só para o sweep (default D25 quando ausentes).
    ote_min_retr, ote_max_retr = OTE_MIN_RETR, OTE_MAX_RETR
    ote_min_leg = OTE_MIN_LEG_ATR
    if args.ote_band is not None:
        if "ote" not in gates:
            ap.error("--ote-band só faz sentido com --gate ... ote")
        try:
            lo_s, hi_s = args.ote_band.split(",")
            ote_min_retr, ote_max_retr = float(lo_s), float(hi_s)
        except ValueError:
            ap.error("--ote-band espera 'min,max' (ex.: 0.5,0.79)")
        if not (0.0 <= ote_min_retr < ote_max_retr <= 1.0):
            ap.error("--ote-band: exige 0 <= min < max <= 1")
    if args.ote_leg is not None:
        if "ote" not in gates:
            ap.error("--ote-leg só faz sentido com --gate ... ote")
        if not (args.ote_leg > 0):
            ap.error("--ote-leg deve ser > 0 (ATR)")
        ote_min_leg = float(args.ote_leg)
    # janela de idade do par do `rsi_div` (D48): grade pre-registrada
    # 48/96/192; default None = comportamento D27 (par mais recente).
    if args.rsi_age is not None:
        if "rsi_div" not in gates:
            ap.error("--rsi-age só faz sentido com --gate ... rsi_div")
        if args.rsi_age < 2:
            ap.error("--rsi-age deve ser >= 2 barras (p2 <= i-2; D48)")
    # SMAs do viés D1 do `top_down` (D58): default 10/30 dias; grade so
    # se o default for INCONCLUSIVO (mesma regra da grade D48/D45).
    if ("top_down" not in gates
            and (args.top_down_fast != TOP_DOWN_FAST
                 or args.top_down_slow != TOP_DOWN_SLOW)):
        ap.error("--top-down-fast/--top-down-slow só faz sentido com "
                 "--gate ... top_down")
    if args.top_down_fast < 1 or args.top_down_slow < 2:
        ap.error("--top-down-fast/--top-down-slow deve ser >= 1 / >= 2")
    if args.top_down_fast >= args.top_down_slow:
        ap.error("--top-down-fast deve ser menor que --top-down-slow")
    # thresholds do detector Wyckoff (diagnostico 2026-12-23, grade
    # pre-registrada em dica.txt antes dos runs): default = constantes.
    wyckoff_params = (args.wyckoff_flat, args.wyckoff_tol,
                      args.wyckoff_min_touches, args.wyckoff_range)
    if any(p is not None for p in wyckoff_params) and not any(
            g.startswith("wyckoff_") for g in gates):
        ap.error("--wyckoff-* só faz sentido com --gate ... wyckoff_*")
    if args.wyckoff_flat is not None and args.wyckoff_flat <= 0:
        ap.error("--wyckoff-flat deve ser > 0 (ATR)")
    if args.wyckoff_tol is not None and args.wyckoff_tol <= 0:
        ap.error("--wyckoff-tol deve ser > 0 (ATR)")
    if args.wyckoff_min_touches is not None and args.wyckoff_min_touches < 1:
        ap.error("--wyckoff-min-touches deve ser >= 1")
    if args.wyckoff_range is not None and args.wyckoff_range <= 0:
        ap.error("--wyckoff-range deve ser > 0 (ATR)")
    wyckoff_min_touches = (args.wyckoff_min_touches
                           if args.wyckoff_min_touches is not None else 2)
    wyckoff_range_atr = (args.wyckoff_range
                         if args.wyckoff_range is not None else RANGE_ATR_MULT)
    wyckoff_flat_atr = (args.wyckoff_flat
                        if args.wyckoff_flat is not None else SLOPE_FLAT_ATR_MULT)
    wyckoff_tol_atr = (args.wyckoff_tol
                       if args.wyckoff_tol is not None else TOUCH_TOL_ATR_MULT)

    import pandas as pd

    m15 = _load_ohlcv(args.m15)
    h1 = _load_ohlcv(args.h1) if args.h1 else None
    needs_m5 = any(g == "ltf" or g.startswith("wyckoff_") for g in gates)
    m5 = _load_ohlcv(args.m5) if needs_m5 and args.m5 else None
    if args.since:
        m15 = m15[m15.index >= pd.Timestamp(args.since)]

    zp = args.zonemap if Path(args.zonemap).exists() else None
    source = build_source(zp, m15)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1)
    cost = dict(spread=args.spread, commission_r=args.commission_r)

    print(f"M15: {len(m15)} barras {m15.index[0]} -> {m15.index[-1]}",
          file=sys.stderr)

    # diag_reject (D42): mapa {(barra, zone_id): p_reject} pre-computado
    # UMA vez por run (modo C `_model_candidates`) e injetado nos contextos
    # — heur_gates nunca importa o modelo/backtest (D15).
    diag_reject_scores: dict | None = None
    if "diag_reject" in gates:
        print("diag_reject: computando scores P(REJECT) "
              "(_model_candidates, 1x por run)...", file=sys.stderr)
        cand_by_bar = _model_candidates(m15, source, atr, builder)
        diag_reject_scores = {
            (i, c[4]): c[1]
            for i, rec in cand_by_bar.items()
            for c in rec["cands"]}
        print(f"diag_reject: {len(diag_reject_scores)} scores em "
              f"{len(cand_by_bar)} barras", file=sys.stderr)

    # baseline: R1 pura ÚNICA para todo o run (gated varia só no gate)
    pure = gen_mode_heuristic(m15, source, atr, builder)
    if args.source != "all":
        pure = filter_source(pure, args.source)
    base_res = simulate(MODE_B_HEUR, pure, m15, **cost)

    ctx_cache: dict = {}

    def _gated(window: int, sep: float):
        ctxs = build_gate_contexts(m15, atr, gates,
                                   builder=builder,
                                   m5=m5,
                                   ctx_cache=ctx_cache,
                                   liq_window=window,
                                   liq_min_sep_atr=sep,
                                   diag_angle_min=args.angle_min,
                                   diag_exclude=diag_exclude,
                                   diag_reject_scores=diag_reject_scores,
                                   diag_reject_min=args.diag_reject_min,
                                   ote_min_retr=ote_min_retr,
                                   ote_max_retr=ote_max_retr,
                                   ote_min_leg_atr=ote_min_leg,
                                   rsi_age_bars=args.rsi_age,
                                   top_down_fast=args.top_down_fast,
                                   top_down_slow=args.top_down_slow,
                                   wyckoff_min_touches=wyckoff_min_touches,
                                   wyckoff_range_atr=wyckoff_range_atr,
                                   wyckoff_flat_atr=wyckoff_flat_atr,
                                   wyckoff_tol_atr=wyckoff_tol_atr)
        sigs = gen_mode_heuristic(m15, source, atr, builder,
                                  gates=gates, gate_ctxs=ctxs)
        if args.source != "all":
            sigs = filter_source(sigs, args.source)
        # subconjunto obrigatório (gated ⊆ pure — guarda extra)
        assert {_key(s) for s in sigs} <= {_key(s) for s in pure}, \
            "gated NAO e subconjunto da R1 pura"
        res = simulate(MODE_B_HEUR, sigs, m15, **cost)
        verdict, reasons = evaluate_gate(base_res, res)
        return sigs, res, verdict, reasons

    meta = {
        "created_at": datetime.now(tz=timezone.utc).isoformat(
            ).replace("+00:00", "Z"),
        "period_start": str(m15.index[0]),
        "period_end": str(m15.index[-1]),
        "bars": len(m15),
        "source": args.source,
        "spread": args.spread,
    }
    if "diag_angle" in gates:
        meta["diag_angle"] = (f"angle_min={args.angle_min} graus | "
                              f"excluidas={','.join(diag_exclude) or '-'}")
    if "diag_reject" in gates:
        meta["diag_reject"] = (f"min={args.diag_reject_min} P(REJECT) | "
                               f"scores={len(diag_reject_scores or {})}")
    if "ote" in gates:
        meta["ote"] = (f"band=[{ote_min_retr}, {ote_max_retr}] "
                       f"leg={ote_min_leg}xATR (D45)")
    if "rsi_div" in gates and args.rsi_age is not None:
        meta["rsi_div"] = (f"age={args.rsi_age} barras (D48) | "
                           "default = so o par mais recente (D27)")
    if "top_down" in gates:
        meta["top_down"] = (f"fast={args.top_down_fast}d slow="
                            f"{args.top_down_slow}d bias D1 (D58)")
    if any(g.startswith("wyckoff_") for g in gates):
        meta["wyckoff"] = (f"flat={wyckoff_flat_atr} tol={wyckoff_tol_atr} "
                           f"min_touches={wyckoff_min_touches} "
                           f"range={wyckoff_range_atr}xATR "
                           f"(defaults {SLOPE_FLAT_ATR_MULT}/"
                           f"{TOUCH_TOL_ATR_MULT}/2/{RANGE_ATR_MULT})")

    if args.calibrate:
        # ordem da grade: default primeiro; alívio crescente p/ achar a
        # conclusiva mais conservadora (regra documentada no relatório)
        grid = [(w, s) for s in (0.5, 0.25) for w in (3, 2, 4, 5, 6)]
        rows: list[dict] = []
        conclusive: list[tuple[float, tuple, dict]] = []
        for w, s in grid:
            sigs, res, verdict, reasons = _gated(w, s)
            row = {"window": w, "sep": s, "n_trades": res.n_trades,
                   "win_rate": res.win_rate, "pf": res.profit_factor,
                   "net_r": res.total_r, "maxdd": res.max_drawdown_r,
                   "verdict": verdict, "reasons": reasons,
                   "signals": len(sigs)}
            rows.append(row)
            # alívio em relação ao default: janela maior / sep menor = +
            # (negativo = mais conservador que o default, seria preferido)
            looseness = ((w - LIQ_WINDOW_BARS) * 2
                         + (0 if s >= LIQ_MIN_SEP_ATR else 1))
            if res.n_trades >= MIN_TRADES_GATE:
                conclusive.append((looseness, (w, s), row))
            print(f"janela={w} sep={s}: n={res.n_trades} "
                  f"PF={res.profit_factor:.2f} netR={res.total_r:.2f} "
                  f"-> {verdict}", file=sys.stderr)

        default_row = next(r for r in rows
                           if r["window"] == LIQ_WINDOW_BARS
                           and r["sep"] == LIQ_MIN_SEP_ATR)
        if default_row["verdict"] != "INCONCLUSIVO":
            final = default_row["verdict"]
            final_reasons = default_row["reasons"]
        elif conclusive:
            conclusive.sort(key=lambda t: t[0])
            _looseness, cfg, best = conclusive[0]
            final = best["verdict"]
            final_reasons = [
                f"default (janela={LIQ_WINDOW_BARS}, sep={LIQ_MIN_SEP_ATR}) "
                f"inconclusivo (n={default_row['n_trades']}); "
                f"conclusiva mais conservadora janela={cfg[0]} sep={cfg[1]}: "
                + ("; ".join(best["reasons"]) or "criterios KEEP atendidos")]
        else:
            final = "INCONCLUSIVO"
            final_reasons = [
                f"nenhuma configuração da grade atingiu "
                f"n_trades >= {MIN_TRADES_GATE} "
                f"(default n={default_row['n_trades']})"]

        report = render_calibration(gate_label, base_res, rows, final,
                                   final_reasons, meta)
        day = datetime.now(tz=timezone.utc).strftime("%Y%m%d")
        out = (Path(args.report) if args.report else
               _ROOT / "Docs" / "status"
               / f"SWEEP-GATES-{gate_label}-CALIB-{day}.md")
    else:
        _sigs, gated_res, verdict, reasons = _gated(args.window,
                                                    args.min_sep)
        meta["signals_pure"] = len(pure)
        meta["signals_gated"] = len(_sigs)
        report = render_report(gate_label, base_res, gated_res, verdict,
                               reasons, meta)
        if args.report:
            out = Path(args.report)
        else:
            day = datetime.now(tz=timezone.utc).strftime("%Y%m%d")
            out = (_ROOT / "Docs" / "status"
                   / f"SWEEP-GATES-{gate_label}-{day}.md")

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(report)
    print(f"relatorio: {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
