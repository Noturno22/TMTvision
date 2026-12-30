"""Conversor de `_drawings.json` do TradingView → visionmap.zonemap.v1."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import cv2

import numpy as np
import pandas as pd
import pytest

from VisionMap.python import tv_drawings_to_zonemap as conv
from VisionMap.python.touch_audit import fit_x_by_bar, touch_point
from VisionMap.python.zone_sources import build_source


def _synthetic_bars() -> pd.DataFrame:
    days = pd.date_range("2026-11-23", "2026-12-18", freq="D")
    idx_list = []
    for day in days:
        if day.weekday() >= 5:
            continue
        idx_list.extend(
            day + pd.Timedelta(minutes=15 * k) for k in range(0, 88)
        )
    idx = pd.DatetimeIndex(idx_list)
    idx = idx[idx.hour % 2 == 1]
    n = len(idx)
    t = np.linspace(0.0, 6.0, n)
    close = 4000.0 - 120.0 * t + 18.0 * np.sin(t * 2.7)
    return pd.DataFrame(
        {
            "open": np.roll(close, 1),
            "high": close + 3.0,
            "low": close - 3.0,
            "close": close,
            "volume": np.full(n, 1000.0),
        },
        index=idx,
    )


def _tv_bars(bars: pd.DataFrame, *, years: int = 0) -> list[dict]:
    dt = bars.index - pd.Timedelta(minutes=60) + pd.DateOffset(years=years)
    utc = dt.tz_localize("UTC")
    keep = (utc.minute == 0) & (utc.hour % 2 == 0)
    seen = set()
    out = []
    for k, ts in enumerate(utc[keep]):
        if ts in seen:
            continue
        seen.add(ts)
        out.append({"index": k + 1000,
                    "time_utc": ts.isoformat().replace("+00:00", "Z")})
    return out


def _tv_point(ts_utc: pd.Timestamp, price: float, *,
              index_shift: int = 1000, interval: str = "120") -> dict:
    return {
        "index": index_shift + 137,
        "price": float(price),
        "time_utc": ts_utc.isoformat().replace("+00:00", "Z"),
        "interval": interval,
    }


def _synthetic_drawings(bars: pd.DataFrame, *, ok: bool = True,
                        years: int = 0) -> dict:
    tv_b = _tv_bars(bars, years=years)
    utc = bars.index - pd.Timedelta(minutes=60)
    t0 = utc[0].tz_localize("UTC")
    t_mid = utc[len(utc) // 2].tz_localize("UTC")
    t_end = utc[-1].tz_localize("UTC")
    t_future = t_end + pd.Timedelta(days=40)
    return {
        "ok": ok,
        "symbol": "XAUUSDm",
        "interval": "120",
        "bar_time_source": "timeScale._points",
        "bars": tv_b,
        "drawings": [
            {"id": "h1", "tool": "LineToolHorzLine", "visible": True,
             "color": "rgba(0, 0, 0, 1)", "linewidth": 2,
             "points": [{"index": 25, "price": 3950.0, "interval": "120"}]},
            {"id": "h2", "tool": "LineToolHorzLine", "visible": True,
             "color": "rgba(0, 0, 0, 1)", "linewidth": 2,
             "points": [{"index": 40, "price": 3880.0, "interval": "120"}]},
            {"id": "hidden", "tool": "LineToolHorzLine", "visible": False,
             "color": "rgba(0, 0, 0, 1)", "linewidth": 2,
             "points": [{"index": 40, "price": 3900.0, "interval": "120"}]},
            {"id": "d1", "tool": "LineToolTrendLine", "visible": True,
             "color": "rgba(0, 0, 0, 1)", "linewidth": 2,
             "points": [
                 _tv_point(t0, 3700.0, index_shift=1000),
                 _tv_point(t_future, 4300.0, index_shift=2100),
             ]},
            {"id": "d2", "tool": "LineToolTrendLine", "visible": True,
             "color": "rgba(255, 0, 0, 1)", "linewidth": 2,
             "points": [
                 _tv_point(t_mid, 3950.0, index_shift=1700, interval="1D"),
                 _tv_point(t_end, 3600.0, index_shift=2500),
             ]},
            {"id": "v1", "tool": "LineToolVertLine", "visible": True,
             "color": "rgba(255, 0, 0, 1)", "linewidth": 3,
             "points": [_tv_point(t_mid, 3800.0, index_shift=1700)]},
            {"id": "rect", "tool": "LineToolRectangle", "visible": True,
             "color": "rgba(0, 128, 255, 1)", "linewidth": 2,
             "points": [
                 _tv_point(t_mid - pd.Timedelta(hours=6), 3900.0,
                           index_shift=1600),
                 _tv_point(t_mid + pd.Timedelta(hours=6), 3750.0,
                           index_shift=1800),
             ]},
            {"id": "txt", "tool": "LineToolText", "visible": True,
             "text": "TMT",
             "points": [_tv_point(t_mid, 3820.0, index_shift=1700)]},
        ],
    }


def _write_drawings(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_convert_synthetic_end_to_end(tmp_path: Path):
    bars = _synthetic_bars()
    dr_path = _write_drawings(
        tmp_path / "tv_20261229_120000_mapaA_drawings.json",
        _synthetic_drawings(bars),
    )
    out_dir = tmp_path / "out"
    meta = conv.convert_capture(dr_path, bars, map_name="mapaA",
                                out_dir=out_dir, px_per_bar=4.0,
                                max_page_width=1200)

    assert meta["tz_offset_min"] == 60
    assert meta["matched_bars"] >= 0.9 * meta["bars_tv"]
    assert meta["drawn"] == {"H": 2, "D": 2, "V": 1, "Z": 1, "T": 1,
                             "nodes": meta["drawn"]["nodes"]}
    assert meta["skipped_hidden"] == 1
    assert meta["annotations"][0]["text"] == "TMT"
    assert meta["touches"]["total"] > 0

    zm = json.loads((out_dir / "zonemap.json").read_text(encoding="utf-8"))
    source = build_source(out_dir / "zonemap.json", bars)
    assert source.passed is True
    fit = fit_x_by_bar(zm["time_anchors"], bars.index, bar_shift=0)
    assert fit is not None and fit.n_anchors >= 2 and fit.max_resid < 1e-6

    h = next(z for z in source.zones_at(len(bars) // 2) if z.id == "H0")
    assert abs(h.price_at(len(bars) // 2) - 3950.0) < 1e-6

    d0 = next(z for z in source.line_groups()[1] if z.id == "D0")
    raw = conv._load_drawings(dr_path)
    tv = conv._tv_bar_table(raw)
    align = conv._align_tz_and_fit(tv, bars.index)
    t_corr = [float(t) + align["delta_sec"] for t in tv["t_arr"]]
    t_corr.extend(conv._epoch_utc(p["time_utc"]) + align["delta_sec"]
                  for dr in raw["drawings"] for p in (dr.get("points") or [])
                  if p.get("time_utc") is not None)
    step_min = max(1, int(round(float(np.median(np.diff(
        conv._index_epoch_sec(bars.index)))) / 60.0)))
    cal = conv._build_cal_index(bars.index, min(t_corr), max(t_corr),
                                step_min=step_min)
    pts = raw["drawings"][3]["points"]
    pos0 = conv._point_pos(pts[0], align, tv, bars.index, cal)
    pos1 = conv._point_pos(pts[1], align, tv, bars.index, cal)
    assert pos1 > len(bars) - 1
    p0, p1 = 3700.0, 4300.0
    i_mid = len(bars) // 2
    t0, t1 = d0.t_lo, d0.t_hi
    assert t0 < bars.index[i_mid].value < t1
    for j in (20, i_mid // 2, i_mid, len(bars) - 2):
        ts = bars.index[j].value
        if not (t0 <= ts <= t1):
            continue
        expected = p0 + (p1 - p0) * (j - pos0) / (pos1 - pos0)
        assert abs(d0.price_at(j) - expected) < 1e-6

    assert (out_dir / "touch_catalog.csv").exists()
    assert (out_dir / "meta.json").exists()
    assert (out_dir / "overview.png").exists()
    assert len(list((out_dir / "pages").glob("page_*.png"))) >= 1
    with (out_dir / "touch_catalog.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows and any(r["zone_kind"] == "diagonal" for r in rows)

    pt = touch_point(rows[0], zm, fit, zm["image_size"]["w"],
                     zm["image_size"]["h"])
    assert pt is not None
    assert zm["roi"]["x0"] <= pt[0] < zm["roi"]["x1"]
    assert zm["roi"]["y0"] <= pt[1] < zm["roi"]["y1"]

    meta_hidden = conv.convert_capture(
        dr_path, bars, map_name="mapaA", out_dir=tmp_path / "out_hidden",
        include_hidden=True, max_page_width=1200)
    assert meta_hidden["skipped_hidden"] == 0
    assert meta_hidden["drawn"]["H"] == 3


def test_negative_invalid_capture_and_bad_tz(tmp_path: Path):
    bars = _synthetic_bars()
    bad = _write_drawings(tmp_path / "bad_drawings.json",
                          {"ok": False, "drawings": []})
    with pytest.raises(ValueError, match="captura invalida"):
        conv.convert_capture(bad, bars, map_name="bad",
                             out_dir=tmp_path / "out_bad")
    assert not (tmp_path / "out_bad" / "zonemap.json").exists()

    future = _synthetic_drawings(bars, years=3)
    p_future = _write_drawings(tmp_path / "future_drawings.json", future)
    with pytest.raises(ValueError, match="alinhamento de fuso"):
        conv.convert_capture(p_future, bars, map_name="future",
                             out_dir=tmp_path / "out_future")
    assert not (tmp_path / "out_future" / "zonemap.json").exists()


def test_batch_discovery_subfolder_and_loose_and_empty(tmp_path: Path):
    bars = _synthetic_bars()
    csv_path = tmp_path / "XAUUSD_M15.csv"
    bars.to_csv(csv_path)
    root = tmp_path / "tv_mapas"
    root.mkdir()
    data = _synthetic_drawings(bars)
    _write_drawings(root / "mapaA"
                    / "tv_20261229_120000_mapaA_drawings.json", data)
    _write_drawings(root / "tv_20261229_120000_mapaB_drawings.json", data)

    (tmp_path / "vazio").mkdir()
    with pytest.raises(SystemExit, match="nenhuma captura"):
        conv.main(["--root", str(tmp_path / "vazio")])
    with pytest.raises(SystemExit, match="pasta --root"):
        conv.main(["--root", str(tmp_path / "inexistente")])
    (tmp_path / "vazio2" / "sem_capturas").mkdir(parents=True)
    with pytest.raises(SystemExit, match="nenhuma captura"):
        conv.main(["--root", str(tmp_path / "vazio2")])

    rc = conv.main([
        "--root", str(root), "--csv", str(csv_path),
        "--px-per-bar", "2.0", "--max-page-width", "900",
    ])
    assert rc == 0
    assert (root / "mapaA" / "zonemap"
            / "tv_20261229_120000_mapaA" / "zonemap.json").exists()
    assert (root / "zonemap" / "mapaB"
            / "tv_20261229_120000_mapaB" / "zonemap.json").exists()


def _long_bars() -> pd.DataFrame:
    days = pd.date_range('2026-06-01', '2026-12-18', freq='D')
    idx_list = []
    for day in days:
        if day.weekday() >= 5:
            continue
        idx_list.extend(day + pd.Timedelta(minutes=15 * k) for k in range(0, 88))
    idx = pd.DatetimeIndex(idx_list)
    n = len(idx)
    t = np.linspace(0.0, 8.0, n)
    close = 3900.0 - 90.0 * t + 14.0 * np.sin(t * 2.1)
    return pd.DataFrame(
        {
            'open': np.roll(close, 1),
            'high': close + 4.0,
            'low': close - 4.0,
            'close': close,
            'volume': np.full(n, 1000.0),
        },
        index=idx,
    )


def _count_color(path: Path, bgr: tuple[int, int, int], tol: int = 3) -> int:
    img = cv2.imread(str(path))
    assert img is not None
    diff = np.abs(img.astype(np.int16) - np.asarray(bgr, dtype=np.int16))
    return int(np.count_nonzero(np.sum(diff, axis=2) < tol))


def test_render_diagonals_and_rect_pixels_and_y_culling(tmp_path: Path):
    bars = _synthetic_bars()
    utc = bars.index - pd.Timedelta(minutes=60)
    t0 = utc[10].tz_localize('UTC')
    t1 = utc[len(utc) // 2].tz_localize('UTC')
    t2 = utc[-20].tz_localize('UTC')
    c_mid = float(bars['close'].iloc[len(bars) // 2])
    data = _synthetic_drawings(bars)
    data['bars'] = _tv_bars(bars)
    data['drawings'] = [
        {'id': 'd_color', 'tool': 'LineToolTrendLine', 'visible': True,
         'color': 'rgba(1, 2, 3, 1)', 'linewidth': 4,
         'points': [_tv_point(t0, c_mid - 40.0), _tv_point(t2, c_mid + 40.0)]},
        {'id': 'z_inside', 'tool': 'LineToolRectangle', 'visible': True,
         'color': 'rgba(11, 12, 13, 1)', 'linewidth': 2,
         'points': [_tv_point(t1, c_mid + 25.0),
                    _tv_point(t1 + pd.Timedelta(hours=6), c_mid - 25.0)]},
        {'id': 'z_culled', 'tool': 'LineToolRectangle', 'visible': True,
         'color': 'rgba(21, 22, 23, 1)', 'linewidth': 2,
         'points': [_tv_point(t0, 9000.0), _tv_point(t2, 8000.0)]},
    ]
    dr_path = _write_drawings(tmp_path / 'tv_20261229_120000_colors_drawings.json', data)
    out_dir = tmp_path / 'out_colors'
    meta = conv.convert_capture(dr_path, bars, map_name='colors',
                                out_dir=out_dir, px_per_bar=4.0,
                                max_page_width=1200)
    assert meta['drawn']['D'] == 1 and meta['drawn']['Z'] == 2
    pngs = [Path(meta['overview'])] + [Path(pg['file']) for pg in meta['pages']]
    assert any(_count_color(p, (3, 2, 1)) > 0 for p in pngs)
    assert any(_count_color(p, (13, 12, 11)) > 0 for p in pngs)
    assert all(_count_color(p, (23, 22, 21)) == 0 for p in pngs)


def test_window_no_lookahead_touches(tmp_path: Path):
    bars = _long_bars()
    n = len(bars)
    tv_b = _tv_bars(bars)[-50:]
    utc = bars.index - pd.Timedelta(minutes=60)
    t_early = utc[n // 4].tz_localize('UTC')
    t_late = utc[-10].tz_localize('UTC')
    c_start, c_end = float(bars['close'].iloc[n // 4]), float(bars['close'].iloc[-10])
    data = {
        'ok': True, 'symbol': 'XAUUSDm', 'interval': '120',
        'bar_time_source': 'timeScale._points', 'bars': tv_b,
        'drawings': [
            {'id': 'h1', 'tool': 'LineToolHorzLine', 'visible': True,
             'color': 'rgba(0, 0, 0, 1)', 'linewidth': 2,
             'points': [{'index': 0, 'price': 3800.0, 'interval': '120'}]},
            {'id': 'd1', 'tool': 'LineToolTrendLine', 'visible': True,
             'color': 'rgba(0, 0, 0, 1)', 'linewidth': 2,
             'points': [_tv_point(t_early, c_start), _tv_point(t_late, c_end)]},
        ],
    }
    dr_path = _write_drawings(tmp_path / 'tv_20261229_120000_win_drawings.json', data)
    out_dir = tmp_path / 'out_win'
    meta = conv.convert_capture(dr_path, bars, map_name='win',
                                out_dir=out_dir, px_per_bar=4.0,
                                max_page_width=1200)
    win = meta['window']
    assert win['i0'] > 0
    assert win['i1'] < n
    assert meta['pages'][0]['bar_start'] == win['i0']
    assert meta['pages'][-1]['bar_end'] <= win['i1']
    assert len(meta['pages']) <= 3

    source = build_source(out_dir / 'zonemap.json', bars)
    t0, t1 = bars.index[win['i0']], bars.index[win['i1']]
    assert source.t0.normalize() == t0.normalize()
    assert source.t1.normalize() == t1.normalize()
    with (out_dir / 'touch_catalog.csv').open(encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    assert rows
    ts = pd.to_datetime([r['timestamp'].replace('Z', '') for r in rows])
    assert ts.min() >= t0 and ts.max() <= t1


def test_future_extrapolation_calendar(tmp_path: Path):
    bars = _long_bars()
    tv_b = _tv_bars(bars)[-50:]
    utc = bars.index - pd.Timedelta(minutes=60)
    t_now = utc[-1].tz_localize('UTC')
    t_in = utc[-20].tz_localize('UTC')
    future_days = (10, 22, 45)
    drawings = [
        {'id': 'h1', 'tool': 'LineToolHorzLine', 'visible': True,
         'color': 'rgba(0, 0, 0, 1)', 'linewidth': 2,
         'points': [{'index': 0, 'price': 3800.0, 'interval': '120'}]},
        {'id': 'v_in', 'tool': 'LineToolVertLine', 'visible': True,
         'color': 'rgba(0, 0, 0, 1)', 'linewidth': 2,
         'points': [_tv_point(t_in, 3800.0)]},
    ]
    for k, d in enumerate(future_days):
        drawings.append({
            'id': f'v_fut_{k}', 'tool': 'LineToolVertLine', 'visible': True,
            'color': 'rgba(255, 0, 0, 1)', 'linewidth': 2,
            'points': [_tv_point(t_now + pd.Timedelta(days=d), 3800.0)],
        })
    data = {'ok': True, 'symbol': 'XAUUSDm', 'interval': '120',
            'bar_time_source': 'timeScale._points', 'bars': tv_b,
            'drawings': drawings}
    dr_path = _write_drawings(tmp_path / 'tv_20261229_120000_fut_drawings.json', data)
    out_dir = tmp_path / 'out_fut'
    meta = conv.convert_capture(dr_path, bars, map_name='fut',
                                out_dir=out_dir, px_per_bar=4.0,
                                max_page_width=1200)
    zm = json.loads((out_dir / 'zonemap.json').read_text(encoding='utf-8'))
    fut = [v for v in zm['verticals'] if v.get('time_utc', '') > '2026-12-18T23:59:59Z']
    assert len(fut) == 3
    assert meta['n_extrapolated_points'] >= 3
    times = [v['time'] for v in fut]
    assert len(set(times)) == 3
    last_label = conv._iso_wall(bars.index[-1])
    assert all(t != last_label for t in times)
    fut.sort(key=lambda v: v['time_utc'])
    xs = [v['pixel_x'] for v in fut]
    assert xs == sorted(xs) and len(set(xs)) == 3
    for v in fut:
        target = pd.Timestamp(v['time_utc'].replace('Z', '')) + pd.Timedelta(hours=1)
        got = pd.Timestamp(v['time'].replace('Z', ''))
        assert abs((got - target).total_seconds()) <= 3 * 86400
    pos = [(x - conv.PAD_X) / 4.0 for x in xs]
    span_bars = pos[-1] - pos[0]
    wall_days = future_days[-1] - future_days[0]
    assert span_bars < wall_days * 24 * 4 * 0.85
    assert span_bars > wall_days * 5 * 4 * 0.5


def test_overview_height_custom(tmp_path: Path):
    bars = _synthetic_bars()
    dr_path = _write_drawings(
        tmp_path / "tv_20261229_120000_mapaH_drawings.json",
        _synthetic_drawings(bars),
    )
    out_dir = tmp_path / "out_h"
    meta = conv.convert_capture(dr_path, bars, map_name="mapaH",
                                out_dir=out_dir, px_per_bar=4.0,
                                max_page_width=1200,
                                overview_height=1440)
    assert meta["overview_height"] == 1440
    ov = cv2.imread(str(Path(meta["overview"])))
    assert ov is not None and ov.shape[0] == 1440
    pg = cv2.imread(meta["pages"][0]["file"])
    assert pg is not None and pg.shape[0] == conv.CANVAS_H

    zm_file = json.loads((out_dir / "zonemap.json").read_text(encoding="utf-8"))
    zr = conv._zm_for_height(zm_file, 1440)
    a, b = zr["price_scale"]["a"], zr["price_scale"]["b"]
    ps = zm_file["price_scale"]
    assert abs((float(ps["max"]) - b) / a - conv.PAD_TOP) < 1e-6
    assert abs((float(ps["min"]) - b) / a
               - (1440 - conv.PAD_BOTTOM)) < 1e-6
    assert zr["image_size"]["h"] == 1440
    assert conv._zm_for_height(zm_file, conv.CANVAS_H) is zm_file

    with pytest.raises(ValueError, match="overview_height"):
        conv.convert_capture(dr_path, bars, map_name="mapaH",
                             out_dir=tmp_path / "out_bad_h",
                             overview_height=10)
    assert not (tmp_path / "out_bad_h" / "zonemap.json").exists()

    meta_def = conv.convert_capture(dr_path, bars, map_name="mapaH",
                                    out_dir=tmp_path / "out_def",
                                    px_per_bar=4.0, max_page_width=1200)
    assert meta_def["overview_height"] == conv.OVERVIEW_H
    ov_def = cv2.imread(str(Path(meta_def["overview"])))
    assert ov_def is not None and ov_def.shape[0] == conv.OVERVIEW_H
