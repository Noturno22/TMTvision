from __future__ import annotations

import itertools
from dataclasses import dataclass
from datetime import datetime

import cv2
import numpy as np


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


def fit_price_scale(line_ys, ref_levels):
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


@dataclass(frozen=True)
class TimeFit:
    a: float
    b: float

    def to_timestamp(self, x: float) -> float:
        return self.a * x + self.b

    def to_x(self, timestamp: float) -> float:
        return (timestamp - self.b) / self.a


def fit_time_scale(time_anchors):
    if not time_anchors or len(time_anchors) < 2:
        return None
    xs = np.array([float(a[0]) for a in time_anchors], dtype=float)
    ts = np.array(
        [datetime.fromisoformat(str(a[1]).replace("Z", "+00:00")).timestamp()
         for a in time_anchors],
        dtype=float,
    )
    coef, *_ = np.linalg.lstsq(np.vstack([xs, np.ones_like(xs)]).T, ts, rcond=None)
    return TimeFit(float(coef[0]), float(coef[1]))


def median_step(values):
    if len(values) < 2:
        return None
    return float(np.median(np.diff(sorted(values))))
