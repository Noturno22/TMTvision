"""Overlay do histórico de ENTRADAS do backtest sobre o mapa (Fase 1).

Cobre `trade_overlay` (cores/legenda/marcador/ROI/fallback de relógio/
gravação do PNG) e a regressão das âncoras do mapa principal: a 2ª âncora
fica FORA do índice M15 (dataset fecha 2026-12-15 04:45) → `fit_x_by_bar`
devolve None → o overlay cai no relógio e o marcador sai da vela
(HANDOFF-OVERLAY-ENTRADAS-20261220.md).
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from VisionMap.python.backtest_compare import Trade
from VisionMap.python.ref_levels import TIME_ANCHORS, map_calibration
from VisionMap.python.touch_audit import XFit, fit_x_by_bar
from VisionMap.python.trade_overlay import (
    EVEN_COLOR,
    LOSS_COLOR,
    WIN_COLOR,
    kind_stats,
    legend_lines,
    render_trades_overlay,
    trade_color,
    write_trades_overlay,
)

ROOT = Path(__file__).resolve().parents[3]

# fit sintético: x = 2*bar + 10 (testável sem a imagem real)
FIT = XFit(slope=2.0, intercept=10.0, max_resid=0.0, n_anchors=2)


def _zm(roi: dict | None = None) -> dict:
    """Zonemap sintético (mesma base do test_touch_audit) + ROI."""
    zm = {
        "$schema": "visionmap.zonemap.v1",
        "version": 1,
        "source": "<synthetic>",
        "created_at": "2026-01-01T00:00:00Z",
        "price_scale": {"min": 3400.0, "max": 4000.0, "step": 10.0,
                        "y_top": 0, "y_bottom": 600, "a": -1.0, "b": 4000.0},
        "time_range": {"start": "2026-11-20T00:00:00Z",
                       "end": "2026-11-24T00:00:00Z"},
        "time_scale": {"start": "2026-11-20T00:00:00Z",
                       "end": "2026-11-24T00:00:00Z",
                       "x_left": 0, "x_right": 1000,
                       "step_px": 10.0, "step_bars": 4.0},
        "horizontals": [], "verticals": [], "diagonals": [], "zones": [],
        "validation": {"ref_levels_matched": 1, "ref_levels_total": 1,
                       "match_rate": 1.0, "passed": True,
                       "discarded_candidates": 0},
    }
    zm["roi"] = roi or {"x0": 0, "y0": 0, "x1": 800, "y1": 600}
    return zm


def _trade(**kw) -> Trade:
    base = dict(mode="B_heuristica", direction=1, entry_bar=50,
                entry=3700.0, sl=3695.0, tp=3715.0, zone_id="D1",
                exit_bar=60, exit_price=3710.0, r=2.0, reason="tp",
                r_net=1.8, entry_time="2026-11-22T06:00:00",
                exit_time="2026-11-22T09:00:00")
    base.update(kw)
    return Trade(**base)


def _blank(w=800, h=600) -> np.ndarray:
    return np.full((h, w, 3), 255, dtype=np.uint8)


def _has_color(img: np.ndarray, color, box) -> int:
    """Pixels dentro de `box`=(x0, y0, x1, y1) com a cor exata."""
    x0, y0, x1, y1 = box
    win = img[y0:y1, x0:x1]
    m = np.all(win == np.asarray(color, dtype=np.uint8), axis=-1)
    return int(m.sum())


def _count_color(img: np.ndarray, color, box) -> int:
    x0, y0, x1, y1 = box
    win = img[y0:y1, x0:x1].astype(int)
    c = np.asarray(color)
    m = np.all(np.abs(win - c) <= 40, axis=-1)
    return int(m.sum())


def test_trade_color_pelo_resultado_liquido():
    assert trade_color(1.5) == WIN_COLOR
    assert trade_color(-0.3) == LOSS_COLOR
    assert trade_color(0.0) == EVEN_COLOR
    assert trade_color(None) == EVEN_COLOR


def test_kind_stats_agrega_por_tipo_e_zona_desconhecida():
    trades = [
        _trade(zone_id="D1", r_net=2.0),
        _trade(zone_id="D2", r_net=-1.0),
        _trade(zone_id="H1", r_net=0.5),
        _trade(zone_id="X9", r_net=0.0),
    ]
    kinds = {"D1": "diagonal", "D2": "diagonal", "H1": "horizontal"}
    stats = kind_stats(trades, kinds)
    assert stats["diagonal"] == {"n": 2, "wins": 1, "net": 1.0}
    assert stats["horizontal"] == {"n": 1, "wins": 1, "net": 0.5}
    assert stats["?"] == {"n": 1, "wins": 0, "net": 0.0}


def test_legend_lines_conta_e_ordena_tipos():
    trades = [
        _trade(zone_id="H1", r_net=-1.0),
        _trade(zone_id="D1", r_net=2.0),
        _trade(zone_id="D2", r_net=0.0),
    ]
    kinds = {"D1": "diagonal", "D2": "diagonal", "H1": "horizontal"}
    line1, line2 = legend_lines(trades, kinds, title="B")
    assert line1 == "B | entradas=3/3 win=1 loss=1 be=1 net=+1.0R"
    # diagonal antes de horizontal (ordem fixa do repo)
    assert line2.index("diagonal=2") < line2.index("horizontal=1")
    assert "diagonal=2 win=50% net=+2.0R" in line2
    assert "horizontal=1 win=0% net=-1.0R" in line2
    # drawn < n quando marcadores caem fora do ROI
    assert "entradas=2/3" in legend_lines(trades, kinds, drawn=2)[0]


def test_render_marcador_buy_verde_preenchido_na_posicao_do_fit():
    img = render_trades_overlay(_zm(), _blank(), [_trade()],
                                fit=FIT, kinds={"D1": "diagonal"})
    # x = 2*50+10 = 110; y = (3700-4000)/(-1) = 300
    # BUY: ápice ACIMA do centro (y=296); diagonal = preenchido (centro verde)
    assert _has_color(img, WIN_COLOR, (108, 294, 113, 298)) >= 3
    assert _has_color(img, WIN_COLOR, (107, 297, 114, 304)) >= 20
    # linha da entrada ate a saida (x=130, y=290)
    assert _count_color(img, WIN_COLOR, (117, 291, 128, 299)) >= 5


def test_render_marcador_sell_vermelho_vazado_para_horizontal():
    t = _trade(direction=-1, r_net=-1.0, zone_id="H1")
    img = render_trades_overlay(_zm(), _blank(), [t],
                                fit=FIT, kinds={"H1": "horizontal"})
    # SELL: ápice ABAIXO do centro (y=304); horizontal = vazado
    assert _has_color(img, LOSS_COLOR, (108, 303, 113, 306)) >= 3
    # interior do triangulo fica branco (só contorno)
    assert _has_color(img, LOSS_COLOR, (109, 300, 112, 303)) <= 2


def test_render_fora_do_roi_nao_desenha():
    zm = _zm(roi={"x0": 0, "y0": 0, "x1": 100, "y1": 600})  # x=110 fora
    img = render_trades_overlay(zm, _blank(), [_trade()], fit=FIT,
                                kinds={"D1": "diagonal"})
    # so a legenda (preta/branca) — nenhum marcador verde
    b, g, r = img[..., 0].astype(int), img[..., 1].astype(int), \
        img[..., 2].astype(int)
    assert int(((g > 150) & (r < 120) & (b < 120)).sum()) == 0


def test_render_sem_fit_usa_relogio_e_pula_sem_timestamp():
    t_ok = _trade()
    t_no_ts = _trade(entry_time="", exit_time="")
    # relógio: Nov22 06:00 em [Nov20, Nov24] -> frac=0.5625 -> x=562.5
    img = render_trades_overlay(_zm(), _blank(), [t_ok, t_no_ts], fit=None)
    assert _has_color(img, WIN_COLOR, (559, 294, 566, 306)) >= 10
    # trade sem timestamp e sem fit nao tem como posicionar -> sem marcador
    line1 = legend_lines([t_ok, t_no_ts], drawn=1)[0]
    assert "entradas=1/2" in line1
    # sem fit E sem timestamp: contagem verde so do t_ok (nenhum do t_no_ts)
    b, g, r = img[..., 0].astype(int), img[..., 1].astype(int), \
        img[..., 2].astype(int)
    green = (g > 150) & (r < 120) & (b < 120)
    assert int(green[:, :300].sum()) == 0   # nada a esquerda de x=300


def test_write_trades_overlay_sem_imagem_retorna_none(tmp_path, capsys):
    out = tmp_path / "x.png"
    p = write_trades_overlay(_zm(), [_trade()], out)
    assert p is None
    assert not out.exists()
    assert "imagem nao encontrada" in capsys.readouterr().err


def test_write_trades_overlay_grava_png(tmp_path):
    src = tmp_path / "mapa.png"
    assert cv2.imwrite(str(src), _blank())
    zm = _zm()
    zm["source"] = str(src)
    out = tmp_path / "out" / "overlay.png"
    p = write_trades_overlay(zm, [_trade()], out, fit=FIT,
                             kinds={"D1": "diagonal"}, title="B")
    assert p == out and out.exists() and out.stat().st_size > 0
    img = cv2.imread(str(out))
    assert img.shape == (600, 800, 3)


def test_time_anchors_principal_resolvem_no_indice_m15():
    """Regressão: as 2 âncoras do mapa principal precisam estar dentro do
    dataset — a antiga (1245, 2026-12-21) ficava fora (dataset fecha
    2026-12-15 04:45) → fit None → overlay no fallback de relógio.
    """
    anchors = map_calibration("magic/mapa até 21 dez.png")[1]
    assert anchors is TIME_ANCHORS
    idx = pd.read_csv(ROOT / "dataset" / "XAUUSD_M15.csv", index_col=0,
                      parse_dates=True, usecols=[0]).index
    for _px, ts in anchors:
        # convenção do repo: dígitos literais, tz cortado sem converter
        t = pd.Timestamp(ts).tz_localize(None)
        assert idx[0] <= t <= idx[-1], f"ancora fora do dataset: {ts}"
    fit = fit_x_by_bar(anchors, idx)
    assert fit is not None and fit.n_anchors == 2
    # eixo medido na imagem 2026-12-20: 0.653 px/bar (envelope x CSV)
    assert 0.60 <= fit.slope <= 0.70
    # a ancora px=839 fixa a ULTIMA VELA da imagem (x=840 = barra
    # 2026-12-15 04:45, medicao envelope HANDOFF-OVERLAY-ENTRADAS §3) —
    # pega typo no px da ancora (o check de slope so pega ~40px). Antes
    # do refresh (HANDOFF-MINMAP-M5 §3) essa barra era tambem a ultima do
    # dataset (check 800..870); o M15 foi estendido ate 12-20 23:00 e a
    # barra final cai na faixa futura do mapa — marcadores fora do ROI
    # sao pulados pelo trade_overlay.
    i_img_end = idx.get_loc(pd.Timestamp("2026-12-15 04:45"))
    assert abs((fit.slope * i_img_end + fit.intercept) - 840.0) <= 2.0
