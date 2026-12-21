"""Features por zona×barra — fase1-walker-features.md §4.

Colunas congeladas em `architecture/data-contracts.md` §2 (ordem importa):
25 features, todas causais (barra i usa apenas dados <= i). O label (i+1..i+N)
é treino e NÃO é feature — quem chama é o walker (labels.py).

Convenções (D13):
- `dist_atr`/`dist_step` = (preco - zona)/ATR (sinal: >0 => preco acima da zona)
- sessões pelo hora do timestamp da barra: asia {0-6,22,23}, london {7-12},
  ny {13-21}
- `in_range` = 1 quando a range das ultimas 20 barras <= 2.0*ATR14
  (consolidacao StructureContext-like)
- swings: pivô fractal 2-2 confirmado com lag de 2 barras (sem look-ahead)
- Fase 2a: `node_dist_atr` = (preco - no mais proximo)/ATR com no elegível
  apenas a partir da propria barra; `touch_h_200`/`touch_d_200` = barras das
  ultimas 200 (recortadas ao range do mapa) que tocaram qualquer H / qualquer D
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from VisionMap.python.market_data import atr, bias_direction, ema
from VisionMap.python.labels import (
    LABEL_BREAK,
    LABEL_REJECT,
    N_LABEL_BARS,
    TOL_ATR_MULT,
    resolve_label,
)

FEATURE_COLUMNS = [
    "dist_atr", "dist_step", "dir_to_zone",
    "touch_count_200", "touch_count_50", "bars_since_touch",
    "touch_rejected_before", "touch_broken_before",
    "h1_bias", "session", "hour", "atr14", "vol_ratio", "bar_range_atr",
    "confluence_count", "nearest_line_dist", "diagonal_nearby", "angle_ratio",
    "ema9_21_state", "swing_high_dist", "swing_low_dist", "in_range",
    # Fase 2a — contexto do mapa (nodes + toques por tipo de linha)
    "node_dist_atr", "touch_h_200", "touch_d_200",
]

# valores das 3 colunas de contexto quando o mapa não as informa
MAP_CONTEXT_DEFAULTS = {
    "node_dist_atr": float("nan"),
    "touch_h_200": 0,
    "touch_d_200": 0,
}

IN_RANGE_ATR_MULT = 2.0
EMA_STATE_DEAD_ATR = 0.05
SWING_K = 2
TOUCH_WINDOW = 200
NEVER_TOUCHED = 9999


def session_of(hour: int) -> str:
    if hour in (7, 8, 9, 10, 11, 12):
        return "london"
    if hour in (13, 14, 15, 16, 17, 18, 19, 20, 21):
        return "ny"
    return "asia"


def _touch_mask(builder: "FeatureBuilder", lo: int, i: int,
                lines) -> np.ndarray:
    """Máscara bool sobre [lo, i]: barra tocou (tol 0.25·ATR) alguma `line`."""
    if not lines or lo > i:
        return np.zeros(0, dtype=bool)
    idx = np.arange(lo, i + 1, dtype=np.int64)
    tol = TOL_ATR_MULT * builder.atr14[lo: i + 1]
    low = builder.low[lo: i + 1]
    high = builder.high[lo: i + 1]
    mask = np.zeros(idx.size, dtype=bool)
    for z in lines:
        pz = z.prices_at(idx)
        mask |= (low <= pz + tol) & (high >= pz - tol)
    return mask


def _line_touch_count(builder: "FeatureBuilder", i: int, lo: int,
                      lines) -> int:
    """Barras de [lo, i] cujo preço tocou (tol 0.25·ATR) alguma das `lines`."""
    return int(_touch_mask(builder, lo, i, lines).sum())


def map_context(source, builder: "FeatureBuilder", i: int) -> dict:
    """Contexto do mapa na barra i (Fase 2a) — 3 colunas de `FEATURE_COLUMNS`.

    - `node_dist_atr`: (close − preço do nó mais próximo)/ATR14 com sinal;
      nó só é elegível a partir da própria barra (`time <= barra i`).
      NaN sem nó elegível ou sem ATR.
    - `touch_h_200` / `touch_d_200`: barras das últimas 200 (recortadas ao
      range do mapa) cujo preço tocou alguma horizontal / diagonal.

    `source` é duck-typed: sem `touch_counts_at`/`line_groups`/`node_prices_at`
    (fonte sem mapa) devolve os defaults de `MAP_CONTEXT_DEFAULTS`. Fontes com
    janelas por mapa (multi-zonemap) implementam `touch_counts_at(builder, i)`
    e têm precedência — cada mapa recorta os toques no próprio `range_lo`.
    """
    out = dict(MAP_CONTEXT_DEFAULTS)
    if source is None:
        return out
    node_prices_at = getattr(source, "node_prices_at", None)
    if node_prices_at is not None:
        prices = np.asarray(node_prices_at(i), dtype=float)
        atr_i = float(builder.atr14[i])
        if prices.size and atr_i > 0:
            nearest = int(np.argmin(np.abs(prices - builder.close[i])))
            out["node_dist_atr"] = float((builder.close[i] - prices[nearest]) / atr_i)
    touch_counts = getattr(source, "touch_counts_at", None)
    if touch_counts is not None:
        out["touch_h_200"], out["touch_d_200"] = touch_counts(builder, i)
        return out
    line_groups = getattr(source, "line_groups", None)
    if line_groups is not None:
        h_lines, d_lines = line_groups()
        lo = max(0, i - TOUCH_WINDOW + 1)
        lo = max(lo, int(getattr(source, "range_lo", 0) or 0))
        out["touch_h_200"] = _line_touch_count(builder, i, lo, h_lines)
        out["touch_d_200"] = _line_touch_count(builder, i, lo, d_lines)
    return out


class FeatureBuilder:
    """Pré-calcula séries causais da barra e monta a linha zona×barra."""

    def __init__(self, m15: pd.DataFrame, h1: pd.DataFrame | None = None,
                 n_label: int = N_LABEL_BARS):
        if len(m15) < 30:
            raise ValueError("m15 muito curto para features (min 30 barras)")
        self.m15 = m15
        self.n_label = int(n_label)
        self.n = len(m15)

        self.open = m15["open"].to_numpy(dtype=float)
        self.high = m15["high"].to_numpy(dtype=float)
        self.low = m15["low"].to_numpy(dtype=float)
        self.close = m15["close"].to_numpy(dtype=float)
        self.volume = m15["volume"].to_numpy(dtype=float) if "volume" in m15 else \
            np.full(self.n, np.nan)

        #-- séries causais (cada valor em i usa apenas <= i) ------------------
        self.atr14 = atr(m15, 14).to_numpy(dtype=float)

        close_s = m15["close"]
        e9 = ema(close_s, 9).to_numpy(dtype=float)
        e21 = ema(close_s, 21).to_numpy(dtype=float)
        dead = EMA_STATE_DEAD_ATR * self.atr14
        self.ema9_21_state = np.zeros(self.n, dtype=np.int64)
        self.ema9_21_state[(e9 - e21) > dead] = 1
        self.ema9_21_state[(e9 - e21) < -dead] = -1

        hours = m15.index.hour.to_numpy()
        self.hour = hours.astype(np.int64)
        self.session = np.array([session_of(int(h)) for h in hours], dtype=object)

        vol = pd.Series(self.volume, index=m15.index)
        vol_mean20 = vol.rolling(20, min_periods=20).mean().to_numpy()
        with np.errstate(divide="ignore", invalid="ignore"):
            self.vol_ratio = np.where(
                np.isfinite(vol_mean20) & (vol_mean20 > 0),
                self.volume / vol_mean20,
                np.nan,
            )

        rng = self.high - self.low
        self.bar_range_atr = np.where(self.atr14 > 0, rng / self.atr14, np.nan)

        self.h1_bias = self._map_h1_bias(m15, h1)

        k = SWING_K
        ph_flag = np.zeros(self.n, dtype=bool)
        if self.n > 2 * k + 1:
            hc = self.high
            ph_flag[k: self.n - k] = (
                (hc[k: self.n - k] > hc[k - 1: self.n - k - 1])
                & (hc[k: self.n - k] > hc[k - 2: self.n - k - 2])
                & (hc[k: self.n - k] > hc[k + 1: self.n - k + 1])
                & (hc[k: self.n - k] > hc[k + 2: self.n - k + 2])
            )
            pl_flag = np.zeros(self.n, dtype=bool)
            lc = self.low
            pl_flag[k: self.n - k] = (
                (lc[k: self.n - k] < lc[k - 1: self.n - k - 1])
                & (lc[k: self.n - k] < lc[k - 2: self.n - k - 2])
                & (lc[k: self.n - k] < lc[k + 1: self.n - k + 1])
                & (lc[k: self.n - k] < lc[k + 2: self.n - k + 2])
            )
        else:
            pl_flag = np.zeros(self.n, dtype=bool)
        idx = pd.RangeIndex(self.n)
        # pivô em j fica disponível em j+k (k barras de confirmação)
        self.swing_high = (
            pd.Series(np.where(ph_flag, self.high, np.nan), index=idx)
            .shift(k).ffill().to_numpy()
        )
        self.swing_low = (
            pd.Series(np.where(pl_flag, self.low, np.nan), index=idx)
            .shift(k).ffill().to_numpy()
        )

        high_s = pd.Series(self.high, index=idx)
        low_s = pd.Series(self.low, index=idx)
        rng20 = (high_s.rolling(20).max() - low_s.rolling(20).min()).to_numpy()
        self.in_range = (
            np.isfinite(rng20) & np.isfinite(self.atr14)
            & (rng20 <= IN_RANGE_ATR_MULT * self.atr14)
        ).astype(np.int64)

    @staticmethod
    def _map_h1_bias(m15: pd.DataFrame, h1: pd.DataFrame | None) -> np.ndarray:
        n = len(m15)
        if h1 is None or len(h1) < 30:
            return np.zeros(n, dtype=np.int64)
        direction = bias_direction(h1, fast=21, slow=210)
        # H1 de open t fecha em t+1h; a barra primária de open t fecha em
        # t + passo do índice (15min em M15, 5min em M5). O passo é a
        # mediana das diferenças do índice — hardcoded p/ 15min puxaria o
        # H1 das barras :45/:50/:55 do M5 (fecham antes do H1 da hora).
        closed = pd.Series(
            direction.to_numpy(),
            index=h1.index + pd.Timedelta(hours=1),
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
        out = np.zeros(n, dtype=np.int64)
        bull = (mapped == "bull").to_numpy()
        bear = (mapped == "bear").to_numpy()
        out[bull] = 1
        out[bear] = -1
        return out

    #-- features --------------------------------------------------------------
    def bar_features(self, i: int) -> dict:
        return {
            "h1_bias": int(self.h1_bias[i]),
            "session": str(self.session[i]),
            "hour": int(self.hour[i]),
            "atr14": float(self.atr14[i]),
            "vol_ratio": float(self.vol_ratio[i]),
            "bar_range_atr": float(self.bar_range_atr[i]),
            "ema9_21_state": int(self.ema9_21_state[i]),
            "swing_high_dist": (
                float("nan") if not np.isfinite(self.swing_high[i])
                else float((self.swing_high[i] - self.close[i]) / self.atr14[i])
                if self.atr14[i] > 0 else float("nan")
            ),
            "swing_low_dist": (
                float("nan") if not np.isfinite(self.swing_low[i])
                else float((self.close[i] - self.swing_low[i]) / self.atr14[i])
                if self.atr14[i] > 0 else float("nan")
            ),
            "in_range": int(self.in_range[i]),
        }

    def confluence_features(self, i: int, lines) -> dict:
        """lines: sequência de (id, price, kind, ratio) ativas na barra i."""
        close = self.close[i]
        atr_i = self.atr14[i]
        if not lines or not (atr_i > 0):
            return {
                "confluence_count": 0,
                "nearest_line_dist": float("nan"),
                "diagonal_nearby": 0,
                "angle_ratio": float("nan"),
            }
        prices = np.array([p for _, p, _, _ in lines], dtype=float)
        dists = np.abs(prices - close)
        tol = TOL_ATR_MULT * atr_i
        diag_mask = np.array([kind == "diagonal" for _, _, kind, _ in lines])
        nearest = int(np.argmin(dists))
        angle = float("nan")
        if diag_mask.any():
            d_idx = int(np.argmin(np.where(diag_mask, dists, np.inf)))
            ratio = lines[d_idx][3]
            if ratio is not None:
                angle = float(ratio)
        return {
            "confluence_count": int((dists <= tol).sum()),
            "nearest_line_dist": float(dists[nearest] / atr_i),
            "diagonal_nearby": int(
                diag_mask.any()
                and float(np.min(dists[diag_mask])) < 0.5 * atr_i
            ),
            "angle_ratio": angle,
        }

    def touch_stats(self, i: int, zone, tol: float) -> dict:
        lo = max(0, i - TOUCH_WINDOW + 1)
        idx = np.arange(lo, i + 1, dtype=np.int64)
        pz = zone.prices_at(idx)
        touch = (self.low[lo: i + 1] <= pz + tol) & (self.high[lo: i + 1] >= pz - tol)
        count200 = int(touch.sum())
        # janela de 50 = últimos 50 elementos do toque de 200 (mesmos preços)
        count50 = int(touch[-min(50, touch.size):].sum())
        hit_pos = np.flatnonzero(touch)
        if hit_pos.size:
            last = int(idx[hit_pos[-1]])
            bars_since = i - last
        else:
            bars_since = NEVER_TOUCHED
        return {
            "touch_count_200": count200,
            "touch_count_50": count50,
            "bars_since_touch": int(bars_since),
            "_touch_bars": idx[hit_pos],
        }

    def touch_fractions(self, i: int, zone, tol: float, touch_bars,
                        cache: dict) -> tuple[float, float]:
        """Fração dos toques PREVIOS já resolvidos (t + n_label < i) -> REJECT/BREAK.

        Retro-causal: só usa labels cuja janela termina antes da barra i.
        O preço da zona é o congelado no snapshot (linha atual).
        """
        n_label = self.n_label
        resolved = touch_bars[touch_bars + n_label < i]
        if resolved.size == 0:
            return 0.0, 0.0
        arrays = (self.close, self.high, self.low)
        p_ts = zone.prices_at(resolved)   # 1 chamada vetorial (não 1/t toque)
        n_rej = n_brk = 0
        for t, p_t in zip(resolved.tolist(), p_ts.tolist()):
            t = int(t)
            key = (zone.id, t, round(p_t, 4), zone.source)
            lab = cache.get(key)
            if lab is None:
                lab, _ev = resolve_label(
                    p_t, t, arrays, n_bars=n_label,
                    atr14=float(self.atr14[t]),
                )
                cache[key] = lab
            if lab == LABEL_REJECT:
                n_rej += 1
            elif lab == LABEL_BREAK:
                n_brk += 1
        total = len(resolved)
        return n_rej / total, n_brk / total

    def build_row(self, i: int, zone, lines, step: float, cache: dict,
                  bar_feats: dict | None = None,
                  confluence: dict | None = None) -> dict:
        """Monta a linha zona×barra.

        `bar_feats` e `confluence` são por BARRA (independem da zona) — o
        walker pré-calcula 1× e reutiliza em todas as zonas da barra.
        """
        atr_i = self.atr14[i]
        close = self.close[i]
        pz = zone.price_at(i)
        tol = TOL_ATR_MULT * atr_i if atr_i > 0 else 0.0

        row = {
            "dist_atr": (close - pz) / atr_i if atr_i > 0 else float("nan"),
            "dist_step": (close - pz) / step if step and np.isfinite(step) and step > 0
            else float("nan"),
            "dir_to_zone": (1 if pz > close else (-1 if pz < close else 0)),
        }
        # contexto do mapa (Fase 2a); quem chama sobrescreve via bar_feats
        row.update(MAP_CONTEXT_DEFAULTS)
        if atr_i > 0:
            tstats = self.touch_stats(i, zone, tol)
            frac_rej, frac_brk = self.touch_fractions(
                i, zone, tol, tstats.pop("_touch_bars"), cache
            )
            row.update(tstats)
            row["touch_rejected_before"] = frac_rej
            row["touch_broken_before"] = frac_brk
        else:
            row.update({
                "touch_count_200": 0, "touch_count_50": 0,
                "bars_since_touch": NEVER_TOUCHED,
                "touch_rejected_before": 0.0, "touch_broken_before": 0.0,
            })
        row.update(
            bar_feats if bar_feats is not None else self.bar_features(i)
        )
        row.update(
            confluence if confluence is not None
            else self.confluence_features(i, lines)
        )
        return row
