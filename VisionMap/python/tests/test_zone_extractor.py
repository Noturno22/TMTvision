from __future__ import annotations

from datetime import datetime

import cv2
import numpy as np
import pytest

from VisionMap.python.axis_calibration import (
    ROI,
    detect_chart_roi,
    detect_horizontal_lines,
    fit_price_scale,
    fit_time_scale,
)
from VisionMap.python.ref_levels import (
    REF_LEVELS,
    REF_LEVELS_BIG_VIEW,
    REF_LEVELS_BIGMAP,
    REF_LEVELS_ESTUDO_REACAO,
    REF_LEVELS_M15,
    REF_LEVELS_M30,
    REF_LEVELS_M5,
    REF_LEVELS_MINMAP_M5,
    REF_LEVELS_NEW_ESTUDO,
    REF_LEVELS_XUUSD_AULA,
    TIME_ANCHORS_BIG_VIEW,
    TIME_ANCHORS_BIGMAP,
    TIME_ANCHORS_ESTUDO_REACAO,
    TIME_ANCHORS_M15,
    TIME_ANCHORS_M30,
    TIME_ANCHORS_M5,
    TIME_ANCHORS_MINMAP_M5,
    TIME_ANCHORS_NEW_ESTUDO,
    TIME_ANCHORS_XUUSD_AULA,
    map_calibration,
    map_bar_shift,
    map_roi,
)
from VisionMap.python.zone_extractor import (
    _chart_center,
    add_nodes,
    consensus_gann_scale,
    detect_diagonals,
    detect_pink_zones,
    endpoint_gann_scale,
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
    # sem diagonais => fallback no meio do ROI
    assert zm["chart_center"]["pixel_x"] == pytest.approx(
        (zm["roi"]["x0"] + zm["roi"]["x1"]) / 2)
    assert zm["chart_center"]["vertical"] is None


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
    assert _count_color(out, (255, 0, 255)) > 0
    assert _count_color(out, (0, 255, 255)) > 0
    cc = zm["chart_center"]
    assert cc["left"] == "passado"
    assert cc["right"] == "futuro"
    assert cc["pixel_x"] == pytest.approx((zm["roi"]["x0"] + zm["roi"]["x1"]) / 2)


def _diag(x1, y1, x2, y2, idx=0):
    return {"id": f"D{idx}", "from": {"x": float(x1), "y": float(y1)},
            "to": {"x": float(x2), "y": float(y2)}}


def test_chart_center_fallback_roi_mid():
    roi = ROI(10, 20, 610, 420)
    cc = _chart_center([], [], roi)
    assert cc["pixel_x"] == pytest.approx(310.0)
    assert cc["vertical"] is None
    assert cc["left"] == "passado"
    assert cc["right"] == "futuro"
    # sem par utilizavel (so uma diagonal) tambem cai no meio do ROI
    cc = _chart_center([_diag(0, 0, 100, 100)], [], roi)
    assert cc["pixel_x"] == pytest.approx(310.0)
    assert cc["vertical"] is None


def test_chart_center_snaps_to_vertical():
    roi = ROI(0, 0, 800, 600)
    # X das duas diagonais cruzando em x=300; vertical V8 em 304 (4 px)
    pos = _diag(0, 0, 600, 600, 0)
    neg = _diag(0, 600, 600, 0, 1)
    verticals = [{"id": "V7", "pixel_x": 200.0}, {"id": "V8", "pixel_x": 304.0}]
    cc = _chart_center([neg, pos], verticals, roi)
    assert cc["pixel_x"] == pytest.approx(304.0)
    assert cc["vertical"] == "V8"


def test_chart_center_keeps_crossing_beyond_snap_tolerance():
    roi = ROI(0, 0, 800, 600)
    # mesmo cruzamento em x=300, vertical mais proxima a 30 px (> 8 px)
    pos = _diag(0, 0, 600, 600, 0)
    neg = _diag(0, 600, 600, 0, 1)
    verticals = [{"id": "V8", "pixel_x": 330.0}]
    cc = _chart_center([pos, neg], verticals, roi)
    assert cc["pixel_x"] == pytest.approx(300.0, abs=1e-6)
    assert cc["vertical"] is None


def test_render_overlay_uses_chart_center_pixel_x():
    img = _blank(400, 300)
    zm = {
        "roi": {"x0": 0, "y0": 0, "x1": 399, "y1": 299},
        "chart_center": {"pixel_x": 123.0, "left": "passado",
                         "right": "futuro", "vertical": None},
        "horizontals": [], "verticals": [], "diagonals": [], "zones": [],
    }
    out = render_overlay(zm, img)
    col = out[:, 123]
    assert _count_color(col, (0, 255, 255)) > 0
    assert _count_color(out[:, 200], (0, 255, 255)) == 0


def test_render_overlay_label_offset():
    img = _blank(400, 300)
    zm = {
        "roi": {"x0": 0, "y0": 0, "x1": 399, "y1": 299},
        "horizontals": [], "verticals": [], "zones": [],
        "diagonals": [
            {"id": "D0", "from": {"x": 10.0, "y": 10.0},
             "to": {"x": 310.0, "y": 60.0}, "ratio": 0.5,
             "label_offset": [150, 40]},
        ],
    }
    out = render_overlay(zm, img)
    # caixa preta do rotulo deslocada perto de (10+150, 10+40)
    # (linha 38+ porque as caixas PASSADO/FUTURO terminam na linha 37)
    win = out[38:56, 150:230]
    assert _count_color(win, (0, 0, 0)) > 50
    # sem offset a mesma janela fica limpa (controle)
    zm["diagonals"][0].pop("label_offset")
    out2 = render_overlay(zm, img)
    assert _count_color(out2[38:56, 150:230], (0, 0, 0)) == 0


def test_endpoint_gann_scale_from_diagonal_nodes():
    cands = [
        {"from": {"x": 150.0, "y": 53.0}, "to": {"x": 1023.0, "y": 567.0}},
        {"from": {"x": 150.0, "y": 567.0}, "to": {"x": 1023.0, "y": 53.0}},
        {"from": {"x": 150.0, "y": 310.0}, "to": {"x": 586.0, "y": 53.0}},
    ]
    scale = endpoint_gann_scale(cands)
    assert scale == pytest.approx((1023.0 - 150.0) / (567.0 - 53.0), rel=0.05)


def test_endpoint_gann_scale_rejects_scattered_nodes():
    cands = [
        {"from": {"x": float(a), "y": float(b)}, "to": {"x": float(c), "y": float(d)}}
        for a, b, c, d in (
            (10, 20, 300, 400), (57, 91, 611, 250), (143, 311, 890, 60),
            (219, 77, 401, 512), (366, 488, 950, 130), (77, 402, 150, 590),
        )
    ]
    assert endpoint_gann_scale(cands) is None


def test_consensus_gann_scale_keeps_prior_without_margin():
    slopes = [0.5, 1.0, 2.0] * 4 + [4.25]
    assert consensus_gann_scale(slopes, 1.0) == pytest.approx(1.0)


def test_consensus_gann_scale_keeps_good_prior():
    slopes = [0.296, 0.5888, 1.1898] * 4
    assert consensus_gann_scale(slopes, 1.6965) == pytest.approx(1.6965)


def test_gann_gate_rejects_non_gann_diagonal(cfg):
    img = _draw(_blank(), (((100, 50), (150, 450)),))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gated = detect_diagonals(gray, _roi(img), cfg, h_step_px=40.0, v_step_px=40.0)
    assert gated == []
    assert len(detect_diagonals(gray, _roi(img), cfg)) == 1


def test_gann_filter_off_keeps_non_gann_with_steps(cfg):
    """POSITIVO (B2): com gann_filter=False a escala é calculada mas a
    linha não-Gann é mantida; o default (ligado) continua descartando."""
    img = _draw(_blank(), (((100, 50), (150, 450)),))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    kept = detect_diagonals(gray, _roi(img), cfg, h_step_px=40.0,
                            v_step_px=40.0, gann_filter=False)
    assert len(kept) == 1
    assert kept[0]["gann_scale"] == pytest.approx(1.0)
    assert detect_diagonals(gray, _roi(img), cfg,
                            h_step_px=40.0, v_step_px=40.0) == []


def test_gann_filter_off_computes_scale_without_v_step(cfg):
    """POSITIVO (B2): v_step_px ausente (mapa com 1 vertical) não impede a
    escala quando o filtro está desligado — todos os candidatos saem com
    gann_scale preenchido."""
    img = _draw(_blank(), FIVE_LINES)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    diags = detect_diagonals(gray, _roi(img), cfg, h_step_px=40.0,
                             gann_filter=False)
    assert len(diags) == 5
    assert all(d["gann_scale"] for d in diags)


def test_extract_zones_no_gann_filter_passthrough(cfg):
    """POSITIVO (B2): extract_zones(gann_filter=False) mantém a diagonal
    não-Gann que o default descartaria, com ratio_estimated=true."""
    img = _grid_with_diagonal()
    cv2.line(img, (0, 250), (400, 390), (0, 0, 0), 1, cv2.LINE_8)
    kw = dict(
        price_scale=(3900.0, 3500.0),
        time_anchors=[(1, "2026-11-25T00:00:00+00:00"),
                      (400, "2026-12-25T00:00:00+00:00")],
        cfg=cfg,
    )
    zm_def = extract_zones(img, **kw)
    zm_off = extract_zones(img, **kw, gann_filter=False)
    assert len(zm_def["diagonals"]) == 1
    assert len(zm_off["diagonals"]) == 2
    est = [d for d in zm_off["diagonals"] if d["ratio_estimated"]]
    assert len(est) == 1
    assert all(d["angle_deg"] is not None for d in zm_off["diagonals"])


def test_map_calibration_dispatch_por_imagem():
    refs, anchors = map_calibration("magic/mapa big view.png")
    assert refs is REF_LEVELS_BIG_VIEW
    assert anchors is TIME_ANCHORS_BIG_VIEW
    assert len(refs) == 19
    assert refs == sorted(refs, reverse=True)
    # case-insensitive e caminho com barras invertidas
    assert map_calibration("MAGIC\\Mapa Big View.PNG")[0] is REF_LEVELS_BIG_VIEW
    # default (principal e qualquer desconhecido) = ref set da Fase 0
    for path in ("magic/mapa até 21 dez.png", "outra imagem qualquer.png"):
        default_refs, default_anchors = map_calibration(path)
        assert default_refs is REF_LEVELS
        assert default_anchors is not TIME_ANCHORS_BIG_VIEW


def test_map_calibration_dispatch_aula_xuusd():
    aula = ("magic/diagonais/1. XUUSD h1 - O melhor exemplo e aula para se "
            "treinar e mostar o quanto lucrativa is .png")
    refs, anchors = map_calibration(aula)
    assert refs is REF_LEVELS_XUUSD_AULA
    assert anchors is TIME_ANCHORS_XUUSD_AULA
    assert len(refs) == 13
    assert refs == sorted(refs, reverse=True)
    assert len(anchors) == 10
    # case-insensitive
    assert map_calibration(aula.upper())[0] is REF_LEVELS_XUUSD_AULA
    # principal e big view inalterados
    assert map_calibration("magic/mapa até 21 dez.png")[0] is REF_LEVELS
    assert map_calibration("magic/mapa big view.png")[0] is REF_LEVELS_BIG_VIEW


def test_map_calibration_dispatch_bigmap_ate_2030():
    refs, anchors = map_calibration("magic/bigmap até 2030.png")
    assert refs is REF_LEVELS_BIGMAP
    assert anchors is TIME_ANCHORS_BIGMAP
    assert len(refs) == 16
    assert refs == sorted(refs, reverse=True)
    assert len(anchors) == 11
    # âncoras em ordem crescente de x e datas monotônicas
    assert [a[0] for a in anchors] == sorted(a[0] for a in anchors)
    # case-insensitive e caminho com barras invertidas
    assert map_calibration("MAGIC\\BigMap Até 2030.PNG")[0] is REF_LEVELS_BIGMAP
    # os demais dispatches não mudam
    assert map_calibration("magic/mapa até 21 dez.png")[0] is REF_LEVELS
    assert map_calibration("magic/mapa big view.png")[0] is REF_LEVELS_BIG_VIEW


def test_map_roi_override_somente_aula():
    aula = ("magic/diagonais/1. XUUSD h1 - O melhor exemplo e aula para se "
            "treinar e mostar o quanto lucrativa is .png")
    assert map_roi(aula) == (0, 0, 1137, 552)
    assert map_roi("MAGIC\\DIAGONAIS\\1. XUUSD H1 ....PNG") == (0, 0, 1137, 552)
    # sem override nos mapas existentes
    assert map_roi("magic/mapa até 21 dez.png") is None
    assert map_roi("magic/mapa big view.png") is None
    assert map_roi("outra imagem qualquer.png") is None


# Stems reais das 3 imagens de magic/diagonais/ (Passo 2 — 2026-12-20).
_M5_IMG = "magic/diagonais/mapa estudi de reacao a linhas.png"
_M15_IMG = ("magic/diagonais/mapa estudi de reacao a linhas diagonais - "
            "continue.png")
_M30_IMG = ("magic/diagonais/1. XUUSD m30 - boas reaçõ es ( marce todos os "
            "toque em diagonais e aprenda as reacoes.png")


def test_map_calibration_dispatch_diagonais_m5_m15_m30():
    refs, anchors = map_calibration(_M5_IMG)
    assert refs is REF_LEVELS_M5
    assert anchors is TIME_ANCHORS_M5
    assert len(refs) == 2
    assert refs == sorted(refs, reverse=True)
    assert len(anchors) == 12

    refs, anchors = map_calibration(_M15_IMG)
    assert refs is REF_LEVELS_M15
    assert anchors is TIME_ANCHORS_M15
    assert len(refs) == 5
    assert refs == sorted(refs, reverse=True)
    assert len(anchors) == 24

    refs, anchors = map_calibration(_M30_IMG)
    assert refs is REF_LEVELS_M30
    assert anchors is TIME_ANCHORS_M30
    assert len(refs) == 7
    assert refs == sorted(refs, reverse=True)
    assert len(anchors) == 10

    # âncoras em ordem crescente de x e datas monotônicas nos 3
    for anchors in (TIME_ANCHORS_M5, TIME_ANCHORS_M15, TIME_ANCHORS_M30):
        assert [a[0] for a in anchors] == sorted(a[0] for a in anchors)
        assert [a[1] for a in anchors] == sorted(a[1] for a in anchors)
    # case-insensitive
    assert map_calibration(_M15_IMG.upper())[0] is REF_LEVELS_M15


def test_map_calibration_ordem_needles_m5_vs_m15():
    """Stem do M5 é prefixo do M15 — M15 precisa casar primeiro (§1 do handoff)."""
    # se o needle do M5 viesse antes, o M15 cairia no calibration do M5
    assert map_calibration(_M15_IMG)[0] is REF_LEVELS_M15
    assert map_calibration(_M5_IMG)[0] is REF_LEVELS_M5
    # e o M5 não pode casar no needle do M15
    assert "diagonais - continue" not in _M5_IMG.lower()
    # outros mapas seguem no default / dispatch antigo
    assert map_calibration("magic/mapa até 21 dez.png")[0] is REF_LEVELS
    assert map_calibration("magic/mapa big view.png")[0] is REF_LEVELS_BIG_VIEW
    assert map_calibration("magic/bigmap até 2030.png")[0] is REF_LEVELS_BIGMAP


def test_map_roi_override_diagonais_m5_m15_m30():
    assert map_roi(_M5_IMG) == (0, 0, 1206, 507)
    assert map_roi(_M15_IMG) == (0, 0, 1223, 550)
    assert map_roi(_M30_IMG) == (0, 0, 1230, 504)
    # ordem dos needles também vale para ROI_OVERRIDES
    assert map_roi(_M15_IMG.upper()) == (0, 0, 1223, 550)
    # sem override nos demais mapas
    assert map_roi("magic/mapa até 21 dez.png") is None
    assert map_roi("magic/bigmap até 2030.png") is None
    assert map_roi("outra imagem qualquer.png") is None


# Fase 2 (2026-12-20): mapa 4h new estudo — HANDOFF-FASE2-CALIBRACAO-M5H1.
_NEW_IMG = "magic/diagonais/new estudo.png"


def test_map_calibration_dispatch_new_estudo():
    refs, anchors = map_calibration(_NEW_IMG)
    assert refs is REF_LEVELS_NEW_ESTUDO
    assert anchors is TIME_ANCHORS_NEW_ESTUDO
    assert len(refs) == 5
    assert refs == sorted(refs, reverse=True)
    assert len(anchors) == 8
    # âncoras em ordem crescente de x e datas monotônicas
    assert [a[0] for a in anchors] == sorted(a[0] for a in anchors)
    assert [a[1] for a in anchors] == sorted(a[1] for a in anchors)
    # case-insensitive + needle único não colide com os demais stems
    assert map_calibration(_NEW_IMG.upper())[0] is REF_LEVELS_NEW_ESTUDO
    assert map_calibration("magic/mapa até 21 dez.png")[0] is REF_LEVELS
    assert map_calibration("magic/bigmap até 2030.png")[0] is REF_LEVELS_BIGMAP
    assert map_calibration(_M30_IMG)[0] is REF_LEVELS_M30


def test_map_roi_override_new_estudo():
    # y0=46 inclui a linha y50-53 (4228.589); y1=518 antes da faixa de tempo
    assert map_roi(_NEW_IMG) == (0, 46, 1171, 518)
    assert map_roi(_NEW_IMG.upper()) == (0, 46, 1171, 518)
    # demais mapas inalterados
    assert map_roi("magic/mapa até 21 dez.png") is None
    assert map_roi(_M15_IMG) == (0, 0, 1223, 550)


# Minmap M5 (2026-12-20): `magic/Minmap_m5/m5.png` — HANDOFF-MINMAP-M5.
_MINMAP_IMG = "magic/Minmap_m5/m5.png"


def test_map_calibration_dispatch_minmap_m5():
    refs, anchors = map_calibration(_MINMAP_IMG)
    assert refs is REF_LEVELS_MINMAP_M5
    assert anchors is TIME_ANCHORS_MINMAP_M5
    assert len(refs) == 11
    assert refs == sorted(refs, reverse=True)
    # 7 âncoras (sessão contínua de 18/12) — as 3 de gap (17/12 22:00,
    # sábado) ficam em TIME_ANCHORS_MINMAP_M5_WALLCLOCK_ONLY
    assert len(anchors) == 7
    # âncoras em ordem crescente de x e datas monotônicas
    assert [a[0] for a in anchors] == sorted(a[0] for a in anchors)
    assert [a[1] for a in anchors] == sorted(a[1] for a in anchors)
    # case-insensitive + needle "m5" único: não colide com nenhum outro stem
    assert map_calibration(_MINMAP_IMG.upper())[0] is REF_LEVELS_MINMAP_M5
    assert map_calibration(_M30_IMG)[0] is REF_LEVELS_M30
    assert map_calibration(_M15_IMG)[0] is REF_LEVELS_M15
    assert map_calibration(_M5_IMG)[0] is REF_LEVELS_M5
    assert map_calibration(_NEW_IMG)[0] is REF_LEVELS_NEW_ESTUDO
    assert map_calibration("magic/mapa até 21 dez.png")[0] is REF_LEVELS


def test_map_roi_override_minmap_m5():
    # y1=678: a faixa de rótulos de tempo fica em y679-697 (fora do ROI)
    assert map_roi(_MINMAP_IMG) == (1, 1, 1264, 678)
    assert map_roi(_MINMAP_IMG.upper()) == (1, 1, 1264, 678)
    # demais mapas inalterados
    assert map_roi(_NEW_IMG) == (0, 46, 1171, 518)
    assert map_roi(_M15_IMG) == (0, 0, 1223, 550)
    assert map_roi("magic/mapa até 21 dez.png") is None
    assert map_roi("outra imagem qualquer.png") is None


def test_minmap_m5_time_anchors_fit_residual():
    """Fit do rodapé: 0.53634 px/min (2.682 px/barra M5) e resíduo <1px."""
    fit = fit_time_scale(TIME_ANCHORS_MINMAP_M5)
    assert fit is not None
    # a = segundos por px (0.53634 px/min = 111.87 s/px)
    assert fit.a == pytest.approx(111.869, rel=1e-3)
    assert 60.0 / fit.a == pytest.approx(0.53634, rel=1e-3)
    residuals = [
        abs(fit.to_x(datetime.fromisoformat(ts).timestamp()) - x)
        for x, ts in TIME_ANCHORS_MINMAP_M5
    ]
    assert max(residuals) < 1.0
    # as 7 âncoras cobrem a sessão contínua de 18/12 (00:00 → 21:30 = 21.5h);
    # fit_time_scale extrapola p/ o resto do rodapé (x=1 e x=1264)
    t0 = datetime.fromisoformat(TIME_ANCHORS_MINMAP_M5[0][1]).timestamp()
    t1 = datetime.fromisoformat(TIME_ANCHORS_MINMAP_M5[-1][1]).timestamp()
    assert (t1 - t0) / 3600.0 == pytest.approx(21.5, abs=0.01)


def test_minmap_m5_ref_levels_fit_residual():
    """Fit y→preço das 11 refs: resíduo <1px (0.63 medido na medição)."""
    ys = np.array([28.5, 83.0, 137.0, 190.0, 243.5, 287.5, 349.5, 414.0,
                   511.0, 564.0, 670.5])
    prices = np.array(REF_LEVELS_MINMAP_M5)
    a, b = np.polyfit(ys, prices, 1)
    assert a == pytest.approx(-0.143370, rel=1e-4)
    assert b == pytest.approx(3723.5557, abs=0.01)
    residuals_px = np.abs((a * ys + b) - prices) / abs(a)
    assert residuals_px.max() < 1.0


def _grid_with_diagonal(size=401):
    """Grade H+V com uma diagonal — base dos testes de nodes[]."""
    img = np.full((size, size, 3), 255, np.uint8)
    for v in range(0, size, 40):
        cv2.line(img, (0, v), (size - 1, v), (0, 0, 0), 1, cv2.LINE_8)
        cv2.line(img, (v, 0), (v, size - 1), (0, 0, 0), 1, cv2.LINE_8)
    cv2.line(img, (0, 0), (399, 399), (0, 0, 0), 1, cv2.LINE_8)
    return img


def _extract_grid(cfg, **kw):
    return extract_zones(
        _grid_with_diagonal(),
        price_scale=(3900.0, 3500.0),
        time_anchors=[(1, "2026-11-25T00:00:00+00:00"),
                      (400, "2026-12-25T00:00:00+00:00")],
        cfg=cfg, **kw,
    )


def test_extract_zones_persist_nodes_with_calibration(cfg):
    zm = _extract_grid(cfg)
    nodes = zm["nodes"]
    assert nodes, "H+D sintética deveria gerar nós"
    for n in nodes:
        assert n["id"].startswith("N")
        assert len(n["lines"]) == 2 and len(n["kinds"]) == 2
        assert "D" in n["kinds"], "nó exige ao menos 1 diagonal"
        assert n["price"] is not None
        assert n["time"] is not None and n["time"].endswith("Z")
        assert 3500.0 <= n["price"] <= 3900.0
    ids = [n["id"] for n in nodes]
    assert ids == [f"N{i}" for i in range(len(nodes))]


def test_extract_zones_nodes_null_without_calibration(cfg):
    zm = extract_zones(_grid_with_diagonal(), cfg=cfg)
    nodes = zm["nodes"]
    assert nodes, "sem calibração os nós continuam existindo (pixel)"
    for n in nodes:
        assert n["price"] is None, "sem price_scale → price null, nunca chute"
        assert n["time"] is None, "sem time_scale → time null"
        assert n["pixel_x"] is not None and n["pixel_y"] is not None


def test_add_nodes_backfill_recomputes_from_json(cfg):
    zm = _extract_grid(cfg)
    expected = zm["nodes"]
    assert expected
    zm.pop("nodes")
    out = add_nodes(zm)
    assert out["nodes"] == expected


def test_extract_persists_time_anchors_for_bar_index_mode(cfg):
    """D2 (§8.10): âncoras brutas entram no JSON p/ o ZoneMapSource refazer
    o eixo no índice de barra; sem calibração a chave é None (fallback)."""
    zm = _extract_grid(cfg)
    assert zm["time_anchors"] == [
        [1.0, "2026-11-25T00:00:00+00:00"],
        [400.0, "2026-12-25T00:00:00+00:00"],
    ]
    # S3.4: offset índice junto das âncoras — array sem nome de mapa = 0
    assert zm["time_anchors_bar_shift"] == 0
    zm_sem = extract_zones(_grid_with_diagonal(), cfg=cfg)
    assert zm_sem["time_anchors"] is None
    assert "time_anchors_bar_shift" not in zm_sem
    # nome de mapa com offset (dispatch do ref_levels) → chave 4
    zm_named = extract_zones(
        _grid_with_diagonal(), cfg=cfg, map_name=_REACAO_IMG,
        time_anchors=[(1.0, "2026-11-25T00:00:00+00:00"),
                      (400.0, "2026-12-25T00:00:00+00:00")])
    assert zm_named["time_anchors_bar_shift"] == 4
    # caller pode forçar o valor (ex.: calibração medida à mão)
    zm_forced = extract_zones(
        _grid_with_diagonal(), cfg=cfg,
        time_anchors=[(1.0, "2026-11-25T00:00:00+00:00")],
        time_anchors_bar_shift=7)
    assert zm_forced["time_anchors_bar_shift"] == 7


def test_nodes_exclude_hxv_grid_crossings():
    """Só cruzamentos com diagonal viram nó (HxV fica de fora)."""
    zm = {
        "image_size": {"w": 800, "h": 600},
        "roi": {"x0": 0, "y0": 0, "x1": 799, "y1": 599},
        "price_scale": None,
        "time_scale": None,
        "horizontals": [{"id": "H0", "pixel_y": 300.0}],
        "verticals": [{"id": "V0", "pixel_x": 400.0}],
        "diagonals": [],
    }
    out = add_nodes(zm)
    assert out["nodes"] == []


def test_extract_zones_reports_real_progress_stages(cfg):
    """Callback recebe fases reais do extrator com percentual monotono."""
    events: list[tuple[float, str]] = []
    zm = extract_zones(_grid_with_diagonal(), cfg=cfg,
                       progress=lambda pct, stage: events.append((pct, stage)))
    assert zm["horizontals"]
    stages = [stage for _, stage in events]
    assert "Carregando imagem" in stages
    assert "Detectando ROI" in stages
    assert "Linhas horizontais" in stages
    assert "Linhas verticais" in stages
    assert any("Detectando diagonais" in s for s in stages)
    assert "Nós / interseções" in stages
    assert "Zonemap pronto" in stages
    pcts = [pct for pct, _ in events]
    assert pcts == sorted(pcts)
    assert 0 < pcts[0] and pcts[-1] <= 100


# Estudo reação 23–24/12 (Parte 2, 2026-12-25): needle "resistencia e suporte"
# no fim do stem; a API salva com _safe_stem (ASCII + truncado em 40) e perde
# a needle — dispatch no upload é pelo nome original
# (PythonAI/api/routes/zonemap.py::_run_extract + extract_zones(map_name=...)).
_REACAO_IMG = ("VisionMap/study/diagonais/estudo de reação em diagonais "
               "(vermelho) e resistencia e suporte.png")


def test_map_calibration_dispatch_estudo_reacao():
    refs, anchors = map_calibration(_REACAO_IMG)
    assert refs is REF_LEVELS_ESTUDO_REACAO
    assert anchors is TIME_ANCHORS_ESTUDO_REACAO
    assert len(refs) == 11
    assert refs == sorted(refs, reverse=True)
    # 6 âncoras (23/12 + 24/12) — eixo comprime a parada diária ~1h
    assert len(anchors) == 6
    # âncoras em ordem crescente de x e datas monotônicas
    assert [a[0] for a in anchors] == sorted(a[0] for a in anchors)
    assert [a[1] for a in anchors] == sorted(a[1] for a in anchors)
    # case-insensitive + needle único: não colide com nenhum outro stem
    assert map_calibration(_REACAO_IMG.upper())[0] is REF_LEVELS_ESTUDO_REACAO
    assert map_calibration(_M30_IMG)[0] is REF_LEVELS_M30
    assert map_calibration(_M15_IMG)[0] is REF_LEVELS_M15
    assert map_calibration(_M5_IMG)[0] is REF_LEVELS_M5
    assert map_calibration(_MINMAP_IMG)[0] is REF_LEVELS_MINMAP_M5
    assert map_calibration(_NEW_IMG)[0] is REF_LEVELS_NEW_ESTUDO
    assert map_calibration("magic/mapa até 21 dez.png")[0] is REF_LEVELS


def test_map_roi_override_estudo_reacao():
    # linhas terminam em x=1264; col 1265 = calha; borda y=676; rodapé y>=677
    assert map_roi(_REACAO_IMG) == (0, 0, 1264, 675)
    assert map_roi(_REACAO_IMG.upper()) == (0, 0, 1264, 675)
    # demais mapas inalterados
    assert map_roi(_MINMAP_IMG) == (1, 1, 1264, 678)
    assert map_roi(_M15_IMG) == (0, 0, 1223, 550)
    assert map_roi("magic/mapa até 21 dez.png") is None
    assert map_roi("outra imagem qualquer.png") is None


def test_map_bar_shift_dispatch_s3_4():
    """S3.4: estudo + minmap M15 grande = +4 (relógio da imagem 1h atrás
    do broker); qualquer outro mapa = 0 (sem regressão do fit anterior)."""
    assert map_bar_shift(_REACAO_IMG) == 4
    assert map_bar_shift(_REACAO_IMG.upper()) == 4
    # cópias do upload (underscores) e o arquivo em magic/ (espaços)
    assert map_bar_shift(
        "magic/Minmap_m15/XAUUSD_M15 17.12 TO 25.12.2026 .png") == 4
    assert map_bar_shift(
        "VisionMap/python/zones/upload/XAUUSD_M15_17.12_TO_25.12.2026_.png") == 4
    # fora da lista: 0
    assert map_bar_shift(_M15_IMG) == 0
    assert map_bar_shift(_MINMAP_IMG) == 0
    assert map_bar_shift("magic/mapa até 21 dez.png") == 0
    assert map_bar_shift("outra imagem qualquer.png") == 0


def test_estudo_reacao_ref_levels_fit_residual():
    """Fit y→preço das 11 refs: a=-0.156795, resíduo máx 0.56px (0.55 medido)."""
    ys = np.array([31.25, 96.66, 193.75, 288.62, 355.16, 434.77, 483.21,
                   515.19, 580.31, 598.80, 616.27])
    prices = np.array(REF_LEVELS_ESTUDO_REACAO)
    a, b = np.polyfit(ys, prices, 1)
    assert a == pytest.approx(-0.156795, rel=1e-4)
    assert b == pytest.approx(3673.8658, abs=0.01)
    residuals_px = np.abs((a * ys + b) - prices) / abs(a)
    assert residuals_px.max() < 1.0


def test_estudo_reacao_time_anchors_fit_residual():
    """Fit wall-clock das 6 âncoras: resíduo máx <30min (14.43min medido)."""
    fit = fit_time_scale(TIME_ANCHORS_ESTUDO_REACAO)
    assert fit is not None
    residuals = [
        abs(fit.to_x(datetime.fromisoformat(ts).timestamp()) - x)
        for x, ts in TIME_ANCHORS_ESTUDO_REACAO
    ]
    assert max(residuals) < 1800.0


def test_extract_zones_roi_dispatch_by_map_name(cfg):
    """`map_name` despacha o ROI override quando `source` é array (upload)."""
    img = np.full((700, 1400, 3), 255, np.uint8)
    zm = extract_zones(img, cfg=cfg, map_name=_REACAO_IMG)
    roi = zm["roi"]
    assert (roi["x0"], roi["y0"], roi["x1"], roi["y1"]) == (0, 0, 1264, 675)
    # sem map_name: detect_chart_roi do array inteiro (sem override)
    zm2 = extract_zones(img, cfg=cfg)
    assert (zm2["roi"]["x0"], zm2["roi"]["y0"],
            zm2["roi"]["x1"], zm2["roi"]["y1"]) == (0, 0, 1399, 699)
