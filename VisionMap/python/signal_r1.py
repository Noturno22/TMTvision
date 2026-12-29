"""Sinal R1 ao vivo — a mesma regra do backtest, barra a barra.

A R1 vencedora do sweep 2 (`backtest_compare.gen_mode_heuristic`) é o sinal
que o EA passa a executar (Fase 3 de `PLAN-MASTER.md`). Este módulo expõe a
versão de UMA barra, reusando os mesmos primitivos do backtest
(`_reaction`, `_make_signal`, `HEUR_MAX_*`) — o backtest em si não é
alterado, então os streams de trabalho continuam separados.

Paridade é garantida por teste (`tests/test_signal_r1.py::test_parity_with_backtest`):
`heuristic_signal_at` barra a barra == `gen_mode_heuristic` — parametrizado
puro (sem gates) e com `DEFAULT_HEUR_GATES` (D36), sempre com os MESMOS
`gates`/`gate_ctxs` nos dois lados. Se a R1 ou os gates mudarem num dos
lados, a suite quebra.

Contrato de saída (`signal_payload`) é o que vira `ScoreResponse.signal`
e o que o `CVisionMapStrategyEngine` consome.
"""
from __future__ import annotations

from VisionMap.python.backtest_compare import (
    DEFAULT_EXIT_MODE,
    DEFAULT_EXIT_VARIANT,
    DEFAULT_MIN_RISK_USD,
    EXIT_MODES,
    HEUR_MAX_BARS_SINCE,
    HEUR_MAX_DIST_ATR,
    Signal,
    _dist_exit,
    _make_signal,
    _reaction,
    _resolve_exit_atr,
    filter_min_risk,
)
from VisionMap.python.heur_gates import apply_gates
from VisionMap.python.labels import TOL_ATR_MULT
from VisionMap.python.diag_confluence import confluence_score
from VisionMap.python.diag_exit import VALID_EXIT_VARIANTS, VARIANT_SPEC


def heuristic_signal_at(builder, source, atr, i: int, *,
                        gates: tuple[str, ...] = (),
                        gate_ctxs: dict | None = None,
                        exit_variant: str | None = DEFAULT_EXIT_VARIANT,
                        exit_mode: str = DEFAULT_EXIT_MODE,
                        min_risk_usd: float = DEFAULT_MIN_RISK_USD,
                        cond_table=None,
                        cond_fallback: str = "linha") -> Signal | None:
    """Sinal R1 da barra FECHADA `i`; `None` se nao ha setup nesta barra.

    `builder`/`source`/`atr` sao os mesmos objetos do backtest
    (`FeatureBuilder`, `ZoneMapSource`, `atr(m15, 14)`).

    `gates`/`gate_ctxs` (D36): filtro AND sobre a R1, identico ao
    `gen_mode_heuristic` (mesmo `apply_gates`; o gate so restringe, nunca
    troca lado). Os contextos sao pre-computados (`build_gate_contexts`,
    1x por run/barra nova — ver `LiveFeatureService._r1_gate_contexts`);
    sem `gate_ctxs` com `gates` nao-vazio e erro do chamador.

    `exit_variant` (D37, `diag_exit`): variante da saida condicionada
    (p50/tgt75/p75) — mesma regra/`_dist_exit` do
    `backtest_compare.gen_mode_heuristic` (paridade testada). Default
    `p50` (D38); `None` = sem spec (saida de linha quando `exit_mode`
    nao aproveita).

    `exit_mode` (D38): ``"linha"|"dist"|"hmin"|"hdist"|"scale"`` — mesma
    semantica/`_make_signal` do backtest (paridade testada nos 2 modos
    hibridos x p50/p75 x puro/gated). Default `hmin` (D38 promovido);
    `exit_mode="linha"` = regra original. `scale` (passo 3) seta
    `Signal.tp2` (2a perna) — o simulate e quem divide em 50/50; o vivo
    usa so `tp` (TP1) ate o wiring de saida parcial.

    `cond` (Fase 4, opt-in): `exit_mode="cond"` com `exit_variant` em
    `"cond"`/`"cond_line"` usa `cond_table` (dict ou callable `(i)->dict`
    por fold; `None` = `EXIT_COND_TABLE` embutida) e `cond_fallback`
    (`"linha"` default ou `"hmin"`), via o mesmo `_resolve_exit_atr` e
    `_make_signal` do backtest — paridade garantida por teste. Sem wiring
    de modo condicional ao vivo por padrao (default continua D38 `hmin`).
    """
    if gates and gate_ctxs is None:
        raise ValueError(
            "gates exigem gate_ctxs pre-computado (build_gate_contexts, "
            "1x por run)")
    if exit_mode not in EXIT_MODES:
        raise ValueError(f"modo de saida desconhecido: {exit_mode!r}")
    if exit_variant is not None and exit_variant not in VALID_EXIT_VARIANTS:
        raise ValueError(f"variante de saida desconhecida: {exit_variant!r}")
    if cond_fallback not in ("linha", "hmin"):
        raise ValueError(f"cond_fallback desconhecido: {cond_fallback!r}")
    atr_i = float(atr[i])
    if not (atr_i > 0):
        return None
    zones = source.zones_at(i)
    if not zones:
        return None
    lines = [z.price_at(i) for z in zones]
    close = float(builder.close[i])
    tol = TOL_ATR_MULT * atr_i
    o = float(builder.open[i])
    h = float(builder.high[i])
    l = float(builder.low[i])

    # candidatos com d = (close-lv)/atr. Horizontal: exige toque recente.
    # Diagonal: NAO descarta por falta de toque - entra por proximidade+reacao
    # como confluencia ativavel; confluencias extras (D34) somam prioridade.
    cands = []
    for z, lv in zip(zones, lines):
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
            # direcao presumida pelo lado da linha: close acima -> buy
            extra = confluence_score(builder, atr, i, +1 if d > 0 else -1)
            cscore = int(extra["conf_score"])
            conf += 20 * cscore
        cands.append((d, lv, z, conf, cscore))

    sig = None
    sig_z = None
    below = [t for t in cands if t[0] > 0]
    if below:
        # mais distante (|d|) como R1; confluencia desempata
        d, lv, z, _conf, _cs = max(below, key=lambda t: (t[3], t[0]))
        if _reaction(o, h, l, close, lv, +1, tol):
            sig = _make_signal(
                i, +1, lv, close, atr_i, lines, z.id,
                exit_atr=_resolve_exit_atr(
                    exit_variant, +1, z, zones, lines, i, close, lv,
                    atr_i, builder, atr, cscore=_cs, cond_table=cond_table),
                exit_mode=exit_mode, cond_fallback=cond_fallback,
                fallback_atr=(
                    _dist_exit(DEFAULT_EXIT_VARIANT, +1, z, _cs)
                    if exit_mode == "cond" and cond_fallback == "hmin"
                    else None))
            if sig is not None:
                sig.source = z.source
                sig_z = z
    if sig is None:
        above = [t for t in cands if t[0] < 0]
        if above:
            d, lv, z, _conf, _cs = min(above, key=lambda t: (-t[3], t[0]))
            if _reaction(o, h, l, close, lv, -1, tol):
                sig = _make_signal(
                    i, -1, lv, close, atr_i, lines, z.id,
                    exit_atr=_resolve_exit_atr(
                        exit_variant, -1, z, zones, lines, i, close, lv,
                        atr_i, builder, atr, cscore=_cs, cond_table=cond_table),
                    exit_mode=exit_mode, cond_fallback=cond_fallback,
                    fallback_atr=(
                        _dist_exit(DEFAULT_EXIT_VARIANT, -1, z, _cs)
                        if exit_mode == "cond" and cond_fallback == "hmin"
                        else None))
                if sig is not None:
                    sig.source = z.source
                    sig_z = z
    # D36: AND dos gates sobre a R1 (identico a gen_mode_heuristic)
    if sig is not None and gates and not apply_gates(
            gates, gate_ctxs, i, sig.direction, zone=sig_z,
            level=sig.level):
        sig = None
    # D50: piso causal de risco (default 0 = desligado; paridade preservada)
    if sig is not None and min_risk_usd > 0.0:
        sig = (filter_min_risk([sig], min_risk_usd) or [None])[0]
    return sig


def signal_payload(sig: Signal | None) -> dict | None:
    """Contrato JSON do sinal (campo `signal` do ScoreResponse)."""
    if sig is None:
        return None
    return {
        "side": "buy" if sig.direction > 0 else "sell",
        "direction": 1 if sig.direction > 0 else -1,
        "entry": float(sig.entry),
        "sl": float(sig.sl),
        "tp": float(sig.tp),
        "rr": float(sig.rr),
        "level": float(sig.level),
        "zone_id": str(sig.zone_id),
        "source": str(sig.source),
        "entry_bar": int(sig.entry_bar),
    }
