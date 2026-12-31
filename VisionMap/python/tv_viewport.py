"""Viewport do chart real (screenshot do TradingView) para o overview.

O `overview.png` deve reproduzir o recorte do `*_chart.png` capturado pelo
kit CDP - mesma janela de tempo (decisão do usuário 2026-12-30, §12.1/§12.4
do HANDOFF-TV-MAPAS-20261229). Cadeia (funções puras, numpy/cv2 + stdlib):

1. `detect_plot_roi` - retângulo do plot: toolbar esquerda escura -> `x0`,
   bloco superior escuro -> `y0`, faixa do eixo de tempo -> `y1`, fim da
   faixa -> `x1` (medições da §12.2: ROI x=[56,1177] y=[46,412] no chart
   real do mapa2);
2. `calibrate_x` - `x = bar_spacing*idx + b`: o `bar_spacing` vem do
   `drawings.json` e só `b` é votado, sobre as colunas de altura total do
   plot (V pretas + bordas de rect; §12.5: coluna com fração escura > 0,75
   = linha vertical, não vela) contra os `index` conhecidos dos desenhos;
3. `viewport_from` - `[idx_from, idx_to]` do recorte -> tempos pela tabela
   `bars` do drawings (ou pelos pares `index`+`time_utc` dos pontos) - o
   conversor converte tempo -> posição de barra M15 com o próprio align.

Qualquer falha levanta `ViewportError`; o conversor cai no fallback
(`visible_logical_range`/`logicalRange` do JSON -> janela carregada +
warning no meta).
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import numpy as np

DARK_THR = 80
PLOT_BRIGHT_THR = 150
TOP_BLOCK_THR = 100
ROW_FRAC = 0.5
COL_FRAC = 0.75
VOTE_TOL_PX = 3.0
MIN_ANCHORS = 3
MIN_ROI_SPAN = 40
ANCHOR_TOOLS = {"LineToolVertLine", "LineToolRectangle"}
LOGICAL_RANGE_KEYS = ("visible_logical_range", "logicalRange")


class ViewportError(ValueError):
    """Viewport do chart indisponível (o conversor usa o fallback)."""


def _epoch_utc(value: str) -> float:
    return datetime.fromisoformat(
        str(value).replace("Z", "+00:00")).timestamp()


def _iso_utc(sec: float) -> str:
    return datetime.fromtimestamp(sec, tz=timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


def _gray(chart_png: str | Path) -> np.ndarray:
    img = cv2.imread(str(chart_png), cv2.IMREAD_GRAYSCALE)
    if img is None or img.size == 0:
        raise ViewportError(f"não consegui ler o chart PNG: {chart_png}")
    return img


def detect_plot_roi(gray: np.ndarray) -> dict[str, int]:
    """Retângulo do plot no screenshot do chart (fail-closed)."""
    h, w = int(gray.shape[0]), int(gray.shape[1])
    if h < 60 or w < 120:
        raise ViewportError(f"chart muito pequeno ({w}x{h})")
    col_mean = gray.mean(axis=0)
    bright = np.flatnonzero(col_mean > PLOT_BRIGHT_THR)
    if not len(bright):
        raise ViewportError("sem borda de toolbar (nenhuma coluna clara)")
    x0 = int(bright[0])
    if x0 >= w - MIN_ROI_SPAN:
        raise ViewportError(f"x0={x0} inválido para largura {w}")
    xa = min(w, x0 + 4)
    row_dark = (gray[:, xa:] < DARK_THR).mean(axis=1)
    runs: list[tuple[int, int]] = []
    start = None
    for y in range(h):
        if row_dark[y] > ROW_FRAC:
            if start is None:
                start = y
        elif start is not None:
            runs.append((start, y - 1))
            start = None
    if start is not None:
        runs.append((start, h - 1))
    # faixa do eixo de tempo: último cluster de runs no terço inferior
    # (a faixa real pode ter gaps de texto - §12.2: y=413..436)
    cand = [r for r in runs if r[0] >= int(0.55 * h)]
    if not cand:
        raise ViewportError("sem faixa do eixo de tempo no rodapé")
    band_s, band_e = cand[-1]
    for a, b in reversed(cand[:-1]):
        if band_s - b <= 5:
            band_s = a
        else:
            break
    y1 = int(band_s)
    band_dark = (gray[band_s:band_e + 1, :] < DARK_THR).mean(axis=0)
    xs = np.flatnonzero(band_dark > ROW_FRAC)
    if not len(xs):
        raise ViewportError("faixa do eixo sem extensão horizontal")
    x1 = int(xs[-1])
    # y0 = fim do bloco superior escuro (toolbar/legenda sobre o plot)
    row_mean = gray[:, x0:].mean(axis=1)
    y0 = 0
    while y0 < h - 10 and row_mean[y0] < TOP_BLOCK_THR:
        y0 += 1
    if y0 >= y1 - 20 or x1 - x0 < MIN_ROI_SPAN:
        raise ViewportError(
            f"ROI inválido (x0={x0},y0={y0},x1={x1},y1={y1})")
    return {"x0": x0, "y0": int(y0), "x1": x1, "y1": y1}


def full_height_columns(gray: np.ndarray, roi: dict[str, int],
                        frac: float = COL_FRAC) -> list[float]:
    """Centros das colunas verticais escuras de altura total no plot."""
    sub = gray[roi["y0"]:roi["y1"] + 1, :]
    if sub.shape[0] < 10:
        raise ViewportError("ROI sem altura útil p/ colunas")
    col_frac = (sub < DARK_THR).mean(axis=0)
    xs = [x for x in range(roi["x0"], roi["x1"] + 1)
          if col_frac[x] > frac]
    if not xs:
        raise ViewportError("nenhuma coluna de altura total (V/rect)")
    groups: list[tuple[int, int]] = []
    g0 = prev = xs[0]
    for x in xs[1:]:
        if x - prev > 2:
            groups.append((g0, prev))
            g0 = x
        prev = x
    groups.append((g0, prev))
    return [(a + b) / 2.0 for a, b in groups]


def _anchor_indices(raw: dict) -> list[int]:
    return sorted({
        int(p["index"])
        for dr in (raw.get("drawings") or [])
        if dr.get("tool") in ANCHOR_TOOLS
        for p in (dr.get("points") or [])
        if p.get("index") is not None
    })


def calibrate_x(raw: dict, gray: np.ndarray,
                roi: dict[str, int]) -> dict[str, Any]:
    """`x = bar_spacing*idx + b` com `b` por votação (slope fixo)."""
    try:
        spacing = float(raw.get("bar_spacing"))
    except (TypeError, ValueError):
        spacing = 0.0
    if not math.isfinite(spacing) or spacing <= 0:
        raise ViewportError("drawings.json sem bar_spacing válido")
    cols = full_height_columns(gray, roi)
    cands = _anchor_indices(raw)
    if not cands:
        raise ViewportError("sem index de V/rect nos desenhos p/ votar b")
    votes = sorted(x - spacing * i for x in cols for i in cands)
    best: list[float] = []
    j = 0
    for k in range(len(votes)):
        while votes[k] - votes[j] > VOTE_TOL_PX:
            j += 1
        if k - j + 1 > len(best):
            best = votes[j:k + 1]
    if len(best) < MIN_ANCHORS:
        raise ViewportError(
            f"calibração x sem âncoras (melhor cluster={len(best)} "
            f"< {MIN_ANCHORS})")
    intercept = float(np.median(best))
    n_anchors = sum(
        1 for x in cols
        if any(abs(x - spacing * i - intercept) <= VOTE_TOL_PX
               for i in cands))
    if n_anchors < MIN_ANCHORS:
        raise ViewportError(f"âncoras distintas insuficientes ({n_anchors})")
    return {"bar_spacing": spacing, "intercept": intercept,
            "n_anchors": int(n_anchors), "n_columns": len(cols)}


def viewport_from(roi: dict[str, int], cal: dict[str, Any]
                  ) -> tuple[float, float]:
    """`[idx_from, idx_to]` do recorte do plot no índice lógico do TV."""
    spacing = float(cal["bar_spacing"])
    b = float(cal["intercept"])
    idx_from = (roi["x0"] - b) / spacing
    idx_to = (roi["x1"] - b) / spacing
    if not (math.isfinite(idx_from) and math.isfinite(idx_to)
            and idx_to > idx_from):
        raise ViewportError(
            f"viewport inválido (idx {idx_from}..{idx_to})")
    return idx_from, idx_to


def _interval_sec(raw: dict, idx: np.ndarray, t: np.ndarray) -> float:
    try:
        sec = float(raw.get("interval")) * 60.0
        if math.isfinite(sec) and sec > 0:
            return sec
    except (TypeError, ValueError):
        pass
    if len(t) >= 2:
        diffs = np.diff(t)
        diffs = diffs[diffs > 0]
        if len(diffs):
            return float(np.median(diffs))
    raise ViewportError("sem intervalo do gráfico (raw.interval/bars)")


def _index_time_table(raw: dict) -> tuple[np.ndarray, np.ndarray, float]:
    """Tabela (idx, epoch TV) p/ mapear índice lógico -> tempo.

    Preferência: tabela `bars` do drawings quando ela concorda (>=80%) com
    os pares `index`+`time_utc` dos pontos - é densa e exata; senão os
    próprios pares dos pontos (espaço de índice dos desenhos, que pode ter
    offset diferente da tabela `bars`, §8.9.2).
    """
    bars_rows = [(int(b["index"]), _epoch_utc(b["time_utc"]))
                 for b in (raw.get("bars") or [])
                 if b.get("index") is not None and b.get("time_utc")]
    pts = [(int(p["index"]), _epoch_utc(p["time_utc"]))
           for dr in (raw.get("drawings") or [])
           for p in (dr.get("points") or [])
           if p.get("index") is not None and p.get("time_utc")]
    if bars_rows and pts:
        by_idx = dict(bars_rows)
        inr = [(i, t) for i, t in pts if i in by_idx]
        if len(inr) >= 3:
            ok = sum(1 for i, t in inr if abs(by_idx[i] - t) <= 3600.0)
            if ok >= 0.8 * len(inr):
                arr = sorted(bars_rows)
                idx = np.asarray([i for i, _ in arr], dtype=np.int64)
                t = np.asarray([v for _, v in arr], dtype=float)
                return idx, t, _interval_sec(raw, idx, t)
    if len(pts) >= 2:
        uniq: dict[int, float] = {}
        for i, t in sorted(pts):
            uniq.setdefault(i, t)
        idx = np.asarray(sorted(uniq), dtype=np.int64)
        t = np.asarray([uniq[i] for i in idx], dtype=float)
        if len(idx) >= 2 and idx[-1] > idx[0]:
            return idx, t, _interval_sec(raw, idx, t)
    raise ViewportError("sem tabela index->tempo (bars/pontos) utilizável")


def time_at_index(idx_tab: np.ndarray, t_tab: np.ndarray,
                  interval_sec: float, idx: float) -> float:
    """Tempo (epoch TV) do índice lógico; extrapola pelos extremos."""
    if idx <= float(idx_tab[0]):
        return float(t_tab[0]) + (idx - float(idx_tab[0])) * interval_sec
    if idx >= float(idx_tab[-1]):
        return float(t_tab[-1]) + (idx - float(idx_tab[-1])) * interval_sec
    j = int(np.searchsorted(idx_tab, idx, side="right"))
    j = min(max(j, 1), len(idx_tab) - 1)
    i0, i1 = float(idx_tab[j - 1]), float(idx_tab[j])
    t0, t1 = float(t_tab[j - 1]), float(t_tab[j])
    if i1 <= i0:
        return t0
    frac = (idx - i0) / (i1 - i0)
    return t0 + frac * (t1 - t0)


def compute_viewport(raw: dict, chart_png: str | Path) -> dict[str, Any]:
    """Viewport completo a partir do chart PNG (fonte primária)."""
    gray = _gray(chart_png)
    roi = detect_plot_roi(gray)
    cal = calibrate_x(raw, gray, roi)
    idx_from, idx_to = viewport_from(roi, cal)
    idx_tab, t_tab, interval_sec = _index_time_table(raw)
    t_from = time_at_index(idx_tab, t_tab, interval_sec, idx_from)
    t_to = time_at_index(idx_tab, t_tab, interval_sec, idx_to)
    if not t_to > t_from:
        raise ViewportError("viewport com tempo invertido")
    return {
        "source": "chart_png",
        "chart_png": str(chart_png),
        "roi": roi,
        "bar_spacing": cal["bar_spacing"],
        "intercept": cal["intercept"],
        "n_anchors": cal["n_anchors"],
        "idx_from": idx_from,
        "idx_to": idx_to,
        "t_from": _iso_utc(t_from),
        "t_to": _iso_utc(t_to),
    }


def viewport_from_logical_range(raw: dict) -> dict[str, Any] | None:
    """Fallback (i) da §12.4.2: `visible_logical_range`/`logicalRange`."""
    for key in LOGICAL_RANGE_KEYS:
        lr = raw.get(key)
        f = t = None
        if isinstance(lr, dict):
            f, t = lr.get("from"), lr.get("to")
        elif isinstance(lr, (list, tuple)) and len(lr) == 2:
            f, t = lr[0], lr[1]
        if not (isinstance(f, (int, float)) and isinstance(t, (int, float))):
            continue
        if not (math.isfinite(f) and math.isfinite(t) and t > f):
            continue
        try:
            idx_tab, t_tab, interval_sec = _index_time_table(raw)
        except ViewportError:
            continue
        t_from = time_at_index(idx_tab, t_tab, interval_sec, float(f))
        t_to = time_at_index(idx_tab, t_tab, interval_sec, float(t))
        return {"source": key, "idx_from": float(f), "idx_to": float(t),
                "t_from": _iso_utc(t_from), "t_to": _iso_utc(t_to)}
    return None
