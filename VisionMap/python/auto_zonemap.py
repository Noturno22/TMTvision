"""Gera zonemap `visionmap.zonemap.v1` a partir de EXTREMOS (Fase C parte 2).

Objetivo: produzir o MESMO contrato dos mapas humanos
(`zonemap_ref.json` / `zonemap_xuusd_aula.json`) para que o walker
(`zone_sources.ZoneMapSource`) consuma sem diferenca. Nada de `grid_auto`.

Algoritmo (causal por janela):
- janela = [start, end] (apenas barras <= end; dados do futuro nunca entram);
- pivots fractais 2-2 (`heur_gates.pivots_2_2`) na janela;
- HORIZONTAIS: clusters de niveis de pivot com >= `min_touches` toques,
  preco = mediana do cluster, ordenadas por preco desc;
- DIAGONAIS: pares de pivots (mesmo tipo) com separacao minima, linha
  pontuada pela contagem de outros pivots que tocam a reta (tol em ATR);
  ficam os top-N por toques;
- NOS: intersecoes analiticas DxH/DxD/DxV (apenas nos envolvendo diagonal),
  mesmo calculo de `zone_extractor.add_nodes` (dedupe 4 px);
- escalas sinteticas (price_scale/time_scale) coerentes com o range da
  janela, para que `ZoneMapSource` interpole preco por barra.

Sem import de cv2 / estrategias antigas (D15).
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from VisionMap.python.heur_gates import pivots_2_2
from VisionMap.python.market_data import atr as calc_atr, load_mt5_csv

SCHEMA = "visionmap.zonemap.v1"
# canvas sintetico (proporcao parecida aos mapas humanos)
DEF_W, DEF_H = 1262, 696
DEF_MARGIN = 18  # px de margem interna do ROI
DEF_ROI = {"x0": 1, "y0": 1, "x1": 1245, "y1": 678}


@dataclass
class _Pivot:
    idx: int          # indice na janela
    price: float
    ts: pd.Timestamp  # naive
    kind: str         # "high" | "low"


def _naive_index(df: pd.DataFrame) -> pd.DatetimeIndex:
    idx = pd.DatetimeIndex(df.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    return idx


def _window(df: pd.DataFrame, start: str | None, end: str | None) -> pd.DataFrame:
    idx = _naive_index(df)
    mask = np.ones(len(df), dtype=bool)
    if start:
        mask &= idx >= pd.Timestamp(start)
    if end:
        mask &= idx <= pd.Timestamp(end)
    out = df.loc[mask].copy()
    out.index = _naive_index(out)
    return out


def _collect_pivots(df: pd.DataFrame) -> list[_Pivot]:
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    pos_h, lvl_h, pos_l, lvl_l = pivots_2_2(highs, lows)
    idx = df.index
    pivots: list[_Pivot] = []
    for p, lvl in zip(pos_h, lvl_h):
        pivots.append(_Pivot(int(p), float(lvl), pd.Timestamp(idx[int(p)]), "high"))
    for p, lvl in zip(pos_l, lvl_l):
        pivots.append(_Pivot(int(p), float(lvl), pd.Timestamp(idx[int(p)]), "low"))
    pivots.sort(key=lambda x: x.idx)
    return pivots


def _cluster_levels(prices: list[float], tol: float) -> list[tuple[float, int]]:
    """Agrupa precos por proximidade (|p - centro| <= tol).

    Retorna [(preco_mediana, contagem)] ordenado por contagem desc, preco desc.
    Deterministico: varre precos ordenados.
    """
    if not prices:
        return []
    vals = sorted(float(p) for p in prices)
    clusters: list[list[float]] = []
    cur: list[float] = [vals[0]]
    for p in vals[1:]:
        center = float(np.median(cur))
        if abs(p - center) <= tol:
            cur.append(p)
        else:
            clusters.append(cur)
            cur = [p]
    clusters.append(cur)
    out = [(float(np.median(c)), len(c)) for c in clusters]
    out.sort(key=lambda x: (-x[1], -x[0]))
    return out


def _price_scale(price_min: float, price_max: float, roi: dict) -> dict:
    y_top = float(roi["y0"])
    y_bottom = float(roi["y1"])
    # margem de 2% para nao colar no bordo
    span = max(price_max - price_min, 1e-9)
    pad = span * 0.02
    pmin = price_min - pad
    pmax = price_max + pad
    # convencao canonica (axis_calibration/zone_sources): price = a*y + b
    a = (pmin - pmax) / (y_bottom - y_top)  # negativo (preco sobe -> y desce)
    b = pmax - a * y_top
    step = _nice_step(span)
    return {
        "min": round(pmin, 4),
        "max": round(pmax, 4),
        "step": round(step, 4),
        "y_top": int(y_top),
        "y_bottom": int(y_bottom),
        "a": round(a, 6),
        "b": round(b, 4),
    }


def _nice_step(span: float) -> float:
    """Passo "redondo" (1/2/5 * 10^k) ~= span/20."""
    if span <= 0:
        return 1.0
    raw = span / 20.0
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        v = m * mag
        if v >= raw:
            return float(v)
    return float(10 * mag)


def _time_scale(index: pd.DatetimeIndex, roi: dict) -> dict:
    start = pd.Timestamp(index.min())
    end = pd.Timestamp(index.max())
    # garante intervalo nao-zero
    if end <= start:
        end = start + pd.Timedelta(minutes=15)
    x_left = int(roi["x0"])
    x_right = int(roi["x1"])
    span_sec = (end - start).total_seconds()
    width = max(x_right - x_left, 1)
    # step_bars ~ numero de barras por "passo" visual; usa mediana do intervalo
    if len(index) > 1:
        deltas = index.to_series().diff().dropna().dt.total_seconds()
        bar_sec = float(deltas.median()) if len(deltas) else 900.0
    else:
        bar_sec = 900.0
    bars_total = span_sec / max(bar_sec, 1.0)
    # step_px tal que step_bars ~= 100 barras (aprox como mapas humanos)
    target_bars = 100.0
    step_px = width * (target_bars / max(bars_total, 1.0))
    step_px = float(np.clip(step_px, 10.0, max(width / 2.0, 10.0)))
    step_bars = round(step_px / width * bars_total, 4)
    return {
        "start": start.tz_localize("UTC").isoformat().replace("+00:00", "Z"),
        "end": end.tz_localize("UTC").isoformat().replace("+00:00", "Z"),
        "x_left": x_left,
        "x_right": x_right,
        "step_px": round(step_px, 2),
        "step_bars": step_bars,
    }


def _y_of(price: float, ps: dict) -> float:
    a = float(ps["a"])
    b = float(ps["b"])
    return (float(price) - b) / a


def _x_of(ts: pd.Timestamp, ts_scale: dict) -> float:
    t_left = pd.Timestamp(ts_scale["start"]).tz_localize(None).value
    t_right = pd.Timestamp(ts_scale["end"]).tz_localize(None).value
    x_left = float(ts_scale["x_left"])
    x_right = float(ts_scale["x_right"])
    t = pd.Timestamp(ts).tz_localize(None).value if pd.Timestamp(ts).tzinfo else pd.Timestamp(ts).value
    if t_right == t_left:
        return x_left
    frac = (t - t_left) / (t_right - t_left)
    return x_left + frac * (x_right - x_left)


def _pivot_price_at_line(p: _Pivot, p0: _Pivot, p1: _Pivot) -> float:
    """Preco da reta (p0->p1) no tempo do pivot p (interp linear no tempo)."""
    t0 = p0.ts.value
    t1 = p1.ts.value
    tp = p.ts.value
    if t1 == t0:
        return p0.price
    frac = (tp - t0) / (t1 - t0)
    return p0.price + frac * (p1.price - p0.price)


def _segment_touches(p0: _Pivot, p1: _Pivot, pivots: list[_Pivot], tol: float) -> int:
    """Conta pivots cujo preco fica a <= tol da reta p0->p1 no seu tempo."""
    t0, t1 = p0.ts.value, p1.ts.value
    lo, hi = (t0, t1) if t0 <= t1 else (t1, t0)
    touches = 0
    for p in pivots:
        tp = p.ts.value
        if tp < lo or tp > hi:
            continue
        line_p = _pivot_price_at_line(p, p0, p1)
        if abs(p.price - line_p) <= tol:
            touches += 1
    return touches


def _build_horizontals(pivots: list[_Pivot], atr_med: float, roi: dict, ps: dict,
                       *, min_touches: int = 2, cluster_atr_mult: float = 0.25,
                       max_lines: int = 40) -> list[dict]:
    tol = max(cluster_atr_mult * atr_med, 1e-6)
    levels = [p.price for p in pivots]
    clusters = _cluster_levels(levels, tol)
    clusters = [(price, n) for price, n in clusters if n >= min_touches]
    clusters = clusters[:max_lines]
    # ordenar por preco desc (como mapas humanos)
    clusters.sort(key=lambda x: -x[0])
    out = []
    for k, (price, n) in enumerate(clusters):
        y = _y_of(price, ps)
        y = float(np.clip(y, roi["y0"], roi["y1"]))
        out.append({
            "id": f"H{k}",
            "price": round(price, 3),
            "pixel_y": round(y, 1),
            "support_px": int(n),
            "confidence": round(min(1.0, n / 5.0), 4),
        })
    return out


def _line_angle_deg(p0: _Pivot, p1: _Pivot, ps: dict, ts_scale: dict) -> float:
    x0 = _x_of(p0.ts, ts_scale)
    y0 = _y_of(p0.price, ps)
    x1 = _x_of(p1.ts, ts_scale)
    y1 = _y_of(p1.price, ps)
    return float(math.degrees(math.atan2(y1 - y0, x1 - x0)))


def _extend_line_to_roi(p0x: float, p0y: float, p1x: float, p1y: float, roi: dict):
    """Estende a reta infinita (p0->p1) ate as bordas do ROI.

    Retorna ((ax,ay),(bx,by)) nos limites do ROI, ou None se degenerada.
    Assim a diagonal alcanca os pontos de intercepcao no grafico (nao para
    no pivot de ancora).
    """
    dx = p1x - p0x
    dy = p1y - p0y
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return None
    x0 = float(roi["x0"])
    x1 = float(roi["x1"])
    y0 = float(roi["y0"])
    y1 = float(roi["y1"])
    ts: list[float] = []
    if abs(dx) > 1e-9:
        for x in (x0, x1):
            t = (x - p0x) / dx
            y = p0y + t * dy
            if y0 - 1.0 <= y <= y1 + 1.0:
                ts.append(t)
    if abs(dy) > 1e-9:
        for y in (y0, y1):
            t = (y - p0y) / dy
            x = p0x + t * dx
            if x0 - 1.0 <= x <= x1 + 1.0:
                ts.append(t)
    if len(ts) < 2:
        return None
    tmin, tmax = min(ts), max(ts)
    if abs(tmax - tmin) < 1e-9:
        return None
    ax = float(np.clip(p0x + tmin * dx, x0, x1))
    ay = float(np.clip(p0y + tmin * dy, y0, y1))
    bx = float(np.clip(p0x + tmax * dx, x0, x1))
    by = float(np.clip(p0y + tmax * dy, y0, y1))
    return (ax, ay), (bx, by)


def _build_diagonals(pivots: list[_Pivot], atr_med: float, roi: dict, ps: dict,
                     ts_scale: dict,
                     *, min_sep_bars: int = 10, min_touches: int = 2,
                     touch_atr_mult: float = 0.35, max_lines: int = 12) -> list[dict]:
    """Pares de extremos (mesmo tipo) -> diagonais top-N por toques."""
    tol_touch = max(touch_atr_mult * atr_med, 1e-6)
    candidates: list[tuple[int, float, _Pivot, _Pivot]] = []  # (touches, -sep, p0, p1)
    by_kind: dict[str, list[_Pivot]] = {"high": [], "low": []}
    for p in pivots:
        by_kind.setdefault(p.kind, []).append(p)
    for kind, arr in by_kind.items():
        n = len(arr)
        for a in range(n):
            for b in range(a + 1, n):
                p0, p1 = arr[a], arr[b]
                sep = abs(p1.idx - p0.idx)
                if sep < min_sep_bars:
                    continue
                touches = _segment_touches(p0, p1, pivots, tol_touch)
                if touches < min_touches:
                    continue
                candidates.append((touches, -float(sep), p0, p1))
    # maior touches, depois maior separacao
    candidates.sort(key=lambda x: (-x[0], x[1], x[2].idx, x[3].idx))
    # dedupe: evita linhas quase identicas (mesmo par de preco extremo aproximado)
    chosen: list[tuple[int, float, _Pivot, _Pivot]] = []
    for cand in candidates:
        touches, _nsep, p0, p1 = cand
        if _too_similar(cand, chosen, ps):
            continue
        chosen.append(cand)
        if len(chosen) >= max_lines:
            break

    out = []
    for k, (touches, _nsep, p0, p1) in enumerate(chosen):
        x0 = float(np.clip(_x_of(p0.ts, ts_scale), roi["x0"], roi["x1"]))
        y0 = float(np.clip(_y_of(p0.price, ps), roi["y0"], roi["y1"]))
        x1 = float(np.clip(_x_of(p1.ts, ts_scale), roi["x0"], roi["x1"]))
        y1 = float(np.clip(_y_of(p1.price, ps), roi["y0"], roi["y1"]))
        angle = _line_angle_deg(p0, p1, ps, ts_scale)
        # ratio: proxy simples = |delta_preco| / (ATR * separacao_barras/4) (estavel, informativo)
        sep_bars = max(abs(p1.idx - p0.idx), 1)
        ratio = abs(p1.price - p0.price) / max(atr_med * (sep_bars / 4.0), 1e-9)
        ratio = float(np.clip(ratio, 0.05, 20.0))
        anchor = "top" if p0.kind == "high" else "bot"
        # estende a reta ate as bordas do ROI para alcancar as intercepcoes
        ext = _extend_line_to_roi(x0, y0, x1, y1, roi)
        if ext is not None:
            (fx, fy), (tx, ty) = ext
        else:
            fx, fy, tx, ty = x0, y0, x1, y1
        out.append({
            "id": f"D{k}",
            "anchor": anchor,
            "anchor_point": {"x": round(x0, 1), "y": round(y0, 1)},
            "from": {"x": round(fx, 1), "y": round(fy, 1)},
            "to": {"x": round(tx, 1), "y": round(ty, 1)},
            "ratio": round(ratio, 4),
            "ratio_estimated": True,
            "angle_deg": round(angle, 2),
            "support_px": int(touches),
            "confidence": round(min(1.0, touches / 8.0), 4),
        })
    return out


def _too_similar(cand, chosen, ps: dict, *, price_tol_frac: float = 0.003) -> bool:
    """Evita diagonal quase duplicada (endpoints com preco muito perto)."""
    _, _, p0, p1 = cand
    span = max(abs(float(ps["max"]) - float(ps["min"])), 1e-9)
    tol = price_tol_frac * span
    for _, _, q0, q1 in chosen:
        if (abs(p0.price - q0.price) <= tol and abs(p1.price - q1.price) <= tol):
            return True
        if (abs(p0.price - q1.price) <= tol and abs(p1.price - q0.price) <= tol):
            return True
    return False


def _chart_center(roi: dict) -> dict:
    x = (int(roi["x0"]) + int(roi["x1"])) / 2.0
    return {"pixel_x": round(x, 1), "left": "passado", "right": "futuro", "vertical": None}


def _seg_intersect(p1, p2, q1, q2, eps=1e-6):
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = q1
    x4, y4 = q2
    d1x, d1y = x2 - x1, y2 - y1
    d2x, d2y = x4 - x3, y4 - y3
    den = d1x * d2y - d1y * d2x
    if abs(den) < eps:
        return None
    rx, ry = x3 - x1, y3 - y1
    t = (rx * d2y - ry * d2x) / den
    u = (rx * d1y - ry * d1x) / den
    if -eps <= t <= 1.0 + eps and -eps <= u <= 1.0 + eps:
        return (x1 + t * d1x, y1 + t * d1y)
    return None


def _crossing_nodes(zm: dict) -> list:
    """Nos DxD/DxH/DxV (mesma semantica do zone_extractor.add_nodes)."""
    roi = zm.get("roi") or {}
    w = int((zm.get("image_size") or {}).get("w", DEF_W))
    h = int((zm.get("image_size") or {}).get("h", DEF_H))
    x0, y0 = float(roi.get("x0", 0)), float(roi.get("y0", 0))
    x1 = float(roi.get("x1", w - 1))
    y1 = float(roi.get("y1", h - 1))
    segs = []
    for hz in zm.get("horizontals", []):
        y = float(hz["pixel_y"])
        segs.append(("H", hz["id"], (x0, y), (x1, y)))
    for vt in zm.get("verticals", []):
        x = float(vt["pixel_x"])
        segs.append(("V", vt["id"], (x, y0), (x, y1)))
    for dg in zm.get("diagonals", []):
        p1 = (float(dg["from"]["x"]), float(dg["from"]["y"]))
        p2 = (float(dg["to"]["x"]), float(dg["to"]["y"]))
        segs.append(("D", dg["id"], p1, p2))

    ps = zm.get("price_scale") or {}
    a = ps.get("a")
    b = ps.get("b")
    ts = zm.get("time_scale") or {}
    has_time = bool(
        ts.get("start") and ts.get("end")
        and ts.get("x_left") is not None and ts.get("x_right") is not None
        and float(ts["x_right"]) != float(ts["x_left"])
    )
    if has_time:
        t_left = pd.Timestamp(ts["start"]).value
        t_right = pd.Timestamp(ts["end"]).value
        x_left = float(ts["x_left"])
        x_right = float(ts["x_right"])

    def _price(y: float):
        return None if a is None or b is None else round(float(a) * y + float(b), 3)

    def _time(x: float):
        if not has_time:
            return None
        frac = (float(x) - x_left) / (x_right - x_left)
        stamp = pd.Timestamp(int(t_left + frac * (t_right - t_left)))
        return stamp.tz_localize("UTC").isoformat().replace("+00:00", "Z")

    nodes = []
    for i in range(len(segs)):
        ki, idi, p1, p2 = segs[i]
        for j in range(i + 1, len(segs)):
            kj, idj, q1, q2 = segs[j]
            if ki != "D" and kj != "D":
                continue
            pt = _seg_intersect(p1, p2, q1, q2)
            if pt is None:
                continue
            if any((pt[0] - ox) ** 2 + (pt[1] - oy) ** 2 < 16.0
                   for ox, oy in ((n["pixel_x"], n["pixel_y"]) for n in nodes)):
                continue
            nodes.append({
                "id": f"N{len(nodes)}",
                "pixel_x": round(float(pt[0]), 1),
                "pixel_y": round(float(pt[1]), 1),
                "price": _price(pt[1]),
                "time": _time(pt[0]),
                "lines": [idi, idj],
                "kinds": [ki, kj],
            })
    return nodes


def build_auto_zonemap(
    df: pd.DataFrame,
    *,
    start: str | None = None,
    end: str | None = None,
    source_name: str = "<auto-extremos>",
    roi: dict | None = None,
    image_size: dict | None = None,
    min_touch_h: int = 2,
    min_touch_d: int = 2,
    max_h: int = 40,
    max_d: int = 12,
    min_sep_bars: int = 10,
    cluster_atr_mult: float = 0.25,
    touch_atr_mult: float = 0.35,
    progress=None,
) -> dict:
    """Constroi um zonemap v1 a partir de extremos da janela (causal)."""
    def _report(pct: float, stage: str) -> None:
        if progress is not None:
            progress(float(pct), stage)

    roi = dict(roi or DEF_ROI)
    image_size = dict(image_size or {"w": DEF_W, "h": DEF_H})
    w = _window(df, start, end)
    if len(w) < 30:
        raise ValueError(f"janela muito curta para auto_zonemap: {len(w)} barras")
    _report(10, "Janela M15 recortada")
    w = w.copy()
    w.index = _naive_index(w)

    atr14 = calc_atr(w, 14)
    atr_med = float(np.nanmedian(atr14.to_numpy(dtype=float)))
    if not math.isfinite(atr_med) or atr_med <= 0:
        atr_med = float((w["high"] - w["low"]).median())
    atr_med = max(atr_med, 1e-6)

    pivots = _collect_pivots(w)
    if not pivots:
        raise ValueError("nenhum pivot 2-2 encontrado na janela")
    _report(25, f"ATR14 e pivots 2-2 ({len(pivots)})")

    pmin = float(w["low"].min())
    pmax = float(w["high"].max())
    ps = _price_scale(pmin, pmax, roi)
    ts = _time_scale(pd.DatetimeIndex(w.index), roi)
    _report(40, "Escalas preço/tempo")

    horizontals = _build_horizontals(
        pivots, atr_med, roi, ps,
        min_touches=min_touch_h, cluster_atr_mult=cluster_atr_mult, max_lines=max_h,
    )
    _report(60, f"Horizontais ({len(horizontals)})")
    diagonals = _build_diagonals(
        pivots, atr_med, roi, ps, ts,
        min_sep_bars=min_sep_bars, min_touches=min_touch_d,
        touch_atr_mult=touch_atr_mult, max_lines=max_d,
    )
    _report(85, f"Diagonais ({len(diagonals)})")

    t_start = pd.Timestamp(w.index.min()).tz_localize("UTC").isoformat().replace("+00:00", "Z")
    t_end = pd.Timestamp(w.index.max()).tz_localize("UTC").isoformat().replace("+00:00", "Z")
    zm = {
        "$schema": SCHEMA,
        "version": 1,
        "source": source_name,
        "created_at": datetime.now(tz=timezone.utc).isoformat().replace("+00:00", "Z"),
        "image_size": {"w": int(image_size["w"]), "h": int(image_size["h"])},
        "roi": {k: int(roi[k]) for k in ("x0", "y0", "x1", "y1")},
        "chart_center": _chart_center(roi),
        "price_scale": ps,
        "time_range": {"start": t_start, "end": t_end},
        "time_scale": ts,
        "horizontals": horizontals,
        "verticals": [],
        "diagonals": diagonals,
        "zones": [],
        "validation": {
            "ref_levels_matched": 0,
            "ref_levels_total": 0,
            "match_rate": 0.0,
            "passed": True,
            "discarded_candidates": 0,
        },
        "nodes": [],
        "meta": {
            "generator": "auto_zonemap_extremos_v1",
            "window": {"start": t_start, "end": t_end},
            "pivot_count": len(pivots),
            "pivot_high": sum(1 for p in pivots if p.kind == "high"),
            "pivot_low": sum(1 for p in pivots if p.kind == "low"),
            "atr_median": round(atr_med, 6),
            "params": {
                "min_touch_h": min_touch_h,
                "min_touch_d": min_touch_d,
                "max_h": max_h,
                "max_d": max_d,
                "min_sep_bars": min_sep_bars,
                "cluster_atr_mult": cluster_atr_mult,
                "touch_atr_mult": touch_atr_mult,
            },
        },
    }
    zm["nodes"] = _crossing_nodes(zm)
    _report(95, f"Nós / interseções ({len(zm['nodes'])})")
    return zm


def _render_overlay_png(zm: dict, out_path: Path, *, bg_path: Path | None = None) -> Path:
    import cv2
    import numpy as np
    from VisionMap.python.zone_extractor import render_overlay

    sz = zm.get("image_size", {"w": DEF_W, "h": DEF_H})
    w, h = int(sz["w"]), int(sz["h"])
    if bg_path is not None:
        bg = cv2.imdecode(np.fromfile(str(bg_path), dtype=np.uint8), cv2.IMREAD_COLOR)
        if bg is None:
            raise ValueError(f"nao foi possivel ler imagem de fundo: {bg_path}")
        if bg.shape[1] != w or bg.shape[0] != h:
            bg = cv2.resize(bg, (w, h), interpolation=cv2.INTER_LINEAR)
        img = bg
    else:
        img = np.full((h, w, 3), 255, dtype=np.uint8)
        for y in range(0, img.shape[0], 50):
            cv2.line(img, (0, y), (img.shape[1] - 1, y), (235, 235, 235), 1)
        for x in range(0, img.shape[1], 50):
            cv2.line(img, (x, 0), (x, img.shape[0] - 1), (235, 235, 235), 1)
    out_img = render_overlay(zm, img)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(".png", out_img)
    if not ok:
        raise ValueError(f"nao foi possivel codificar overlay: {out_path}")
    buf.tofile(str(out_path))
    return out_path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Gera zonemap v1 a partir de extremos (causal, sem grid_auto)")
    ap.add_argument("--m15", default=None, help="CSV M15 (MT5) para gerar zonemap")
    ap.add_argument("--start", default=None, help="inicio da janela (YYYY-MM-DD)")
    ap.add_argument("--end", default=None, help="fim da janela (YYYY-MM-DD, causal)")
    ap.add_argument("--out", default=None, help="caminho do zonemap .json")
    ap.add_argument("--source-name", default=None)
    ap.add_argument("--min-touch-h", type=int, default=2)
    ap.add_argument("--min-touch-d", type=int, default=2)
    ap.add_argument("--max-h", type=int, default=40)
    ap.add_argument("--max-d", type=int, default=12)
    ap.add_argument("--min-sep-bars", type=int, default=10)
    ap.add_argument("--cluster-atr-mult", type=float, default=0.25)
    ap.add_argument("--touch-atr-mult", type=float, default=0.35)
    ap.add_argument("--overlay", default=None,
                    help="gera PNG de overlay do mapa (conferência visual)")
    ap.add_argument("--bg-image", default=None,
                    help="PNG de fundo (ex.: candles limpas) para desenhar o overlay por cima")
    ap.add_argument("--render", default=None,
                    help="renderiza overlay de um zonemap JSON existente (sem --m15)")
    args = ap.parse_args(argv)

    if args.render:
        zm = json.loads(Path(args.render).read_text(encoding="utf-8"))
        out_png = Path(args.overlay) if args.overlay else Path(args.render).with_suffix(".overlay.png")
        overlay_path = _render_overlay_png(zm, out_png, bg_path=Path(args.bg_image) if args.bg_image else None)
        print(f"overlay: {overlay_path} | H={len(zm.get('horizontals', []))} D={len(zm.get('diagonals', []))} N={len(zm.get('nodes', []))}")
        return 0

    if not args.m15 or not args.out:
        ap.error("--m15 e --out s?o obrigat?rios para gerar zonemap (ou use --render <zonemap.json>)")

    df = load_mt5_csv(args.m15)
    source = args.source_name or f"<auto:{Path(args.out).stem}>"
    zm = build_auto_zonemap(
        df, start=args.start, end=args.end, source_name=source,
        min_touch_h=args.min_touch_h, min_touch_d=args.min_touch_d,
        max_h=args.max_h, max_d=args.max_d,
        min_sep_bars=args.min_sep_bars,
        cluster_atr_mult=args.cluster_atr_mult,
        touch_atr_mult=args.touch_atr_mult,
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(zm, ensure_ascii=False, indent=2), encoding="utf-8")
    overlay_path = None
    if args.overlay:
        overlay_path = _render_overlay_png(zm, Path(args.overlay),
                                           bg_path=Path(args.bg_image) if args.bg_image else None)
    print(
        f"auto_zonemap: {out} | H={len(zm['horizontals'])} D={len(zm['diagonals'])} "
        f"N={len(zm['nodes'])} pivots={zm['meta']['pivot_count']} "
        f"janela={zm['time_range']['start']}..{zm['time_range']['end']}"
    )
    if overlay_path:
        print(f"overlay: {overlay_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
