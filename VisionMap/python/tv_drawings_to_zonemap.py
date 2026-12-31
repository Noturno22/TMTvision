"""Conversor de capturas TradingView (kit CDP) para `visionmap.zonemap.v1`.

Cada `_drawings.json` gravado por `VisionMap/study/Tradingview/tv.ps1` traz as
coordenadas exatas dos desenhos do model do TradingView (`price`, `time_utc`,
`index`), a tabela `bars` do timeScale visível e o `interval` do gráfico. Este
módulo converte esse desenho no contrato consumido por `ZoneMapSource`,
`touch_audit` e pela API, sem pixel/OCR e sem costura de imagens.

Mapeamento tempo TV → posição no CSV (validação ao vivo 2026-12-29, §2.1 do
HANDOFF-TV-MAPAS-20261229): `point.index` tem deslocamentos múltiplos por
grupo de desenho e NÃO é usado para mapear; todo ponto com `time_utc` é
convertido por `_bar_position(t_tv + tz_offset)` no índice do CSV (exato
inclusive atravessando fins de semana). O fit linear `pos_csv = alpha*u_tv +
beta` sobre o overlap serve só para extrapolar pontos fora do range do CSV.

Uso:
    python -m VisionMap.python.tv_drawings_to_zonemap \\
        --root magic/tv_mapas --since 2026-11-01
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import cv2
import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python import tv_viewport
from VisionMap.python.market_data import atr as _atr
from VisionMap.python.touch_audit import (
    DIRECAO_COLORS,
    LABEL_BREAK,
    LABEL_REJECT,
    _bar_position,
    fit_x_by_bar,
    iter_touches,
    write_catalog,
)
from VisionMap.python.zone_extractor import _chart_center, add_nodes
from VisionMap.python.zone_sources import build_source
from VisionMap.python.zone_walker import _fetch_mt5, _load_ohlcv

PAD_X = 80.0
PAD_TOP = 70.0
PAD_BOTTOM = 70.0
PAD_RIGHT = 80.0
CANVAS_H = 800
# PNG por zona (DECISÃO do usuário 2026-12-31, §15 do HANDOFF-TV-MAPAS):
# 1 zona por tela com a proporção do gráfico Exness em modo tela cheia.
ZONE_W = 1366
ZONE_H = 641
_HEADER_H = 28
TZ_SEARCH_MIN = 14 * 60
MIN_TZ_MATCHES = 20
MIN_TZ_FRACTION = 0.2
ANCHOR_COUNT = 12
DRAWING_PREFIX = "tv_"
DRAWING_SUFFIX = "_drawings.json"
CAPTURE_RE = re.compile(r"^tv_(\d{8}_\d{6})(?:_(.+))?$")
RGBA_RE = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)")
HEX_RE = re.compile(r"^#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")
_NAV = (0, 0, 180)
_BUY = (0, 180, 0)
_SELL = (0, 0, 220)
_HEADER = (40, 40, 40)
_GRID = (235, 235, 235)
_TEXT = (20, 20, 20)
# Estilo das velas: fallback identico ao comportamento antigo (corpo cheio
# verde/vermelho, sem borda) quando a captura nao traz `series_style`.
_DEFAULT_CANDLES = {
    "source": "default",
    "up": _BUY, "down": _SELL,
    "border_up": _BUY, "border_down": _SELL,
    "wick_up": _BUY, "wick_down": _SELL,
    "draw_body": True, "draw_border": False, "draw_wick": True,
}


def _epoch_utc(value: str | float | pd.Timestamp) -> float:
    ts = pd.Timestamp(value)
    if ts.tzinfo is None:
        ts = ts.tz_localize("UTC")
    return float(ts.value) / 1e9


def _ts_from_sec(sec: float) -> pd.Timestamp:
    return pd.Timestamp(float(sec), unit="s")


def _index_epoch_sec(index: pd.DatetimeIndex) -> np.ndarray:
    unit = getattr(index, "unit", None) or np.datetime_data(index.dtype)[0]
    div = {"s": 1, "ms": 10 ** 3, "us": 10 ** 6, "ns": 10 ** 9}[unit]
    return index.asi8.astype(np.int64) // div


def _iso_wall(value) -> str:
    ts = pd.Timestamp(value)
    if ts.tzinfo is not None:
        ts = ts.tz_localize(None)
    return ts.isoformat() + "Z"


def _pos_to_iso(index: pd.DatetimeIndex, pos: float,
                cal: SimpleNamespace | None = None) -> str:
    n = len(index)
    p = float(pos)
    if cal is not None and (p < 0.0 or p > n - 1):
        p_cal = p + int(cal.past_count)
        c = cal.index
        p_cal = min(max(p_cal, 0.0), len(c) - 1)
        i = int(p_cal)
        if i >= len(c) - 1:
            ts = c[-1]
        else:
            ns = c[i].value + (p_cal - i) * (c[i + 1].value - c[i].value)
            ts = pd.Timestamp(int(round(ns)))
            unit = getattr(c, "unit", None)
            if unit:
                ts = ts.as_unit(unit)
        return _iso_wall(ts)
    p = min(max(p, 0.0), n - 1)
    i = int(p)
    if i >= n - 1:
        ts = index[-1]
    else:
        ns = index[i].value + (p - i) * (index[i + 1].value - index[i].value)
        ts = pd.Timestamp(int(round(ns)))
        unit = getattr(index, "unit", None)
        if unit:
            ts = ts.as_unit(unit)
    return _iso_wall(ts)


def _iso_round_second(iso: str) -> str:
    """Arredonda um label de `_pos_to_iso` para o segundo (cosmético).

    A interpolação em float ns deixa ~256ns de erro e o rótulo de zona
    futura sai `...T03:59:59.999999Z`. Só usado no `_render_zones`
    (título + `meta.zones_png`); o `_pos_to_iso` em si continua intacto
    porque alimenta os `verticals` com teste de tolerância.
    """
    ts = pd.Timestamp(iso[:-1] if iso.endswith("Z") else iso)
    return ts.round("s").isoformat() + "Z"


def _session_labels(index: pd.DatetimeIndex,
                    window_days: int = 42) -> dict[int, set[tuple[int, int]]]:
    tail = index[index >= index[-1] - pd.Timedelta(days=window_days)]
    if len(tail) < 50:
        tail = index[max(0, len(index) - 2000):]
    iso = tail.isocalendar()
    yr, wk = iso.year.to_numpy(), iso.week.to_numpy()
    weeks_by_key: dict[tuple[int, int, int], set[tuple[int, int]]] = {}
    weeks_by_wd: dict[int, set[tuple[int, int]]] = {}
    for ts, y, w in zip(tail, yr, wk):
        wid = (int(y), int(w))
        key = (int(ts.weekday()), int(ts.hour), int(ts.minute))
        weeks_by_key.setdefault(key, set()).add(wid)
        weeks_by_wd.setdefault(key[0], set()).add(wid)
    mask: dict[int, set[tuple[int, int]]] = {}
    for key, weeks in weeks_by_key.items():
        wd, hhmm = key[0], (key[1], key[2])
        threshold = max(1, math.ceil(0.5 * len(weeks_by_wd[wd])))
        if len(weeks) >= threshold:
            mask.setdefault(wd, set()).add(hhmm)
    return mask


def _build_cal_index(index: pd.DatetimeIndex, min_sec: float, max_sec: float,
                     *, step_min: int = 15) -> SimpleNamespace:
    unit = getattr(index, "unit", None) or np.datetime_data(index.dtype)[0]
    tick_step = int(step_min) * 60 * 10 ** 9
    mask = _session_labels(index)
    idx_sec = _index_epoch_sec(index)
    past_count = 0
    past_idx = index[:0]
    fut_idx = index[:0]
    if min_sec < idx_sec[0]:
        first = int(index[0].value)
        ticks = np.arange(first - tick_step,
                          int(math.floor(min_sec)) * 10 ** 9 - tick_step,
                          -tick_step, dtype=np.int64)[::-1]
        cand = pd.DatetimeIndex(pd.to_datetime(ticks, unit="ns")).as_unit(unit)
        keep = np.asarray([
            (int(t.weekday()) in mask
             and (int(t.hour), int(t.minute)) in mask[int(t.weekday())])
            for t in cand
        ], dtype=bool)
        past_idx = cand[keep]
        past_count = len(past_idx)
    if max_sec > idx_sec[-1]:
        last = int(index[-1].value)
        ticks = np.arange(last + tick_step,
                          int(math.ceil(max_sec)) * 10 ** 9 + tick_step,
                          tick_step, dtype=np.int64)
        cand = pd.DatetimeIndex(pd.to_datetime(ticks, unit="ns")).as_unit(unit)
        keep = np.asarray([
            (int(t.weekday()) in mask
             and (int(t.hour), int(t.minute)) in mask[int(t.weekday())])
            for t in cand
        ], dtype=bool)
        fut_idx = cand[keep]
    cal = past_idx.append(index).append(fut_idx).as_unit(unit)
    return SimpleNamespace(index=cal, past_count=past_count,
                           n_future=len(fut_idx), step_min=int(step_min))


def _rgba_to_bgr(color: Any, default: tuple[int, int, int] = _NAV) -> tuple[int, int, int]:
    s = str(color or "").strip()
    m = RGBA_RE.search(s)
    if m:
        r, g, b = (int(m.group(k)) for k in (1, 2, 3))
        return (b, g, r)
    m = HEX_RE.match(s)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        return (int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16))
    return default


def _candle_style(raw: dict) -> dict:
    """Cores das velas lidas do `series_style` capturado pelo tv.js.

    `style == 1` = candles (SeriesStyle do TradingView); outros estilos
    (linha/HA/...) ficam com o fallback `_DEFAULT_CANDLES`. As cores do TV
    chegam em `rgba()`/`#hex` e viram BGR p/ cv2.
    """
    ss = raw.get("series_style")
    if not isinstance(ss, dict):
        return _DEFAULT_CANDLES
    try:
        style = ss.get("style")
        if style is not None and int(style) != 1:
            return _DEFAULT_CANDLES
    except (TypeError, ValueError):
        return _DEFAULT_CANDLES
    up = _rgba_to_bgr(ss.get("upColor"), _BUY)
    down = _rgba_to_bgr(ss.get("downColor"), _SELL)
    return {
        "source": "tv_series_style",
        "style": 1,
        "up": up,
        "down": down,
        "border_up": _rgba_to_bgr(ss.get("borderUpColor"), up),
        "border_down": _rgba_to_bgr(ss.get("borderDownColor"), down),
        "wick_up": _rgba_to_bgr(ss.get("wickUpColor"), up),
        "wick_down": _rgba_to_bgr(ss.get("wickDownColor"), down),
        "draw_body": ss.get("drawBody", True) is not False,
        "draw_border": ss.get("drawBorder", True) is not False,
        "draw_wick": ss.get("drawWick", True) is not False,
    }


def _load_drawings(path: Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("ok") is not True
            or not isinstance(data.get("drawings"), list)):
        raise ValueError(f"captura invalida (ok != true ou sem drawings): {path}")
    return data


def _resolve_csv(symbol: str | None) -> Path:
    base = re.sub(r"[mc]$", "", str(symbol or "XAUUSD"), flags=re.IGNORECASE)
    dataset = _ROOT / "dataset"
    cand = dataset / f"{base}_M15.csv"
    if cand.exists():
        return cand
    for p in sorted(dataset.glob("*_M15.csv")):
        if p.stem.upper().startswith(base.upper()):
            return p
    raise ValueError(
        f"sem CSV M15 para symbol={symbol!r} em {dataset}; informe --csv")


def _align_mt5_clock(fresh: pd.DataFrame, local: pd.DataFrame
                     ) -> tuple[pd.DataFrame, int]:
    step = pd.Timedelta(minutes=15)
    best = (float("inf"), 0)
    for s in range(-16, 17):
        shifted = fresh.copy()
        shifted.index = fresh.index + s * step
        idx = local.index.intersection(shifted.index)
        if len(idx) < 200:
            continue
        err = float(np.median(np.abs(
            local.loc[idx, "close"].to_numpy(dtype=float)
            - shifted.loc[idx, "close"].to_numpy(dtype=float))))
        if err < best[0]:
            best = (err, s)
    err, s = best
    if not np.isfinite(err) or err > 1.0:
        raise ValueError(
            f"não foi possível alinhar o relógio das barras MT5 ao CSV "
            f"(melhor deslocamento {s * 15:+d}min, erro={err})")
    fresh = fresh.copy()
    fresh.index = fresh.index + s * step
    return fresh, s * 15


def _load_bars(csv_path: str | Path | None, *, symbol: str | None = None,
               since: str | None = None, until: str | None = None,
               mt5: bool = False, mt5_count: int = 50000
               ) -> tuple[pd.DataFrame, int]:
    csv = Path(csv_path) if csv_path else _resolve_csv(symbol)
    clock_shift_min = 0
    if mt5:
        mt5_sym = symbol or "XAUUSDm"
        fresh = _fetch_mt5(mt5_sym, 15, int(mt5_count))
        if csv.exists():
            local = _load_ohlcv(str(csv))
            fresh, clock_shift_min = _align_mt5_clock(fresh, local)
            # ordem estável: `fresh` (MT5) depois de `local` + keep="last"
            # faz o MT5 vencer no overlap - determinístico (§13.3.2)
            bars = pd.concat([local, fresh]).sort_index(kind="stable")
            bars = bars[~bars.index.duplicated(keep="last")]
        else:
            bars = fresh
    else:
        bars = _load_ohlcv(str(csv))
    if since:
        bars = bars[bars.index >= pd.Timestamp(since)]
    if until:
        bars = bars[bars.index <= pd.Timestamp(until)]
    if len(bars) < 2:
        raise ValueError(
            f"CSV de barras com {len(bars)} linhas (csv={csv}, since={since}, "
            f"until={until}, mt5={mt5})")
    return bars.copy(), clock_shift_min


def _tv_bar_table(drawings: dict) -> dict:
    rows = drawings.get("bars") or []
    pairs = []
    for r in rows:
        t = r.get("time_utc")
        if t is not None:
            pairs.append((int(r["index"]), _epoch_utc(t)))
    if len(pairs) < 2:
        raise ValueError("drawings.json sem tabela `bars` utilizável (bars < 2)")
    pairs.sort(key=lambda x: x[1])
    t_arr = np.asarray([p[1] for p in pairs], dtype=float)
    idx_arr = np.asarray([p[0] for p in pairs], dtype=np.int64)
    if np.any(np.diff(t_arr) <= 0):
        raise ValueError("tabela `bars` do TV não é monotônica em time_utc")
    diffs = np.diff(t_arr)
    short = diffs[diffs <= 6 * 3600]
    step_tv_sec = float(np.median(short)) if len(short) else float(np.median(diffs))
    try:
        interval_sec = float(drawings.get("interval")) * 60.0
    except (TypeError, ValueError):
        interval_sec = step_tv_sec
    if not np.isfinite(interval_sec) or interval_sec <= 0:
        interval_sec = step_tv_sec
    return {
        "t_arr": t_arr, "idx_arr": idx_arr, "step_tv_sec": step_tv_sec,
        "interval_sec": interval_sec, "source": drawings.get("bar_time_source"),
    }


def _align_tz_and_fit(tv: dict, bars_index: pd.DatetimeIndex,
                      step_min_csv: int = 15) -> dict:
    csv_sec = _index_epoch_sec(bars_index)
    t_arr = tv["t_arr"]
    step_min = max(1, int(step_min_csv))
    best = None
    for delta_min in range(-TZ_SEARCH_MIN, TZ_SEARCH_MIN + 1, step_min):
        cand = t_arr + delta_min * 60.0
        pos = np.searchsorted(csv_sec, cand)
        clipped = np.minimum(pos, len(csv_sec) - 1)
        matched = int(np.count_nonzero(csv_sec[clipped] == cand))
        score = (matched, -abs(delta_min))
        if best is None or score > best[0]:
            best = (score, delta_min, matched)
    _, delta_min, matched = best
    threshold = max(MIN_TZ_MATCHES,
                    MIN_TZ_FRACTION * min(len(t_arr), len(csv_sec)))
    if matched < threshold:
        raise ValueError(
            f"alinhamento de fuso impossível: melhor tz_offset={delta_min:+d}min "
            f"com matched={matched}/{len(t_arr)} barras TV "
            f"(mínimo {threshold:.0f}); verifique CSV/symbol/--since")
    delta_sec = delta_min * 60.0
    corr = t_arr + delta_sec
    overlap = np.flatnonzero((corr >= csv_sec[0]) & (corr <= csv_sec[-1]))
    u_vals = overlap.astype(float)
    p_vals = np.asarray([_bar_position(_ts_from_sec(corr[j]), bars_index)
                         for j in overlap], dtype=float)
    valid = np.isfinite(p_vals)
    u_vals, p_vals = u_vals[valid], p_vals[valid]
    if len(u_vals) >= 2:
        alpha, beta = (float(v) for v in np.polyfit(u_vals, p_vals, 1))
    elif len(u_vals) == 1:
        alpha = float(tv["interval_sec"] / (step_min * 60.0))
        beta = float(p_vals[0] - alpha * u_vals[0])
    else:
        raise ValueError("overlap TV×CSV vazio após alinhamento de fuso")
    if not np.isfinite(alpha) or alpha <= 0:
        raise ValueError(f"fit u_tv→pos_csv inválido (alpha={alpha})")
    resid = float(np.max(np.abs(p_vals - (alpha * u_vals + beta)))) if len(u_vals) else 0.0
    return {
        "tz_offset_min": int(delta_min), "delta_sec": delta_sec,
        "matched_bars": matched, "alpha": alpha, "beta": beta,
        "max_resid_bars": resid, "n_overlap_bars": int(len(u_vals)),
        "csv_sec": csv_sec, "step_tv_sec": tv["step_tv_sec"],
    }


def _tv_ordinal(t_tv: float, align: dict, tv: dict) -> float:
    t_arr, step = tv["t_arr"], align["step_tv_sec"]
    m = len(t_arr)
    if t_tv <= t_arr[0]:
        return (t_tv - t_arr[0]) / step
    if t_tv >= t_arr[-1]:
        return (m - 1) + (t_tv - t_arr[-1]) / step
    j = int(np.searchsorted(t_arr, t_tv, side="right"))
    if j <= 0:
        return 0.0
    t0, t1 = float(t_arr[j - 1]), float(t_arr[j])
    return (j - 1) + (t_tv - t0) / (t1 - t0) if t1 > t0 else float(j - 1)


def _point_pos(point: dict, align: dict, tv: dict,
               bars_index: pd.DatetimeIndex,
               cal: SimpleNamespace | None = None) -> float | None:
    t_str = point.get("time_utc")
    if t_str is None:
        return None
    t_corr = _epoch_utc(t_str) + align["delta_sec"]
    csv_sec = align["csv_sec"]
    if csv_sec[0] <= t_corr <= csv_sec[-1]:
        p = _bar_position(_ts_from_sec(t_corr), bars_index)
        if p is not None:
            return float(p)
    if cal is not None:
        cal_sec = _index_epoch_sec(cal.index)
        if cal_sec[0] <= t_corr <= cal_sec[-1]:
            p = _bar_position(_ts_from_sec(t_corr), cal.index)
            if p is not None:
                return float(p) - int(cal.past_count)
    u = _tv_ordinal(_epoch_utc(t_str), align, tv)
    return float(align["alpha"] * u + align["beta"])


def _discover_groups(root: Path) -> list[dict]:
    if not root.exists():
        raise ValueError(f"pasta --root não existe: {root}")
    groups: list[dict] = []
    for sub in sorted(p for p in root.iterdir() if p.is_dir()):
        if sub.name.lower() in {"zonemap", "zonemaps"}:
            continue
        files = sorted(sub.glob("*" + DRAWING_SUFFIX))
        if not files:
            continue
        groups.append({
            "key": f"subpasta:{sub.name}", "name": sub.name,
            "out_base": sub / "zonemap",
            "captures": [{"path": f, "stem": f.stem[:-len("_drawings")]}
                         for f in files],
        })
    loose = sorted(root.glob("*" + DRAWING_SUFFIX))
    by_tag: dict[str, list[dict]] = {}
    for f in loose:
        stem = f.stem[:-len("_drawings")]
        m = CAPTURE_RE.match(stem)
        tag = (m.group(2) if m and m.group(2) else (m.group(1) if m else stem))
        by_tag.setdefault(tag or "mapa", []).append({"path": f, "stem": stem})
    for tag, caps in sorted(by_tag.items()):
        groups.append({
            "key": f"tag:{tag}", "name": tag,
            "out_base": root / "zonemap" / tag, "captures": caps,
        })
    for g in groups:
        g["captures"].sort(key=lambda c: c["stem"], reverse=True)
    if not groups:
        raise ValueError(f"nenhuma captura *{DRAWING_SUFFIX} em {root}")
    return groups


def _clip_segment(x1: float, y1: float, x2: float, y2: float,
                  xmin: float, xmax: float):
    if x1 > x2:
        x1, y1, x2, y2 = x2, y2, x1, y1
    if x2 < xmin or x1 > xmax:
        return None
    dx = x2 - x1
    if abs(dx) < 1e-9:
        return (x1, y1, x2, y2) if xmin <= x1 <= xmax else None
    t0 = max(0.0, (xmin - x1) / dx)
    t1 = min(1.0, (xmax - x1) / dx)
    return (x1 + t0 * dx, y1 + t0 * (y2 - y1),
            x1 + t1 * dx, y1 + t1 * (y2 - y1))


def _aggregate_candles(bars: pd.DataFrame, interval_sec: float,
                       anchor_sec: float) -> pd.DataFrame:
    """1 vela por intervalo do TV, ancorado em `anchor_sec` (1ª barra TV).

    Fronteiras de TEMPO (não de índice): barras ausentes (fim de semana,
    gap de feed) não desalinham as velas agregadas das do chart. Colunas:
    open (1ª), high (máx), low (mín), close (última), i0/i1 = índices M15
    inclusos do grupo (posição/lançura no espaço M15 do `x_map`).
    """
    n = len(bars)
    if n == 0:
        return pd.DataFrame(columns=["open", "high", "low", "close",
                                     "i0", "i1"])
    t = _index_epoch_sec(bars.index)
    grp = np.floor((t - float(anchor_sec)) / float(interval_sec)).astype(np.int64)
    df = pd.DataFrame({
        "i": np.arange(n, dtype=np.int64),
        "grp": grp,
        "open": bars["open"].to_numpy(dtype=float),
        "high": bars["high"].to_numpy(dtype=float),
        "low": bars["low"].to_numpy(dtype=float),
        "close": bars["close"].to_numpy(dtype=float),
    })
    g = df.groupby("grp", sort=True)
    return pd.DataFrame({
        "open": g["open"].first(),
        "high": g["high"].max(),
        "low": g["low"].min(),
        "close": g["close"].last(),
        "i0": g["i"].min(),
        "i1": g["i"].max(),
    }).reset_index(drop=True)


def _render_slice(bars: pd.DataFrame, zm: dict, rows: list[dict],
                  items: list[dict], *, x_map, width: int, height: int,
                  b0: int, b1: int, title: str,
                  markers: bool = True,
                  candles: dict | None = None,
                  candle_bars: pd.DataFrame | None = None) -> np.ndarray:
    a, b = float(zm["price_scale"]["a"]), float(zm["price_scale"]["b"])
    img = np.full((height, width, 3), 255, dtype=np.uint8)
    ps = zm["price_scale"]
    p_lo, p_hi = float(ps["min"]), float(ps["max"])
    step = (p_hi - p_lo) / 8.0
    if step > 0:
        for k in range(1, 8):
            gy = int(round((p_hi - k * step - b) / a))
            if 0 <= gy < height:
                cv2.line(img, (0, gy), (width, gy), _GRID, 1)

    if candle_bars is not None:
        # velas agregadas ao intervalo do TV (§17): 1 vela por grupo,
        # x no CENTRO do grupo em espaço M15 (toques/linhas continuam
        # no índice M15 e caem dentro da vela que os contém).
        i0_a = candle_bars["i0"].to_numpy(dtype=int)
        i1_a = candle_bars["i1"].to_numpy(dtype=int)
        refs = 0.5 * (i0_a.astype(float) + i1_a.astype(float))
        spans = (i1_a - i0_a + 1).astype(float)
        src = candle_bars
    else:
        refs = np.arange(len(bars), dtype=float)
        spans = np.ones(len(bars), dtype=float)
        src = bars
    o = src["open"].to_numpy(dtype=float)
    h = src["high"].to_numpy(dtype=float)
    lo = src["low"].to_numpy(dtype=float)
    c = src["close"].to_numpy(dtype=float)
    cs = candles if isinstance(candles, dict) else _DEFAULT_CANDLES
    px_bar = abs(x_map(1.0) - x_map(0.0))
    for k in range(len(refs)):
        # janela em barras M15: a vela agregada aparece se o grupo
        # (i0..i1) sobrepõe [b0, b1); sem agregar, span=1 = sempre foi.
        if candle_bars is not None:
            if not (i0_a[k] < int(b1) and i1_a[k] >= int(b0)):
                continue
        elif not (int(b0) <= k < int(b1)):
            continue
        # Largura do corpo proporcional (§12.4.4 - DECISÃO 2b): sem modo
        # "thin" de só-pavio. px/bar=4 -> 3px (igual ao antigo); 1,69 -> 1px;
        # 0,44 -> 1px + pavio (envelope cheio, não linha). Vela agregada
        # ocupa span*px_bar px (8 M15 -> corpo 31px com borda na escala).
        bw = max(1, int(round(px_bar * spans[k])) - 1)
        x = int(round(x_map(float(refs[k]))))
        x_left = x - bw // 2
        x_right = x_left + bw - 1
        if candle_bars is not None:
            # cull pela EXTENSÃO do corpo: a vela agregada é larga e pode
            # entrar no PNG mesmo com o centro fora.
            if x_right < -2 or x_left > width + 2:
                continue
        elif x < -2 or x > width + 2:
            continue
        up = c[k] >= o[k]
        col = cs["up"] if up else cs["down"]
        if cs["draw_wick"]:
            wick = cs["wick_up"] if up else cs["wick_down"]
            yh, yl = int(round((h[k] - b) / a)), int(round((lo[k] - b) / a))
            cv2.line(img, (x, yh), (x, yl), wick, 1)
        yo, yc = int(round((o[k] - b) / a)), int(round((c[k] - b) / a))
        y0, y1 = min(yo, yc), max(yo, yc)
        if cs["draw_body"]:
            cv2.rectangle(img, (x_left, y0), (x_right, y1), col, -1)
        if cs["draw_border"] and bw >= 3:
            border = cs["border_up"] if up else cs["border_down"]
            cv2.rectangle(img, (x_left, y0), (x_right, y1), border, 1)

    for it in items:
        col = it["bgr"]
        if it["kind"] == "rect":
            x1 = int(round(x_map(it["pos1"])))
            x2 = int(round(x_map(it["pos2"])))
            y1 = int(round((it["price_top"] - b) / a))
            y2 = int(round((it["price_bottom"] - b) / a))
            top_raw, bot_raw = min(y1, y2), max(y1, y2)
            if bot_raw < 0 or top_raw > height - 1:
                continue
            x1, x2 = max(0, x1), min(width - 1, x2)
            if x1 <= x2:
                top, bot = max(0, top_raw), min(height - 1, bot_raw)
                if top <= bot:
                    patch = img[top: bot + 1, x1: x2 + 1]
                    tint = np.full_like(patch, col)
                    blend = cv2.addWeighted(patch, 0.88, tint, 0.12, 0)
                    img[top: bot + 1, x1: x2 + 1] = blend
                    cv2.rectangle(img, (x1, top), (x2, bot), col, 1)
        elif it["kind"] == "H":
            y = int(round((it["price"] - b) / a))
            if 0 <= y < height:
                cv2.line(img, (0, y), (width, y), col,
                         max(1, int(it.get("linewidth", 2))))
        elif it["kind"] == "V":
            x = int(round(x_map(it["pos"])))
            if 0 <= x < width:
                cv2.line(img, (x, 0), (x, height), col,
                         max(1, int(it.get("linewidth", 2))))
        elif it["kind"] == "D":
            seg = _clip_segment(x_map(it["pos1"]), (it["p1"] - b) / a,
                                x_map(it["pos2"]), (it["p2"] - b) / a,
                                0.0, float(width - 1))
            if seg is not None:
                cv2.line(img, (int(round(seg[0])), int(round(seg[1]))),
                         (int(round(seg[2])), int(round(seg[3]))), col,
                         max(1, int(it.get("linewidth", 2))), cv2.LINE_AA)
        elif it["kind"] == "T":
            x = int(round(x_map(it["pos"])))
            y = int(round((it["price"] - b) / a))
            if 0 <= x < width and 0 <= y < height:
                cv2.putText(img, str(it["text"]), (x + 4, max(14, y - 4)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, col, 1, cv2.LINE_AA)

    if markers:
        for r in rows:
            price = float(r.get("wick_price", r["zone_price"]))
            x = int(round(x_map(float(r.get("wick_bar", r["bar_index"])))))
            y = int(round((price - b) / a))
            if not (0 <= x < width and 0 <= y < height):
                continue
            col = DIRECAO_COLORS.get(r.get("direcao", "none"),
                                     DIRECAO_COLORS["none"])
            if r["label"] == LABEL_REJECT:
                cv2.circle(img, (x, y), 4, col, -1, cv2.LINE_AA)
            elif r["label"] == LABEL_BREAK:
                cv2.circle(img, (x, y), 4, col, 2, cv2.LINE_AA)
                cv2.line(img, (x - 3, y - 3), (x + 3, y + 3), col, 2, cv2.LINE_AA)
                cv2.line(img, (x - 3, y + 3), (x + 3, y - 3), col, 2, cv2.LINE_AA)
            else:
                cv2.circle(img, (x, y), 4, col, 2, cv2.LINE_AA)

    cv2.rectangle(img, (0, 0), (width - 1, _HEADER_H), _HEADER, -1)
    cv2.putText(img, title, (8, _HEADER_H - 8), cv2.FONT_HERSHEY_SIMPLEX,
                0.55, (255, 255, 255), 1, cv2.LINE_AA)
    return img


def _write_png(img: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        raise ValueError(f"falha ao codificar PNG: {path}")
    buf.tofile(str(path))


def _chart_png_path(drawings_path: Path) -> Path | None:
    stem = drawings_path.stem
    if stem.endswith("_drawings"):
        return drawings_path.with_name(stem[:-len("_drawings")] + "_chart.png")
    return None


def convert_capture(drawings_path: Path, bars: pd.DataFrame, *,
                    map_name: str, out_dir: Path, px_per_bar: float = 4.0,
                    include_hidden: bool = False, with_touches: bool = True,
                    mt5_clock_shift_min: int = 0,
                    window_pad_bars: int = 16) -> dict:
    drawings_path = Path(drawings_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    # DECISÕES do usuário (§12.1 + §15 do HANDOFF-TV-MAPAS): pages e
    # overview.png removidos - apaga lixo de capturas antigas; a saída de
    # imagem agora é 1 PNG por zona (`zones/`), 1 zona por tela.
    pages_dir = out_dir / "pages"
    if pages_dir.exists():
        shutil.rmtree(pages_dir)
    stale_overview = out_dir / "overview.png"
    if stale_overview.exists():
        stale_overview.unlink()
    raw = _load_drawings(drawings_path)
    candles = _candle_style(raw)
    tv = _tv_bar_table(raw)
    align = _align_tz_and_fit(tv, bars.index)
    n = len(bars)
    x = lambda pos: PAD_X + float(pos) * float(px_per_bar)
    csv_sec = align["csv_sec"]
    step_min_csv = max(1, int(round(
        float(np.median(np.diff(_index_epoch_sec(bars.index)))) / 60.0)))
    t_corr_all = [float(t) + align["delta_sec"] for t in tv["t_arr"]]
    t_corr_all.extend(
        _epoch_utc(p["time_utc"]) + align["delta_sec"]
        for dr in raw["drawings"] for p in (dr.get("points") or [])
        if p.get("time_utc") is not None)
    cal = _build_cal_index(bars.index, min(t_corr_all), max(t_corr_all),
                           step_min=step_min_csv)

    # Viewport do chart real (§12.4.2): recorte igual ao *_chart.png. serve
    # (a) para marcar em meta quais zonas estavam na tela do usuário e
    # (b) documentar a escala panada do chart (§13.1). Primária = calibração
    # x do screenshot; fallback = logicalRange do JSON; senão warning.
    viewport: dict | None = None
    viewport_warnings: list[str] = []
    chart_png = _chart_png_path(drawings_path)
    if chart_png is not None and chart_png.exists():
        try:
            viewport = tv_viewport.compute_viewport(raw, chart_png)
        except (tv_viewport.ViewportError, OSError) as exc:
            viewport_warnings.append(
                f"viewport do chart.png indisponível ({exc})")
    if viewport is None:
        lr_vp = tv_viewport.viewport_from_logical_range(raw)
        if lr_vp is not None:
            viewport = lr_vp
    if viewport is None:
        viewport_warnings.append(
            "viewport do chart indisponível: meta.viewport nulo "
            "(zonemap/atalhos seguem com a janela carregada)")

    tools: dict[str, int] = {}
    skipped_hidden = 0
    skipped_nopoints = 0
    items: list[dict] = []
    annotations: list[dict] = []
    point_prices: list[float] = []
    n_extrapolated_points = 0

    for idx, dr in enumerate(raw["drawings"]):
        tool = str(dr.get("tool", ""))
        tools[tool] = tools.get(tool, 0) + 1
        if dr.get("visible") is False and not include_hidden:
            skipped_hidden += 1
            continue
        pts = dr.get("points") or []
        if not pts:
            skipped_nopoints += 1
            continue
        tagged = []
        for p in pts:
            if p.get("time_utc") is not None:
                t_corr = _epoch_utc(p["time_utc"]) + align["delta_sec"]
                if t_corr < csv_sec[0] or t_corr > csv_sec[-1]:
                    n_extrapolated_points += 1
            pos = _point_pos(p, align, tv, bars.index, cal)
            price = float(p["price"]) if p.get("price") is not None else None
            if price is not None:
                point_prices.append(price)
            tagged.append((pos, price, p))
        bgr = _rgba_to_bgr(dr.get("color"))
        lw = int(dr.get("linewidth") or 2)
        tv_id = str(dr.get("id", ""))

        if tool == "LineToolHorzLine":
            price = tagged[0][1]
            if price is None:
                continue
            hid = f"H{sum(1 for z in items if z['kind'] == 'H')}"
            items.append({"kind": "H", "id": hid, "price": price, "bgr": bgr,
                          "linewidth": lw, "tv_id": tv_id, "tv_tool": tool})
        elif tool in {"LineToolTrendLine", "LineToolRay", "LineToolExtendedLine"}:
            usable = [(pos, price) for pos, price, _ in tagged
                      if pos is not None and price is not None]
            if len(usable) < 2:
                continue
            usable.sort(key=lambda v: (v[0], v[1]))
            (pos1, p1), (pos2, p2) = usable[0], usable[-1]
            did = f"D{sum(1 for z in items if z['kind'] == 'D')}"
            items.append({"kind": "D", "id": did, "x1": x(pos1), "x2": x(pos2),
                          "p1": p1, "p2": p2, "bgr": bgr, "linewidth": lw,
                          "tv_id": tv_id, "tv_tool": tool,
                          "pos1": pos1, "pos2": pos2})
        elif tool == "LineToolVertLine":
            pos, _, pt = tagged[0]
            if pos is None:
                continue
            vid = f"V{sum(1 for z in items if z['kind'] == 'V')}"
            items.append({"kind": "V", "id": vid, "pos": pos, "bgr": bgr,
                          "linewidth": lw, "tv_id": tv_id, "tv_tool": tool,
                          "time_utc": pt.get("time_utc")})
        elif tool == "LineToolRectangle":
            usable = [(pos, price) for pos, price, _ in tagged
                      if pos is not None and price is not None]
            if len(usable) < 2:
                continue
            (pa, q1), (pb, q2) = usable[0], usable[1]
            zid = f"Z{sum(1 for z in items if z['kind'] == 'rect')}"
            items.append({"kind": "rect", "id": zid,
                          "x1": min(x(pa), x(pb)), "x2": max(x(pa), x(pb)),
                          "pos1": min(pa, pb), "pos2": max(pa, pb),
                          "price_top": max(q1, q2), "price_bottom": min(q1, q2),
                          "bgr": bgr, "linewidth": lw, "tv_id": tv_id,
                          "tv_tool": tool})
        elif tool == "LineToolText":
            pos, price, pt = tagged[0]
            if pos is None or price is None:
                continue
            annotations.append({"id": f"T{len(annotations)}", "tv_id": tv_id,
                                "text": dr.get("text", ""), "pos": pos,
                                "price": price, "pixel_x": x(pos),
                                "time": _pos_to_iso(bars.index, pos, cal),
                                "color": dr.get("color")})
            items.append({"kind": "T", "pos": pos, "price": price,
                          "text": dr.get("text", ""), "bgr": bgr,
                          "linewidth": lw, "tv_id": tv_id, "tv_tool": tool})

    if not point_prices:
        raise ValueError(f"nenhum preço utilizável em {drawings_path}")

    p_vis0 = _bar_position(_ts_from_sec(float(tv["t_arr"][0]) + align["delta_sec"]),
                           bars.index)
    p_vis1 = _bar_position(_ts_from_sec(float(tv["t_arr"][-1]) + align["delta_sec"]),
                           bars.index)
    if p_vis0 is None or p_vis1 is None:
        raise ValueError("barras visíveis do TV fora do range de barras carregadas")
    # Velas do render agregadas ao intervalo do TV (§17 do handoff): 1 vela
    # por `factor` barras M15 reproduz o chart ao vivo (120min = 8 M15).
    # Sem `interval` no JSON, não múltiplo do passo do CSV ou ratio < 2 ->
    # fator 1 = comportamento de sempre (candle_bars None, byte a byte).
    factor = 1
    interval_tv_sec = 0.0
    try:
        interval_raw = raw.get("interval")
        interval_tv_min = float(interval_raw) if interval_raw is not None else None
    except (TypeError, ValueError):
        interval_tv_min = None
    if interval_tv_min is not None and interval_tv_min > 0:
        ratio = interval_tv_min / float(step_min_csv)
        if ratio >= 2 and abs(ratio - round(ratio)) < 1e-9:
            factor = int(round(ratio))
            interval_tv_sec = interval_tv_min * 60.0
    candle_bars = None
    if factor > 1:
        # âncora = 1ª barra TV visível (mesma de p_vis0): as fronteiras de
        # tempo das velas agregadas caem nas do chart do TV.
        candle_bars = _aggregate_candles(
            bars, interval_tv_sec, float(tv["t_arr"][0]) + align["delta_sec"])
    interval_sec = float(align.get("step_tv_sec", 7200.0))
    extra_bars = max(0, int(round(interval_sec / (step_min_csv * 60.0))) - 1)
    pad = max(0, int(window_pad_bars))
    i0_win = max(0, int(math.floor(p_vis0 - pad)))
    i1_win = min(n, int(math.ceil(p_vis1 + extra_bars + pad)) + 1)
    if i1_win - i0_win < 2:
        i0_win, i1_win = 0, n

    # Janela do viewport em barras (pode exceder len(bars): o futuro vazio
    # fica marcado em meta.viewport.future_bars). Só serve para dizer quais
    # zonas estavam na tela do chart (meta.viewport.bar_from/bar_to).
    vp_b0, vp_b1 = i0_win, i1_win
    if viewport is not None:
        pos0 = _point_pos({"time_utc": viewport["t_from"]},
                          align, tv, bars.index, cal)
        pos1 = _point_pos({"time_utc": viewport["t_to"]},
                          align, tv, bars.index, cal)
        a0 = int(math.floor(pos0)) if pos0 is not None else -1
        a1 = int(math.ceil(pos1)) if pos1 is not None else -1
        if a1 - a0 >= 2:
            vp_b0, vp_b1 = max(0, a0), a1
        else:
            viewport_warnings.append(
                "viewport do chart sem janela válida em barras: "
                "meta.viewport sem bar_from/bar_to")
            viewport = None
    # escala de preço visível no chart (auto-scale das velas do recorte;
    # a escala do chart real pode estar panada - §13.1)
    n_vis = min(vp_b1, n) - max(0, vp_b0)
    vp_p_lo = vp_p_hi = None
    if n_vis >= 1:
        seg = bars.iloc[max(0, vp_b0):min(vp_b1, n)]
        vp_p_lo = float(seg["low"].min())
        vp_p_hi = float(seg["high"].max())
        if not (math.isfinite(vp_p_lo) and math.isfinite(vp_p_hi)
                and vp_p_hi > vp_p_lo):
            vp_p_lo = vp_p_hi = None
    if viewport is not None:
        viewport = {
            **viewport,
            "bar_from": vp_b0, "bar_to": min(vp_b1, n - 1),
            "future_bars": max(0, vp_b1 - n),
            "price_scale": ({"min": vp_p_lo, "max": vp_p_hi}
                            if vp_p_lo is not None else None),
        }

    ohlc_prices = np.concatenate([
        bars["high"].to_numpy(dtype=float)[i0_win:i1_win],
        bars["low"].to_numpy(dtype=float)[i0_win:i1_win],
    ])
    c_lo, c_hi = float(np.min(ohlc_prices)), float(np.max(ohlc_prices))
    span_c = max(1e-6, c_hi - c_lo)
    near_lo, near_hi = c_lo - 0.15 * span_c, c_hi + 0.15 * span_c
    scale_vals = [c_lo, c_hi]
    for z in items:
        if z["kind"] == "H" and near_lo <= z["price"] <= near_hi:
            scale_vals.append(z["price"])
        elif z["kind"] == "D" and abs(z["pos2"] - z["pos1"]) > 1e-9:
            ja = max(z["pos1"], float(i0_win))
            jb = min(z["pos2"], float(i1_win - 1))
            if ja <= jb:
                slope = (z["p2"] - z["p1"]) / (z["pos2"] - z["pos1"])
                for j in (ja, jb):
                    pv = z["p1"] + slope * (j - z["pos1"])
                    if near_lo <= pv <= near_hi:
                        scale_vals.append(pv)
    p_lo, p_hi = float(np.min(scale_vals)), float(np.max(scale_vals))
    margin = max(0.5, 0.06 * (p_hi - p_lo))
    p_lo -= margin
    p_hi += margin
    y_top, y_bottom = PAD_TOP, float(CANVAS_H) - PAD_BOTTOM
    inner_height = y_bottom - y_top
    a = -(p_hi - p_lo) / inner_height
    b = p_hi - a * y_top
    price_at = lambda py: a * float(py) + b
    pixel_y = lambda price: (float(price) - b) / a
    y = pixel_y

    h_prices = sorted(z["price"] for z in items if z["kind"] == "H")
    diffs = [round(h_prices[j] - h_prices[j - 1], 4)
             for j in range(1, len(h_prices))
             if h_prices[j] - h_prices[j - 1] > 0]
    if diffs:
        step = min(diffs)
    else:
        atr_med = float(np.nanmedian(_atr(bars, 14).to_numpy(dtype=float)))
        step = max(0.01, round(2.0 * (atr_med if np.isfinite(atr_med) else 1.0), 2))

    hi_anchor = min(i1_win, n - 1)
    roi = {"x0": x(i0_win), "y0": y_top, "x1": x(i1_win), "y1": y_bottom}
    image_size = {"w": int(math.ceil(x(i1_win))) + int(PAD_RIGHT), "h": CANVAS_H}
    anchors_pos = np.unique(
        np.linspace(i0_win, max(i0_win + 1, hi_anchor), ANCHOR_COUNT).round().astype(int))
    anchors_pos = anchors_pos[anchors_pos <= hi_anchor]
    time_anchors = [[float(x(int(k))), _pos_to_iso(bars.index, int(k), cal)]
                    for k in anchors_pos]
    t_start = _iso_wall(bars.index[i0_win])
    t_end = _iso_wall(bars.index[min(i1_win, n - 1)])

    horizontals = [{
        "id": z["id"], "price": float(z["price"]),
        "pixel_y": pixel_y(z["price"]),
        "support_px": int(roi["x1"] - roi["x0"]), "confidence": 1.0,
        "tv_id": z["tv_id"], "tv_tool": z["tv_tool"],
    } for z in items if z["kind"] == "H"]
    diagonals = []
    for z in (v for v in items if v["kind"] == "D"):
        angle = round(math.degrees(math.atan2(
            pixel_y(z["p2"]) - pixel_y(z["p1"]), z["x2"] - z["x1"])), 2)
        diagonals.append({
            "id": z["id"], "anchor": "tv_drawings",
            "anchor_point": {"x": z["x1"], "y": pixel_y(z["p1"])},
            "from": {"x": z["x1"], "y": pixel_y(z["p1"])},
            "to": {"x": z["x2"], "y": pixel_y(z["p2"])},
            "ratio": None, "ratio_estimated": True,
            "angle_deg": angle,
            "support_px": int(round(math.hypot(z["x2"] - z["x1"],
                                               pixel_y(z["p2"]) - pixel_y(z["p1"])))),
            "confidence": 1.0, "tv_id": z["tv_id"], "tv_tool": z["tv_tool"],
            "price_per_bar": ((z["p2"] - z["p1"]) / (z["pos2"] - z["pos1"])
                              if abs(z["pos2"] - z["pos1"]) > 1e-9 else None),
        })
    verticals = [{
        "id": z["id"], "time": _pos_to_iso(bars.index, z["pos"], cal),
        "time_utc": z.get("time_utc"),
        "pixel_x": x(z["pos"]),
        "support_px": int(roi["y1"] - roi["y0"]), "confidence": 1.0,
        "color": _bgr_to_css(z["bgr"]), "tv_id": z["tv_id"],
        "tv_tool": z["tv_tool"],
    } for z in items if z["kind"] == "V"]
    zones = [{
        "id": z["id"], "kind": "time_band",
        "x1": z["x1"], "x2": z["x2"],
        "time_start": _pos_to_iso(bars.index, z["pos1"], cal),
        "time_end": _pos_to_iso(bars.index, z["pos2"], cal),
        "price_top": float(z["price_top"]),
        "price_bottom": float(z["price_bottom"]),
        "y_top": pixel_y(z["price_top"]), "y_bottom": pixel_y(z["price_bottom"]),
        "color": _bgr_to_css(z["bgr"]), "tv_id": z["tv_id"],
        "tv_tool": z["tv_tool"],
    } for z in items if z["kind"] == "rect"]

    zm = {
        "$schema": "visionmap.zonemap.v1",
        "version": 1,
        "source": f"tv:{map_name}:{drawings_path.stem}",
        "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "image_size": image_size,
        "roi": roi,
        "chart_center": _chart_center(
            diagonals, verticals,
            SimpleNamespace(x0=roi["x0"], x1=roi["x1"])),
        "price_scale": {
            "min": price_at(y_bottom), "max": price_at(y_top),
            "step": step, "y_top": y_top, "y_bottom": y_bottom,
            "a": a, "b": b,
        },
        "time_range": {"start": t_start, "end": t_end},
        "time_scale": {"start": t_start, "end": t_end,
                       "x_left": x(i0_win), "x_right": x(i1_win), "step_px": px_per_bar},
        "time_anchors": time_anchors,
        "time_anchors_bar_shift": 0,
        "horizontals": horizontals,
        "verticals": verticals,
        "diagonals": diagonals,
        "zones": zones,
        "validation": {
            "ref_levels_matched": 0, "ref_levels_total": 0,
            "match_rate": 1.0, "passed": True,
            "discarded_candidates": 0,
            "source_kind": "tv_drawings_exact",
        },
        "nodes": [],
    }
    add_nodes(zm)
    kept_nodes = []
    for node in zm["nodes"]:
        px, py = float(node["pixel_x"]), float(node["pixel_y"])
        if not (roi["x0"] <= px < roi["x1"] and roi["y0"] <= py < roi["y1"]):
            continue
        pos = (px - PAD_X) / px_per_bar
        node["time"] = _pos_to_iso(bars.index, pos, cal)
        node["price"] = price_at(py)
        kept_nodes.append(node)
    for k, node in enumerate(kept_nodes):
        node["id"] = f"N{k}"
    zm["nodes"] = kept_nodes

    zm_path = out_dir / "zonemap.json"
    zm_path.write_text(json.dumps(zm, ensure_ascii=False, indent=1),
                       encoding="utf-8")

    source = build_source(zm_path, bars)
    fit = fit_x_by_bar(time_anchors, bars.index, bar_shift=0)
    if not source.passed or fit is None or fit.max_resid >= 1e-6 or fit.n_anchors < 2:
        raise ValueError(
            f"falha na validação do zonemap gerado: passed={source.passed}, "
            f"fit={fit}")

    rows = []
    if with_touches:
        rows = iter_touches(bars, source, kinds=("diagonal", "horizontal"))
        write_catalog(rows, out_dir)

    warnings: list[str] = list(viewport_warnings)
    if align["matched_bars"] < len(tv["t_arr"]):
        miss = len(tv["t_arr"]) - align["matched_bars"]
        warnings.append(
            f"{miss} de {len(tv['t_arr'])} barras TV sem barra M15 exata no CSV "
            "(gap/feriado ou pausa diaria); posição interpolada pelo índice")
    if align["max_resid_bars"] > 1.0:
        warnings.append(
            f"fit linear com resíduo {align['max_resid_bars']:.2f} barras "
            "(diagnóstico; não usado para posicionar pontos mapeados por timestamp)")
    if n_extrapolated_points > 0:
        warnings.append(
            f"{n_extrapolated_points} ponto(s) fora do range do CSV: "
            "posição por calendário de negociação estendido (fallback linear só se calendário não cobrir)")

    n_touches_d = sum(1 for r in rows if r["zone_kind"] == "diagonal")
    n_touches_h = sum(1 for r in rows if r["zone_kind"] == "horizontal")

    zone_pngs, zone_warns = _render_zones(
        bars, zm, rows, items, out_dir, map_name, raw, cal=cal,
        candles=candles, vp_b0=vp_b0, vp_b1=vp_b1,
        candle_bars=candle_bars)
    warnings.extend(zone_warns)

    meta = {
        "map": map_name,
        "drawings_file": str(drawings_path),
        "symbol": raw.get("symbol"),
        "interval_tv": raw.get("interval"),
        # agregação das velas do render (§17): minutos da vela desenhada
        # (null = sem agregação, fator 1 = M15 como antes)
        "candle_interval": (int(round(interval_tv_min))
                            if factor > 1 else None),
        "candle_factor": factor,
        "captured_page_url": raw.get("captured_page_url"),
        "bar_time_source": tv["source"],
        "mt5_clock_shift_min": mt5_clock_shift_min,
        "bars_tv": len(tv["t_arr"]),
        "bars_csv": n,
        # range COMPLETO do array carregado (§13.3.1; a janela está em
        # "window"/ts_start/ts_end - o antigo csv_range era a janela)
        "csv_range": [_iso_wall(bars.index[0]), _iso_wall(bars.index[-1])],
        "window": {"i0": i0_win, "i1": min(i1_win, n - 1),
                   "ts_start": t_start, "ts_end": t_end,
                   "pad_bars": int(window_pad_bars)},
        "viewport": viewport,
        "counts_by_tool": tools,
        "drawn": {"H": len(horizontals), "D": len(diagonals),
                  "V": len(verticals), "Z": len(zones),
                  "T": len(annotations), "nodes": len(kept_nodes)},
        "skipped_hidden": skipped_hidden,
        "skipped_nopoints": skipped_nopoints,
        "candle_style": {
            "source": candles["source"],
            "up": _bgr_to_css(candles["up"]),
            "down": _bgr_to_css(candles["down"]),
            "border_up": _bgr_to_css(candles["border_up"]),
            "border_down": _bgr_to_css(candles["border_down"]),
            "wick_up": _bgr_to_css(candles["wick_up"]),
            "wick_down": _bgr_to_css(candles["wick_down"]),
            "draw_body": bool(candles["draw_body"]),
            "draw_border": bool(candles["draw_border"]),
            "draw_wick": bool(candles["draw_wick"]),
        },
        "n_extrapolated_points": n_extrapolated_points,
        "tz_offset_min": align["tz_offset_min"],
        "matched_bars": align["matched_bars"],
        "fit": {"alpha": align["alpha"], "beta": align["beta"],
                "max_resid_bars": align["max_resid_bars"],
                "n_overlap_bars": align["n_overlap_bars"]},
        "anchors_fit": {"slope": fit.slope, "intercept": fit.intercept,
                        "max_resid": fit.max_resid, "n_anchors": fit.n_anchors},
        "touches": {"total": len(rows), "diagonal": n_touches_d,
                    "horizontal": n_touches_h},
        "annotations": annotations,
        "zones_png": zone_pngs,
        "warnings": warnings,
    }
    (out_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def alinhamento_parcial(align: dict, tv: dict) -> bool:
    return align.get("matched_bars", len(tv["t_arr"])) < len(tv["t_arr"])


def _bgr_to_css(bgr: tuple[int, int, int]) -> str:
    return f"rgba({bgr[2]}, {bgr[1]}, {bgr[0]}, 1)"


def _common_header(zm: dict, raw: dict) -> str:
    return (f"{zm['source']} | TV {raw.get('symbol')} "
            f"interval={raw.get('interval')} | "
            f"{zm['time_range']['start']} .. {zm['time_range']['end']}")


def _zm_for_height(zm: dict, height: int, *,
                   p_lo: float | None = None,
                   p_hi: float | None = None,
                   y0: float | None = None,
                   y1: float | None = None) -> dict:
    """Reescala o eixo de preço para um canvas de `height` px.

    `y0`/`y1` = linhas do canvas onde ficam `p_hi`/`p_lo` (full-bleed da
    caixa de preço: `y0=_HEADER_H`, `y1=height-1`); default = margens do
    canvas (`PAD_TOP`/`height-PAD_BOTTOM`). Identidade só quando nada mudou.
    """
    height = int(height)
    if (height == int(CANVAS_H) and p_lo is None and p_hi is None
            and y0 is None and y1 is None):
        return zm
    ps = zm["price_scale"]
    lo = float(ps["min"]) if p_lo is None else float(p_lo)
    hi = float(ps["max"]) if p_hi is None else float(p_hi)
    if not (math.isfinite(lo) and math.isfinite(hi) and hi > lo):
        lo, hi = float(ps["min"]), float(ps["max"])
    ry0 = PAD_TOP if y0 is None else float(y0)
    ry1 = float(height) - PAD_BOTTOM if y1 is None else float(y1)
    if not (math.isfinite(ry0) and math.isfinite(ry1) and ry1 > ry0):
        ry0, ry1 = PAD_TOP, float(height) - PAD_BOTTOM
    a = -(hi - lo) / (ry1 - ry0)
    b = hi - a * ry0
    out = dict(zm)
    out["price_scale"] = {**ps, "a": a, "b": b, "min": lo, "max": hi}
    out["roi"] = {**zm.get("roi", {}), "y0": ry0, "y1": ry1}
    out["image_size"] = {**zm.get("image_size", {}), "h": height}
    return out


def _render_zones(bars: pd.DataFrame, zm: dict, rows: list[dict],
                  items: list[dict], out_dir: Path, map_name: str,
                  raw: dict, *, cal, candles: dict | None = None,
                  vp_b0: int = 0, vp_b1: int = 0,
                  candle_bars: pd.DataFrame | None = None
                  ) -> tuple[list[dict], list[str]]:
    """1 PNG por zona (`rect`) da janela, 1366x641 = 1 zona por tela (§15.1).

    A caixa tempo da zona preenche a largura e a caixa de preço dela preenche
    a altura (full-bleed a partir da linha `_HEADER_H`), como a tela cheia do
    gráfico Exness de referência. Zona fora do range de barras carregado é
    renderizada mesmo assim (sem velas) - o `x_map` é da caixa da zona, não
    do índice. `in_viewport` diz se a zona cruzava o recorte do chart.png
    (diagnóstico, `meta.viewport`).
    """
    zones_dir = out_dir / "zones"
    if zones_dir.exists():
        shutil.rmtree(zones_dir)
    zones_dir.mkdir(parents=True, exist_ok=True)
    n = len(bars)
    out: list[dict] = []
    warns: list[str] = []
    vp_lo, vp_hi = int(vp_b0), int(vp_b1)
    for z in items:
        if z.get("kind") != "rect":
            continue
        pos1, pos2 = float(z["pos1"]), float(z["pos2"])
        p_top, p_bot = float(z["price_top"]), float(z["price_bottom"])
        span = pos2 - pos1
        if not (math.isfinite(span) and span >= 1.0
                and math.isfinite(p_top) and math.isfinite(p_bot)
                and p_top > p_bot):
            warns.append(
                f"zona {z['id']} degradada ignorada "
                f"(span={span:.3f} barras, preco={p_bot}..{p_top})")
            continue
        # intervalo de velas (clamp no range carregado; zona futura fica
        # sem velas - o loop de candles do _render_slice pula x fora do PNG)
        b0 = max(0, min(n, int(math.floor(pos1))))
        b1 = max(b0, min(n, int(math.ceil(pos2)) + 1))
        if b1 <= b0:
            warns.append(
                f"zona {z['id']} sem velas na janela carregada "
                f"(pos {pos1:.2f}..{pos2:.2f} de {n} barras): PNG sem candles")

        def _x_map(pos: float, _a: float = pos1,
                   _s: float = span) -> float:
            return (float(pos) - _a) / _s * (ZONE_W - 1)

        zm_z = _zm_for_height(zm, ZONE_H, p_lo=p_bot, p_hi=p_top,
                              y0=float(_HEADER_H), y1=float(ZONE_H - 1))
        t0 = _iso_round_second(_pos_to_iso(bars.index, pos1, cal))
        t1 = _iso_round_second(_pos_to_iso(bars.index, pos2, cal))
        in_vp = not (pos2 < vp_lo or pos1 >= vp_hi)
        title = (_common_header(zm, raw)
                 + f" | ZONE {z['id']} {t0}..{t1} "
                 f"{p_bot:.6g}..{p_top:.6g}"
                 + (" | viewport" if in_vp else ""))
        img = _render_slice(bars, zm_z, rows, items, x_map=_x_map,
                            width=ZONE_W, height=ZONE_H, b0=b0, b1=b1,
                            title=title, candles=candles,
                            candle_bars=candle_bars)
        fname = f"zone_{z['id']}.png"
        _write_png(img, zones_dir / fname)
        out.append({
            "id": z["id"], "file": f"zones/{fname}",
            "tv_id": z.get("tv_id"), "tv_tool": z.get("tv_tool"),
            "bar_from": b0, "bar_to": max(b0, b1 - 1),
            "bar_start": t0, "bar_end": t1,
            "price_top": p_top, "price_bottom": p_bot,
            "width": ZONE_W, "height": ZONE_H,
            "in_viewport": bool(in_vp),
        })
    if not out:
        warns.append("nenhuma zona (rect) renderizada: "
                     "zonemap sem retângulos utilizáveis")
    return out, warns


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Converte capturas TradingView (magic/tv_mapas) para "
                    "visionmap.zonemap.v1 + toques + overlays")
    ap.add_argument("--root", default=str(_ROOT / "magic" / "tv_mapas"))
    ap.add_argument("--csv", default=None,
                    help="CSV M15 (default: auto por symbol do drawings.json)")
    ap.add_argument("--since", default=None, help="recorte inicial YYYY-MM-DD")
    ap.add_argument("--until", default=None, help="recorte final YYYY-MM-DD")
    ap.add_argument("--mt5", action="store_true",
                    help="opt-in: mescla barras frescas do MT5 (M15) ao CSV")
    ap.add_argument("--mt5-count", type=int, default=50000)
    ap.add_argument("--px-per-bar", type=float, default=4.0)
    ap.add_argument("--window-pad-bars", type=int, default=16,
                    help="margem M15 simétrica além das barras visíveis do TV")
    ap.add_argument("--include-hidden", action="store_true")
    ap.add_argument("--no-touches", action="store_true")
    ap.add_argument("--all", action="store_true",
                    help="processa todas as capturas (default: última por mapa)")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_absolute():
        root = _ROOT / root
    try:
        groups = _discover_groups(root)
        bars_cache: dict[tuple, pd.DataFrame] = {}
        processed = 0
        for g in groups:
            caps = g["captures"] if args.all else g["captures"][:1]
            for cap in caps:
                raw = _load_drawings(cap["path"])
                symbol = raw.get("symbol")
                csv_key = (str(args.csv) if args.csv else None, str(symbol),
                           args.since, args.until, args.mt5, args.mt5_count)
                if csv_key not in bars_cache:
                    bars_cache[csv_key] = _load_bars(
                        args.csv, symbol=symbol, since=args.since,
                        until=args.until, mt5=args.mt5,
                        mt5_count=args.mt5_count)
                bars, mt5_shift = bars_cache[csv_key]
                out_dir = g["out_base"] / cap["stem"]
                meta = convert_capture(
                    cap["path"], bars, map_name=g["name"],
                    out_dir=out_dir, px_per_bar=args.px_per_bar,
                    include_hidden=args.include_hidden,
                    with_touches=not args.no_touches,
                    mt5_clock_shift_min=mt5_shift,
                    window_pad_bars=args.window_pad_bars)
                vp = (meta.get("viewport") or {}).get("source", "janela")
                print(f"[{g['key']}] {cap['path'].name} -> {out_dir} "
                      f"(H={meta['drawn']['H']} D={meta['drawn']['D']} "
                      f"V={meta['drawn']['V']} Z={len(meta['zones_png'])} "
                      f"toques={meta['touches']['total']} "
                      f"viewport={vp})")
                processed += 1
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"tv_drawings_to_zonemap: {exc}") from None
    print(f"processadas {processed} captura(s) de {len(groups)} mapa(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
