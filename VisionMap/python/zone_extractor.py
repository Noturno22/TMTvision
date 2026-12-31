from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

try:
    from .axis_calibration import (
        ROI,
        ExtractConfig,
        PriceFit,
        detect_chart_roi,
        detect_horizontal_lines,
        detect_vertical_lines,
        fit_price_scale,
        fit_time_scale,
        imread_u,
        median_step,
    )
except ImportError:
    from axis_calibration import (
        ROI,
        ExtractConfig,
        PriceFit,
        detect_chart_roi,
        detect_horizontal_lines,
        detect_vertical_lines,
        fit_price_scale,
        fit_time_scale,
        imread_u,
        median_step,
    )

ROOT = Path(__file__).resolve().parents[2]
OVERLAY_DIR = Path(__file__).resolve().parents[1] / "output" / "overlays"
GANN_RATIOS = (0.25, 0.5, 1.0, 2.0, 4.0)


def _safe_stem(name: str) -> str:
    """Stem ASCII seguro para Windows (nomes de mapa podem ter bytes inválidos)."""
    stem = Path(name).stem
    safe = "".join(c if (c.isascii() and (c.isalnum() or c in "._-")) else "_"
                   for c in stem)
    return safe or "overlay"


def load_map_calibration(path):
    """`(ref_levels, time_anchors)` por mapa — dispatch D16 (default: principal)."""
    from VisionMap.python.ref_levels import map_calibration

    return map_calibration(path)


def load_map_roi(path):
    """`(x0, y0, x1, y1)` de override por mapa (D17), ou None."""
    from VisionMap.python.ref_levels import map_roi

    return map_roi(path)


def _angdiff(a, b):
    d = abs(a - b) % (2 * np.pi)
    return min(d, 2 * np.pi - d)


def merge_segments(segs, cfg: ExtractConfig):
    groups = []
    for s in sorted(segs, key=lambda s: -np.hypot(s[2] - s[0], s[3] - s[1])):
        x1, y1, x2, y2 = s
        ang = float(np.arctan2(y2 - y1, x2 - x1))
        placed = False
        for g in groups:
            if _angdiff(g["ang"], ang) > np.radians(cfg.merge_ang_tol_deg):
                continue
            origin = g["orig"]
            pts = np.array([[x1, y1], [x2, y2]], dtype=float) - origin
            if np.abs(pts @ g["n"]).max() > cfg.merge_perp_tol:
                continue
            proj = pts @ g["dir"]
            ivs = sorted(g["ivs"] + [(float(proj.min()), float(proj.max()))])
            merged = []
            for iv in ivs:
                if merged and iv[0] - merged[-1][1] <= cfg.merge_gap:
                    merged[-1] = (merged[-1][0], max(merged[-1][1], iv[1]))
                else:
                    merged.append(iv)
            g["ivs"] = merged
            g["nseg"] += 1
            placed = True
            break
        if not placed:
            d = np.array([x2 - x1, y2 - y1], dtype=float)
            length = float(np.linalg.norm(d))
            if length < 1:
                continue
            d /= length
            n = np.array([-d[1], d[0]])
            origin = np.array([x1, y1], dtype=float)
            proj = (np.array([[x1, y1], [x2, y2]], dtype=float) - origin) @ d
            groups.append(
                dict(ang=ang, dir=d, n=n, orig=origin,
                     ivs=[(float(proj.min()), float(proj.max()))], nseg=1)
            )
    return groups


def _clip_to_roi(p1, p2, w, h):
    x, y = float(p1[0]), float(p1[1])
    dx = float(p2[0] - p1[0])
    dy = float(p2[1] - p1[1])
    ts = [0.0, 1.0]
    for pv, qv in ((0 - x, dx), (w - 1 - x, dx), (0 - y, dy), (h - 1 - y, dy)):
        if abs(qv) < 1e-9:
            if pv < 0:
                return None
        else:
            t = pv / qv
            if 0 <= t <= 1:
                ts.append(t)
    if not ts:
        return None
    t0, t1 = min(ts), max(ts)
    return (x + t0 * dx, y + t0 * dy, x + t1 * dx, y + t1 * dy)


def line_quality(gray: np.ndarray, p1, p2, samples: int = 60):
    d = np.array([p2[0] - p1[0], p2[1] - p1[1]], dtype=float)
    length = float(np.linalg.norm(d))
    if length < 1:
        return 0.0, 0.0
    d /= length
    n = np.array([-d[1], d[0]])
    h, w = gray.shape[:2]
    open_count = 0
    drawn_count = 0
    for t in np.linspace(0, 1, samples):
        cx = p1[0] + (p2[0] - p1[0]) * t
        cy = p1[1] + (p2[1] - p1[1]) * t
        if not (2 <= cx < w - 2 and 2 <= cy < h - 2):
            continue
        bg = []
        for off in list(range(-8, -3)) + list(range(4, 9)):
            px = int(round(cx + n[0] * off))
            py = int(round(cy + n[1] * off))
            if 0 <= px < w and 0 <= py < h:
                bg.append(gray[py, px])
        if not bg:
            continue
        if float(np.mean(bg)) <= 170:
            continue
        open_count += 1
        vals = []
        for off in (-1, 0, 1):
            px = int(round(cx + n[0] * off))
            py = int(round(cy + n[1] * off))
            if 0 <= px < w and 0 <= py < h:
                vals.append(gray[py, px])
        if vals and min(vals) < 150:
            drawn_count += 1
    if open_count == 0:
        return 0.0, 0.0
    return drawn_count / open_count, open_count / samples


def detect_diagonals(gray: np.ndarray, roi, cfg: ExtractConfig, *,
                     h_step_px=None, v_step_px=None, progress=None,
                     gann_filter: bool = True):
    w, h = roi.width, roi.height
    patch = gray[roi.y0:roi.y1 + 1, roi.x0:roi.x1 + 1]
    binary = ((patch < cfg.line_dark_threshold).astype(np.uint8)) * 255
    raw = cv2.HoughLinesP(binary, 1, np.pi / 360, threshold=cfg.hough_threshold,
                          minLineLength=cfg.hough_min_len, maxLineGap=cfg.hough_max_gap)
    segs = [tuple(map(int, r)) for r in raw.reshape(-1, 4)] if raw is not None else []
    groups = merge_segments(segs, cfg)
    step = max(1, len(groups) // 20)
    out = []
    for idx, g in enumerate(groups):
        if progress is not None and (idx % step == 0 or idx == len(groups) - 1):
            progress(idx / max(1, len(groups)))
        origin = g["orig"]
        d = g["dir"]
        lo = min(a for a, _ in g["ivs"])
        hi = max(b for _, b in g["ivs"])
        p1 = origin + d * lo
        p2 = origin + d * hi
        if np.hypot(*(p2 - p1)) < cfg.hough_min_len:
            continue
        if p2[0] == p1[0]:
            continue
        slope = float((p2[1] - p1[1]) / (p2[0] - p1[0]))
        if abs(slope) < 0.02 or abs(slope) > 50:
            continue
        clipped = _clip_to_roi(p1, p2, w, h)
        if clipped is None:
            continue
        support = float(np.hypot(p2[0] - p1[0], p2[1] - p1[1]))
        expected = float(np.hypot(clipped[2] - clipped[0], clipped[3] - clipped[1]))
        if support < cfg.min_diag_coverage * expected:
            continue
        abs_p1 = (clipped[0] + roi.x0, clipped[1] + roi.y0)
        abs_p2 = (clipped[2] + roi.x0, clipped[3] + roi.y0)
        drawn_frac, open_frac = line_quality(gray, abs_p1, abs_p2)
        if open_frac < cfg.min_open_frac or drawn_frac < cfg.min_drawn_frac:
            continue
        out.append(
            dict(
                **{"from": {"x": round(abs_p1[0], 1), "y": round(abs_p1[1], 1)},
                   "to": {"x": round(abs_p2[0], 1), "y": round(abs_p2[1], 1)}},
                pixel_slope=slope,
                support_px=int(round(support)),
                expected_px=int(round(expected)),
                drawn_frac=round(drawn_frac, 3),
                open_frac=round(open_frac, 3),
                anchor="top" if slope > 0 else "bot",
            )
        )
    scale = None
    # gann_filter=False = modo B2 (decisão do usuário 2026-12-31): a escala
    # Gann é obtida mesmo sem os DOIS steps (prior = v/h quando existe,
    # senão endpoint_gann_scale, senão None) e as linhas não-Gann NÃO são
    # descartadas — entram com ratio_estimated=true. Com o filtro ligado
    # (default), gate e comportamento são idênticos aos antigos (exige
    # h_step_px AND v_step_px; ver HANDOFF-DH-ANGLE-REEXTRACT-20261231 §3).
    if out and (not gann_filter or (h_step_px and v_step_px)):
        slopes = [d["pixel_slope"] for d in out]
        prior = v_step_px / h_step_px if (h_step_px and v_step_px) else None
        ep = endpoint_gann_scale(out)
        if prior is None:
            prior = ep
        elif ep and _gann_snap_count(slopes, ep) >= _gann_snap_count(slopes, prior) + 2:
            prior = ep
        scale = consensus_gann_scale(slopes, prior)
        if scale and gann_filter:
            out = [d for d in out
                   if not snap_gann_ratio(abs(d["pixel_slope"]) * scale)[1]]
    for d in out:
        d["gann_scale"] = scale
    out.sort(key=lambda d: (d["pixel_slope"], d["from"]["x"]))
    if progress is not None:
        progress(1.0)
    return out


def detect_pink_zones(img: np.ndarray, roi, cfg: ExtractConfig):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    (h_lo, h_hi), (s_lo, s_hi), (v_lo, v_hi) = cfg.pink_hsv
    mask = (
        (((hsv[:, :, 0].astype(int) <= h_hi) & (hsv[:, :, 0].astype(int) >= h_lo))
         | (hsv[:, :, 0].astype(int) >= 165))
        & (hsv[:, :, 1].astype(int) >= s_lo)
        & (hsv[:, :, 1].astype(int) <= s_hi)
        & (hsv[:, :, 2].astype(int) >= v_lo)
    ).astype(np.uint8)
    mask[: roi.y0, :] = 0
    mask[roi.y1 + 1:, :] = 0
    mask[:, : roi.x0] = 0
    mask[:, roi.x1 + 1:] = 0
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    boxes = []
    for i in range(1, n):
        x, y, bw, bh, area = (int(v) for v in stats[i])
        if area < cfg.zone_min_area:
            continue
        boxes.append([x, y, bw, bh, area])
    boxes.sort(key=lambda b: b[0])
    merged = []
    for b in boxes:
        if merged and b[0] <= merged[-1][0] + merged[-1][2] + 8:
            cur = merged[-1]
            x2 = max(cur[0] + cur[2], b[0] + b[2])
            y2 = max(cur[1] + cur[3], b[1] + b[3])
            cur[0] = min(cur[0], b[0])
            cur[1] = min(cur[1], b[1])
            cur[2] = x2 - cur[0]
            cur[3] = y2 - cur[1]
            cur[4] += b[4]
        else:
            merged.append(list(b))
    zones = []
    for x, y, bw, bh, area in merged:
        if bh < cfg.zone_min_height_frac * roi.height:
            continue
        if bw > cfg.zone_max_width_frac * roi.width:
            if not (bh >= cfg.zone_tall_height_frac * roi.height
                    and bw <= cfg.zone_max_width_frac_tall * roi.width):
                continue
        zones.append(
            dict(x1=x, x2=x + bw, y1=y, y2=y + bh,
                 width=bw, height=bh, color="pink", area=area)
        )
    return zones


def snap_gann_ratio(raw_ratio: float):
    best = min(GANN_RATIOS, key=lambda r: abs(r - raw_ratio) / r)
    if abs(best - raw_ratio) / best <= 0.20:
        return best, False
    return raw_ratio, True


def _gann_snap_count(slopes, scale):
    if not scale:
        return -1
    return sum(1 for m in slopes if not snap_gann_ratio(abs(float(m)) * scale)[1])


def _cluster(vals, tol=8.0):
    vals = sorted(float(v) for v in vals)
    if not vals:
        return []
    groups = [[vals[0]]]
    for v in vals[1:]:
        if v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [sum(g) / len(g) for g in groups]


def _node_step(nodes, tol=8.0):
    """Passo do lattice formado pelos nós; None se irregular/fino demais."""
    nodes = sorted(nodes)
    if len(nodes) < 3:
        return None
    gaps = [b - a for a, b in zip(nodes, nodes[1:]) if b - a > tol]
    if len(gaps) < 2:
        return None
    modal = None
    for g in gaps:
        grp = [x for x in gaps if abs(x - g) <= max(2.0, 0.08 * g)]
        if modal is None or len(grp) > len(modal):
            modal = grp
    if len(modal) * 2 < len(gaps):
        return None
    cands = set(gaps)
    cands.add(float(np.median(modal)))
    for g in tuple(cands):
        for k in (2, 3, 4):
            cands.add(g / k)
    min_step = 2.5 * tol
    for s in sorted(cands, reverse=True):
        if s < min_step:
            continue
        hits = max(
            sum(1 for n in nodes
                if min(abs((n - o) % s), s - abs((n - o) % s)) <= tol)
            for o in nodes
        )
        if hits >= 0.8 * len(nodes):
            return s
    return None


def endpoint_gann_scale(candidates, tol=8.0):
    """Escala v/h medida nos nós onde as diagonais terminam.

    As pontas das diagonais caem nos nós do grid; a razão entre o passo em x
    e em y recupera a escala mesmo quando os eixos estão contaminados por
    linhas de preço. None quando os nós não formam lattice regular.
    """
    xs, ys = [], []
    for c in candidates:
        xs += [c["from"]["x"], c["to"]["x"]]
        ys += [c["from"]["y"], c["to"]["y"]]
    sx = _node_step(_cluster(xs, tol), tol)
    sy = _node_step(_cluster(ys, tol), tol)
    if not sx or not sy:
        return None
    return sx / sy


def consensus_gann_scale(slopes, prior=None):
    """Escala v/h que faz o máximo de candidatos snapar nas razões Gann.

    O prior (escala dos eixos ou dos nós das diagonais) é o padrão; só é
    substituído quando outro valor explica claramente mais candidatos
    (margem >= 2), para não trocar de escala por causa de um encaixe à toa.
    """
    mags = [abs(float(m)) for m in slopes if m]
    if not mags:
        return prior
    need = max(2, (len(mags) + 1) // 2)

    def count(s):
        return sum(1 for m in mags if not snap_gann_ratio(m * s)[1])

    def dist(s):
        return 0.0 if not prior else abs(float(np.log(s / prior)))

    cnt_prior = count(prior) if prior else -1
    best_scale, best_cnt, best_d = prior, cnt_prior, 0.0
    for m in mags:
        for r in GANN_RATIOS:
            s = r / m
            cnt = count(s)
            d = dist(s)
            if cnt > best_cnt or (cnt == best_cnt and d < best_d):
                best_scale, best_cnt, best_d = s, cnt, d
    if best_scale is not prior and (best_cnt < need or best_cnt < cnt_prior + 2):
        return prior
    return best_scale


def extract_zones(
    source,
    *,
    ref_levels=None,
    price_scale=None,
    time_anchors=None,
    time_anchors_bar_shift: int | None = None,
    bar_seconds: int = 900,
    cfg: ExtractConfig | None = None,
    progress=None,
    map_name=None,
    gann_filter: bool = True,
) -> dict:
    """Extrai zonemap v1; `progress(pct, stage)` opcional reporta fases reais.

    `map_name` = nome original do mapa p/ dispatch do ROI override
    (`load_map_roi`). A API salva o arquivo com `_safe_stem` (ASCII +
    truncado em 40 chars) e esse path perde a needle do mapa; sem
    `map_name`, quando `source` é array o override não é consultado.

    `time_anchors_bar_shift` = offset índice imagem↔CSV (S3.4); None =
    deriva do dispatch do ref_levels pelo mesmo nome da calibração.

    `gann_filter=False` = modo B2 (decisão 2026-12-31): escala Gann
    calculada mesmo sem os dois steps e linhas não-Gann mantidas
    (`ratio_estimated=true`); ver `detect_diagonals`.
    """
    def _report(pct: float, stage: str) -> None:
        if progress is not None:
            progress(float(pct), stage)

    cfg = cfg or ExtractConfig()
    _report(5, "Carregando imagem")
    if isinstance(source, (str, Path)):
        img = imread_u(source)
        source_name = str(source)
    else:
        img = source
        source_name = "<array>"
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = img.shape[:2]
    _report(12, "Detectando ROI")
    roi = detect_chart_roi(gray, cfg)
    roi_key = map_name if map_name is not None else (
        source if isinstance(source, (str, Path)) else None)
    if roi_key is not None:
        override = load_map_roi(roi_key)
        if override is not None:
            # clamp nos limites da imagem: o override é medido na imagem
            # original (ex.: 1319x703) mas a upload pode trazer outra com
            # o mesmo nome (sintético/redimensionado) — sem clamp o roi
            # estoura o índice do gray (index 600 of size 600 -> 500).
            ox0, oy0, ox1, oy1 = (int(v) for v in override)
            cx0, cx1 = max(0, min(ox0, w - 1)), max(0, min(ox1, w - 1))
            cy0, cy1 = max(0, min(oy0, h - 1)), max(0, min(oy1, h - 1))
            if cx0 > cx1:
                cx0, cx1 = cx1, cx0
            if cy0 > cy1:
                cy0, cy1 = cy1, cy0
            roi = ROI(cx0, cy0, cx1, cy1)

    _report(22, "Linhas horizontais")
    h_lines = detect_horizontal_lines(gray, roi, cfg)
    _report(32, "Linhas verticais")
    v_lines = detect_vertical_lines(gray, roi, cfg)
    _report(42, "Calibrando escalas")

    price_fit = None
    if price_scale is not None:
        pmax, pmin = float(price_scale[0]), float(price_scale[1])
        a = (pmin - pmax) / max(1, roi.height - 1)
        b = pmax - a * roi.y0
        price_fit = PriceFit(a, b, [], {}, 0.0)
        if ref_levels:
            price_fit.price_step = float(np.median(np.abs(np.diff(sorted(ref_levels)))))
    elif ref_levels:
        price_fit = fit_price_scale([y for y, _ in h_lines], ref_levels)

    time_fit = fit_time_scale(time_anchors)

    # offset índice (S3.4): caller pode forçar; senão deriva do dispatch do
    # ref_levels pelo MESMO nome usado na calibração (roi_key) — API usa
    # `source_name or image_path` nos dois, CLI usa o path nos dois.
    if time_anchors_bar_shift is not None:
        _time_shift = int(time_anchors_bar_shift)
    elif time_anchors and roi_key is not None:
        from VisionMap.python.ref_levels import map_bar_shift

        _time_shift = map_bar_shift(roi_key)
    else:
        _time_shift = 0

    h_step_px = median_step([y for y, _ in h_lines])
    v_step_px = median_step([x for x, _ in v_lines])

    horizontals = []
    discarded = 0
    for idx, (y, support) in enumerate(h_lines):
        if support < cfg.min_support_frac * roi.width:
            discarded += 1
            continue
        price = price_fit.to_price(y) if price_fit else None
        if price_fit and ref_levels:
            if min(abs(price - r) for r in ref_levels) > 0.5 * price_fit.price_step:
                discarded += 1
                continue
        horizontals.append(
            dict(id=f"H{idx}", price=None if price is None else round(price, 3),
                 pixel_y=round(y, 1), support_px=int(support),
                 confidence=round(min(1.0, support / roi.width), 3))
        )

    verticals = []
    for idx, (x, support) in enumerate(v_lines):
        if support < cfg.min_support_frac * roi.height:
            discarded += 1
            continue
        ts = None
        if time_fit:
            ts = datetime.fromtimestamp(time_fit.to_timestamp(x), tz=timezone.utc)
        verticals.append(
            dict(id=f"V{idx}", time=None if ts is None else ts.isoformat().replace("+00:00", "Z"),
                 pixel_x=round(x, 1), support_px=int(support),
                 confidence=round(min(1.0, support / roi.height), 3))
        )

    diagonals = []
    for idx, d in enumerate(detect_diagonals(
            gray, roi, cfg, h_step_px=h_step_px, v_step_px=v_step_px,
            gann_filter=gann_filter,
            progress=(lambda f: _report(48 + 37 * f, "Detectando diagonais (Gann ±20%)"))
            if progress is not None else None)):
        ratio = None
        estimated = True
        scale = d.get("gann_scale")
        if scale:
            ratio, estimated = snap_gann_ratio(abs(d["pixel_slope"]) * scale)
        angle = None if ratio is None else round(
            float(np.degrees(np.arctan(ratio))) * (1 if d["pixel_slope"] > 0 else -1), 2)
        diagonals.append(
            dict(id=f"D{idx}", anchor=d["anchor"], anchor_point=d["from"],
                 **{"from": d["from"], "to": d["to"]},
                 ratio=None if ratio is None else round(float(ratio), 4),
                 ratio_estimated=estimated, angle_deg=angle,
                 support_px=d["support_px"], confidence=round(d["drawn_frac"], 3))
        )

    _report(90, "Zonas de tempo")
    zones = []
    for idx, z in enumerate(detect_pink_zones(img, roi, cfg)):
        t0 = t1 = None
        if time_fit:
            t0 = datetime.fromtimestamp(time_fit.to_timestamp(z["x1"]), tz=timezone.utc)
            t1 = datetime.fromtimestamp(time_fit.to_timestamp(z["x2"]), tz=timezone.utc)
        zones.append(
            dict(id=f"Z{idx}", kind="time_band", x1=z["x1"], x2=z["x2"], color=z["color"],
                 time_start=None if t0 is None else t0.isoformat().replace("+00:00", "Z"),
                 time_end=None if t1 is None else t1.isoformat().replace("+00:00", "Z"))
        )

    matched = 0
    match_rate = 0.0
    if price_fit and ref_levels:
        matched = len(price_fit.matched_refs)
        match_rate = matched / len(ref_levels)
    passed = bool(horizontals) and (not ref_levels or match_rate >= cfg.ref_match_rate)

    time_range = None
    time_scale = None
    if time_fit:
        t_a = datetime.fromtimestamp(time_fit.to_timestamp(roi.x0), tz=timezone.utc)
        t_b = datetime.fromtimestamp(time_fit.to_timestamp(roi.x1), tz=timezone.utc)
        time_range = {"start": t_a.isoformat().replace("+00:00", "Z"),
                      "end": t_b.isoformat().replace("+00:00", "Z")}
        span_sec = (t_b - t_a).total_seconds()
        step_sec = None
        if v_step_px and roi.width > 1:
            step_sec = round(v_step_px / (roi.width - 1) * span_sec / max(1, bar_seconds), 4)
        time_scale = {"start": time_range["start"], "end": time_range["end"],
                      "x_left": roi.x0, "x_right": roi.x1,
                      "step_px": None if v_step_px is None else round(v_step_px, 2),
                      "step_bars": step_sec}

    price_scale_out = None
    if price_fit:
        price_scale_out = {
            "min": round(price_fit.to_price(roi.y1), 4),
            "max": round(price_fit.to_price(roi.y0), 4),
            "step": None if not price_fit.price_step else round(price_fit.price_step, 4),
            "y_top": roi.y0, "y_bottom": roi.y1,
            "a": round(price_fit.a, 6), "b": round(price_fit.b, 4),
        }

    out = {
        "$schema": "visionmap.zonemap.v1",
        "version": 1,
        "source": source_name,
        "created_at": datetime.now(tz=timezone.utc).isoformat().replace("+00:00", "Z"),
        "image_size": {"w": w, "h": h},
        "roi": {"x0": roi.x0, "y0": roi.y0, "x1": roi.x1, "y1": roi.y1},
        "chart_center": _chart_center(diagonals, verticals, roi),
        "price_scale": price_scale_out,
        "time_range": time_range,
        "time_scale": time_scale,
        # âncoras brutas do fit de tempo (D2 do §8.10): o consumidor pode
        # refazer o eixo no ÍNDICE de barra (fit wall-clock atravessa o fim
        # de semana e erra horas — §8.8). None quando não há calibração.
        "time_anchors": (
            None if not time_anchors
            else [[float(px), str(ts)] for px, ts in time_anchors]
        ),
        # offset índice rótulo-imagem ↔ vela CSV (S3.4 do handoff
        # TOUCH-AUDIT-GRANDE-M15): consumidor soma à posição das âncoras
        # no fit x↔barra. Só persiste junto de `time_anchors` (sem
        # calibração não há o que deslocar); ausente = 0 (JSON antigo).
        **({"time_anchors_bar_shift": int(_time_shift)} if time_anchors else {}),
        "horizontals": horizontals,
        "verticals": verticals,
        "diagonals": diagonals,
        "zones": zones,
        "validation": {
            "ref_levels_matched": matched,
            "ref_levels_total": len(ref_levels) if ref_levels else 0,
            "match_rate": round(match_rate, 4),
            "passed": passed,
            "discarded_candidates": discarded,
        },
    }
    _report(96, "Nós / interseções")
    result = add_nodes(out)
    _report(99, "Zonemap pronto")
    return result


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


def _chart_center(diagonals: list, verticals: list, roi) -> dict:
    """Centro do gráfico (PASSADO|FUTURO) = cruzamento das diagonais
    principais (o X do quadrado), não o meio do ROI.

    O par é a mais longa de cada inclinação; se o cruzamento cair sobre
    uma vertical do grid (<= 8 px), adota a linha dela e registra o id
    (ex.: V8 no big view). Sem par utilizável, cai no meio do ROI.
    """
    pos = neg = None
    for d in diagonals:
        a, b = d["from"], d["to"]
        dx = float(b["x"]) - float(a["x"])
        dy = float(b["y"]) - float(a["y"])
        if abs(dx) < 1e-9 or abs(dy) < 1e-9:
            continue
        length = float(np.hypot(dx, dy))
        if dy * dx > 0:
            if pos is None or length > pos[0]:
                pos = (length, d)
        elif neg is None or length > neg[0]:
            neg = (length, d)
    x = vertical = None
    if pos and neg:
        pt = _seg_intersect(
            (float(pos[1]["from"]["x"]), float(pos[1]["from"]["y"])),
            (float(pos[1]["to"]["x"]), float(pos[1]["to"]["y"])),
            (float(neg[1]["from"]["x"]), float(neg[1]["from"]["y"])),
            (float(neg[1]["to"]["x"]), float(neg[1]["to"]["y"])),
        )
        if pt is not None:
            x = float(pt[0])
            near = min(verticals, key=lambda v: abs(float(v["pixel_x"]) - x),
                       default=None)
            if near is not None and abs(float(near["pixel_x"]) - x) <= 8.0:
                x = float(near["pixel_x"])
                vertical = near["id"]
    if x is None:
        x, vertical = (roi.x0 + roi.x1) / 2.0, None
    return {"pixel_x": round(x, 1), "left": "passado", "right": "futuro",
            "vertical": vertical}


def _crossing_nodes(zm: dict, roi: dict) -> list:
    """Nós (interseções) envolvendo ao menos 1 diagonal (DxD, DxH, DxV).

    HxV (nós do grid) fica de fora por decisão: só importa onde a diagonal
    cruza. Pontos duplicados (mesmo nó, pares diferentes) sao dedupados
    com raio 4 px. Cada nó guarda os ids/kinds das linhas que se cruzam e,
    quando há calibração, o preço e o tempo do ponto.
    """
    x0, y0 = float(roi.get("x0", 0)), float(roi.get("y0", 0))
    x1, y1 = float(roi.get("x1", zm.get("image_size", {}).get("w", 0) - 1)), \
        float(roi.get("y1", zm.get("image_size", {}).get("h", 0) - 1))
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
        stamp = pd.Timestamp(t_left + frac * (t_right - t_left))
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
            if any((pt[0] - a_) ** 2 + (pt[1] - b_) ** 2 < 16.0
                   for a_, b_ in ((n["pixel_x"], n["pixel_y"]) for n in nodes)):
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


def _crossings(zm: dict, roi: dict) -> list:
    """Pontos (x, y) dos nós — mantido p/ o overlay (render_overlay)."""
    return [(n["pixel_x"], n["pixel_y"]) for n in _crossing_nodes(zm, roi)]


def add_nodes(zm: dict) -> dict:
    """(Re)calcula `zm["nodes"]` a partir das linhas já extraídas.

    Usado pelo `extract_zones` e pelo backfill `--add-nodes` de mapas
    existentes (só precisa do próprio JSON: linhas + price/time_scale).
    """
    zm["nodes"] = _crossing_nodes(zm, zm.get("roi") or {})
    return zm



def _crossing_levels(zm: dict, pts, tol: float = 4.0):
    """Niveis (y, x) novos das intersecoes: descarta os ja cobertos por
    uma H/V existente (linha verde/azul la esta) e deduplica entre si
    com tolerancia `tol` px."""
    h_ys = [float(hz["pixel_y"]) for hz in zm.get("horizontals", [])]
    v_xs = [float(vt["pixel_x"]) for vt in zm.get("verticals", [])]
    ys, xs = [], []
    for x, y in pts:
        if not any(abs(y - a) <= tol for a in h_ys + ys):
            ys.append(y)
        if not any(abs(x - a) <= tol for a in v_xs + xs):
            xs.append(x)
    return ys, xs


def render_overlay(zm: dict, img: np.ndarray) -> np.ndarray:
    out = img.copy()
    h, w = out.shape[:2]
    roi = zm.get("roi") or {}
    x0 = int(roi.get("x0", 0))
    y0 = int(roi.get("y0", 0))
    x1 = int(roi.get("x1", w - 1))
    y1 = int(roi.get("y1", h - 1))

    def _text(tx, ty, label, color):
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.4, 1)
        tx = int(min(max(2, tx), max(2, w - tw - 4)))
        ty = int(min(max(th + 4, ty), h - 4))
        cv2.rectangle(out, (tx - 3, ty - th - 3), (tx + tw + 3, ty + 3), (0, 0, 0), -1)
        cv2.putText(out, label, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1, cv2.LINE_AA)

    cv2.rectangle(out, (x0, y0), (x1, y1), (128, 128, 128), 1, cv2.LINE_AA)

    for hz in zm.get("horizontals", []):
        y = int(round(hz["pixel_y"]))
        cv2.line(out, (x0, y), (x1, y), (0, 200, 0), 1, cv2.LINE_AA)
        _text(x0 + 6, y - 5, hz["id"], (0, 200, 0))

    for vt in zm.get("verticals", []):
        x = int(round(vt["pixel_x"]))
        cv2.line(out, (x, y0), (x, y1), (255, 160, 0), 1, cv2.LINE_AA)
        _text(x + 5, y0 + 16, vt["id"], (255, 160, 0))

    for dg in zm.get("diagonals", []):
        p1 = (int(round(dg["from"]["x"])), int(round(dg["from"]["y"])))
        p2 = (int(round(dg["to"]["x"])), int(round(dg["to"]["y"])))
        cv2.line(out, p1, p2, (0, 0, 255), 2, cv2.LINE_AA)
        cv2.circle(out, p1, 4, (0, 0, 255), -1, cv2.LINE_AA)
        ox, oy = dg.get("label_offset") or (7, 18)
        _text(p1[0] + int(ox), p1[1] + int(oy),
              f"{dg['id']} r={dg.get('ratio')}", (0, 0, 255))

    for zn in zm.get("zones", []):
        zx1, zx2 = int(zn["x1"]), int(zn["x2"])
        zy1, zy2 = int(zn.get("y1", y0)), int(zn.get("y2", y1))
        patch = out[zy1:zy2, zx1:zx2]
        if patch.size:
            fill = np.full_like(patch, (0, 140, 255))
            out[zy1:zy2, zx1:zx2] = cv2.addWeighted(patch, 0.55, fill, 0.45, 0)
        cv2.rectangle(out, (zx1, zy1), (zx2, zy2), (0, 140, 255), 2, cv2.LINE_AA)
        _text(zx1 + 5, zy1 + 18, zn["id"], (0, 140, 255))

    pts = _crossings(zm, roi)
    ys, xs = _crossing_levels(zm, pts)
    for ly in ys:
        cv2.line(out, (x0, int(round(ly))), (x1, int(round(ly))),
                 (255, 0, 255), 1, cv2.LINE_AA)
    for lx in xs:
        cv2.line(out, (int(round(lx)), y0), (int(round(lx)), y1),
                 (255, 0, 255), 1, cv2.LINE_AA)
    for cx, cy in pts:
        cv2.circle(out, (int(round(cx)), int(round(cy))), 2,
                   (255, 0, 255), -1, cv2.LINE_AA)

    cc = zm.get("chart_center") or {}
    mid = float(cc.get("pixel_x", (x0 + x1) / 2.0))
    cv2.line(out, (int(round(mid)), y0), (int(round(mid)), y1),
             (0, 255, 255), 2, cv2.LINE_AA)
    (twl, _), _ = cv2.getTextSize("PASSADO", cv2.FONT_HERSHEY_SIMPLEX, 0.4, 1)
    _text(mid - twl - 10, y0 + 34, "PASSADO", (0, 255, 255))
    _text(mid + 10, y0 + 34, "FUTURO", (0, 255, 255))

    v = zm.get("validation", {})
    summary = (f"H={len(zm.get('horizontals', []))} "
               f"V={len(zm.get('verticals', []))} "
               f"D={len(zm.get('diagonals', []))} "
               f"Z={len(zm.get('zones', []))} "
               f"REF {v.get('ref_levels_matched', 0)}/{v.get('ref_levels_total', 0)} "
               f"passed={v.get('passed')}")
    (tw, th), _ = cv2.getTextSize(summary, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
    cv2.rectangle(out, (4, 4), (tw + 12, th + 14), (0, 0, 0), -1)
    cv2.putText(out, summary, (10, th + 11), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                (255, 255, 255), 1, cv2.LINE_AA)
    return out


def write_overlay(zm: dict, img: np.ndarray, path) -> Path:
    out = render_overlay(zm, img)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(".png", out)
    if not ok:
        raise ValueError(f"nao foi possivel codificar o overlay: {path}")
    buf.tofile(str(path))
    return path


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("image", nargs="?",
                        default=str(ROOT / "magic" / "mapa até 21 dez.png"))
    parser.add_argument("--out", default=None)
    parser.add_argument(
        "--add-nodes", metavar="ZONEMAP", default=None,
        help="(re)calcula nodes[] de um zonemap JSON existente e sai")
    parser.add_argument(
        "--no-gann-filter", action="store_true",
        help="modo B2: popula angle_deg sem descartar diagonais não-Gann")
    args = parser.parse_args(argv)
    sys.path.insert(0, str(ROOT / "PythonAI"))
    if args.add_nodes:
        path = Path(args.add_nodes)
        zm = json.loads(path.read_text(encoding="utf-8"))
        add_nodes(zm)
        path.write_text(
            json.dumps(zm, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"nodes: {len(zm['nodes'])} em {path}", file=sys.stderr)
        return 0
    ref_levels, time_anchors = load_map_calibration(args.image)

    zm = extract_zones(
        args.image,
        ref_levels=ref_levels,
        time_anchors=time_anchors,
        gann_filter=not args.no_gann_filter,
    )
    try:
        overlay_path = write_overlay(
            zm, imread_u(args.image),
            OVERLAY_DIR / f"{_safe_stem(args.image)}.overlay.png")
    except (OSError, ValueError) as exc:
        overlay_path = None
        print(f"overlay pulado: {exc}", file=sys.stderr)
    text = json.dumps(zm, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        print(text)
    v = zm["validation"]
    print(
        f"\nREF {v['ref_levels_matched']}/{v['ref_levels_total']} "
        f"rate={v['match_rate']} passed={v['passed']} "
        f"H={len(zm['horizontals'])} V={len(zm['verticals'])} "
        f"D={len(zm['diagonals'])} Z={len(zm['zones'])} "
        f"discarded={v['discarded_candidates']}",
        file=sys.stderr,
    )
    print(f"overlay: {overlay_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
