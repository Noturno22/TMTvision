from __future__ import annotations

import cv2
import numpy as np
import pytest

from VisionMap.python.axis_calibration import (
    ROI,
    detect_chart_roi,
    detect_horizontal_lines,
    fit_price_scale,
)
from VisionMap.python.zone_extractor import (
    detect_diagonals,
    detect_pink_zones,
    extract_zones,
    render_overlay,
)

FIVE_LINES = (
    ((50, 50), (450, 190)),
    ((50, 350), (400, 227)),
    ((50, 500), (450, 360)),
    ((500, 100), (760, 360)),
    ((500, 560), (700, 360)),
)


def _blank(width=800, height=600):
    return np.full((height, width, 3), 255, np.uint8)


def _draw(img, segments, thickness=2):
    for p1, p2 in segments:
        cv2.line(img, p1, p2, (0, 0, 0), thickness, cv2.LINE_8)
    return img


def _roi(img):
    h, w = img.shape[:2]
    return ROI(0, 0, w - 1, h - 1)


def test_hough_detects_synthetic_lines(cfg):
    img = _draw(_blank(), FIVE_LINES)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    diags = detect_diagonals(gray, _roi(img), cfg)
    assert len(diags) == 5


def test_no_ghost_lines(cfg):
    img = _draw(_blank(), FIVE_LINES[:3])
    zm = extract_zones(img, cfg=cfg)
    total = len(zm["horizontals"]) + len(zm["verticals"]) + len(zm["diagonals"])
    assert total <= 3


def test_horizontal_classification(cfg):
    img = _draw(_blank(), (((50, 200), (750, 200)),))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    rows = detect_horizontal_lines(gray, _roi(img), cfg)
    assert len(rows) == 1
    assert rows[0][0] == pytest.approx(200, abs=cfg.row_group_gap)
    assert detect_diagonals(gray, _roi(img), cfg) == []


def test_diagonal_ratio_gann(cfg):
    size = 401
    img = np.full((size, size, 3), 255, np.uint8)
    for v in range(0, size, 40):
        cv2.line(img, (0, v), (size - 1, v), (0, 0, 0), 1, cv2.LINE_8)
        cv2.line(img, (v, 0), (v, size - 1), (0, 0, 0), 1, cv2.LINE_8)
    cv2.line(img, (0, 0), (399, 399), (0, 0, 0), 1, cv2.LINE_8)
    zm = extract_zones(
        img,
        price_scale=(3900.0, 3500.0),
        time_anchors=[(1, "2026-11-25T00:00:00+00:00"),
                      (400, "2026-12-25T00:00:00+00:00")],
        cfg=cfg,
    )
    assert zm["diagonals"]
    for d in zm["diagonals"]:
        assert d["ratio"] == pytest.approx(1.0, abs=1e-6)
        assert d["angle_deg"] == pytest.approx(45.0, abs=0.5)


def test_extractor_matches_ref_levels(ref_image, ref_levels, cfg):
    zm = extract_zones(ref_image, ref_levels=ref_levels, cfg=cfg)
    v = zm["validation"]
    assert v["ref_levels_matched"] >= int(0.9 * len(ref_levels))
    assert v["passed"]


def test_zone_color_detection(cfg):
    img = _blank(600, 600)
    pink = cv2.cvtColor(np.uint8([[[170, 60, 220]]]), cv2.COLOR_HSV2BGR)[0, 0]
    img[100:500, 200:240] = pink
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    roi = detect_chart_roi(gray, cfg)
    zones = detect_pink_zones(img, roi, cfg)
    assert len(zones) == 1
    assert zones[0]["x1"] == 200
    assert zones[0]["x2"] == 240
    assert zones[0]["color"] == "pink"


def test_pixel_to_price_roundtrip():
    fit = fit_price_scale([100.0, 150.0, 200.0, 250.0],
                          [3800.0, 3700.0, 3600.0, 3500.0])
    assert fit is not None
    for price in (3450.0, 3612.5, 3777.75, 3850.0):
        assert fit.to_price(fit.to_pixel(price)) == pytest.approx(price, abs=1e-6)


def test_validation_fails_on_empty_image(cfg):
    zm = extract_zones(_blank(400, 300), cfg=cfg)
    assert zm["validation"]["passed"] is False
    assert zm["horizontals"] == []
    assert zm["verticals"] == []
    assert zm["diagonals"] == []
    assert zm["zones"] == []


def _count_color(arr, color, tol=30):
    diff = np.abs(arr.astype(int) - np.array(color)).max(axis=-1)
    return int((diff <= tol).sum())


def test_render_overlay(cfg):
    size = 401
    img = np.full((size, size, 3), 255, np.uint8)
    for v in range(0, size, 40):
        cv2.line(img, (0, v), (size - 1, v), (0, 0, 0), 1, cv2.LINE_8)
        cv2.line(img, (v, 0), (v, size - 1), (0, 0, 0), 1, cv2.LINE_8)
    cv2.line(img, (0, 0), (399, 399), (0, 0, 0), 1, cv2.LINE_8)
    zm = extract_zones(img, cfg=cfg)
    out = render_overlay(zm, img)
    assert out.shape == img.shape
    assert out.dtype == img.dtype
    assert _count_color(out, (0, 200, 0)) > 0
    assert _count_color(out, (255, 160, 0)) > 0
    assert _count_color(out, (0, 0, 255)) > 0
