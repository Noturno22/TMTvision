"""Backtest comparativo da Fase 1 (fase1-walker-features.md §7).

Dois modos sobre o MESMO histórico M15:

- **A — atual (fixo):** baseline das regras atuais do EA: toque +
  `reaction()` (piercing + fecho de volta) + confluência >= limiar.
  A regra está **embutida aqui** (`_reaction`) — o VisionMap não importa
  código das estratégias antigas; a comparação é exigida pela Fase 1 §7.
- **B-teto (oracle leve):** entra quando o label FUTURO da zona seria REJECT.
  **Só mede o teto do sinal** — usa look-ahead por construção; nunca é o
  sistema final (o sistema final é o modelo da Fase 2).
- **B-heurística (causal):** sem futuro; `dist_atr` baixo + toque recente
  nas features da barra.

Saída de trades idêntica nos 3 modos (mesma máquina de SL/TP/time-stop)
para a comparação ser justa. Métricas: trades, win rate, avg RR, profit
factor (em R), drawdown máximo, expectativa.

Uso:
    python -m VisionMap.python.backtest_compare --since 2025-12-15
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.market_data import atr as atr_series
from VisionMap.python.feature_builder import FEATURE_COLUMNS, FeatureBuilder, map_context
from VisionMap.python.heur_gates import (
    GATES,
    DEFAULT_HEUR_GATES,
    apply_gates,
    build_gate_contexts,
)
from VisionMap.python.diag_confluence import confluence_score
from VisionMap.python import diag_exit as _diag_exit
from VisionMap.python.diag_exit import (
    COND_VARIANTS,
    VALID_EXIT_VARIANTS,
    VARIANT_SPEC,
    cond_exit_for,
    exit_for,
    kind_alvo_of,
)
from VisionMap.python.labels import (
    LABEL_REJECT,
    N_LABEL_BARS,
    TOL_ATR_MULT,
    resolve_label,
)
from VisionMap.python.zone_sources import build_source
from VisionMap.python.zone_walker import DEFAULT_WARMUP, MAX_DIST_ATR, _fetch_mt5, _load_ohlcv

from VisionMap.python.score_one import load_active_model, score_features_batch

SL_ATR_MULT = 0.5          # SL alem da zona (espelho do regra atual)
MIN_RR = 1.5               # RR minimo da regra atual
MAX_HOLD_BARS = 96         # time-stop ~24h de M15
HEUR_MAX_DIST_ATR = 1.0    # zona a no max 1.0*ATR do preco (heuristica R1)
HEUR_MAX_BARS_SINCE = 12   # toque nas ultimas 12 barras (heuristica R1)
EXIT_MODES = ("linha", "dist", "hmin", "hdist", "scale", "cond")  # saidas R1
DEFAULT_EXIT_MODE = "hmin"       # D38: hmin/p50 promovido (usuario 2026-12-20)
DEFAULT_EXIT_VARIANT = "p50"     # variante do modo hibrido/dist (D38)
DEFAULT_MIN_RISK_USD = 0.0       # D50: piso de risco |entry-sl| (0 = desligado)
MIN_RISK_USD_BY_SYMBOL = {"XAUUSD": 6.0, "XAUUSDM": 6.0, "XAUUSDC": 6.0}


def min_risk_usd_for_symbol(symbol: str) -> float:
    """D51: piso causal promovido por simbolo (XAUUSD = 6 USD; outros = off).

    A escala e de preco do ativo (XAUUSDc cent 1:1000, point 0.001): um piso
    fixo em USD nao generaliza para EURUSD nem para fixtures sinteticos.
    """
    return float(MIN_RISK_USD_BY_SYMBOL.get(str(symbol).strip().upper(),
                                            DEFAULT_MIN_RISK_USD))
MODE_A = "A_fixo"
MODE_B_ORACLE = "B_teto_oracle"
MODE_B_HEUR = "B_heuristica"
MODE_C_MODEL = "C_modelo"


def _reaction(o: float, h: float, l: float, c: float, level: float,
              direction: int, tol: float) -> bool:
    """Vela de reação na linha: piercing + fecho de volta.

    Regra embutida aqui (o VisionMap não importa código das estratégias
    antigas); espelha a definição usada pelas regras atuais do EA — é o
    baseline que o Modo A precisa reproduzir (fase1 §7).
    """
    if direction > 0:
        return l <= level + tol and c > level and c >= o
    return h >= level - tol and c < level and c <= o


@dataclass
class Signal:
    entry_bar: int
    direction: int          # +1 long, -1 short
    level: float            # zona tocada/alvo (SL deriva dela)
    zone_id: str
    entry: float = 0.0
    sl: float = 0.0
    tp: float = 0.0
    tp2: float = 0.0       # 2a perna do scale-out (0 = saida unica)
    rr: float = 0.0
    score: float = 0.0      # P(REJECT) no modo C; 0 nos demais
    source: str = ""        # zonemap


@dataclass
class Trade:
    mode: str
    direction: int
    entry_bar: int
    entry: float
    sl: float
    tp: float
    zone_id: str
    exit_bar: int
    exit_price: float
    r: float                # resultado bruto em múltiplos de risco
    reason: str             # tp / sl / time
    source: str = ""
    score: float = 0.0
    cost_r: float = 0.0     # spread + comissão, em R
    r_net: float = 0.0      # r - cost_r (métricas usam este)
    entry_time: str = ""    # ISO da barra de entrada (overlay no mapa)
    exit_time: str = ""     # ISO da barra de saída (overlay no mapa)


@dataclass
class ModeResult:
    mode: str
    n_trades: int = 0
    wins: int = 0
    win_rate: float = 0.0
    avg_rr_win: float = 0.0
    profit_factor: float = 0.0
    max_drawdown_r: float = 0.0
    expectancy_r: float = 0.0
    total_r: float = 0.0
    total_r_gross: float = 0.0   # sem custos (liq = bruto - cost_total)
    cost_total_r: float = 0.0
    trades: list[Trade] = field(default_factory=list)


def _tp_beyond(lines: list[float], entry: float, risk: float,
               direction: int) -> float | None:
    """Primeira linha do mapa além de entry + MIN_RR*risk (line_beyond)."""
    need = entry + direction * MIN_RR * risk
    if direction > 0:
        cands = [lv for lv in lines if lv >= need]
        return min(cands) if cands else None
    cands = [lv for lv in lines if lv <= need]
    return max(cands) if cands else None


def _make_signal(i: int, direction: int, level: float, close: float,
                 atr_i: float, lines: list[float], zone_id: str,
                 exit_atr: tuple[float, float] | None = None,
                 exit_mode: str = "linha", *,
                 cond_fallback: str = "linha",
                 fallback_atr: tuple[float, float] | None = None) -> Signal | None:
    """Signal de entrada; SL/TP por linha (default), dist ou hibridos.

    `exit_atr = (target_atr, stop_atr)` (D37, `diag_exit`): alvo/stop em
    multiplos de ATR a partir do close da entrada.

    `exit_mode` (D38):
    - ``"linha"``: regra atual — SL = level ± SL_ATR_MULT*ATR, TP = 1a
      linha alem de MIN_RR*risk (populacao baseline);
    - ``"dist"``: SL/TP do `exit_atr` (sem `_tp_beyond`/MIN_RR, a
      distribuicao decide o RR); sem spec (`None`) = fallback linha;
    - ``"hmin"``: SL de linha + TP = o mais proximo entre linha e dist
      (conserta "TP ignora a proxima linha" e "alvo longo trava");
    - ``"hdist"``: SL de linha (stop curto 0,5–1,5 ATR) + TP de dist
      (conserta stop 1,27/2,20 ATR da tabela);
    - ``"scale"``: scale-out 50/50 (D38 passo 3) — SL de linha; 50% da
      posicao fecha no TP1 = o mais proximo entre linha e dist (guarda
      MIN_RR) e os outros 50% seguem ate o TP2 = linha. Se o dist nao e
      mais perto que a linha (ou a guarda falha) => sem split (tp2=0,
      saida unica de linha).

    Nos hibridos o TP so troca se passar na guarda MIN_RR (>= entry +
    MIN_RR*risk no sentido do trade); senao mantem o TP de linha. A
    populacao e da regra de linha POR CONSTRUCAO: o drop e sempre o de
    linha (n de entradas preservado).

    `cond` (Fase 4, opt-in — fora do default): SL e TP da tabela condicional
    (`exit_atr = (target_atr, stop_atr)` ja resolvido) em multiplos de ATR
    a partir do close; exige `target_atr >= MIN_RR*stop_atr` (sem epsilon)
    e TP/SL do lado certo com guarda MIN_RR. Se nao houver spec ou falhar na
    guarda, cai em `cond_fallback` (`"linha"` = SL/TP de linha; `"hmin"` =
    hmin com `fallback_atr`, tipicamente p50, e guarda MIN_RR). O drop
    previo continua o de linha (populacao de entradas preservada).
    """
    if exit_mode not in EXIT_MODES:
        raise ValueError(f"modo de saida desconhecido: {exit_mode!r}")
    if cond_fallback not in ("linha", "hmin"):
        raise ValueError(f"cond_fallback desconhecido: {cond_fallback!r}")
    if exit_mode == "dist" and exit_atr is not None:
        target_atr, stop_atr = exit_atr
        if not (target_atr > 0 and stop_atr > 0):
            return None
        risk = stop_atr * atr_i
        sl = close - direction * risk
        tp = close + direction * target_atr * atr_i
        return Signal(
            entry_bar=i, direction=direction, level=level, zone_id=zone_id,
            entry=close, sl=sl, tp=tp, rr=target_atr / stop_atr,
        )
    #-- linha: default e base dos hibridos --------------------------------
    if direction > 0:
        sl = level - SL_ATR_MULT * atr_i
        risk = close - sl
    else:
        sl = level + SL_ATR_MULT * atr_i
        risk = sl - close
    if not (risk > 0):
        return None
    tp = _tp_beyond(lines, close, risk, direction)
    if tp is None:
        return None
    if direction > 0 and not (tp > close):
        return None
    if direction < 0 and not (tp < close):
        return None
    if exit_mode == "cond":
        if exit_atr is not None:
            target_atr, stop_atr = float(exit_atr[0]), float(exit_atr[1])
            if (np.isfinite(target_atr) and np.isfinite(stop_atr)
                    and target_atr > 0 and stop_atr > 0
                    and target_atr >= MIN_RR * stop_atr):
                risk_c = stop_atr * atr_i
                sl_c = close - direction * risk_c
                tp_c = close + direction * (target_atr * atr_i)
                if (direction * (close - sl_c) > 0
                        and direction * (tp_c - close) >= MIN_RR * risk_c):
                    return Signal(
                        entry_bar=i, direction=direction, level=level,
                        zone_id=zone_id, entry=close, sl=sl_c, tp=tp_c,
                        tp2=0.0, rr=abs(tp_c - close) / risk_c,
                    )
        if cond_fallback == "hmin" and fallback_atr is not None:
            fb_t = float(fallback_atr[0])
            if np.isfinite(fb_t) and fb_t > 0:
                tp_dist = close + direction * fb_t * atr_i
                tp_h = min(tp, tp_dist) if direction > 0 else max(tp, tp_dist)
                need = close + direction * MIN_RR * risk
                if (tp_h >= need) if direction > 0 else (tp_h <= need):
                    tp = tp_h
    if exit_mode in ("hmin", "hdist") and exit_atr is not None:
        target_atr, _stop_atr = exit_atr
        if target_atr > 0:
            tp_dist = close + direction * target_atr * atr_i
            if exit_mode == "hmin":
                tp_h = (min(tp, tp_dist) if direction > 0
                        else max(tp, tp_dist))
            else:
                tp_h = tp_dist
            need = close + direction * MIN_RR * risk
            if (tp_h >= need) if direction > 0 else (tp_h <= need):
                tp = tp_h
    tp2 = 0.0
    if exit_mode == "scale" and exit_atr is not None:
        target_atr, _stop_atr = exit_atr
        if target_atr > 0:
            tp_dist = close + direction * target_atr * atr_i
            tp_near = (min(tp, tp_dist) if direction > 0
                       else max(tp, tp_dist))
            need = close + direction * MIN_RR * risk
            # so divide se o dist for MAIS PERTO que a linha E passar na
            # guarda; senao saida unica de linha (tp2=0)
            if ((tp_near >= need) if direction > 0 else (tp_near <= need)) \
                    and tp_near != tp:
                tp2, tp = tp, tp_near
    return Signal(
        entry_bar=i, direction=direction, level=level, zone_id=zone_id,
        entry=close, sl=sl, tp=tp, tp2=tp2, rr=abs(tp - close) / risk,
    )


#-- geradores de sinal -------------------------------------------------------
def gen_mode_a(m15: pd.DataFrame, source, atr: np.ndarray, *,
               min_confluence: int = 0) -> list[Signal]:
    """Regras fixas atuais: toque + reaction() (piercing + fecho de volta).

    Fiel ao GannStrategyEngine real: ele NÃO filtra por confluência (soma
    `3 + min(2, Confluence)` na confiança). `min_confluence=0` = sem gate;
    valores >0 permitem experimentar o gate (que é do BOOM, não do Gann).
    """
    n = len(m15)
    opens = m15["open"].to_numpy(float)
    highs = m15["high"].to_numpy(float)
    lows = m15["low"].to_numpy(float)
    closes = m15["close"].to_numpy(float)
    sigs: list[Signal] = []
    for i in range(DEFAULT_WARMUP, n):
        atr_i = float(atr[i])
        if not (atr_i > 0):
            continue
        zones = source.zones_at(i)
        if not zones:
            continue
        lines = [z.price_at(i) for z in zones]
        tol = TOL_ATR_MULT * atr_i
        close = float(closes[i])
        confluence = sum(1 for lv in lines if abs(lv - close) <= tol)
        if confluence < min_confluence:
            continue

        #-- LONG: linha abaixo tocada com reacao de alta (prioridade, como EA)
        best_lv = None
        best_z = None
        for z, lv in zip(zones, lines):
            if lv >= close:
                continue
            if not (lows[i] <= lv + tol and lows[i] >= lv - tol):
                continue
            if best_lv is None or lv > best_lv:
                best_lv, best_z = lv, z
        if best_lv is not None and _reaction(
            float(opens[i]), float(highs[i]), float(lows[i]), close,
            best_lv, +1, tol,
        ):
            sig = _make_signal(i, +1, best_lv, close, atr_i, lines, best_z.id)
            if sig is not None:
                sig.source = best_z.source
                sigs.append(sig)
                continue

        #-- SHORT: linha acima tocada com reacao de baixa
        best_lv = best_z = None
        for z, lv in zip(zones, lines):
            if lv <= close:
                continue
            if not (highs[i] >= lv - tol and highs[i] <= lv + tol):
                continue
            if best_lv is None or lv < best_lv:
                best_lv, best_z = lv, z
        if best_lv is not None and _reaction(
            float(opens[i]), float(highs[i]), float(lows[i]), close,
            best_lv, -1, tol,
        ):
            sig = _make_signal(i, -1, best_lv, close, atr_i, lines, best_z.id)
            if sig is not None:
                sig.source = best_z.source
                sigs.append(sig)
    return sigs


def gen_mode_oracle(m15: pd.DataFrame, source, atr: np.ndarray, *,
                    n_label: int) -> list[Signal]:
    """TETO (look-ahead): entra quando o label futuro da zona seria REJECT.

    Zona abaixo com REJECT -> LONG (bounce de suporte); zona acima -> SHORT.
    """
    n = len(m15)
    closes = m15["close"].to_numpy(float)
    arrays = (closes, m15["high"].to_numpy(float), m15["low"].to_numpy(float))
    sigs: list[Signal] = []
    for i in range(DEFAULT_WARMUP, n - n_label):
        atr_i = float(atr[i])
        if not (atr_i > 0):
            continue
        zones = source.zones_at(i)
        if not zones:
            continue
        lines = [z.price_at(i) for z in zones]
        close = float(closes[i])
        below = [(lv, z) for z, lv in zip(zones, lines) if lv < close]
        above = [(lv, z) for z, lv in zip(zones, lines) if lv > close]
        sig = None
        if below:
            lv, z = max(below, key=lambda t: t[0])      # zona abaixo mais próxima
            label, _ = resolve_label(
                lv, i, arrays, n_bars=n_label, atr14=atr_i
            )
            if label == LABEL_REJECT:
                sig = _make_signal(i, +1, lv, close, atr_i, lines, z.id)
                if sig is not None:
                    sig.source = z.source
        if sig is None and above:
            lv, z = min(above, key=lambda t: t[0])      # zona acima mais próxima
            label, _ = resolve_label(
                lv, i, arrays, n_bars=n_label, atr14=atr_i
            )
            if label == LABEL_REJECT:
                sig = _make_signal(i, -1, lv, close, atr_i, lines, z.id)
                if sig is not None:
                    sig.source = z.source
        if sig is not None:
            sigs.append(sig)
    return sigs


def _dist_exit(exit_variant: str | None, direction: int, zone,
               cscore: int | None) -> tuple[float, float] | None:
    """`(target_atr, stop_atr)` da tabela D37; `None` = saída de linha.

    Só para DIAGONAIS com `cscore` conhecido e célula calibrada
    (`diag_exit.exit_for`); horizontais/células sem spec → linha.
    """
    if not exit_variant or cscore is None:
        return None
    if getattr(zone, "kind", "") != "diagonal":
        return None
    spec = exit_for("buy" if direction > 0 else "sell",
                    int(cscore), exit_variant)
    if spec is None:
        return None
    return (spec.target_atr, spec.stop_atr)


def _resolve_exit_atr(
        exit_variant: str | None, direction: int, zone, zones: list,
        lines: list[float], i: int, close: float, level: float,
        atr_i: float, builder: FeatureBuilder, atr: np.ndarray,
        cscore: int | None = None, cond_table=None
) -> tuple[float, float] | None:
    """Resolve `(target_atr, stop_atr)` para `_make_signal` (legado ou Fase 4).

    Variantes fora de `COND_VARIANTS` delegam literalmente a `_dist_exit`
    (pass-through 100% do comportamento D37/D38). Variantes condicionais
    (`cond`/`cond_line`) resolvem `(direcao, conf_band, angle_band, kind_alvo)`
    com `conf_score` da barra `i` (inclusive em horizontais, como na
    populacao de treino da Fase 4), `angle_deg` da zona tocada, `kind_alvo`
    da 1a linha do mapa alem de `MIN_RR*risk_linha` e `stp_linha_atr` do SL
    de linha. `cond_table` pode ser dict, callable `(i) -> dict` (resolver
    OOF por mes/fold) ou `None` (`EXIT_COND_TABLE` embutida); resolver que
    devolve `{}`/`None` -> `cond_exit_for` recebe `{}` (nunca cai na tabela
    full-sample). Retorna `None` se nao houver spec valida ou se
    `target_atr < MIN_RR*stop_atr` (sem epsilon).
    """
    if exit_variant not in COND_VARIANTS:
        return _dist_exit(exit_variant, direction, zone, cscore)
    if not (atr_i > 0):
        return None
    sl_linha = (level - SL_ATR_MULT * atr_i if direction > 0
                else level + SL_ATR_MULT * atr_i)
    risk_linha = close - sl_linha if direction > 0 else sl_linha - close
    if not (risk_linha > 0):
        return None
    if callable(cond_table):
        tbl = cond_table(i)
    elif cond_table is None:
        tbl = _diag_exit.EXIT_COND_TABLE
    else:
        tbl = cond_table
    lines_kind = [(str(getattr(zz, "kind", "")), float(ll))
                  for zz, ll in zip(zones, lines)]
    kind_alvo = kind_alvo_of(lines_kind, close, direction, risk_linha,
                             min_rr=MIN_RR)
    cs = int(confluence_score(builder, atr, i, direction)["conf_score"])
    spec = cond_exit_for(
        "buy" if direction > 0 else "sell", cs,
        getattr(zone, "angle_deg", None), kind_alvo, exit_variant,
        stp_linha_atr=risk_linha / atr_i,
        table={} if tbl is None else tbl)
    if spec is None:
        return None
    if spec.target_atr < MIN_RR * spec.stop_atr:
        return None
    return (float(spec.target_atr), float(spec.stop_atr))


def gen_mode_heuristic(m15: pd.DataFrame, source, atr: np.ndarray,
                       builder: FeatureBuilder, *,
                       gates: tuple[str, ...] = (),
                       gate_ctxs: dict | None = None,
                       exit_variant: str | None = DEFAULT_EXIT_VARIANT,
                       exit_mode: str = DEFAULT_EXIT_MODE,
                       cond_table=None,
                       cond_fallback: str = "linha") -> list[Signal]:
    """Causal (variante vencedora R1 do sweep 2): zona a <=1.0*ATR com
    toque recente (touch_count_50 >= 1, bars_since_touch <= 12) +
    confirmacao de vela de reacao na linha (`_reaction`).

    `gates` (HANDOFF-HEUR-GATES): filtro AND sobre a R1 — o sinal da R1
    so entra se TODOS os gates passarem na direcao escolhida; a regra R1
    nunca e substituida (gated ⊆ pure por construcao; o gate nao tenta o
    outro lado). `gate_ctxs` permite reaproveitar o pre-computo.

    `exit_variant` (D37, `diag_exit`): variante de saida condicionada
    (p50/tgt75/p75) para DIAGONAIS com célula calibrada; horizontais e
    células sem spec continuam com a saída de linha (população idêntica ao
    baseline). `None` = sem spec (saida de linha quando `exit_mode` nao
    aproveita — no default D38 (`hmin`/`p50`) os hibridos usam o p50).

    `exit_mode` (D38): ``"linha"|"dist"|"hmin"|"hdist"|"scale"`` — mesma
    semantica de `_make_signal` (hibridos SL de linha + guarda MIN_RR,
    populacao = linha por construcao; scale = 50% no TP1 + 50% ate a
    linha). Default `hmin` (D38 promovido);
    `exit_mode="linha"` = regra original. So a R1 usa a saida; os demais
    modos continuam na regra de linha.

    `cond` (Fase 4, opt-in): `exit_mode="cond"` com `exit_variant` em
    `"cond"`/`"cond_line"` usa a tabela condicional (`cond_table` dict ou
    callable por barra para OOF; `None` = `EXIT_COND_TABLE` embutida) e
    `cond_fallback` (`"linha"` default ou `"hmin"` com variante D38).
    """
    if gates and gate_ctxs is None:
        gate_ctxs = build_gate_contexts(m15, atr, gates, builder=builder)
    if exit_mode not in EXIT_MODES:
        raise ValueError(f"modo de saida desconhecido: {exit_mode!r}")
    if exit_variant is not None and exit_variant not in VALID_EXIT_VARIANTS:
        raise ValueError(f"variante de saida desconhecida: {exit_variant!r}")
    if cond_fallback not in ("linha", "hmin"):
        raise ValueError(f"cond_fallback desconhecido: {cond_fallback!r}")
    n = len(m15)
    closes = builder.close
    opens = m15["open"].to_numpy(float)
    highs = m15["high"].to_numpy(float)
    lows = m15["low"].to_numpy(float)
    sigs: list[Signal] = []
    for i in range(DEFAULT_WARMUP, n):
        atr_i = float(atr[i])
        if not (atr_i > 0):
            continue
        zones = source.zones_at(i)
        if not zones:
            continue
        lines = [z.price_at(i) for z in zones]
        close = float(closes[i])
        tol = TOL_ATR_MULT * atr_i
        o, h, l, c = float(opens[i]), float(highs[i]), float(lows[i]), close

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
                extra = confluence_score(builder, atr, i, +1 if d > 0 else -1)
                cscore = int(extra["conf_score"])
                conf += 20 * cscore
            cands.append((d, lv, z, conf, cscore))
        sig = None
        sig_z = None
        below = [t for t in cands if t[0] > 0]
        if below:
            d, lv, z, _conf, _cs = max(below, key=lambda t: (t[3], t[0]))
            if _reaction(o, h, l, c, lv, +1, tol):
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
                if _reaction(o, h, l, c, lv, -1, tol):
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
        if sig is not None and gates and not apply_gates(
                gates, gate_ctxs, i, sig.direction, zone=sig_z,
                level=sig.level):
            sig = None
        if sig is not None:
            sigs.append(sig)
    return sigs




def _model_candidates(m15: pd.DataFrame, source, atr: np.ndarray,
                      builder: FeatureBuilder, *, artifacts=None,
                      model_bundle: tuple | None = None,
                      warmup: int = DEFAULT_WARMUP) -> dict:
    """Fase única do modo C: features + UM predict em lote.

    `{i: {"close", "atr", "lines", "cands": [(dist, p, dir, lv, zid, src)]}}`
    — permite varrer thresholds depois sem re-pontuar.
    """
    n = len(m15)
    closes = builder.close
    opens = m15["open"].to_numpy(float)
    highs = m15["high"].to_numpy(float)
    lows = m15["low"].to_numpy(float)
    if model_bundle is None:
        booster, meta, _latest = (load_active_model(artifacts)
                                  if artifacts is not None else load_active_model())
    else:
        booster, meta = model_bundle
    cols = list(meta.get("feature_columns") or FEATURE_COLUMNS)
    out: dict = {}
    rows: list[tuple] = []            # features na ordem de `cols`
    where: list[tuple[int, int]] = []  # (barra, índice do candidato)
    cache: dict = {}
    for i in range(warmup, n):
        atr_i = float(atr[i])
        if not (atr_i > 0):
            continue
        zones = source.zones_at(i)
        if not zones:
            continue
        # formato canônico p/ confluence_features/build_row (id, price, kind, ratio)
        lines = [(z.id, z.price_at(i), z.kind, z.ratio) for z in zones]
        prices = [p for _lid, p, _kind, _ratio in lines]
        close = float(closes[i])
        bar_feats = builder.bar_features(i)
        bar_feats.update(map_context(source, builder, i))
        confluence = builder.confluence_features(i, lines)
        step = source.step_at(i)
        cands = []
        for z, lv in zip(zones, prices):
            d = (close - lv) / atr_i
            # mesmo corte do treino (D14): so zona acionavel vira candidato
            if d == 0.0 or abs(d) > MAX_DIST_ATR:
                continue
            direction = 1 if d > 0 else -1
            feats = builder.build_row(
                i, z, lines, step, cache,
                bar_feats=bar_feats, confluence=confluence,
            )
            rows.append(tuple(feats.get(c) for c in cols))
            where.append((i, len(cands)))
            cands.append((abs(d), 0.0, direction, lv, z.id, z.source))
        if cands:
            out[i] = {"close": close, "atr": atr_i, "lines": prices,
                      "open": float(opens[i]), "high": float(highs[i]),
                      "low": float(lows[i]), "cands": cands}
    # UM predict para todas as linhas (o predict por amostra era ~90% do custo)
    scores = score_features_batch(rows, cols, booster=booster, meta=meta)
    for (i, k), p in zip(where, scores):
        d, _p0, direction, lv, zid, src = out[i]["cands"][k]
        out[i]["cands"][k] = (d, float(p), direction, lv, zid, src)
    return out


def select_model_signals(cand_by_bar: dict, *,
                         min_score: float,
                         require_reaction: bool = False) -> list[Signal]:
    """Seleciona 1 sinal/barra entre os candidatos com p >= min_score
    (mais próximo; empate no p) e monta o Signal — regra idêntica à
    do passe original do modo C.

    `require_reaction=True` exige a mesma confirmação de vela da
    heurística (`_reaction` piercing + fecho de volta) — teste de
    diagnóstico: o modo C puro entra sem confirmação.
    """
    sigs: list[Signal] = []
    for i in sorted(cand_by_bar):
        rec = cand_by_bar[i]
        pass_ = [c for c in rec["cands"] if c[1] >= min_score]
        pass_.sort(key=lambda c: (c[0], -c[1]))
        chosen = None
        for cand in pass_:
            _d, p, direction, lv, zid, src = cand
            if require_reaction:
                tol = TOL_ATR_MULT * rec["atr"]
                if not _reaction(rec["open"], rec["high"], rec["low"],
                                 rec["close"], lv, direction, tol):
                    continue
            chosen = cand
            break
        if chosen is None:
            continue
        _dist, p, direction, lv, zid, src = chosen
        sig = _make_signal(i, direction, lv, rec["close"], rec["atr"],
                           rec["lines"], zid)
        if sig is not None:
            sig.score = p
            sig.source = src
            sigs.append(sig)
    return sigs


def gen_mode_model(m15: pd.DataFrame, h1, source, atr: np.ndarray,
                   builder: FeatureBuilder, *, artifacts=None,
                   min_score: float = 0.5,
                   model_bundle: tuple | None = None,
                   warmup: int = DEFAULT_WARMUP) -> list[Signal]:
    cand_by_bar = _model_candidates(
        m15, source, atr, builder, artifacts=artifacts,
        model_bundle=model_bundle, warmup=warmup,
    )
    return select_model_signals(cand_by_bar, min_score=min_score)

#-- filtro por fonte (--source) ----------------------------------------------
def filter_source(signals: list[Signal], source: str) -> list[Signal]:
    """Mantem so os sinais da fonte pedida; 'all' (ou vazio) = sem filtro."""
    if not source or source == "all":
        return signals
    return [s for s in signals if s.source == source]


def filter_min_risk(signals: list[Signal], min_risk_usd: float) -> list[Signal]:
    """Piso causal de risco `|entry - sl|` (D50); 0 = desligado (baseline).

    `entry` e `sl` sao conhecidos no sinal, entao o filtro e pre-entrada e
    nao usa futuro. Unidade = preco do simbolo (USD no XAUUSD); configuravel
    por simbolo/conta. Destinado aos modos causais (B-heur / C-modelo): o
    teto oracle explora SLs curtos e piora com o corte.
    """
    if min_risk_usd <= 0.0:
        return signals
    return [s for s in signals
            if s.sl > 0.0 and abs(float(s.entry) - float(s.sl)) >= min_risk_usd]


#-- simulador (idêntico p/ todos os modos) -----------------------------------
class _Open:
    """Posicao em aberto no simulate (suporta scale-out parcial)."""
    __slots__ = ("sig", "entry_bar", "frac", "legs")

    def __init__(self, sig: "Signal", entry_bar: int) -> None:
        self.sig = sig
        self.entry_bar = entry_bar
        self.frac = 1.0            # fracao restante da posicao
        self.legs: list[tuple[float, float, int, str]] = []  # parciais


def simulate(mode: str, signals: list[Signal], m15: pd.DataFrame, *,
             spread: float = 0.0, commission_r: float = 0.0,
             max_open: int = 1,
             day_ids: list[str] | None = None,
             max_trades_per_day: int = 0,
             daily_loss_limit_r: float = 0.0,
             max_consec_losses: int = 0,
             block_zone_dirs: set[tuple[str, int]] | None = None) -> ModeResult:
    """Simula trades. max_open=1 preserva comportamento original (1 posição por vez).
    max_open>1 habilita portfólio: múltiplas posições simultâneas com guardrails
    (1 por zona, sem duplicar direção na mesma zona).
    Guardrails opcionais (dia = day_ids[i]): stop-day por perda acumulada,
    limite de trades/dia e limite de perdas consecutivas; bloqueio por zona/dir.

    Scale-out (D38 passo 3, `Signal.tp2 > 0`): 50% fecha no TP1 (`tp`)
    e os 50% restantes seguem com o MESMO SL ate o TP2 (`tp2`)/time-stop.
    O trade emite UM `Trade` combinado (r = media ponderada das pernas,
    custo cobrado uma unica vez, `reason` = "tp+tp"/"tp+sl"/"tp+time",
    `exit_price` = media ponderada, `exit_bar` = barra do fechamento
    final). A posicao segue ocupando a vaga de `max_open` ate a perna
    final fechar.
    """
    n = len(m15)
    highs = m15["high"].to_numpy(float)
    lows = m15["low"].to_numpy(float)
    closes = m15["close"].to_numpy(float)
    by_bar: dict[int, list[Signal]] = {}
    for s in signals:
        if block_zone_dirs and (s.zone_id, s.direction) in block_zone_dirs:
            continue
        by_bar.setdefault(s.entry_bar, []).append(s)

    result = ModeResult(mode=mode)
    open_positions: list[_Open] = []
    day_stats: dict[str, dict[str, float | int | bool]] = {}

    def _day(i: int) -> str | None:
        if day_ids is None or i < 0 or i >= len(day_ids):
            return None
        return day_ids[i]

    def _stats(day: str) -> dict[str, float | int | bool]:
        st = day_stats.get(day)
        if st is None:
            st = {"trades": 0, "pnl": 0.0, "consec_losses": 0, "blocked": False}
            day_stats[day] = st
        return st

    def _blocked(day: str | None) -> bool:
        if day is None:
            return False
        st = _stats(day)
        if bool(st["blocked"]):
            return True
        if max_trades_per_day > 0 and int(st["trades"]) >= max_trades_per_day:
            return True
        if daily_loss_limit_r > 0 and float(st["pnl"]) <= -abs(daily_loss_limit_r):
            st["blocked"] = True
            return True
        if max_consec_losses > 0 and int(st["consec_losses"]) >= max_consec_losses:
            st["blocked"] = True
            return True
        return False

    def _close(op: _Open, j: int, price: float, reason: str) -> None:
        pos = op.sig
        risk = pos.entry - pos.sl if pos.direction > 0 else pos.sl - pos.entry
        if risk <= 0:
            return
        legs = op.legs + [(op.frac, float(price), j, reason)]
        r = sum(f * pos.direction * (p - pos.entry) / risk
                for f, p, _j, _rs in legs)
        cost = (spread / risk) + commission_r
        r_net = float(r - cost)
        exit_price = sum(f * p for f, p, _j, _rs in legs)
        reason_s = "+".join(rs for _f, _p, _j, rs in legs)
        idx = m15.index
        entry_time = (str(idx[pos.entry_bar])
                      if 0 <= pos.entry_bar < len(idx) else "")
        exit_time = str(idx[j]) if 0 <= j < len(idx) else ""
        result.trades.append(Trade(
            mode=mode, direction=pos.direction, entry_bar=pos.entry_bar,
            entry=pos.entry, sl=pos.sl, tp=pos.tp, zone_id=pos.zone_id,
            exit_bar=j, exit_price=float(exit_price), r=float(r),
            reason=reason_s,
            source=pos.source, score=pos.score, cost_r=float(cost),
            r_net=r_net, entry_time=entry_time, exit_time=exit_time,
        ))
        day = _day(j)
        if day is not None:
            st = _stats(day)
            st["pnl"] = float(st["pnl"]) + r_net
            if r_net <= 0:
                st["consec_losses"] = int(st["consec_losses"]) + 1
            else:
                st["consec_losses"] = 0
            if daily_loss_limit_r > 0 and float(st["pnl"]) <= -abs(daily_loss_limit_r):
                st["blocked"] = True
            if max_consec_losses > 0 and int(st["consec_losses"]) >= max_consec_losses:
                st["blocked"] = True

    max_open = max(1, int(max_open))
    for i in range(n):
        still_open: list[_Open] = []
        for op in open_positions:
            if i <= op.entry_bar:
                still_open.append(op)
                continue
            d, sl = op.sig.direction, op.sig.sl
            hit_sl = lows[i] <= sl if d > 0 else highs[i] >= sl
            if hit_sl:
                _close(op, i, sl, "sl")
                continue
            if op.legs:
                # 1a perna (50%) ja fechou: resto vai pro TP2 ou time-stop
                tp2 = op.sig.tp2
                hit_tp2 = highs[i] >= tp2 if d > 0 else lows[i] <= tp2
                if hit_tp2:
                    _close(op, i, tp2, "tp")
                elif i - op.entry_bar >= MAX_HOLD_BARS:
                    _close(op, i, float(closes[i]), "time")
                else:
                    still_open.append(op)
                continue
            tp = op.sig.tp
            hit_tp = highs[i] >= tp if d > 0 else lows[i] <= tp
            if hit_tp:
                if op.sig.tp2 > 0.0:
                    # scale-out: 50% fecha no TP1; 50% segue ate TP2
                    op.legs.append((0.5, float(tp), i, "tp"))
                    op.frac = 0.5
                    tp2 = op.sig.tp2
                    hit_tp2 = highs[i] >= tp2 if d > 0 else lows[i] <= tp2
                    if hit_tp2:
                        _close(op, i, tp2, "tp")
                        continue
                    if i - op.entry_bar >= MAX_HOLD_BARS:
                        _close(op, i, float(closes[i]), "time")
                        continue
                    still_open.append(op)
                    continue
                _close(op, i, tp, "tp")
            elif i - op.entry_bar >= MAX_HOLD_BARS:
                _close(op, i, float(closes[i]), "time")
            else:
                still_open.append(op)
        open_positions = still_open

        day = _day(i)
        if i in by_bar and len(open_positions) < max_open and i < n - 1 and not _blocked(day):
            open_keys = {(p.sig.zone_id, p.sig.direction)
                         for p in open_positions}
            for s in by_bar[i]:
                if len(open_positions) >= max_open or _blocked(day):
                    break
                key = (s.zone_id, s.direction)
                if key in open_keys:
                    continue
                open_positions.append(_Open(s, i))
                open_keys.add(key)
                if day is not None:
                    st = _stats(day)
                    st["trades"] = int(st["trades"]) + 1

    for op in open_positions:
        _close(op, n - 1, float(closes[-1]), "eod")

    rs = [t.r_net for t in result.trades]
    result.total_r_gross = float(sum(t.r for t in result.trades))
    result.cost_total_r = float(sum(t.cost_r for t in result.trades))
    result.n_trades = len(rs)
    if rs:
        wins = [r for r in rs if r > 0]
        losses = [r for r in rs if r <= 0]
        result.wins = len(wins)
        result.win_rate = len(wins) / len(rs)
        # ganhos em múltiplos de risco realizados (R por trade vencedor)
        result.avg_rr_win = float(np.mean(wins)) if wins else 0.0
        gross_w = sum(wins)
        gross_l = abs(sum(losses))
        result.profit_factor = (gross_w / gross_l) if gross_l > 0 else float("inf")
        result.total_r = float(sum(rs))
        result.expectancy_r = float(np.mean(rs))
        cum = np.cumsum(rs)
        peak = np.maximum.accumulate(cum)
        result.max_drawdown_r = float(np.max(peak - cum))
    return result


#-- relatório ----------------------------------------------------------------
def _fmt(x: float) -> str:
    if x == float("inf"):
        return "inf"
    return f"{x:.2f}"


def _daily_stats(trades: list[Trade], index) -> dict:
    by: dict[str, float] = {}
    for t in trades:
        if 0 <= t.entry_bar < len(index):
            day = str(index[t.entry_bar].date())
        else:
            day = "?"
        by[day] = by.get(day, 0.0) + float(t.r_net)
    days = sorted(by)
    pos = sum(1 for d in days if by[d] > 0)
    neg = sum(1 for d in days if by[d] < 0)
    zero = len(days) - pos - neg
    return {
        "days": len(days),
        "pos": pos,
        "neg": neg,
        "zero": zero,
        "positive_rate": (pos / len(days)) if days else 0.0,
        "by_day": {d: round(by[d], 4) for d in days},
    }


def _worst_zone_dirs(trades: list[Trade], *, min_trades: int = 5, top: int = 10) -> list[dict]:
    agg: dict[tuple[str, int], dict] = {}
    for t in trades:
        k = (t.zone_id, int(t.direction))
        a = agg.setdefault(k, {"zone_id": t.zone_id, "direction": int(t.direction), "n": 0, "wins": 0, "net_r": 0.0})
        a["n"] += 1
        a["net_r"] += float(t.r_net)
        a["wins"] += 1 if float(t.r_net) > 0 else 0
    rows = [v for v in agg.values() if v["n"] >= min_trades]
    rows.sort(key=lambda r: (r["net_r"], -r["n"]))
    return rows[:top]


def write_entry_overlays(zm: dict, results: list[ModeResult], m15_index,
                         out_dir, *, stem: str, image: str | None = None,
                         kinds: dict[str, str] | None = None) -> list[Path]:
    """PNG por modo com o histórico de ENTRADAS sobre a imagem do mapa.

    É a prova visual dos "testes de resultado": cada trade vira um
    triângulo na barra/preço de entrada (verde=win, vermelho=loss;
    cheio=diagonal, vazado=horizontal) + linha até a saída, com legenda
    de win-rate por tipo de zona — dá para conferir se as entradas
    caem em cima das diagonais.

    Reaproveita o espaçamento do `touch_audit` (`fit_x_by_bar` das
    âncoras de tempo + `price_scale` do zonemap). Grava
    `<out_dir>/<stem>__<modo>.png`; retorna só os caminhos gravados
    (imagem ausente/fora do ROI = modo pulado, aviso em stderr).
    """
    from VisionMap.python.ref_levels import map_bar_shift, map_calibration
    from VisionMap.python.touch_audit import fit_x_by_bar
    from VisionMap.python.trade_overlay import write_trades_overlay

    # JSON novo traz `time_anchors_bar_shift` (S3.4); antigo cai no dispatch
    # — mesmo fit do touch_audit/zone_sources (marcador na vela certa).
    anchors = zm.get("time_anchors") or map_calibration(zm.get("source", ""))[1]
    if zm.get("time_anchors_bar_shift") is None:
        bar_shift = map_bar_shift(zm.get("source", ""))
    else:
        bar_shift = int(zm["time_anchors_bar_shift"] or 0)
    fit = fit_x_by_bar(anchors, m15_index, bar_shift=bar_shift)
    if fit is None:
        print("overlay entradas: fit x por bar_index INDISPONIVEL -> "
              "fallback de relogio (marcador pode cair fora da vela)",
              file=sys.stderr)
    out_dir = Path(out_dir)
    paths: list[Path] = []
    for r in results:
        if not r.trades:
            continue
        p = write_trades_overlay(
            zm, r.trades, out_dir / f"{stem}__{r.mode}.png",
            image=image, fit=fit, kinds=kinds, title=r.mode,
        )
        if p is not None:
            paths.append(p)
    return paths


def render_report(results: list[ModeResult], meta: dict,
                  sweep: list[tuple[float, ModeResult]] | None = None,
                  daily: dict[str, dict] | None = None) -> str:
    order = [m for m in (MODE_A, MODE_B_ORACLE, MODE_B_HEUR, MODE_C_MODEL) if m in {r.mode for r in results}]
    headers = {
        MODE_A: "A - regras fixas",
        MODE_B_ORACLE: "B-teto (oracle)",
        MODE_B_HEUR: "B-heuristica",
        MODE_C_MODEL: "C-modelo",
    }
    spread = float(meta.get("spread", 0.0) or 0.0)
    comm = float(meta.get("commission_r", 0.0) or 0.0)
    cost_on = spread > 0 or comm > 0
    exit_mode = meta.get("exit", "linha")
    exit_variant = meta.get("exit_variant")
    if exit_mode == "linha":
        saida_txt = (
            f"> Saida: REGRAS DAS LINHAS em todos os modos: "
            f"SL={SL_ATR_MULT}*ATR alem da zona, "
            f"TP=1a linha alem de {MIN_RR}*risco, time-stop={MAX_HOLD_BARS} "
            f"barras, 1 posicao por vez, SL vence empate na mesma barra.")
    elif exit_mode == "dist":
        saida_txt = (
            f"> Saida: R1 (B-heuristica) com tabela D37 `--exit dist` "
            f"variante {exit_variant} (alvo/stop em ATR do close, "
            f"diagonais com célula calibrada; horizontais/sem spec = linha). "
            f"Demais modos: linha (SL={SL_ATR_MULT}*ATR da zona, TP=1a linha "
            f"alem de {MIN_RR}*risco, time-stop={MAX_HOLD_BARS} barras).")
    elif exit_mode == "scale":
        saida_txt = (
            f"> Saida: R1 scale-out 50/50 `--exit scale` variante "
            f"{exit_variant} (D38 passo 3): SL = da linha "
            f"({SL_ATR_MULT}*ATR alem da zona); 50% da posicao fecha no "
            f"TP1 = o mais proximo entre a 1a linha alem de MIN_RR e o "
            f"alvo da tabela (guarda MIN_RR) e 50% seguem ate o TP2 = "
            f"linha; sem spec/dist >= linha = saida unica de linha "
            f"(populacao = linha). time-stop={MAX_HOLD_BARS} barras.")
    elif exit_mode == "cond":  # Fase 4 — tabela condicional opt-in
        saida_txt = (
            f"> Saida: R1 condicional `--exit cond` variante {exit_variant} "
            f"(Fase 4, pre-stop MFE/MAE shrinkado): SL/TP em ATR da chave "
            f"causal (direcao, conf_band, angle_band, kind_alvo) com "
            f"backoff L3->L2->L1->L0; guarda MIN_RR sem epsilon; fallback "
            f"conforme --cond-fallback; populacao = linha; "
            f"time-stop={MAX_HOLD_BARS} barras.")
    else:  # hmin / hdist (D38)
        tp_txt = ("o mais proximo entre a 1a linha alem de MIN_RR e o "
                  "alvo da tabela" if exit_mode == "hmin"
                  else "o alvo da tabela D37")
        saida_txt = (
            f"> Saida: R1 hibrida `--exit {exit_mode}` variante "
            f"{exit_variant} (D38): SL = da linha ({SL_ATR_MULT}*ATR alem "
            f"da zona, stop curto 0,5-1,5 ATR), TP = {tp_txt} com guarda "
            f"MIN_RR (sem ela, TP de linha); diagonais com célula "
            f"calibrada; horizontais/sem spec = linha; populacao = linha. "
            f"Demais modos: linha (time-stop={MAX_HOLD_BARS} barras).")
    lines = [
        "# BACKTEST COMPARATIVO - VisionMap Fase 1",
        "",
        f"> Gerado: {meta['created_at']} periodo {meta['period_start']} -> "
        f"{meta['period_end']} | {meta['bars']} barras M15 | "
        f"warmup={meta['warmup']} | ZoneMap+grid (D6)",
        saida_txt,
        (f"> Custos por trade: spread={spread} (preco) + comissao={comm} R "
         f"-> metricas LIQUIDAS" if cost_on else
         "> Custos: NENHUM (metricas brutas) - usar com spread real antes "
         "de concluir que lucra."),
        "",
        "Aviso: Modo B-teto usa label futuro (look-ahead) por construcao - "
        "mede APENAS o teto do sinal das features. Nunca e o sistema final "
        "(Fase 2 = modelo sem futuro).",
        "",
        "| Metrica | " + " | ".join(headers.get(m, m) for m in order) + " |",
        "|---|" + "|".join(["---"] * len(order)) + "|",
    ]
    by = {r.mode: r for r in results}

    def row(label: str, fn, suffix: str = "") -> str:
        cells = [_fmt(fn(by[m])) + suffix if m in by else "-" for m in order]
        return "| " + label + " | " + " | ".join(cells) + " |"

    lines += [
        row("N trades", lambda r: r.n_trades),
        row("Win rate", lambda r: r.win_rate * 100, "%"),
        row("Avg ganho (R)", lambda r: r.avg_rr_win),
        row("Profit factor (R)", lambda r: r.profit_factor),
        row("Total R", lambda r: r.total_r),
        row("Expectativa (R/trade)", lambda r: r.expectancy_r),
        row("Max drawdown (R)", lambda r: r.max_drawdown_r),
    ]
    if cost_on:
        lines += [
            row("Total R bruto", lambda r: r.total_r_gross),
            row("Custos pagos (R)", lambda r: r.cost_total_r),
        ]
    lines += [
        "",
        "## Criterio da Fase 1 (sec 7)",
        "",
        "- **B-heuristica > A** -> as features tem sinal sem look-ahead",
        "- B-teto > A -> ha teto de melhoria para o modelo da Fase 2",
        "- **C-modelo >= B-heuristica** -> modelo agrega valor causal",
        "",
        "## Notas",
        "",
        "- Sinais por modo: " + ", ".join(f"{m}={meta['signals'].get(m, 0)}" for m in order),
        f"- Fonte de zonas: {meta['source_counts']}",
        f"- Filtro de fonte: {meta.get('source_filter', 'all')}",
        f"- Confluencia minima (A): {meta['min_confluence']}",
        f"- Score minimo (C): {meta.get('model_min_score')}",
        f"- Reacao de vela exigida (C): {meta.get('model_reaction', False)}",
        "- Gates heur (AND na R1): "
        + (", ".join(meta.get("heur_gates") or []) or "nenhum (R1 pura)"),
        "- Saida da R1: "
        + ("linha (regra atual)" if exit_mode == "linha" else
           f"tabela D37 dist/{exit_variant}" if exit_mode == "dist" else
           f"scale-out 50/50 {exit_variant} (TP1=min(linha,dist) 50%, "
           f"TP2=linha 50%, SL de linha)" if exit_mode == "scale" else
           f"condicional {exit_variant} (tabela Fase 4, guarda MIN_RR)"
           if exit_mode == "cond" else
           f"hibrida {exit_mode}/{exit_variant} (SL de linha, TP com "
           f"guarda MIN_RR)"),
    ]
    if meta.get("overlays"):
        lines += [
            "",
            "## Historico de entradas (PNG)",
            "",
            "> Triangulo na entrada + linha ate a saida sobre a imagem do "
            "mapa: verde=win, vermelho=loss; cheio=diagonal, "
            "vazado=horizontal. Win-rate por tipo de zona na legenda.",
            "",
        ] + [f"- `{p}`" for p in meta["overlays"]]

    if sweep:
        lines += [
            "",
            "## Curva de threshold - C-modelo",
            "",
            "> Passe unico do modelo; cada limiar so re-seleciona os "
            "candidatos (mesma regra: zona mais proxima com p >= limiar).",
            "",
            "| limiar | N trades | Win rate | PF (R) | Expectativa | Total R |",
            "|---|---|---|---|---|---|",
        ]
        for t, r in sweep:
            lines.append(
                f"| {t:.2f} | {r.n_trades} | {r.win_rate * 100:.1f}% | "
                f"{_fmt(r.profit_factor)} | {r.expectancy_r:.3f} | "
                f"{_fmt(r.total_r)} |"
            )

    if daily:
        lines += [
            "",
            "## Consistencia diaria (liquido, por dia de entrada)",
            "",
            "| Modo | Dias | Dias+ | Dias- | Dias=0 | %dias+ |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for m in order:
            ds = (daily or {}).get(m) or {}
            lines.append(
                f"| {headers.get(m, m)} | {ds.get('days', 0)} | {ds.get('pos', 0)} | "
                f"{ds.get('neg', 0)} | {ds.get('zero', 0)} | {ds.get('positive_rate', 0.0) * 100:.1f}% |"
            )
        worst = _worst_zone_dirs(by[order[-1]].trades, min_trades=3, top=10) if order and order[-1] in by else []
        if worst:
            lines += [
                "",
                f"## Piores zona/dir ({headers.get(order[-1], order[-1])}, diagnostico)",
                "",
                "| Zona | Dir | N | Wins | NetR |",
                "|---|---:|---:|---:|---:|",
            ]
            for r in worst:
                d = "BUY" if r["direction"] > 0 else "SELL"
                lines.append(f"| {r['zone_id']} | {d} | {r['n']} | {r['wins']} | {_fmt(r['net_r'])} |")

    #-- contribuicao por fonte de zonas (mapa humano x grid automatico)
    src_rows: dict[tuple[str, str], list[Trade]] = {}
    for r in results:
        for t in r.trades:
            src_rows.setdefault((r.mode, t.source or "?"), []).append(t)
    if src_rows:
        lines += [
            "",
            "## Contribuicao por fonte de zonas",
            "",
            "> zonemap = mapa desenhado (Fase 0). "
            "Periodo do mapa cobre so o fim da amostra (D6: fallback).",
            "",
            "| Modo | Fonte | N trades | Win rate | PF (R) | Total R |",
            "|---|---|---|---|---|---|",
        ]
        for (mode, src), ts in sorted(src_rows.items()):
            rs = [t.r_net for t in ts]
            wins = [x for x in rs if x > 0]
            losses = [x for x in rs if x <= 0]
            gw, gl = sum(wins), abs(sum(losses))
            pf = gw / gl if gl > 0 else float("inf")
            lines.append(
                f"| {headers.get(mode, mode)} | {src} | {len(ts)} | "
                f"{(len(wins) / len(rs) * 100) if rs else 0:.1f}% | "
                f"{_fmt(pf)} | {_fmt(sum(rs))} |"
            )
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Fase 1 sec 7 - backtest A vs B vs C")
    ap.add_argument("--m15", default=str(_ROOT / "dataset" / "XAUUSD_M15.csv"))
    ap.add_argument("--h1", default=str(_ROOT / "dataset" / "XAUUSD_H1.csv"))
    ap.add_argument("--m5", default=str(_ROOT / "dataset" / "XAUUSD_M5.csv"),
                    help="dataset M5 (gate ltf, D29; só carregado no gate)")
    ap.add_argument("--zonemap", default=str(
        Path(__file__).resolve().parent / "zones" / "zonemap_ref.json"))
    ap.add_argument("--since", default=None)
    ap.add_argument("--n-label", type=int, default=N_LABEL_BARS)
    ap.add_argument("--min-confluence", type=int, default=0,
                    help="0 = sem gate (fiel ao Gann atual); >0 experimenta gate de confluencia")
    ap.add_argument("--symbol", default="XAUUSDm")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--no-model", action="store_true",
                    help="nao executa o modo C (modelo ativo)")
    ap.add_argument("--model-min-score", type=float, default=0.5)
    ap.add_argument("--model-artifacts", default=None)
    ap.add_argument("--spread", type=float, default=0.0,
                    help="spread em preco (ex.: 0.20 no XAUUSD) cobrado na entrada")
    ap.add_argument("--commission-r", type=float, default=0.0,
                    help="comissao por trade em R (ex.: 0.05)")
    ap.add_argument("--sweep", default="0.40,0.50,0.60,0.70,0.80",
                    help="limiares do curva threshold do modo C; vazio desliga")
    ap.add_argument("--model-reaction", action="store_true",
                    help="modo C exige confirmacao de vela (diagnostico)")
    ap.add_argument("--source", choices=("zonemap", "all"),
                    default="all",
                    help="restringe sinais/trades a uma fonte de zonas")
    ap.add_argument("--heur-gate", default=",".join(DEFAULT_HEUR_GATES),
                    help="gates AND sobre a R1 (default D36: ma_cross,ltf); "
                         "vazio = R1 pura")
    ap.add_argument("--exit", choices=EXIT_MODES, default=DEFAULT_EXIT_MODE,
                    help="saida da R1 (default D38: hmin = SL de linha + TP "
                         "min(linha,dist) com guarda MIN_RR); linha = regra "
                         "original (SL da zona + 1a linha alem de MIN_RR); "
                         "dist = alvo/stop da tabela condicionada D37 (so "
                         "diagonais); hdist = SL de linha + TP dist com "
                         "guarda MIN_RR (hibridos D38); scale = scale-out "
                         "50/50 (TP1=min(linha,dist) 50%% + TP2=linha 50%%)")
    ap.add_argument("--exit-variant", choices=sorted(VALID_EXIT_VARIANTS),
                    default=DEFAULT_EXIT_VARIANT,
                    help="variante da saida: p50/tgt75/p75 (D37) ou "
                         "cond/cond_line (tabela condicional Fase 4 com "
                         "--exit cond)")
    ap.add_argument("--cond-fallback", choices=("linha", "hmin"),
                    default="linha",
                    help="fallback do modo cond quando a chave nao tem "
                         "celula ou falha na guarda MIN_RR (default linha)")
    ap.add_argument("--max-open", type=int, default=1,
                    help="portfólio: max posições simultâneas (1=desligado/original)")
    ap.add_argument("--max-trades-per-day", type=int, default=0,
                    help="limite de entradas por dia (0=desligado)")
    ap.add_argument("--daily-loss-limit-r", type=float, default=0.0,
                    help="stop-day: bloqueia novas entradas quando pnl do dia <= -X R (0=desligado)")
    ap.add_argument("--max-consec-losses", type=int, default=0,
                    help="stop-day apos N perdas consecutivas no dia (0=desligado)")
    ap.add_argument("--block-zone-dirs", default="",
                    help="bloqueia zona/dir (ex.: H13:-1,D7:-1)")
    ap.add_argument("--min-risk-usd", type=float, default=None,
                    help="piso causal de risco |entry-sl| em preco da moeda "
                         "(default D51: 6 no XAUUSD, off nos demais; "
                         "0 = desligado/baseline D50); corta SL no ruido "
                         "antes da entrada")
    ap.add_argument("--no-overlay", action="store_true",
                    help="nao grava o PNG do historico de entradas por modo "
                         "(default: grava em VisionMap/output/overlays/)")
    ap.add_argument("--report", default=None,
                    help="caminho do .md do relatorio (default: Docs/status/BACKTEST-COMPARE-<data>.md)")
    args = ap.parse_args(argv)
    if args.min_risk_usd is None:
        args.min_risk_usd = min_risk_usd_for_symbol(args.symbol)

    gates = tuple(g.strip() for g in args.heur_gate.split(",") if g.strip())
    bad = [g for g in gates if g not in GATES]
    if bad:
        ap.error(f"gate desconhecido: {','.join(bad)} "
                 f"(disponiveis: {','.join(sorted(GATES))})")

    if args.refresh:
        import MetaTrader5 as mt5

        m15 = _fetch_mt5(args.symbol, mt5.TIMEFRAME_M15, 20000)
        h1 = _fetch_mt5(args.symbol, mt5.TIMEFRAME_H1, 5000)
    else:
        m15 = _load_ohlcv(args.m15)
        h1 = _load_ohlcv(args.h1) if args.h1 else None
    needs_m5 = any(g == "ltf" or g.startswith("wyckoff_") for g in gates)
    m5 = _load_ohlcv(args.m5) if needs_m5 and args.m5 else None
    if args.since:
        m15 = m15[m15.index >= pd.Timestamp(args.since)]

    zp = args.zonemap if Path(args.zonemap).exists() else None
    source = build_source(zp, m15)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1, n_label=args.n_label)

    print(f"M15: {len(m15)} barras {m15.index[0]} -> {m15.index[-1]}",
          file=sys.stderr)
    cost = dict(spread=args.spread, commission_r=args.commission_r)
    exit_variant = args.exit_variant if args.exit != "linha" else None
    gate_ctxs = build_gate_contexts(m15, atr, gates, builder=builder,
                                    m5=m5)
    signals = {
        MODE_A: gen_mode_a(m15, source, atr,
                          min_confluence=args.min_confluence),
        MODE_B_ORACLE: gen_mode_oracle(m15, source, atr, n_label=args.n_label),
        MODE_B_HEUR: gen_mode_heuristic(m15, source, atr, builder,
                                        gates=gates, gate_ctxs=gate_ctxs,
                                        exit_variant=exit_variant,
                                        exit_mode=args.exit,
                                        cond_fallback=args.cond_fallback),
    }
    cand_by_bar = None
    if not args.no_model:
        artifacts = Path(args.model_artifacts) if args.model_artifacts else None
        # passe unico do modelo; thresholds do sweep re-selecionam daqui
        cand_by_bar = _model_candidates(m15, source, atr, builder,
                                        artifacts=artifacts)
        signals[MODE_C_MODEL] = select_model_signals(
            cand_by_bar, min_score=args.model_min_score,
            require_reaction=args.model_reaction)
    mode_order = [MODE_A, MODE_B_ORACLE, MODE_B_HEUR] + ([MODE_C_MODEL] if MODE_C_MODEL in signals else [])
    if args.min_risk_usd > 0.0:
        signals = {m: filter_min_risk(s, args.min_risk_usd)
                   for m, s in signals.items()}
    if args.source != "all":
        signals = {m: filter_source(s, args.source) for m, s in signals.items()}
    max_open = max(1, int(args.max_open))
    day_ids = [str(ts.date()) for ts in m15.index]
    block_zone_dirs = set()
    for item in (args.block_zone_dirs or "").split(","):
        item = item.strip()
        if not item:
            continue
        if ":" in item:
            z, d = item.rsplit(":", 1)
            block_zone_dirs.add((z.strip(), int(d.strip())))
    sim_kw = dict(max_open=max_open, day_ids=day_ids,
                  max_trades_per_day=int(args.max_trades_per_day),
                  daily_loss_limit_r=float(args.daily_loss_limit_r),
                  max_consec_losses=int(args.max_consec_losses),
                  block_zone_dirs=block_zone_dirs)
    results = [simulate(m, signals[m], m15, **sim_kw, **cost) for m in mode_order]

    sweep: list[tuple[float, ModeResult]] = []
    if cand_by_bar is not None and args.sweep.strip():
        for raw in args.sweep.split(","):
            if not raw.strip():
                continue
            t = float(raw)
            sweep.append((t, simulate(
                MODE_C_MODEL,
                filter_source(filter_min_risk(
                    select_model_signals(cand_by_bar, min_score=t,
                                         require_reaction=args.model_reaction),
                    args.min_risk_usd), args.source),
                m15, **sim_kw, **cost,
            )))

    src_counts: dict[str, int] = {}
    # contagem simples de fontes ativas por barra (para o relatorio)
    for i in range(DEFAULT_WARMUP, len(m15), 96):
        for z in source.zones_at(i):
            src_counts[z.source] = src_counts.get(z.source, 0) + 1

    meta = {
        "created_at": datetime.now(tz=timezone.utc).isoformat(
            ).replace("+00:00", "Z"),
        "period_start": str(m15.index[0]),
        "period_end": str(m15.index[-1]),
        "bars": len(m15),
        "warmup": DEFAULT_WARMUP,
        "min_confluence": args.min_confluence,
        "model_min_score": args.model_min_score,
        "model_reaction": args.model_reaction,
        "model_enabled": not args.no_model,
        "spread": args.spread,
        "commission_r": args.commission_r,
        "sweep_thresholds": [t for t, _ in sweep],
        "signals": {m: len(s) for m, s in signals.items()},
        "source_counts": src_counts,
        "source_filter": args.source,
        "n_label_bars": args.n_label,
        "heur_gates": list(gates),
        "exit": args.exit,
        "exit_variant": (args.exit_variant if args.exit != "linha"
                         else None),
        "max_open": max_open,
        "max_trades_per_day": int(args.max_trades_per_day),
        "daily_loss_limit_r": float(args.daily_loss_limit_r),
        "max_consec_losses": int(args.max_consec_losses),
        "block_zone_dirs": sorted([f"{z}:{d}" for z, d in block_zone_dirs]),
        "min_risk_usd": float(args.min_risk_usd),
    }

    daily = {r.mode: _daily_stats(r.trades, m15.index) for r in results}
    if args.report:
        out = Path(args.report)
    else:
        day = datetime.now(tz=timezone.utc).strftime("%Y%m%d")
        out = _ROOT / "Docs" / "status" / f"BACKTEST-COMPARE-{day}.md"

    #-- overlay do historico de entradas (PNG por modo) --------------------
    # Prova visual dos testes: triângulo na entrada + linha até a saída
    # sobre a imagem do mapa (cheio=diagonal, vazado=horizontal).
    overlay_paths: list[str] = []
    if not args.no_overlay and zp:
        try:
            zm = json.loads(Path(zp).read_text(encoding="utf-8"))
            h_lines, d_lines = source.line_groups()
            kinds = {z.id: z.kind for z in list(h_lines) + list(d_lines)}
            overlay_dir = (Path(__file__).resolve().parents[1]
                           / "output" / "overlays")
            written = write_entry_overlays(
                zm, results, m15.index, overlay_dir,
                stem=out.stem, kinds=kinds,
            )
            overlay_paths = [str(p) for p in written]
            for p in written:
                print(f"overlay: {p}", file=sys.stderr)
        except Exception as exc:      # overlay nunca derruba o backtest
            print(f"overlay pulado: {exc}", file=sys.stderr)
    meta["overlays"] = overlay_paths

    report = render_report(results, meta, sweep=sweep, daily=daily)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")

    json_path = out.with_suffix(".json")
    json_path.write_text(
        json.dumps(
            {
                "meta": meta,
                "daily": daily,
                "results": [
                    {**{k: v for k, v in asdict(r).items() if k != "trades"},
                     "trades": [asdict(t) for t in r.trades]}
                    for r in results
                ],
            },
            ensure_ascii=False, indent=2, default=str,
        ),
        encoding="utf-8",
    )

    print(report)
    print(f"relatorio: {out}", file=sys.stderr)
    print(f"json:      {json_path}", file=sys.stderr)

    a = next(r for r in results if r.mode == MODE_A)
    bh = next(r for r in results if r.mode == MODE_B_HEUR)
    cm = next((r for r in results if r.mode == MODE_C_MODEL), None)
    if cm is not None and cm.total_r < bh.total_r:
        print("AVISO: C-modelo pior que B-heuristica em Total R", file=sys.stderr)
    if a.n_trades == 0 and bh.n_trades == 0 and (cm is None or cm.n_trades == 0):
        print("AVISO: nenhum trade em A, B-heuristica e C-modelo", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
