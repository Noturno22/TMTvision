"""Diagnóstico do gate REF: quais níveis batem/faltam e por quê."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from VisionMap.python.axis_calibration import (  # noqa: E402
    ExtractConfig, detect_chart_roi, detect_horizontal_lines,
    fit_price_scale, imread_u, median_step,
)
from VisionMap.python.ref_levels import map_calibration  # noqa: E402
import cv2  # noqa: E402


def main(path: str):
    cfg = ExtractConfig()
    ref_levels, _ = map_calibration(path)
    img = imread_u(path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    roi = detect_chart_roi(gray, cfg)
    h_lines = detect_horizontal_lines(gray, roi, cfg)
    ys = [y for y, _ in h_lines]
    fit = fit_price_scale(ys, ref_levels)
    print(f"roi={roi} h_lines={len(ys)}")
    print(f"price_step={fit.price_step:.4f} a={fit.a:.6f} b={fit.b:.4f}")
    print(f"preco no topo y={roi.y0}: {fit.to_price(roi.y0):.3f} "
          f"| base y={roi.y1}: {fit.to_price(roi.y1):.3f}")
    print(f"matched={len(fit.matched_refs)}/{len(ref_levels)}")

    tol_px = 0.5 * fit.price_step / abs(fit.a)
    print(f"tol_px={tol_px:.2f}")
    print("\nrefs (desc):")
    for r in sorted(ref_levels, reverse=True):
        ypred = fit.to_pixel(r)
        dists = np.abs(np.asarray(ys) - ypred)
        j = int(dists.argmin())
        ok = dists[j] <= tol_px
        print(f"  {r:9.3f}  y_pred={ypred:8.1f}  nearest_y={ys[j]:8.1f} "
              f"dist={dists[j]:6.1f} {'OK' if ok else 'MISS'}")
    print("\nh_lines (y, suporte, preço):")
    for y, s in h_lines:
        near = min(abs(fit.to_price(y) - r) for r in ref_levels)
        print(f"  y={y:7.1f} sup={s:5d} price={fit.to_price(y):8.3f} "
              f"min_dist_ref={near:7.3f}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1
         else str(ROOT / "magic" / "mapa big view.png"))
