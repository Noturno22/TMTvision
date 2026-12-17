from __future__ import annotations

import argparse
import importlib.util
import itertools
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
GANN_RATIOS = (0.25, 0.5, 1.0, 2.0, 4.0)


def load_ref_levels():
    spec = importlib.util.spec_from_file_location(
        "visionmap_ref_levels", ROOT / "PythonAI" / "tests" / "test_gann_map.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.REF_LEVELS


def imread_u(path):
    data = np.fromfile(str(path), dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"nao foi possivel ler a imagem: {path}")
    return img


@dataclass(frozen=True)
class ROI:
    x0: int
    y0: int
    x1: int
    y1: int

    @property
    def width(self) -> int:
        return self.x1 - self.x0 + 1

    @property
    def height(self) -> int:
        return self.y1 - self.y0 + 1


@dataclass
class ExtractConfig:
    dark_threshold: int = 180
    line_dark_threshold: int = 150
    min_support_frac: float = 0.5
    line_contrast: float = 0.2
    row_group_gap: int = 3
    border_col_density: float = 0.7
    border_col_clear: float = 0.3
    axis_band_min_rows: int = 8
    axis_band_density: float = 0.5
    hough_threshold: int = 90
    hough_min_len: int = 110
    hough_max_gap: int = 15
    merge_ang_tol_deg: float = 2.5
    merge_perp_tol: float = 6.0
    merge_gap: float = 40.0
    min_diag_coverage: float = 0.3
    min_open_frac: float = 0.3
    min_drawn_frac: float = 0.6
    pink_hsv: tuple = ((0, 10), (8, 120), (180, 255))
    zone_min_area: int = 400
    zone_min_height_frac: float = 0.3
    zone_max_width_frac: float = 0.10
    zone_max_width_frac_tall: float = 0.20
    zone_tall_height_frac: float = 0.8
    ref_match_rate: float = 0.7


def detect_chart_roi(gray: np.ndarray, cfg: ExtractConfig) -> ROI:
    h, w = gray.shape[:2]
    th = cfg.dark_threshold

    def col_den(x: int) -> float:
        return float((gray[:, x] < th).mean())

    def row_den(y: int, x0: int, x1: int) -> float:
        return float((gray[y, x0:x1 + 1] < th).mean())

    x_right = None
    for x in range(w - 1, 0, -1):
        if col_den(x) > cfg.border_col_clear + 0.4:
            if all(col_den(min(w - 1, x + i)) < cfg.border_col_clear for i in (3, 4, 5, 6)):
                x_right = x
                break
    if x_right is None:
        x1 = w - 1
    else:
        start = x_right
        while start > 0 and col_den(start - 1) > cfg.border_col_clear + 0.4:
            start -= 1
        x1 = start - 1
    x0 = 1 if col_den(0) > cfg.border_col_clear + 0.4 else 0

    band_start = None
    y = int(0.6 * h)
    while y < h:
        if row_den(y, x0, x1) >= cfg.axis_band_density:
            s = y
            while y < h and row_den(y, x0, x1) >= cfg.axis_band_density:
                y += 1
            if y - s >= cfg.axis_band_min_rows:
                band_start = s if band_start is None else max(band_start, s)
        else:
            y += 1
    y1 = band_start - 1 if band_start is not None else h - 1
    y0 = 1 if row_den(0, x0, x1) > cfg.border_col_clear + 0.4 else 0
    return ROI(x0, y0, x1, max(y0, y1))


def _group(values, support, gap):
    groups = []
    for v, s in values:
        if groups and v - groups[-1][-1][0] <= gap:
            groups[-1].append((v, s))
        else:
            groups.append([(v, s)])
    out = []
    for g in groups:
        total = sum(s for _, s in g)
        center = sum(v * s for v, s in g) / total
        out.append((float(center), int(max(s for _, s in g))))
    return out


def detect_horizontal_lines(gray: np.ndarray, roi: ROI, cfg: ExtractConfig):
    th = cfg.dark_threshold
    rows = []
    for y in range(roi.y0, roi.y1 + 1):
        strip = gray[y, roi.x0:roi.x1 + 1]
        dark = strip < th
        den = float(dark.mean())
        if den < cfg.min_support_frac:
            continue
        nb = max(
            float((gray[max(0, y - 3), roi.x0:roi.x1 + 1] < th).mean()),
            float((gray[min(gray.shape[0] - 1, y + 3), roi.x0:roi.x1 + 1] < th).mean()),
        )
        if den - nb < cfg.line_contrast:
            continue
        rows.append((y, int(dark.sum())))
    return _group(rows, None, cfg.row_group_gap)


def detect_vertical_lines(gray: np.ndarray, roi: ROI, cfg: ExtractConfig):
    th = cfg.dark_threshold
    cols = []
    for x in range(roi.x0, roi.x1 + 1):
        strip = gray[roi.y0:roi.y1 + 1, x]
        dark = strip < th
        den = float(dark.mean())
        if den < cfg.min_support_frac:
            continue
        nb = max(
            float((gray[roi.y0:roi.y1 + 1, max(0, x - 3)] < th).mean()),
            float((gray[roi.y0:roi.y1 + 1, min(gray.shape[1] - 1, x + 3)] < th).mean()),
        )
        if den - nb < cfg.line_contrast:
            continue
        cols.append((x, int(dark.sum())))
    return _group(cols, None, cfg.row_group_gap)


@dataclass
class PriceFit:
    a: float
    b: float
    matched_refs: list
    ref_to_y: dict
    price_step: float

    def to_price(self, y: float) -> float:
        return self.a * y + self.b

    def to_pixel(self, price: float) -> float:
        return (price - self.b) / self.a


def fit_price_scale(line_ys, ref_levels, cfg: ExtractConfig):
    lys = np.asarray(sorted(float(v) for v in line_ys), dtype=float)
    refs = np.asarray(sorted((float(v) for v in ref_levels), reverse=True), dtype=float)
    if lys.size < 2 or refs.size < 2:
        return None
    price_step = float(np.median(np.abs(np.diff(refs))))
    h_span = (lys.max() - lys.min()) or 1.0
    p_span = (refs.max() - refs.min()) or 1.0
    best = None
    for i, j in itertools.combinations(range(lys.size), 2):
        if abs(lys[j] - lys[i]) < 0.3 * h_span:
            continue
        for a, b in itertools.combinations(range(refs.size), 2):
            if abs(refs[a] - refs[b]) < 0.3 * p_span:
                continue
            if not (lys[i] < lys[j] and refs[a] > refs[b]):
                continue
            slope = (refs[b] - refs[a]) / (lys[j] - lys[i])
            if slope >= 0:
                continue
            inter = refs[a] - slope * lys[i]
            tol_px = 0.5 * price_step / abs(slope)
            ypred = (refs - inter) / slope
            dist = np.abs(ypred[:, None] - lys[None, :]).min(axis=1)
            score = int((dist <= tol_px).sum())
            if best is None or score > best[0]:
                best = (score, slope, inter, tol_px)
    if best is None:
        return None
    _, slope, inter, tol_px = best
    ypred = (refs - inter) / slope
    nearest = lys[np.abs(ypred[:, None] - lys[None, :]).argmin(axis=1)]
    resid = np.abs(slope * nearest + inter - refs)
    inliers = resid <= tol_px
    if inliers.sum() < 2:
        return None
    ys = nearest[inliers]
    ps = refs[inliers]
    coef, *_ = np.linalg.lstsq(np.vstack([ys, np.ones_like(ys)]).T, ps, rcond=None)
    a, b = float(coef[0]), float(coef[1])
    final_resid = np.array([abs(a * lys[np.abs(lys - (r - b) / a).argmin()] + b - r) for r in refs])
    matched = [float(r) for r in refs if final_resid[list(refs).index(r)] <= 0.5 * price_step]
    ref_to_y = {
        float(r): float(lys[np.abs(lys - (r - b) / a).argmin()])
        for r in refs
        if final_resid[list(refs).index(r)] <= 0.5 * price_step
    }
    return PriceFit(a, b, matched, ref_to_y, price_step)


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
        vals = [gray[int(round(cy)), int(round(cx))]]
        for off in (-1, 0, 1):
            px = int(round(cx + d[0] * off))
            py = int(round(cy + d[1] * off))
            if 0 <= px < w and 0 <= py < h:
                vals.append(gray[py, px])
        if min(vals) < 150:
            drawn_count += 1
    if open_count == 0:
        return 0.0, 0.0
    return drawn_count / open_count, open_count / samples


def detect_diagonals(gray: np.ndarray, roi: ROI, cfg: ExtractConfig):
    w, h = roi.width, roi.height
    patch = gray[roi.y0:roi.y1 + 1, roi.x0:roi.x1 + 1]
    binary = ((patch < cfg.line_dark_threshold).astype(np.uint8)) * 255
    raw = cv2.HoughLinesP(binary, 1, np.pi / 360, threshold=cfg.hough_threshold,
                          minLineLength=cfg.hough_min_len, maxLineGap=cfg.hough_max_gap)
    segs = [tuple(map(int, r)) for r in raw.reshape(-1, 4)] if raw is not None else []
    out = []
    for g in merge_segments(segs, cfg):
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
    out.sort(key=lambda d: (d["pixel_slope"], d["from"]["x"]))
    return out


def detect_pink_zones(img: np.ndarray, roi: ROI, cfg: ExtractConfig):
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


def median_step(values):
    if len(values) < 2:
        return None
    return float(np.median(np.diff(sorted(values))))


def extract_zones(
    source,
    *,
    ref_levels=None,
    price_scale=None,
    time_anchors=None,
    bar_seconds: int = 900,
    cfg: ExtractConfig | None = None,
) -> dict:
    cfg = cfg or ExtractConfig()
    if isinstance(source, (str, Path)):
        img = imread_u(source)
        source_name = str(source)
    else:
        img = source
        source_name = "<array>"
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = img.shape[:2]
    roi = detect_chart_roi(gray, cfg)

    h_lines = detect_horizontal_lines(gray, roi, cfg)
    v_lines = detect_vertical_lines(gray, roi, cfg)

    price_fit = None
    if price_scale is not None:
        pmax, pmin = float(price_scale[0]), float(price_scale[1])
        a = (pmin - pmax) / max(1, roi.height - 1)
        b = pmax - a * roi.y0
        price_fit = PriceFit(a, b, [], {}, 0.0)
        if ref_levels:
            price_fit.price_step = float(np.median(np.abs(np.diff(sorted(ref_levels)))))
    elif ref_levels:
        price_fit = fit_price_scale([y for y, _ in h_lines], ref_levels, cfg)

    time_fit = None
    if time_anchors and len(time_anchors) >= 2:
        xs = np.array([float(a[0]) for a in time_anchors], dtype=float)
        ts = np.array([datetime.fromisoformat(str(a[1]).replace("Z", "+00:00")).timestamp()
                       for a in time_anchors], dtype=float)
        coef, *_ = np.linalg.lstsq(np.vstack([xs, np.ones_like(xs)]).T, ts, rcond=None)
        time_fit = (float(coef[0]), float(coef[1]))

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
            ts = datetime.fromtimestamp(x * time_fit[0] + time_fit[1], tz=timezone.utc)
        verticals.append(
            dict(id=f"V{idx}", time=None if ts is None else ts.isoformat().replace("+00:00", "Z"),
                 pixel_x=round(x, 1), support_px=int(support),
                 confidence=round(min(1.0, support / roi.height), 3))
        )

    diagonals = []
    for idx, d in enumerate(detect_diagonals(gray, roi, cfg)):
        ratio = None
        estimated = True
        if h_step_px and v_step_px:
            raw = abs(d["pixel_slope"]) * v_step_px / h_step_px
            ratio, estimated = snap_gann_ratio(raw)
        angle = None if ratio is None else round(
            float(np.degrees(np.arctan(ratio))) * (1 if d["pixel_slope"] > 0 else -1), 2)
        diagonals.append(
            dict(id=f"D{idx}", anchor=d["anchor"], anchor_point=d["from"],
                 **{"from": d["from"], "to": d["to"]},
                 ratio=None if ratio is None else round(float(ratio), 4),
                 ratio_estimated=estimated, angle_deg=angle,
                 support_px=d["support_px"], confidence=round(d["drawn_frac"], 3))
        )

    zones = []
    for idx, z in enumerate(detect_pink_zones(img, roi, cfg)):
        t0 = t1 = None
        if time_fit:
            t0 = datetime.fromtimestamp(z["x1"] * time_fit[0] + time_fit[1], tz=timezone.utc)
            t1 = datetime.fromtimestamp(z["x2"] * time_fit[0] + time_fit[1], tz=timezone.utc)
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
        t_a = datetime.fromtimestamp(roi.x0 * time_fit[0] + time_fit[1], tz=timezone.utc)
        t_b = datetime.fromtimestamp(roi.x1 * time_fit[0] + time_fit[1], tz=timezone.utc)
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

    return {
        "$schema": "visionmap.zonemap.v1",
        "version": 1,
        "source": source_name,
        "created_at": datetime.now(tz=timezone.utc).isoformat().replace("+00:00", "Z"),
        "image_size": {"w": w, "h": h},
        "roi": {"x0": roi.x0, "y0": roi.y0, "x1": roi.x1, "y1": roi.y1},
        "price_scale": price_scale_out,
        "time_range": time_range,
        "time_scale": time_scale,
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


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("image", nargs="?",
                        default=str(ROOT / "magic" / "mapa até 21 dez.png"))
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    sys.path.insert(0, str(ROOT / "PythonAI"))
    REF_LEVELS = load_ref_levels()

    zm = extract_zones(
        args.image,
        ref_levels=REF_LEVELS,
        time_anchors=[(1, "2026-11-25T00:00:00+00:00"),
                      (1245, "2026-12-21T00:00:00+00:00")],
    )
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
