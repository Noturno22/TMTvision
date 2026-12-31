"""Conversor de `_drawings.json` do TradingView → visionmap.zonemap.v1."""
from __future__ import annotations

import csv
import json
import re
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
                                out_dir=out_dir, px_per_bar=4.0)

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
    # DECISÃO 2026-12-31 (§15.1): 1 PNG por zona, sem overview/pages
    assert not (out_dir / "overview.png").exists()
    assert not (out_dir / "pages").exists()
    zp = meta["zones_png"]
    assert len(zp) == meta["drawn"]["Z"] == 1
    assert zp[0]["width"] == conv.ZONE_W and zp[0]["height"] == conv.ZONE_H
    assert zp[0]["file"] == f"zones/zone_{zp[0]['id']}.png"
    img_z = cv2.imread(str(out_dir / zp[0]["file"]))
    assert img_z is not None and img_z.shape == (conv.ZONE_H, conv.ZONE_W, 3)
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
        include_hidden=True)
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
        "--px-per-bar", "2.0",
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
                                out_dir=out_dir, px_per_bar=4.0)
    assert meta['drawn']['D'] == 1 and meta['drawn']['Z'] == 2
    # 1 PNG por zona (1366x641); cada zona define a própria escala de preço
    zp = meta['zones_png']
    assert len(zp) == 2 and all(p['width'] == conv.ZONE_W for p in zp)
    pngs = [out_dir / p['file'] for p in zp]
    assert all(cv2.imread(str(p)).shape == (conv.ZONE_H, conv.ZONE_W, 3)
               for p in pngs)
    # culling Y: o rect fora da escala da janela só aparece na ZONA DELE
    # (eixo próprio 8000..9000), nunca na zona vizinha com preço ~3900
    z_in = next(out_dir / p['file'] for p in zp if p['price_bottom'] < 5000.0)
    z_out = next(out_dir / p['file'] for p in zp if p['price_bottom'] >= 5000.0)
    # diagonal dentro da zona, tingida pelo retângulo dela (blend 0.88/0.12)
    assert _count_color(z_in, _tinted((3, 2, 1), (13, 12, 11))) > 0
    assert _count_color(z_out, _tinted((3, 2, 1), (23, 22, 21))) == 0
    assert _count_color(z_in, (13, 12, 11)) > 0   # borda do próprio rect
    assert _count_color(z_out, (23, 22, 21)) > 0
    assert _count_color(z_in, (23, 22, 21)) == 0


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
                                out_dir=out_dir, px_per_bar=4.0)
    win = meta['window']
    assert win['i0'] > 0
    assert win['i1'] < n
    # sem rects na captura -> nenhuma zona PNG (só zonemap/toques)
    assert meta['zones_png'] == []
    assert not (out_dir / 'zones' / 'zone_Z0.png').exists()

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
                                out_dir=out_dir, px_per_bar=4.0)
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


def test_zone_png_fullbleed_and_stale_cleanup(tmp_path: Path):
    bars = _synthetic_bars()
    dr_path = _write_drawings(
        tmp_path / "tv_20261229_120000_mapaH_drawings.json",
        _synthetic_drawings(bars),
    )
    out_dir = tmp_path / "out_h"
    # lixo de capturas antigas (overview/pages) apagado pela conversão
    (out_dir / "pages").mkdir(parents=True)
    (out_dir / "overview.png").write_bytes(b"old")
    (out_dir / "pages" / "page_001.png").write_bytes(b"old")
    meta = conv.convert_capture(dr_path, bars, map_name="mapaH",
                                out_dir=out_dir, px_per_bar=4.0)
    assert not (out_dir / "overview.png").exists()
    assert not (out_dir / "pages").exists()
    assert "overview" not in meta and "overview_height" not in meta
    assert "overview_window" not in meta and "overview_price_scale" not in meta

    zp = meta["zones_png"]
    assert len(zp) == meta["drawn"]["Z"] == 1
    img = cv2.imread(str(out_dir / zp[0]["file"]))
    assert img is not None and img.shape == (conv.ZONE_H, conv.ZONE_W, 3)
    assert zp[0]["width"] == conv.ZONE_W and zp[0]["height"] == conv.ZONE_H
    # labels sem fração de segundo (cosmético `.999999` do float ns)
    for z in zp:
        for key in ("bar_start", "bar_end"):
            assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z",
                                z[key]), (key, z[key])

    # eixo full-bleed: p_hi cai na linha _HEADER_H, p_lo na última linha
    zm_file = json.loads((out_dir / "zonemap.json").read_text(encoding="utf-8"))
    p_bot, p_top = zp[0]["price_bottom"], zp[0]["price_top"]
    zr = conv._zm_for_height(zm_file, conv.ZONE_H, p_lo=p_bot, p_hi=p_top,
                             y0=float(conv._HEADER_H),
                             y1=float(conv.ZONE_H - 1))
    a, b = zr["price_scale"]["a"], zr["price_scale"]["b"]
    assert abs((p_top - b) / a - conv._HEADER_H) < 1e-6
    assert abs((p_bot - b) / a - (conv.ZONE_H - 1)) < 1e-6
    assert zr["image_size"]["h"] == conv.ZONE_H
    # identidade só com o canvas canônico e sem overrides
    assert conv._zm_for_height(zm_file, conv.CANVAS_H) is zm_file
    # margens default (PAD_TOP/PAD_BOTTOM) continuam valendo
    zr2 = conv._zm_for_height(zm_file, 1440)
    a2, b2 = zr2["price_scale"]["a"], zr2["price_scale"]["b"]
    ps = zm_file["price_scale"]
    assert abs((float(ps["max"]) - b2) / a2 - conv.PAD_TOP) < 1e-6
    assert abs((float(ps["min"]) - b2) / a2
               - (1440 - conv.PAD_BOTTOM)) < 1e-6
    assert zr2["image_size"]["h"] == 1440

    # negativo: rect degenerado (2 pontos na mesma barra) -> sem PNG + aviso
    deg = _synthetic_drawings(bars)
    deg["drawings"] = [d for d in deg["drawings"]
                       if d["tool"] == "LineToolRectangle"]
    rect = deg["drawings"][0]
    p0 = dict(rect["points"][0])
    p1 = dict(rect["points"][1])
    p1["time_utc"] = p0["time_utc"]
    rect["points"] = [p0, p1]
    dr_deg = _write_drawings(
        tmp_path / "tv_20261229_120002_degen_drawings.json", deg)
    meta_deg = conv.convert_capture(dr_deg, bars, map_name="degen",
                                    out_dir=tmp_path / "out_degen",
                                    px_per_bar=4.0)
    assert meta_deg["zones_png"] == []
    assert any("degradada" in w for w in meta_deg["warnings"])


def test_iso_round_second_cosmetic_label():
    # bug de cosmético do STOP 2026-12-31: float ns -> .999999 no label
    assert conv._iso_round_second(
        "2027-01-09T03:59:59.999999Z") == "2027-01-09T04:00:00Z"
    assert conv._iso_round_second(
        "2027-01-09T03:59:59.400000Z") == "2027-01-09T03:59:59Z"
    # label já limpo passa adiante (idempotente)
    assert conv._iso_round_second(
        "2027-01-09T04:00:00Z") == "2027-01-09T04:00:00Z"


def _candle_bars() -> pd.DataFrame:
    """2 barras: [0] alta, [1] baixa (OHLC controlado p/ pixel exato)."""
    idx = pd.DatetimeIndex(["2026-12-01 00:00", "2026-12-01 00:15"],
                           tz="UTC")
    return pd.DataFrame({
        "open": [100.0, 110.0],
        "high": [115.0, 115.0],
        "low": [95.0, 95.0],
        "close": [110.0, 100.0],
        "volume": [1000.0, 1000.0],
    }, index=idx)


_CANDLE_ZM = {
    "price_scale": {"a": -1.0, "b": 200.0, "min": 90.0, "max": 120.0,
                    "step": 5.0, "y_top": 70.0, "y_bottom": 730.0},
}

_TV_STYLE = {
    "source": "tv_series_style", "style": 1,
    "up": (0, 0, 255),        # BGR vermelho (corpo alta)
    "down": (0, 255, 0),      # BGR verde (corpo baixa)
    "border_up": (255, 0, 0),  # BGR azul (borda)
    "border_down": (255, 0, 0),
    "wick_up": (0, 255, 255),  # BGR amarelo (wick)
    "wick_down": (0, 255, 255),
    "draw_body": True, "draw_border": True, "draw_wick": True,
}


def test_candle_style_render_unit():
    bars = _candle_bars()
    # px_bar=4 -> bw=3 (§12.4.4): corpo em x=20 (borda 19/21) e x=24
    # (borda 23/25) - bate com a largura de corpo proporcional
    x_map = lambda pos: 20.0 + float(pos) * 4.0

    img = conv._render_slice(bars, _CANDLE_ZM, [], [], x_map=x_map,
                             width=80, height=200, b0=0, b1=2, title="t",
                             candles=_TV_STYLE)
    # y = (p - 200) / (-1) = 200 - p: corpo 90..100, wick topo y=85
    assert tuple(img[95, 20]) == (0, 0, 255)     # alta: corpo vermelho
    assert tuple(img[95, 19]) == (255, 0, 0)     # alta: borda azul
    assert tuple(img[85, 20]) == (0, 255, 255)   # alta: wick amarelo
    assert tuple(img[95, 24]) == (0, 255, 0)     # baixa: corpo verde
    assert tuple(img[95, 23]) == (255, 0, 0)     # baixa: borda azul
    assert tuple(img[85, 24]) == (0, 255, 255)   # baixa: wick amarelo

    # fallback (sem candles): verde/vermelho cheio, sem borda (comportamento
    # antigo byte a byte: wick e corpo com a mesma cor)
    img_fb = conv._render_slice(bars, _CANDLE_ZM, [], [], x_map=x_map,
                                width=80, height=200, b0=0, b1=2, title="t")
    assert tuple(img_fb[95, 20]) == conv._BUY
    assert tuple(img_fb[95, 19]) == conv._BUY      # sem borda: corpo cheio
    assert tuple(img_fb[85, 20]) == conv._BUY
    assert tuple(img_fb[95, 24]) == conv._SELL
    assert tuple(img_fb[85, 24]) == conv._SELL


def test_candle_style_parse_from_series_style():
    # ausente -> fallback
    assert conv._candle_style({})["source"] == "default"
    # estilo diferente de candles (style=1) -> fallback
    ss = {"style": 2, "upColor": "rgba(1, 2, 3, 1)"}
    assert conv._candle_style({"series_style": ss})["source"] == "default"
    # estilo invalido (nao numerico) -> fallback
    assert conv._candle_style(
        {"series_style": {"style": "x"}})["source"] == "default"
    # series_style valido: rgba + hex + defaults de borda/wick
    ss = {"style": 1, "upColor": "rgba(255, 255, 255, 1)",
          "downColor": "rgba(0, 0, 0, 1)",
          "borderUpColor": "#123456", "borderDownColor": "#abc",
          "drawBody": True, "drawBorder": False, "drawWick": True}
    cs = conv._candle_style({"series_style": ss})
    assert cs["source"] == "tv_series_style"
    assert cs["up"] == (255, 255, 255)
    assert cs["down"] == (0, 0, 0)
    assert cs["border_up"] == (0x56, 0x34, 0x12)
    assert cs["border_down"] == (0xcc, 0xbb, 0xaa)
    assert cs["wick_up"] == cs["up"]       # ausente -> default = up
    assert cs["draw_body"] is True and cs["draw_border"] is False
    assert cs["draw_wick"] is True
    # hex curto #abc
    assert conv._rgba_to_bgr("#abc") == (0xcc, 0xbb, 0xaa)


def _tinted(color_bgr: tuple[int, int, int],
            rect_bgr: tuple[int, int, int] = (255, 128, 0)) -> tuple:
    """Cor após o blend 0.88/0.12 do retângulo da zona (§12.4.4)."""
    out = cv2.addWeighted(np.array([[color_bgr]], np.uint8), 0.88,
                          np.array([[rect_bgr]], np.uint8), 0.12, 0)
    return tuple(int(v) for v in out[0, 0])


def _full_window_rect_drawings(bars: pd.DataFrame, *,
                               style: dict | None = None) -> dict:
    """Só 1 rect cobrindo tempo+preço da janela: as velas entram na zona."""
    data = _synthetic_drawings(bars)
    utc = bars.index - pd.Timedelta(minutes=60)
    t0 = utc[0].tz_localize("UTC")
    t1 = utc[-1].tz_localize("UTC")
    data["drawings"] = [{
        "id": "zfull", "tool": "LineToolRectangle", "visible": True,
        "color": "rgba(0, 128, 255, 1)", "linewidth": 2,
        "points": [_tv_point(t0, 4300.0), _tv_point(t1, 3100.0)],
    }]
    if style is not None:
        data["series_style"] = style
    return data


def test_series_style_end_to_end_and_fallback(tmp_path: Path):
    bars = _synthetic_bars()
    # cores do TV real (preto/branco): alta corpo branco+borda preta, baixa
    # corpo preto; sem verde/vermelho do fallback
    style = {
        "style": 1, "upColor": "rgba(255, 255, 255, 1)",
        "downColor": "rgba(0, 0, 0, 1)",
        "borderUpColor": "rgba(0, 0, 0, 1)",
        "borderDownColor": "rgba(0, 0, 0, 1)",
        "wickUpColor": "rgba(0, 0, 0, 1)",
        "wickDownColor": "rgba(0, 0, 0, 1)",
        "drawBody": True, "drawBorder": True, "drawWick": True,
    }
    dr_tv = _write_drawings(
        tmp_path / "tv_20261229_120000_style_drawings.json",
        _full_window_rect_drawings(bars, style=style))
    out_tv = tmp_path / "out_style"
    meta_tv = conv.convert_capture(dr_tv, bars, map_name="style",
                                   out_dir=out_tv, px_per_bar=4.0)
    assert meta_tv["candle_style"]["source"] == "tv_series_style"
    pngs_tv = [out_tv / p["file"] for p in meta_tv["zones_png"]]
    assert len(pngs_tv) == 1
    # sem verde/vermelho do fallback em lugar nenhum (as cores vêm tingidas
    # pelo retângulo da zona; corpo preto das baixas = fonte única aqui)
    assert all(_count_color(p, _tinted(conv._BUY)) == 0 for p in pngs_tv)
    assert all(_count_color(p, _tinted(conv._SELL)) == 0 for p in pngs_tv)
    assert any(_count_color(p, _tinted((0, 0, 0))) > 0 for p in pngs_tv)

    # captura antiga sem series_style -> fallback verde/vermelho
    dr_old = _write_drawings(
        tmp_path / "tv_20261229_120001_old_drawings.json",
        _full_window_rect_drawings(bars))
    out_old = tmp_path / "out_old"
    meta_old = conv.convert_capture(dr_old, bars, map_name="old",
                                    out_dir=out_old, px_per_bar=4.0)
    assert meta_old["candle_style"]["source"] == "default"
    pngs_old = [out_old / p["file"] for p in meta_old["zones_png"]]
    assert pngs_old
    # 879/880 barras são de baixa -> corpo vermelho do fallback presente
    assert any(_count_color(p, _tinted(conv._SELL)) > 0 for p in pngs_old)
    assert all(_count_color(p, _tinted((0, 0, 0))) == 0 for p in pngs_old)


def test_candle_aggregation_8m15_to_1_ohlc_and_body_px(tmp_path: Path):
    # §17: 8 M15 -> 1 vela de 120min no render (mesma contagem do TV ao vivo)
    idx = pd.DatetimeIndex(pd.date_range("2026-12-01 00:00", periods=16,
                                         freq="15min"))
    o = [100.0] * 8 + [110.0] * 8
    h = [106.0] * 8 + [112.0] * 8
    lo = [99.0] * 8 + [98.0] * 8
    c = [105.0] * 8 + [100.0] * 8
    h[3], lo[5] = 110.0, 90.0        # extremos do grupo 0 (alta)
    h[10], lo[12] = 115.0, 95.0      # extremos do grupo 1 (baixa)
    bars = pd.DataFrame({"open": o, "high": h, "low": lo, "close": c,
                         "volume": [1000.0] * 16}, index=idx)
    anchor = float(conv._index_epoch_sec(idx)[0])
    cb = conv._aggregate_candles(bars, 7200.0, anchor)
    assert len(cb) == 2
    g0, g1 = cb.iloc[0], cb.iloc[1]
    assert (int(g0["i0"]), int(g0["i1"])) == (0, 7)
    assert (int(g1["i0"]), int(g1["i1"])) == (8, 15)
    assert (g0["open"], g0["high"], g0["low"], g0["close"]) == \
        (100.0, 110.0, 90.0, 105.0)
    assert (g1["open"], g1["high"], g1["low"], g1["close"]) == \
        (110.0, 115.0, 95.0, 100.0)

    # render na escala de zona: 16 M15 em 160px -> px_bar=10; a vela de
    # 8 M15 ocupa 80px -> corpo 79px (>= 3px) com borda (bw >= 3)
    x_map = lambda pos: float(pos) * 10.0
    img = conv._render_slice(bars, _CANDLE_ZM, [], [], x_map=x_map,
                             width=160, height=200, b0=0, b1=16,
                             title="t", candles=_TV_STYLE,
                             candle_bars=cb)
    # y = 200 - preco; grupo 0 (alta): corpo 95..100 centrado em x=35
    assert tuple(img[97, 10]) == (0, 0, 255)      # vermelho (up)
    assert tuple(img[97, 74]) == (255, 0, 0)      # borda direita (x_left=-4, bw=79)
    assert tuple(img[90, 35]) == (0, 255, 255)    # wick topo (high=110)
    n_red = int(np.count_nonzero((img[97] == (0, 0, 255)).all(axis=1)))
    assert n_red >= 3
    # grupo 1 (baixa): corpo 90..100 centrado em x=115
    assert tuple(img[95, 100]) == (0, 255, 0)     # verde (down)
    assert tuple(img[95, 76]) == (255, 0, 0)      # borda esquerda

    # fiação end-to-end: captura 120min -> fator 8 e o PNG muda de verdade
    # (rect full-window: as velas entram na zona e são visíveis)
    bars2 = _synthetic_bars()
    dr = _write_drawings(
        tmp_path / "tv_20261229_120000_agg_drawings.json",
        _full_window_rect_drawings(bars2))
    meta8 = conv.convert_capture(dr, bars2, map_name="mapaA",
                                 out_dir=tmp_path / "out_agg",
                                 px_per_bar=4.0)
    assert meta8["candle_factor"] == 8
    assert meta8["candle_interval"] == 120

    data15 = _full_window_rect_drawings(bars2)
    data15["interval"] = "15"
    dr15 = _write_drawings(
        tmp_path / "tv_20261229_120001_plain_drawings.json", data15)
    meta15 = conv.convert_capture(dr15, bars2, map_name="mapaA",
                                  out_dir=tmp_path / "out_plain",
                                  px_per_bar=4.0)
    png8 = tmp_path / "out_agg" / meta8["zones_png"][0]["file"]
    png15 = tmp_path / "out_plain" / meta15["zones_png"][0]["file"]
    # velas presentes na zona (cores do fallback tingidas pelo retângulo)
    assert (_count_color(png8, _tinted(conv._BUY))
            + _count_color(png8, _tinted(conv._SELL))) > 0
    img8, img15 = cv2.imread(str(png8)), cv2.imread(str(png15))
    assert img8 is not None and img15 is not None
    # abaixo do header (o título cita interval=) a agregação muda os pixels
    assert not (img8[conv._HEADER_H:] == img15[conv._HEADER_H:]).all()


def test_no_interval_tv_factor_1_keeps_current_render(tmp_path: Path):
    # negativo: sem `interval` no JSON (ou não múltiplo do passo CSV) ->
    # fator 1 = M15 por M15, pixel a pixel o render de sempre (sem candle_bars)
    bars = _synthetic_bars()

    def _run(data: dict, name: str) -> tuple[dict, np.ndarray]:
        p = _write_drawings(tmp_path / f"{name}_drawings.json", data)
        meta = conv.convert_capture(p, bars, map_name="mapaA",
                                    out_dir=tmp_path / name,
                                    px_per_bar=4.0)
        img = cv2.imread(str(tmp_path / name / meta["zones_png"][0]["file"]))
        assert img is not None
        return meta, img

    data_no = _full_window_rect_drawings(bars)
    del data_no["interval"]
    meta_no, img_no = _run(data_no, "no_interval")

    data_15 = _full_window_rect_drawings(bars)
    data_15["interval"] = "15"          # ratio 1 < 2: nada a agregar
    meta_15, img_15 = _run(data_15, "interval_15")

    assert meta_no["candle_factor"] == 1
    assert meta_no["candle_interval"] is None
    assert meta_15["candle_factor"] == 1
    assert meta_15["candle_interval"] is None
    # velas M15 visíveis nas duas (o caminho de sempre está renderizando)
    assert (_count_color(str(tmp_path / "no_interval"
                             / meta_no["zones_png"][0]["file"]),
                         _tinted(conv._BUY))
            + _count_color(str(tmp_path / "no_interval"
                               / meta_no["zones_png"][0]["file"]),
                           _tinted(conv._SELL))) > 0
    # mesmo render M15 de sempre: idêntico pixel a pixel (fora do header,
    # que cita o campo `interval` diferente nas duas capturas)
    assert (img_no[conv._HEADER_H:] == img_15[conv._HEADER_H:]).all()
