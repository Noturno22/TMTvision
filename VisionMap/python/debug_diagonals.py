from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = Path(__file__).resolve().parents[1] / "output" / "diag"
sys.path.insert(0, str(ROOT))

try:
    from .axis_calibration import (
        ExtractConfig,
        detect_chart_roi,
        detect_horizontal_lines,
        detect_vertical_lines,
        median_step,
    )
    from .zone_extractor import (
        _clip_to_roi, _gann_snap_count, consensus_gann_scale, endpoint_gann_scale,
        imread_u, line_quality, merge_segments, snap_gann_ratio,
    )
except ImportError:
    from axis_calibration import (
        ExtractConfig,
        detect_chart_roi,
        detect_horizontal_lines,
        detect_vertical_lines,
        median_step,
    )
    from zone_extractor import (
        _clip_to_roi, _gann_snap_count, consensus_gann_scale, endpoint_gann_scale,
        imread_u, line_quality, merge_segments, snap_gann_ratio,
    )

DEFAULT_IMAGE = ROOT / "magic" / "mapa até 21 dez.png"


def diagnose(img, cfg, hough_threshold, min_len, max_gap):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    roi = detect_chart_roi(gray, cfg)
    h_step = median_step([y for y, _ in detect_horizontal_lines(gray, roi, cfg)])
    v_step = median_step([x for x, _ in detect_vertical_lines(gray, roi, cfg)])
    scale = (v_step / h_step) if (h_step and v_step) else None

    patch = gray[roi.y0:roi.y1 + 1, roi.x0:roi.x1 + 1]
    binary = ((patch < cfg.line_dark_threshold).astype(np.uint8)) * 255
    raw = cv2.HoughLinesP(binary, 1, np.pi / 360, threshold=hough_threshold,
                          minLineLength=min_len, maxLineGap=max_gap)
    segs = [tuple(map(int, r)) for r in raw.reshape(-1, 4)] if raw is not None else []

    rows = []
    for g in merge_segments(segs, cfg):
        origin, d = g["orig"], g["dir"]
        lo = min(a for a, _ in g["ivs"])
        hi = max(b for _, b in g["ivs"])
        p1 = origin + d * lo
        p2 = origin + d * hi
        length = float(np.hypot(*(p2 - p1)))
        if p2[0] == p1[0] or length < min_len:
            continue
        slope = float((p2[1] - p1[1]) / (p2[0] - p1[0]))
        if abs(slope) < 0.02 or abs(slope) > 50:
            continue
        clipped = _clip_to_roi(p1, p2, roi.width, roi.height)
        if clipped is None:
            continue
        support = float(np.hypot(p2[0] - p1[0], p2[1] - p1[1]))
        expected = float(np.hypot(clipped[2] - clipped[0], clipped[3] - clipped[1]))
        cov = support / expected if expected else 0.0
        abs_p1 = (clipped[0] + roi.x0, clipped[1] + roi.y0)
        abs_p2 = (clipped[2] + roi.x0, clipped[3] + roi.y0)
        drawn, openf = line_quality(gray, abs_p1, abs_p2)
        rows.append({
            "slope": slope,
            "len_px": round(length),
            "cov": round(cov, 3),
            "drawn_frac": round(drawn, 3),
            "open_frac": round(openf, 3),
            "from": {"x": round(abs_p1[0], 1), "y": round(abs_p1[1], 1)},
            "to": {"x": round(abs_p2[0], 1), "y": round(abs_p2[1], 1)},
        })
    base = [r for r in rows
            if r["cov"] >= cfg.min_diag_coverage
            and r["open_frac"] >= cfg.min_open_frac
            and r["drawn_frac"] >= cfg.min_drawn_frac]
    src = base or rows
    slopes = [r["slope"] for r in src]
    prior = scale
    ep = endpoint_gann_scale(src) if src else None
    if ep and _gann_snap_count(slopes, ep) >= _gann_snap_count(slopes, prior) + 2:
        prior = ep
    gann_scale = consensus_gann_scale(slopes, prior) if src else prior
    for r in rows:
        ratio = abs(r["slope"]) * gann_scale if gann_scale else None
        estimated = bool(ratio is not None and snap_gann_ratio(ratio)[1])
        if r["cov"] < cfg.min_diag_coverage:
            verdict = "REJECT:coverage"
        elif r["open_frac"] < cfg.min_open_frac:
            verdict = "REJECT:open_frac"
        elif r["drawn_frac"] < cfg.min_drawn_frac:
            verdict = "REJECT:drawn_frac"
        elif estimated:
            verdict = "REJECT:gann_ratio"
        else:
            verdict = "KEEP"
        r.update(
            verdict=verdict,
            ratio_raw=None if ratio is None else round(ratio, 4),
            ratio_estimated=estimated,
            gann_scale=None if gann_scale is None else round(gann_scale, 4),
        )
    rows.sort(key=lambda r: (r["verdict"] != "KEEP", -r["len_px"]))
    print(f"gann_scale={gann_scale} prior={prior} axis={scale} endpoint={ep}")
    return rows, roi


def render(img, roi, rows):
    out = img.copy()
    for r in rows:
        keep = r["verdict"] == "KEEP"
        color = (0, 255, 0) if keep else (255, 0, 255)
        p1 = (int(r["from"]["x"]), int(r["from"]["y"]))
        p2 = (int(r["to"]["x"]), int(r["to"]["y"]))
        cv2.line(out, p1, p2, color, 2, cv2.LINE_AA)
        mx, my = (p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2
        label = f"{r['verdict']} d={r['drawn_frac']:.2f} o={r['open_frac']:.2f} s={r['slope']:.2f}"
        cv2.rectangle(out, (mx, my - 15), (mx + 195, my + 3), (0, 0, 0), -1)
        cv2.putText(out, label, (mx + 4, my - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                    color, 1, cv2.LINE_AA)
    cv2.rectangle(out, (roi.x0, roi.y0), (roi.x1, roi.y1), (128, 128, 128), 1, cv2.LINE_AA)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("image", nargs="?", default=str(DEFAULT_IMAGE))
    parser.add_argument("--hough-threshold", type=int, default=40)
    parser.add_argument("--min-len", type=int, default=60)
    parser.add_argument("--max-gap", type=int, default=20)
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    args = parser.parse_args(argv)

    cfg = ExtractConfig()
    img = imread_u(args.image)
    rows, roi = diagnose(img, cfg, args.hough_threshold, args.min_len, args.max_gap)

    print(f"{'verdict':<20} {'len':>5} {'slope':>8} {'ratio':>7} {'cov':>5} "
          f"{'drawn':>6} {'open':>5}  from -> to")
    for r in rows:
        print(f"{r['verdict']:<20} {r['len_px']:>5} {round(r['slope'], 4):>8} "
              f"{str(r['ratio_raw']):>7} {r['cov']:>5} {r['drawn_frac']:>6} "
              f"{r['open_frac']:>5}  {r['from']} -> {r['to']}")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(args.image).stem
    tag = f"t{args.hough_threshold}_l{args.min_len}_g{args.max_gap}"
    overlay = out_dir / f"{stem}.{tag}.diag.png"
    ok, buf = cv2.imencode(".png", render(img, roi, rows))
    if not ok:
        raise ValueError(f"nao foi possivel codificar: {overlay}")
    buf.tofile(str(overlay))
    payload = out_dir / f"{stem}.{tag}.diag.json"
    payload.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\noverlay: {overlay}")
    print(f"json:    {payload}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
