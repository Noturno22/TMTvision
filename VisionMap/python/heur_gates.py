"""Gates de confluência da B-heur (HANDOFF-HEUR-GATES-2026-12-17).

Gate = filtro AND sobre a R1: baseline R1 intacta; entra se R1 E gate
passarem (gated ⊆ pure por construção). Todo gate usa só dados <= barra
i FECHADA (causal — teste espelho em test_no_lookahead.py).

D15 (DECISIONS.md): tudo vendorado aqui — zero import de
`PythonAI/strategies.*`. Origens do port:
- pivôs 2-2 / sweep: `PythonAI/strategies/aurum/structure.py:26-65`
- lado high/low + janela com teto `now`: `MQL5/Indicators/SweepDetector.mqh:64-75,146-148`
- ob_fvg (D26): `aurum/structure.py::find_fvgs:97-127` +
  `boom/confluence.py::_ob_zone:84-103`
- rsi_div (D27): RSI Wilder de `boom/decision.py::rsi:18-41` (a
  divergência em si é definição mínima D27 — sem precedente no repo)
- ma_cross (D28): sem port externo — `ema9_21_state`/`h1_bias` já são
  do VisionMap (`feature_builder.py`, `market_data.py`)
- ltf (D29): mapeamento por fechamento espelha
  `feature_builder._map_h1_bias`; EMA9 M5 = `market_data.ema`; reação =
  espelho de `backtest_compare._reaction` vendorado aqui (D15 — não
  importa `backtest_compare`, que já importa os gates: circular)
- diag_angle (candidato): sem port externo — `ANALISE-INCLINACAO-PERNAS-
  20261220` §2.4 (ângulo da diagonal vem de `Zone.angle_deg`, campo do
  zonemap); veredito só via sweep D24
- diag_reject (D42): sem port externo — score P(REJECT) do modelo
  `zone_model_v2` (classe positiva REJECT) pré-computado pelo chamador
  (modo C `backtest_compare._model_candidates`) e **injetado** como mapa
  `{(barra, zone_id): p}` (D15 — nunca importar modelo/backtest aqui);
  veredito só via sweep D24
- top_down (D58): sem port externo — viés D1 =
  `market_data.bias_direction` sobre o D1 resample do próprio M15,
  mapeado por fecho diário (espelho `_map_h1_bias`); definição mínima
  D58, veredito só via sweep D24
- contrato: `PythonAI/tests/test_structure.py`, `test_confluence.py`

`liq_sweep` (gate mestre): wick BEYOND o pivô + fecho de volta para
dentro nas últimas N barras M15, lado a favor do sinal, pivô mais
recente confirmado do lado, separação >= 0.5*ATR do vizinho. Pré-
computado na construção do contexto (vetorizado; nunca por barra —
loop por barra medido 8,5s em `.superpawers/plans/2026-12-15-tester-
performance.md:192`).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from VisionMap.python.labels import TOL_ATR_MULT
from VisionMap.python.market_data import bias_direction, ema

PIVOT_K = 2             # pivô fractal 2-2 (paridade FeatureBuilder.swing_*)
LIQ_WINDOW_BARS = 3     # evento nas últimas N barras M15 (45 min; calibrável 2–6)
LIQ_MIN_SEP_ATR = 0.5   # separação mínima do vizinho (senão ruído de range)
# sr_strength (definição mínima registrada em DECISIONS.md D24)
SR_MIN_TOUCHES_200 = 3
SR_MIN_REJECTED = 0.5
SR_MAX_BROKEN = 0.25
# ote (definição mínima registrada em DECISIONS.md D25)
OTE_MIN_RETR = 0.618       # banda OTE: retramação mínima da perna
OTE_MAX_RETR = 0.79        # banda OTE: retramação máxima da perna
OTE_MIN_LEG_ATR = 1.0      # perna mínima em ATR (senão Fib é ruído)
# ob_fvg (definição mínima registrada em DECISIONS.md D26)
OB_FVG_MAX_DIST_ATR = 0.25  # distância máxima da zona da R1 até a estrutura
FVG_MAX_AGE_BARS = 48       # idade máx. do FVG (MAX_ZONE_AGE_BARS de structure.py)
# rsi_div (definição mínima registrada em DECISIONS.md D27)
RSI_PERIOD = 14             # Wilder (boom/decision.py::rsi default period=14)
# ma_cross (definição mínima registrada em DECISIONS.md D28)
MA_CROSS_FRESH_BARS = 6     # "últimos K≤6 barras" do §5 — K calibrável 1–6
# ltf (definição mínima registrada em DECISIONS.md D29)
LTF_EMA_SPAN = 9            # EMA9 das closes M5 (§5: "EMA9 M5")
# diag_angle (ANALISE-INCLINACAO-PERNAS-20261220 §2.4 — candidato de gate
# de confiança; veredito só via sweep D24, nada promovido ainda)
ANGLE_MIN_DEG = 30.0        # corte monotônico do estudo: <30° = 73% da
                            # amostra e a pior faixa de win do label
# diag_reject (DECISIONS.md D42 — definição mínima; veredito só via sweep D24)
DIAG_REJECT_MIN = 0.5       # default do classificador (grade 0.5/0.65/0.8;
                            # 0.80 = limiar validado OOS, InpAIScoreMin)
# top_down (DECISIONS.md D58 — definição mínima; veredito só via sweep D24)
TOP_DOWN_FAST = 10          # dias — SMA rápida do viés D1 (calibrável)
TOP_DOWN_SLOW = 30          # dias — SMA lenta do viés D1 (calibrável)


def pivots_2_2(highs: np.ndarray, lows: np.ndarray
               ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Pivôs fractais 2-2 estritos (structure._pivots vendorado, D15).

    Retorna (pos_high, lvl_high, pos_low, lvl_low) em ordem crescente.
    A confirmação (`pos + PIVOT_K` fechada) é imposta pelo consumidor —
    detecção em `pos` só é conhecida em `pos + 2`.
    """
    n = len(highs)
    k = PIVOT_K
    pos_h: list[int] = []
    lvl_h: list[float] = []
    pos_l: list[int] = []
    lvl_l: list[float] = []
    for i in range(k, n - k):
        hi = float(highs[i])
        if (hi >= highs[i - k] and hi >= highs[i - 1]
                and hi >= highs[i + 1] and hi >= highs[i + k]
                and highs[i - 1] < hi and highs[i + 1] < hi):
            pos_h.append(i)
            lvl_h.append(hi)
        lo = float(lows[i])
        if (lo <= lows[i - k] and lo <= lows[i - 1]
                and lo <= lows[i + 1] and lo <= lows[i + k]
                and lows[i - 1] > lo and lows[i + 1] > lo):
            pos_l.append(i)
            lvl_l.append(lo)
    return (
        np.asarray(pos_h, dtype=np.int64), np.asarray(lvl_h, dtype=float),
        np.asarray(pos_l, dtype=np.int64), np.asarray(lvl_l, dtype=float),
    )


def find_sweep_events(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray,
                      pivot_pos: np.ndarray, pivot_lvl: np.ndarray,
                      side: str) -> np.ndarray:
    """Primeiro evento de sweep por pivô (pré-computado, uma vez só).

    side="high": wick acima + fecho de volta para dentro
                 (`high[j] > level and close[j] < level`) — compra varrida;
    side="low":  `low[j] < level and close[j] > level` — venda varrida.
    `j >= pos + PIVOT_K` (pivô confirmado antes do evento; os vizinhos
    estritos do 2-2 tornam `j = pos`/`pos+1` impossíveis de qualquer forma).
    Se `close` atravessa e fica → BOS, não é sweep (fica de fora).
    Retorna -1 quando não há evento. Custo: uma passada por pivô —
    NUNCA chamar por barra.
    """
    if side not in ("high", "low"):
        raise ValueError(f"side invalido: {side!r}")
    n = len(highs)
    out = np.full(len(pivot_pos), -1, dtype=np.int64)
    for p in range(len(pivot_pos)):
        start = int(pivot_pos[p]) + PIVOT_K
        if start >= n:
            continue
        level = float(pivot_lvl[p])
        if side == "high":
            hit = (highs[start:] > level) & (closes[start:] < level)
        else:
            hit = (lows[start:] < level) & (closes[start:] > level)
        if hit.any():
            out[p] = start + int(np.argmax(hit))
    return out


class LiqSweepCtx:
    """Contexto pré-computado do gate `liq_sweep` (constuído 1× por run)."""

    def __init__(self, m15: pd.DataFrame, atr: np.ndarray, *,
                 window: int = LIQ_WINDOW_BARS,
                 min_sep_atr: float = LIQ_MIN_SEP_ATR):
        highs = m15["high"].to_numpy(dtype=float)
        lows = m15["low"].to_numpy(dtype=float)
        closes = m15["close"].to_numpy(dtype=float)
        self.window = int(window)
        self.min_sep_atr = float(min_sep_atr)
        self.atr = np.asarray(atr, dtype=float)
        self.n = len(m15)
        self.pos_high, self.lvl_high, self.pos_low, self.lvl_low = pivots_2_2(
            highs, lows)
        self.evt_high = find_sweep_events(
            highs, lows, closes, self.pos_high, self.lvl_high, "high")
        self.evt_low = find_sweep_events(
            highs, lows, closes, self.pos_low, self.lvl_low, "low")

    def ok(self, i: int, direction: int) -> bool:
        """True se o sweep de liquidez a favor de `direction` passa na barra i.

        - LONG (+1) exige sweep de LOW (sell-side limpa → fuel de alta);
        - SHORT (-1) exige sweep de HIGH (buy-side limpa → fuel de baixa);
        - evento `j` nas últimas `window` barras e `pos+2 <= j <= i`
          (implícito: pivô confirmado antes do evento, evento ≤ i fechada);
        - relevância: o pivô varrido é o MAIS RECENTE confirmado do lado;
        - separação >= min_sep_atr * ATR[i] do vizinho (mesmo lado,
          só vizinho já confirmado em i — sem look-ahead).
        """
        if direction > 0:
            pos, lvl, evt = self.pos_low, self.lvl_low, self.evt_low
        elif direction < 0:
            pos, lvl, evt = self.pos_high, self.lvl_high, self.evt_high
        else:
            return False
        if not (0 <= i < self.n) or i >= self.atr.size:
            return False
        atr_i = float(self.atr[i])
        if not (atr_i > 0):
            return False
        # último pivô com pos + PIVOT_K <= i (confirmado até a barra fechada)
        c = int(np.searchsorted(pos, i - PIVOT_K, side="right")) - 1
        if c < 0:
            return False
        # evento na janela [i - window + 1, i] (cobre j = -1 e j > i)
        j = int(evt[c])
        lo = max(i - self.window + 1, 0)
        if j < lo or j > i:
            return False
        # separação do vizinho (só confirmado em i; prev sempre confirmado)
        sep_min = self.min_sep_atr * atr_i
        for nb in (c - 1, c + 1):
            if nb < 0 or nb >= pos.size:
                continue
            if int(pos[nb]) + PIVOT_K > i:
                continue
            if abs(float(lvl[nb]) - float(lvl[c])) < sep_min:
                return False
        return True


def _gate_liq_sweep(ctx: LiqSweepCtx, i: int, direction: int,
                    zone, level) -> bool:
    return ctx.ok(i, direction)


class SrStrengthCtx:
    """Gate `sr_strength` (§5 linha 2): só zonas fortes.

    `touch_count_200 >= 3` ∧ `touch_rejected_before >= 0.5` ∧
    `touch_broken_before <= 0.25` ("baixo" congelado como ≤ 0.25· dos
    toques resolvidos — definição mínima em DECISIONS.md D24). Usa só
    features retro-causais já existentes (`touch_stats`/`touch_fractions`:
    só labels cuja janela termina antes de i). Propriedade da zona —
    independe da direção do sinal.
    """

    def __init__(self, builder, *,
                 min_touches: int = SR_MIN_TOUCHES_200,
                 min_rejected: float = SR_MIN_REJECTED,
                 max_broken: float = SR_MAX_BROKEN):
        self.builder = builder
        self.min_touches = int(min_touches)
        self.min_rejected = float(min_rejected)
        self.max_broken = float(max_broken)
        self.cache: dict = {}   # cache de labels por (zone, t, price, src)

    def ok(self, i: int, direction: int, zone=None, level=None) -> bool:
        if zone is None or not (0 <= i < self.builder.n):
            return False
        atr_i = float(self.builder.atr14[i])
        if not (atr_i > 0):
            return False
        tol = TOL_ATR_MULT * atr_i
        stats = self.builder.touch_stats(i, zone, tol)
        if stats["touch_count_200"] < self.min_touches:
            return False
        frac_rej, frac_brk = self.builder.touch_fractions(
            i, zone, tol, stats["_touch_bars"], self.cache)
        return frac_rej >= self.min_rejected and frac_brk <= self.max_broken


def _gate_sr_strength(ctx: SrStrengthCtx, i: int, direction: int,
                      zone, level) -> bool:
    return ctx.ok(i, direction, zone, level)


def _swing_legs(pos_high: np.ndarray, lvl_high: np.ndarray,
                pos_low: np.ndarray, lvl_low: np.ndarray
                ) -> tuple[list, list]:
    """Pernas de impulso pares (pivô final + pivô oposto imediato anterior).

    `(confirm, lo, hi)` com `confirm = pos do pivô final + PIVOT_K`
    (a perna só é conhecida quando o pivô final é confirmado —
    anti-look-ahead). LONG usa `legs_up` (baixo→alto), SHORT `legs_dn`
    (alto→baixo). Pré-computado, NUNCA por barra.
    """
    legs_up: list[tuple[int, float, float]] = []
    legs_dn: list[tuple[int, float, float]] = []
    # perna de alta: cada pivot high emparelhado com o pivot low imediatamente anterior
    for ph, h in zip(pos_high.tolist(), lvl_high.tolist()):
        k = int(np.searchsorted(pos_low, ph, side="left")) - 1
        if k >= 0:
            legs_up.append((int(ph) + PIVOT_K, float(lvl_low[k]), float(h)))
    # perna de baixa: cada pivot low emparelhado com o pivot high imediatamente anterior
    for pl, l in zip(pos_low.tolist(), lvl_low):
        k = int(np.searchsorted(pos_high, pl, side="left")) - 1
        if k >= 0:
            legs_dn.append((int(pl) + PIVOT_K, float(l), float(lvl_high[k])))
    legs_up.sort(key=lambda t: t[0])
    legs_dn.sort(key=lambda t: t[0])
    return legs_up, legs_dn


class OteCtx:
    """Gate `ote` (§5 linha 3): zona na banda OTE da perna fractal.

    Definição mínima em DECISIONS.md D25: `r ∈ [0.618, 0.79]` da
    retramação da perna de swing 2-2 **mais recente confirmada até i**
    a favor do sinal, com perna ≥ 1.0·ATR[i]. Usa só `level` (preço da
    zona da R1); `zone` é ignorado. Pré-computa as pernas 1× por run.
    """

    def __init__(self, m15: pd.DataFrame, atr: np.ndarray, *,
                 min_retr: float = OTE_MIN_RETR,
                 max_retr: float = OTE_MAX_RETR,
                 min_leg_atr: float = OTE_MIN_LEG_ATR):
        highs = m15["high"].to_numpy(dtype=float)
        lows = m15["low"].to_numpy(dtype=float)
        pos_h, lvl_h, pos_l, lvl_l = pivots_2_2(highs, lows)
        legs_up, legs_dn = _swing_legs(pos_h, lvl_h, pos_l, lvl_l)
        self.legs_up = legs_up
        self.legs_dn = legs_dn
        self._conf_up = np.fromiter((t[0] for t in legs_up),
                                    dtype=np.int64, count=len(legs_up))
        self._conf_dn = np.fromiter((t[0] for t in legs_dn),
                                    dtype=np.int64, count=len(legs_dn))
        self.min_retr = float(min_retr)
        self.max_retr = float(max_retr)
        self.min_leg_atr = float(min_leg_atr)
        self.atr = np.asarray(atr, dtype=float)
        self.n = len(m15)

    def ok(self, i: int, direction: int, zone=None, level=None) -> bool:
        """True se a zona cai na banda OTE da perna confirmada em i.

        - LONG (+1): perna de alta; `r = (high - level)/(high - low)`;
        - SHORT (-1): perna de baixa; `r = (level - low)/(high - low)`;
        - perna = a mais recente com pivô final confirmado (`pos+2 <= i`);
        - perna ≥ min_leg_atr * ATR[i]; `r ∈ [min_retr, max_retr]`.
        """
        if level is None or not np.isfinite(float(level)):
            return False
        if direction > 0:
            legs, confirms = self.legs_up, self._conf_up
        elif direction < 0:
            legs, confirms = self.legs_dn, self._conf_dn
        else:
            return False
        if not (0 <= i < self.n) or i >= self.atr.size:
            return False
        atr_i = float(self.atr[i])
        if not (atr_i > 0):
            return False
        # última perna com pivô final confirmado até i (causal)
        c = int(np.searchsorted(confirms, i, side="right")) - 1
        if c < 0:
            return False
        _, lo, hi = legs[c]
        leg = hi - lo
        if leg < self.min_leg_atr * atr_i:
            return False
        if direction > 0:
            r = (hi - float(level)) / leg
        else:
            r = (float(level) - lo) / leg
        return self.min_retr <= r <= self.max_retr


def _gate_ote(ctx: OteCtx, i: int, direction: int,
              zone, level) -> bool:
    return ctx.ok(i, direction, zone, level)


def _zone_dist(level: float, bottom: float, top: float) -> float:
    """Distância do nível à zona (0 se dentro) — métrica de choose_zone.dist."""
    if bottom <= level <= top:
        return 0.0
    return min(abs(level - bottom), abs(level - top))


class ObFvgCtx:
    """Gate `ob_fvg` (§5 linha 4): OB ou FVG a favor perto da zona.

    Definição mínima em DECISIONS.md D26: FVG de 3 barras (3ª barra
    `k+2 <= i`, idade <= 48 barras) **ou** envelope do último pivô 2-2
    confirmado do lado (`pos+2 <= i` + close de volta), a distância
    <= 0.25*ATR[i] de `level`. Fiel às origens: `find_fvgs`/`choose_zone`
    (structure.py) e `_ob_zone` (confluence.py). Pré-computa FVGs e
    envelopes dos pivôs 1x por run — NUNCA por barra.
    """

    def __init__(self, m15: pd.DataFrame, atr: np.ndarray, *,
                 max_dist_atr: float = OB_FVG_MAX_DIST_ATR,
                 max_age_bars: int = FVG_MAX_AGE_BARS):
        highs = m15["high"].to_numpy(dtype=float)
        lows = m15["low"].to_numpy(dtype=float)
        closes = m15["close"].to_numpy(dtype=float)
        n = len(m15)
        self.atr = np.asarray(atr, dtype=float)
        self.closes = closes
        self.n = n
        self.max_dist_atr = float(max_dist_atr)
        self.max_age_bars = int(max_age_bars)
        # FVGs (find_fvgs vendorado): confirm = 3ª barra = k+2
        if n >= 3:
            k = np.arange(n - 2)
            conf = k + 2
            bull = lows[2:] > highs[:-2]
            bear = highs[2:] < lows[:-2]
            self.fvg_conf = {
                +1: conf[bull], -1: conf[bear],
            }
            self.fvg_lo = {
                +1: highs[:-2][bull], -1: highs[2:][bear],
            }
            self.fvg_hi = {
                +1: lows[2:][bull], -1: lows[:-2][bear],
            }
        else:
            empty = np.empty(0, dtype=np.int64)
            self.fvg_conf = {+1: empty, -1: empty.copy()}
            self.fvg_lo = {+1: np.empty(0), -1: np.empty(0)}
            self.fvg_hi = {+1: np.empty(0), -1: np.empty(0)}
        # envelopes dos pivôs 2-2 (OB): bars pos-1..pos+1 (structure._ob_zone)
        pos_h, lvl_h, pos_l, lvl_l = pivots_2_2(highs, lows)

        def _envelopes(pos: np.ndarray):
            lo = np.array([lows[p - 1:p + 2].min() for p in pos])
            hi = np.array([highs[p - 1:p + 2].max() for p in pos])
            return lo, hi

        self.pos = {+1: pos_l, -1: pos_h}
        self.lvl = {+1: lvl_l, -1: lvl_h}
        env_lo_l, env_hi_l = _envelopes(pos_l)
        env_lo_h, env_hi_h = _envelopes(pos_h)
        self.env_lo = {+1: env_lo_l, -1: env_lo_h}
        self.env_hi = {+1: env_hi_l, -1: env_hi_h}

    def ok(self, i: int, direction: int, zone=None, level=None) -> bool:
        """True se OB ou FVG a favor está a <= 0.25*ATR[i] de `level`.

        - LONG (+1): FVG bull + envelope do último pivot low com
          `close[i] > lvl_low`; SHORT (-1) espelhado;
        - FVG: 3ª barra `k+2 <= i` e `i - (k+2) <= max_age_bars`;
        - OB: pivô com `pos+2 <= i` (confirmado até a barra fechada).
        """
        if level is None or not np.isfinite(float(level)):
            return False
        if direction not in (1, -1):
            return False
        if not (0 <= i < self.n) or i >= self.atr.size:
            return False
        atr_i = float(self.atr[i])
        if not (atr_i > 0):
            return False
        tol = self.max_dist_atr * atr_i
        lv = float(level)
        # OB: último pivô do lado confirmado até i (_ob_zone, pos+2 <= i)
        pos, lvl = self.pos[direction], self.lvl[direction]
        c = int(np.searchsorted(pos, i - PIVOT_K, side="right")) - 1
        if c >= 0 and ((direction > 0 and self.closes[i] > float(lvl[c]))
                       or (direction < 0 and self.closes[i] < float(lvl[c]))):
            if _zone_dist(lv, float(self.env_lo[direction][c]),
                          float(self.env_hi[direction][c])) <= tol:
                return True
        # FVG: confirm em [i - max_age, i] (3ª barra <= i + idade <= 48)
        conf = self.fvg_conf[direction]
        if conf.size:
            lo_i = i - self.max_age_bars
            s = int(np.searchsorted(conf, lo_i, side="left"))
            e = int(np.searchsorted(conf, i, side="right"))
            if e > s:
                bottoms = self.fvg_lo[direction][s:e]
                tops = self.fvg_hi[direction][s:e]
                dist = np.where((bottoms <= lv) & (lv <= tops), 0.0,
                                np.minimum(np.abs(lv - bottoms),
                                           np.abs(lv - tops)))
                if float(dist.min()) <= tol:
                    return True
        return False


def _gate_ob_fvg(ctx: ObFvgCtx, i: int, direction: int,
                 zone, level) -> bool:
    return ctx.ok(i, direction, zone, level)


def rsi_series(closes: np.ndarray, period: int = RSI_PERIOD) -> np.ndarray:
    """RSI-14 Wilder em todas as barras (port de decision.py::rsi:18-41).

    Paridade com a origem: `rsi_series[t] == rsi(closes[:t+1])` — mesmas
    regras (`50.0` se `len < period+1`; seed = médias dos primeiros
    `period` deltas; suavização Wilder; `100.0` se `avg_loss == 0`).
    Pré-computado 1× por run — NUNCA por barra.
    """
    n = len(closes)
    out = np.full(n, 50.0, dtype=float)
    if n < period + 1:
        return out
    avg_gain = 0.0
    avg_loss = 0.0
    for i in range(1, period + 1):
        delta = closes[i] - closes[i - 1]
        if delta > 0:
            avg_gain += delta
        else:
            avg_loss -= delta
    avg_gain /= period
    avg_loss /= period
    out[period] = 100.0 if avg_loss == 0.0 else (
        100.0 - 100.0 / (1.0 + avg_gain / avg_loss))
    for i in range(period + 1, n):
        delta = closes[i] - closes[i - 1]
        gain = delta if delta > 0 else 0.0
        loss = -delta if delta < 0 else 0.0
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
        out[i] = 100.0 if avg_loss == 0.0 else (
            100.0 - 100.0 / (1.0 + avg_gain / avg_loss))
    return out


class RsiDivCtx:
    """Gate `rsi_div` (§5 linha 5): divergência RSI nos pivôs lag-2.

    Definição mínima em DECISIONS.md D27: par dos dois pivôs 2-2 do lado
    mais recentes, ambos confirmados (`pos+2 <= i`) e com RSI real
    (`pos >= RSI_PERIOD` — antes a origem devolve o placeholder 50.0);
    LONG exige fundo de preço mais baixo + fundo de RSI mais alto (div de
    alta), SHORT espelhado (div de baixa), ambos estritos. RSI-14 Wilder
    vendorado de `boom/decision.py::rsi`. `zone`/`level` ignorados
    (propriedade de mercado, como `liq_sweep`). Pré-computa pivôs e RSI
    1× por run — NUNCA por barra.

    `age_bars` (D48, amend do D27): janela de idade do par em barras M15.
    Com janela, o gate varre os pares confirmados do mais recente para o
    mais antigo e passa no primeiro cujo `p2` tenha `i - p2 <= age_bars`
    e divergir a favor (pares não divergentes são pulados; `p1 < period`
    encerra — pares mais antigos têm p1 ainda menor). Sem janela
    (default, D27 inalterado) = só o par mais recente é checado.
    """

    def __init__(self, m15: pd.DataFrame, *, period: int = RSI_PERIOD,
                 age_bars: int | None = None):
        if age_bars is not None and int(age_bars) < 2:
            raise ValueError(
                "age_bars deve ser >= 2 barras (p2 <= i-2; D48)")
        highs = m15["high"].to_numpy(dtype=float)
        lows = m15["low"].to_numpy(dtype=float)
        closes = m15["close"].to_numpy(dtype=float)
        self.period = int(period)
        self.age_bars = None if age_bars is None else int(age_bars)
        self.rsi = rsi_series(closes, self.period)
        pos_h, lvl_h, pos_l, lvl_l = pivots_2_2(highs, lows)
        self.pos = {+1: pos_l, -1: pos_h}
        self.lvl = {+1: lvl_l, -1: lvl_h}
        self.n = len(m15)

    def ok(self, i: int, direction: int, zone=None, level=None) -> bool:
        """True se um par confirmado de pivôs diverge a favor (D48).

        - LONG (+1): pivot lows, `low[p2] < low[p1]` ∧ `rsi[p2] > rsi[p1]`;
        - SHORT (-1): pivot highs, `high[p2] > high[p1]` ∧
          `rsi[p2] < rsi[p1]` (estrito dos dois lados);
        - par = dois pivôs do lado com `pos+2 <= i`; sem par ou com RSI
          placeholder no pivô anterior → gate fechado;
        - `age_bars=None` (D27): só o par mais recente (j = c);
        - `age_bars=N` (D48): pares `j = c, c-1, ...` com `i - pos[j] <=
          N`, do mais recente para o mais antigo, no primeiro divergente;
          nenhum na janela → fechado.
        """
        if direction not in (1, -1):
            return False
        if not (0 <= i < self.n):
            return False
        pos, lvl = self.pos[direction], self.lvl[direction]
        c = int(np.searchsorted(pos, i - PIVOT_K, side="right")) - 1
        if c < 1:
            return False
        if self.age_bars is None:
            js = (c,)
        else:
            js = tuple(j for j in range(c, 0, -1)
                       if i - int(pos[j]) <= self.age_bars)
        for j in js:
            p1, p2 = int(pos[j - 1]), int(pos[j])
            if p1 < self.period:  # RSI real nos dois (50.0 fora); pares
                break             # mais antigos têm p1 ainda menor (D48)
            l1, l2 = float(lvl[j - 1]), float(lvl[j])
            r1, r2 = float(self.rsi[p1]), float(self.rsi[p2])
            if direction > 0:
                if l2 < l1 and r2 > r1:
                    return True
            elif l2 > l1 and r2 < r1:
                return True
            if self.age_bars is None:
                return False      # D27: só o par mais recente conta
        return False


def _gate_rsi_div(ctx: RsiDivCtx, i: int, direction: int,
                  zone, level) -> bool:
    return ctx.ok(i, direction, zone, level)


class MaCrossCtx:
    """Gate `ma_cross` (§5 linha 6): EMA9/21 fresco OU h1_bias a favor.

    Definição mínima em DECISIONS.md D28: **(A)** `ema9_21_state[i] ==
    direction` (dead-zone 0.05·ATR não é direção) **∧** cruzamento
    fresco — a última mudança de estado caiu na janela `[i-K+1, i]`
    (K=`MA_CROSS_FRESH_BARS`=6) — **OU (B)** `h1_bias[i] == direction`
    (último H1 fechado ≤ fecho da M15 i; neutro não passa). Ramo B
    passa sozinho, mesmo com o state M15 oposto (leitura congelada no
    D28). `zone`/`level` ignorados (propriedade de mercado, como
    `liq_sweep`). Pré-computa a última mudança de estado 1× por run —
    NUNCA por barra.
    """

    def __init__(self, builder, *,
                 fresh_bars: int = MA_CROSS_FRESH_BARS):
        self.builder = builder
        self.fresh_bars = int(fresh_bars)
        self.state = np.asarray(builder.ema9_21_state, dtype=np.int64)
        self.h1_bias = np.asarray(builder.h1_bias, dtype=np.int64)
        self.n = int(self.state.size)
        # última barra j <= i com state[j] != state[j-1] (-1 = nenhuma;
        # state[0] é sempre 0 — mudanças só a partir de j >= 1, D28)
        self.last_change = np.full(self.n, -1, dtype=np.int64)
        if self.n > 1:
            chg = np.flatnonzero(self.state[1:] != self.state[:-1]) + 1
            if chg.size:
                pos = np.searchsorted(chg, np.arange(self.n),
                                      side="right") - 1
                valid = pos >= 0
                self.last_change[valid] = chg[pos[valid]]

    def ok(self, i: int, direction: int, zone=None, level=None) -> bool:
        """True se (state a favor ∧ cruzamento fresco) OU h1_bias alinhado.

        - ramo B: `h1_bias[i] == direction` (passa independente do state);
        - ramo A: `state[i] == direction` ∧ última troca em
          `[i - fresh_bars + 1, i]` (com state[i]==direction a última
          troca da janela é necessariamente para `direction`);
        - `direction=0`, i fora de faixa → fechado.
        """
        if direction not in (1, -1):
            return False
        if not (0 <= i < self.n):
            return False
        if int(self.h1_bias[i]) == direction:      # ramo B (D28)
            return True
        if int(self.state[i]) != direction:        # ramo A exige state a favor
            return False
        j = int(self.last_change[i])
        return j >= 0 and (i - j) <= self.fresh_bars - 1


def _gate_ma_cross(ctx: MaCrossCtx, i: int, direction: int,
                   zone, level) -> bool:
    return ctx.ok(i, direction, zone, level)


def _reaction(o: float, h: float, l: float, c: float, level: float,
              direction: int, tol: float) -> bool:
    """Vela de reação na linha: piercing + fecho de volta (D29).

    Espelho vendorado de `backtest_compare._reaction:64-74` (D15: tudo
    local — heur_gates não importa backtest_compare, que já importa os
    gates: circular).
    """
    if direction > 0:
        return l <= level + tol and c > level and c >= o
    return h >= level - tol and c < level and c <= o


class LtfCtx:
    """Gate `ltf` (§5 linha 7): último candle M5 fechado a favor.

    Definição mínima em DECISIONS.md D29: para a barra M15 `i` (fecha em
    `index[i] + 15min`), o M5 escolhido é o **último** cujo fechamento
    `time + 5min <= m15_close` (mapeamento só por fechamento, paridade
    `_map_h1_bias`). Gate passa se **(A)** `close_m5 > EMA9 M5` para LONG
    (`<` para SHORT — mesma `market_data.ema` do repo) **OU (B)** a vela
    M5 escolhida é de reação em `level` (piercing + fecho de volta,
    `tol = TOL_ATR_MULT * ATR15[i]` — espelho do `_reaction`). Sem M5
    fechado até `m15_close` ou sem dataset `m5` → gate fechado
    (precedente do ramo "sem H1" do D28). Pré-computa mapeamento + EMA9
    1× por run — NUNCA por barra.
    """

    def __init__(self, m15: pd.DataFrame, m5: pd.DataFrame | None,
                 atr: np.ndarray, *, ema_span: int = LTF_EMA_SPAN,
                 tol_atr: float = TOL_ATR_MULT):
        self.atr = np.asarray(atr, dtype=float)
        self.n = len(m15)
        self.ema_span = int(ema_span)
        self.tol_atr = float(tol_atr)
        self.has_m5 = m5 is not None and len(m5) > 0
        self.m5_idx = np.full(self.n, -1, dtype=np.int64)
        self.opens = np.empty(0, dtype=float)
        self.highs = np.empty(0, dtype=float)
        self.lows = np.empty(0, dtype=float)
        self.closes = np.empty(0, dtype=float)
        self.ema = np.empty(0, dtype=float)
        if not self.has_m5:
            return
        self.opens = m5["open"].to_numpy(dtype=float)
        self.highs = m5["high"].to_numpy(dtype=float)
        self.lows = m5["low"].to_numpy(dtype=float)
        self.closes = m5["close"].to_numpy(dtype=float)
        self.ema = ema(pd.Series(self.closes), self.ema_span).to_numpy(
            dtype=float)
        # último M5 FECHADO (time + 5min) <= fecho da M15 i (causal)
        m5_close = (m5.index + pd.Timedelta(minutes=5)).asi8
        m15_close = (m15.index + pd.Timedelta(minutes=15)).asi8
        self.m5_idx = np.searchsorted(m5_close, m15_close,
                                      side="right").astype(np.int64) - 1

    def ok(self, i: int, direction: int, zone=None, level=None) -> bool:
        """True se o último M5 fechado mapeado em i está a favor.

        - ramo A: `close_m5 > ema9_m5` (LONG) / `<` (SHORT), estrito;
        - ramo B: vela M5 de reação em `level` com tol 0.25*ATR15[i]
          (`level` ausente/não-finito → ramo B fechado);
        - `(A) ∨ (B)`; sem M5 mapeado ou `m5 is None` → fechado;
        - `direction=0`, i/ATR fora de faixa → fechado.
        """
        if direction not in (1, -1):
            return False
        if not (0 <= i < self.n) or i >= self.atr.size or not self.has_m5:
            return False
        atr_i = float(self.atr[i])
        if not (atr_i > 0):
            return False
        k = int(self.m5_idx[i])
        if k < 0:                      # nenhum M5 fechado até o fecho da i
            return False
        c = float(self.closes[k])
        e = float(self.ema[k])
        if direction > 0:
            if c > e:
                return True
        elif c < e:
            return True
        if level is None or not np.isfinite(float(level)):
            return False
        tol = self.tol_atr * atr_i
        return _reaction(float(self.opens[k]), float(self.highs[k]),
                         float(self.lows[k]), c, float(level),
                         direction, tol)


def _gate_ltf(ctx: LtfCtx, i: int, direction: int,
              zone, level) -> bool:
    return ctx.ok(i, direction, zone, level)


class DiagAngleCtx:
    """Gate `diag_angle`: diagonal precisa ser íngreme (`|angle| >= min`).

    Definição (ANALISE-INCLINACAO-PERNAS-20261220 §2.4 — candidato; o
    estudo mostrou win do label monotônico por faixa de |angle| 59,7% →
    86,7%, e D2 como diagonal ruim; promover exige sweep D2):

    - só restringe zonas **diagonais** com `angle_deg` conhecido:
      `|angle_deg| < ANGLE_MIN_DEG` → fechado;
    - **horizontais e ângulo desconhecido PASSAM** (o estudo só mediu
      diagonais; sem ângulo não há o que julgar — mapa sem `angle_deg`);
    - `exclude`: ids de diagonal com histórico negativo no estudo (ex.:
      D2, §2.3) → fechados quando aparecem. Propriedade da zona —
      independe da direção do sinal; pré-computo nenhum (1 property).
    """

    def __init__(self, min_angle_deg: float = ANGLE_MIN_DEG,
                 exclude=()):
        self.min_angle_deg = float(min_angle_deg)
        self.exclude = frozenset(exclude)

    def ok(self, i: int, direction: int, zone=None, level=None) -> bool:
        if zone is None or getattr(zone, "kind", "") != "diagonal":
            return True
        if getattr(zone, "id", None) in self.exclude:
            return False
        ang = getattr(zone, "angle_deg", None)
        if ang is None:
            return True
        try:
            ang = float(ang)
        except (TypeError, ValueError):
            return True
        if not np.isfinite(ang):
            return True
        return abs(ang) >= self.min_angle_deg


def _gate_diag_angle(ctx: DiagAngleCtx, i: int, direction: int,
                     zone, level) -> bool:
    return ctx.ok(i, direction, zone, level)


class DiagRejectCtx:
    """Gate `diag_reject` (D42): diagonal exige P(REJECT) >= min.

    Definição mínima em DECISIONS.md D42:

    - só restringe zonas **diagonais** (`kind == "diagonal"`); horizontais
      e `zone is None` PASSAM (convenção do `diag_angle`/D41);
    - diagonal passa se `scores[(i, zone.id)] >= min_score` na barra
      fechada `i`;
    - diagonal **sem score → bloqueada** (fail-closed; precedente D29
      "sem dado = gate fechado");
    - `scores` = mapa `{(barra, zone_id): p_reject}` pré-computado pelo
      chamador (modo C `_model_candidates`, causal — features ≤ i) e
      **injetado** — este módulo NÃO importa `backtest_compare`/modelo
      (D15, circular). Sem scores a fábrica `build_gate_contexts` lança
      `ValueError` (espelho do `ltf`/m5).
    """

    def __init__(self, scores, min_score: float = DIAG_REJECT_MIN):
        self.scores = scores
        self.min_score = float(min_score)

    def ok(self, i: int, direction: int, zone=None, level=None) -> bool:
        if zone is None or getattr(zone, "kind", "") != "diagonal":
            return True
        p = self.scores.get((i, getattr(zone, "id", None)))
        if p is None:
            return False
        try:
            p = float(p)
        except (TypeError, ValueError):
            return False
        if not np.isfinite(p):
            return False
        return p >= self.min_score


def _gate_diag_reject(ctx: DiagRejectCtx, i: int, direction: int,
                      zone, level) -> bool:
    return ctx.ok(i, direction, zone, level)


class TopDownCtx:
    """Gate `top_down` (D58): direção precisa alinhar com o viés D1.

    Definição mínima (candidato; veredito só via sweep D24): viés
    diário = `bias_direction` (dead-zones do repo) sobre o D1 resample
    do próprio M15 (open first / high max / low min / close last; dias
    vazios dropados). Mapeamento por FECHO diário espelhando
    `_map_h1_bias`: o dia D só entra a partir do fecho da 1a M15 de
    D+1 (D+1 00:00) — barra M15 i usa o último dia FECHADO <= fecho de
    i (a M15 que fecha exatamente no fecho do dia vê o próprio dia
    fechado: causal, mesma paridade do H1). Neutro (dead-zones), ATR<=0
    ou história insuficiente (< slow barras D1) = 0 = gate FECHADO nos
    DOIS lados (precedente D28 "neutro não passa" / D29 "sem dado =
    fechado"). `zone`/`level` ignorados (propriedade de mercado, como
    `liq_sweep`/`ma_cross`). Pré-computa o mapeamento 1× por run —
    NUNCA por barra.
    """

    def __init__(self, m15: pd.DataFrame, *,
                 fast: int = TOP_DOWN_FAST,
                 slow: int = TOP_DOWN_SLOW):
        self.fast = int(fast)
        self.slow = int(slow)
        self.n = len(m15)
        self.bias = np.zeros(self.n, dtype=np.int64)
        if self.n == 0:
            return
        d1 = (
            m15.resample("D")
            .agg({"open": "first", "high": "max",
                  "low": "min", "close": "last"})
            .dropna(subset=["close"])
        )
        if len(d1) < self.slow:
            return                      # sem história D1 -> 0 (fechado)
        direction = bias_direction(d1, fast=self.fast, slow=self.slow)
        # dia D fecha no fecho da 1a M15 de D+1 (paridade _map_h1_bias)
        closed = pd.Series(
            direction.to_numpy(),
            index=d1.index + pd.Timedelta(days=1),
        ).sort_index()
        step = m15.index.to_series().diff().dropna()
        bar_min = int(step.median().total_seconds() // 60) if len(step) else 15
        m15_close = m15.index + pd.Timedelta(minutes=bar_min or 15)
        mapped = (
            closed.reindex(closed.index.union(m15_close))
            .sort_index()
            .ffill()
            .reindex(m15_close)
        )
        self.bias[(mapped == "bull").to_numpy()] = 1
        self.bias[(mapped == "bear").to_numpy()] = -1

    def ok(self, i: int, direction: int, zone=None, level=None) -> bool:
        """True se o viés D1 fechado até o fecho da barra i = `direction`.

        - neutro/sem dado (bias 0) fecha os DOIS lados;
        - `direction=0` ou i fora de faixa → fechado.
        """
        if direction not in (1, -1):
            return False
        if not (0 <= i < self.n):
            return False
        return int(self.bias[i]) == direction


def _gate_top_down(ctx: TopDownCtx, i: int, direction: int,
                   zone, level) -> bool:
    return ctx.ok(i, direction, zone, level)


from VisionMap.python.wyckoff import (  # defaults do detector (calibracao)
    RANGE_ATR_MULT,
    SLOPE_FLAT_ATR_MULT,
    TOUCH_TOL_ATR_MULT,
)
from VisionMap.python.wyckoff_gate import WYCKOFF_GATES, WyckoffPhaseCtx

#: registry: nome -> GateFn(ctx, i, direction, zone, level) -> bool
GATES: dict = {
    "liq_sweep": _gate_liq_sweep,
    "sr_strength": _gate_sr_strength,
    "ote": _gate_ote,
    "ob_fvg": _gate_ob_fvg,
    "rsi_div": _gate_rsi_div,
    "ma_cross": _gate_ma_cross,
    "ltf": _gate_ltf,
    "diag_angle": _gate_diag_angle,
    "diag_reject": _gate_diag_reject,
    "top_down": _gate_top_down,
    **WYCKOFF_GATES,
}

#: Gates padrao da R1 (D36): sweep conjunto 2026-12-19 KEEP
#: (n=133, PF 1.45 vs 1.17, netR +37.29 vs +19.58, maxDD 8.95).
#: Backtest (`--heur-gate`) e sinal vivo (`signal_r1`/`r1_signal`)
#: usam esta mesma tupla — trocar aqui muda os DOIS lados juntos.
DEFAULT_HEUR_GATES: tuple[str, ...] = ("ma_cross", "ltf")


def build_gate_contexts(m15: pd.DataFrame, atr: np.ndarray,
                        gates=(), *,
                        builder=None,
                        m5: pd.DataFrame | None = None,
                        liq_window: int = LIQ_WINDOW_BARS,
                        liq_min_sep_atr: float = LIQ_MIN_SEP_ATR,
                        diag_angle_min: float = ANGLE_MIN_DEG,
                        diag_exclude=(),
                        diag_reject_scores: dict | None = None,
                        diag_reject_min: float = DIAG_REJECT_MIN,
                        ote_min_retr: float = OTE_MIN_RETR,
                        ote_max_retr: float = OTE_MAX_RETR,
                        ote_min_leg_atr: float = OTE_MIN_LEG_ATR,
                         rsi_age_bars: int | None = None,
                         top_down_fast: int = TOP_DOWN_FAST,
                         top_down_slow: int = TOP_DOWN_SLOW,
                         wyckoff_min_touches: int = 2,
                         wyckoff_range_atr: float = RANGE_ATR_MULT,
                         wyckoff_flat_atr: float = SLOPE_FLAT_ATR_MULT,
                         wyckoff_tol_atr: float = TOUCH_TOL_ATR_MULT,
                         ctx_cache: dict | None = None) -> dict:
    """Constrói os contextos pré-computados dos gates pedidos (1× por run).

    `builder`: FeatureBuilder obrigatório para `sr_strength` e
    `ma_cross`.
    `m5`: DataFrame M5 obrigatório para `ltf` (dataset XAUUSD_M5.csv;
    D29 — sem ele o gate não tem mapeamento e o contexto é indefinido).
    `liq_window`/`liq_min_sep_atr`: parâmetros calibráveis do liq_sweep
    (§8: calibrar janela 2–6 e sep 0.5→0.25·ATR antes de concluir DROP).
    `diag_angle_min`/`diag_exclude`: limiar e ids do gate `diag_angle`
    (ANALISE-INCLINACAO-PERNAS §2.4; default 30°, sem exclusões).
    `diag_reject_scores`: mapa `{(barra, zone_id): p_reject}` OBRIGATÓRIO
    para `diag_reject` (D42) — pré-computado pelo chamador via modo C
    (`_model_candidates`) e injetado (D15: aqui nunca se importa o
    modelo/backtest); `diag_reject_min` = limiar (default 0.5, grade
    {0.5, 0.65, 0.8}).
    `ote_min_retr`/`ote_max_retr`/`ote_min_leg_atr`: banda OTE e perna
    mínima do gate `ote` (D25 default 0.618/0.79/1.0; grade de
    calibração banda × perna pré-registrada em D45 — só o sweep usa).
    `rsi_age_bars`: janela de idade do par do gate `rsi_div` (D27 default
    None = só o par mais recente; grade de calibração pré-registrada em
    D48 = 48/96/192 barras — só o sweep usa).
    `top_down_fast`/`top_down_slow`: SMAs em dias do viés D1 do gate
    `top_down` (D58 default 10/30; só o sweep usa a grade se o default
    for INCONCLUSIVO).
    `wyckoff_min_touches`/`wyckoff_range_atr`/`wyckoff_flat_atr`/
    `wyckoff_tol_atr`: thresholds do detector Wyckoff (defaults = constantes
    de `wyckoff.py`; diagnóstico 2026-12-23 mostrou default nunca confirma
    no dado real — HANDOFF-WYCKOFF §2.1 — grade de calibração via sweep).
    `ctx_cache`: dicionário opcional (por chamada/run) que compartilha o
    `WyckoffPhaseCtx` caro entre chamadas com m15/m5 e thresholds iguais
    (D52 / HANDOFF-WYCKOFF §5.2); None = comportamento anterior.
    """
    ctxs: dict = {}
    for name in gates:
        if name == "liq_sweep":
            ctxs[name] = LiqSweepCtx(m15, atr,
                                     window=liq_window,
                                     min_sep_atr=liq_min_sep_atr)
        elif name == "sr_strength":
            if builder is None:
                raise ValueError(
                    "gate sr_strength exige builder=FeatureBuilder")
            ctxs[name] = SrStrengthCtx(builder)
        elif name == "ote":
            ctxs["ote"] = OteCtx(m15, atr,
                                 min_retr=ote_min_retr,
                                 max_retr=ote_max_retr,
                                 min_leg_atr=ote_min_leg_atr)
        elif name == "ob_fvg":
            ctxs[name] = ObFvgCtx(m15, atr)
        elif name == "rsi_div":
            ctxs[name] = RsiDivCtx(m15, age_bars=rsi_age_bars)
        elif name == "ma_cross":
            if builder is None:
                raise ValueError(
                    "gate ma_cross exige builder=FeatureBuilder")
            ctxs[name] = MaCrossCtx(builder)
        elif name == "ltf":
            if m5 is None:
                raise ValueError(
                    "gate ltf exige m5=DataFrame (dataset XAUUSD_M5.csv)")
            ctxs[name] = LtfCtx(m15, m5, atr)
        elif name == "diag_angle":
            ctxs[name] = DiagAngleCtx(diag_angle_min, diag_exclude)
        elif name == "top_down":
            ctxs[name] = TopDownCtx(m15, fast=top_down_fast,
                                    slow=top_down_slow)
        elif name == "diag_reject":
            if diag_reject_scores is None:
                raise ValueError(
                    "gate diag_reject exige scores=map {(barra, zone_id): p} "
                    "pre-computado via _model_candidates e injetado (D15)")
            ctxs[name] = DiagRejectCtx(diag_reject_scores, diag_reject_min)
        elif name in ("wyckoff_accum", "wyckoff_dist", "wyckoff_range"):
            if m5 is None:
                raise ValueError(
                    f"gate {name} exige m5=DataFrame (dataset XAUUSD_M5.csv)")
            if "_wyckoff" not in ctxs:
                wyckoff_ctx = None
                if ctx_cache is not None:
                    key = (
                        len(m15), str(m15.index[0]), str(m15.index[-1]),
                        float(m15["close"].iloc[-1]),
                        len(m5), str(m5.index[0]), str(m5.index[-1]),
                        float(m5["close"].iloc[-1]),
                        wyckoff_min_touches, wyckoff_range_atr,
                        wyckoff_flat_atr, wyckoff_tol_atr,
                    )
                    wyckoff_ctx = ctx_cache.get(key)
                    if wyckoff_ctx is None:
                        wyckoff_ctx = WyckoffPhaseCtx(
                            m15, m5,
                            min_touches=wyckoff_min_touches,
                            range_atr_mult=wyckoff_range_atr,
                            flat_atr_mult=wyckoff_flat_atr,
                            tol_atr_mult=wyckoff_tol_atr)
                        ctx_cache[key] = wyckoff_ctx
                else:
                    wyckoff_ctx = WyckoffPhaseCtx(
                        m15, m5,
                        min_touches=wyckoff_min_touches,
                        range_atr_mult=wyckoff_range_atr,
                        flat_atr_mult=wyckoff_flat_atr,
                        tol_atr_mult=wyckoff_tol_atr)
                ctxs["_wyckoff"] = wyckoff_ctx
            ctxs[name] = ctxs["_wyckoff"]
        else:
            raise KeyError(
                f"gate desconhecido: {name!r} (disponiveis: {sorted(GATES)})")
    return ctxs


def apply_gates(names, ctxs: dict, i: int, direction: int,
                zone=None, level=None) -> bool:
    """AND dos gates sobre a barra/direção — só restringe, nunca troca lado."""
    for name in names:
        if not GATES[name](ctxs[name], i, direction, zone, level):
            return False
    return True
