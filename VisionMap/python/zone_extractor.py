from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

try:
    from .axis_calibration import (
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


def load_ref_levels():
    spec = importlib.util.spec_from_file_location(
        "visionmap_ref_levels", ROOT / "PythonAI" / "tests" / "test_gann_map.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.REF_LEVELS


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


def detect_diagonals(gray: np.ndarray, roi, cfg: ExtractConfig):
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
        price_fit = fit_price_scale([y for y, _ in h_lines], ref_levels)

    time_fit = fit_time_scale(time_anchors)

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
        _text(p1[0] + 7, p1[1] + 18, f"{dg['id']} r={dg.get('ratio')}", (0, 0, 255))

    for zn in zm.get("zones", []):
        zx1, zx2 = int(zn["x1"]), int(zn["x2"])
        zy1, zy2 = int(zn.get("y1", y0)), int(zn.get("y2", y1))
        patch = out[zy1:zy2, zx1:zx2]
        if patch.size:
            fill = np.full_like(patch, (0, 140, 255))
            out[zy1:zy2, zx1:zx2] = cv2.addWeighted(patch, 0.55, fill, 0.45, 0)
        cv2.rectangle(out, (zx1, zy1), (zx2, zy2), (0, 140, 255), 2, cv2.LINE_AA)
        _text(zx1 + 5, zy1 + 18, zn["id"], (0, 140, 255))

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
    args = parser.parse_args(argv)
    sys.path.insert(0, str(ROOT / "PythonAI"))
    REF_LEVELS = load_ref_levels()

    zm = extract_zones(
        args.image,
        ref_levels=REF_LEVELS,
        time_anchors=[(1, "2026-11-25T00:00:00+00:00"),
                      (1245, "2026-12-21T00:00:00+00:00")],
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
