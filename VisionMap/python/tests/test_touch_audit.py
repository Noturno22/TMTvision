"""Fase 4.1 — touch_audit: episódios de toque, label/latência e overlay."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from VisionMap.python.labels import LABEL_BREAK, LABEL_REJECT, _origin_side
from VisionMap.python.touch_audit import (
    AUDIT_COLUMNS,
    TOUCH_KINDS,
    XFit,
    fit_x_by_bar,
    iter_touches,
    parse_kinds,
    render_touch_overlay,
    touch_legend,
    touch_point,
    touch_xy,
    touch_xy_time,
    write_catalog,
)
from VisionMap.python.zone_sources import ZoneMapSource


def _bars(n=300, start="2026-11-20") -> pd.DataFrame:
    """Série com 2 visitas à zona 3600: REJECT (3 barras) e BREAK (2 barras)."""
    idx = pd.date_range(start, periods=n, freq="15min")
    close = np.full(n, 3610.0)
    close[100:103] = 3600.0        # visita 1 (toque de 3 barras) -> REJECT
    close[103:150] = 3620.0        # afasta p/ cima (lado origem +1)
    close[150:152] = 3600.0        # visita 2 (toque de 2 barras) -> BREAK
    close[152:] = 3580.0           # atravessa p/ baixo
    return pd.DataFrame(
        {
            "open": np.roll(close, 1),
            "high": close + 1.5,
            "low": close - 1.5,
            "close": close,
            "volume": np.full(n, 1000.0),
        },
        index=idx,
    )


def _bars_pierce(n=300, start="2026-11-20") -> pd.DataFrame:
    """Episódio em que a âncora só encosta e a barra seguinte fura fundo.

    Zona 3600 (diagonal horizontal do `_zonemap`): barra 100 tem low 3599.5
    (só encosta via tol), barra 101 tem low 3590 = pivo de maior penetração
    no lado de origem (preço veio de cima -> wick baixo), barra 102 3599.0.
    """
    idx = pd.date_range(start, periods=n, freq="15min")
    open_ = np.full(n, 3610.0)
    high = np.full(n, 3611.5)
    low = np.full(n, 3608.5)
    close = np.full(n, 3610.0)
    for i, lo in ((100, 3599.5), (101, 3590.0), (102, 3599.0)):
        open_[i] = 3605.0
        high[i] = 3606.0
        low[i] = lo
        close[i] = 3602.0            # fecha acima da zona -> lado "acima"
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close,
         "volume": np.full(n, 1000.0)},
        index=idx,
    )


def _zonemap(t0="2026-11-20T00:00:00Z", t1="2026-11-24T00:00:00Z") -> dict:
    return {
        "$schema": "visionmap.zonemap.v1",
        "version": 1,
        "source": "<synthetic>",
        "created_at": "2026-01-01T00:00:00Z",
        "price_scale": {"min": 3400.0, "max": 4000.0, "step": 10.0,
                        "y_top": 0, "y_bottom": 600, "a": -1.0, "b": 4000.0},
        "time_range": {"start": t0, "end": t1},
        "time_scale": {"start": t0, "end": t1,
                       "x_left": 0, "x_right": 1000,
                       "step_px": 10.0, "step_bars": 4.0},
        # y=400 -> preço 3600 constante (from.y == to.y)
        "horizontals": [{"id": "H0", "price": 3600.0, "pixel_y": 400.0,
                         "support_px": 900, "confidence": 1.0}],
        "verticals": [],
        "diagonals": [{"id": "D0",
                       "from": {"x": 0.0, "y": 400.0},
                       "to": {"x": 1000.0, "y": 400.0},
                       "ratio": 1.0}],
        "zones": [],
        "validation": {"ref_levels_matched": 1, "ref_levels_total": 1,
                       "match_rate": 1.0, "passed": True,
                       "discarded_candidates": 0},
    }


def test_two_episodes_labels_latency_and_count():
    m15 = _bars()
    src = ZoneMapSource(_zonemap(), m15.index)
    rows = iter_touches(m15, src)

    assert [r["zone_id"] for r in rows] == ["D0", "D0"]
    assert [r["n_toque_na_zona"] for r in rows] == [1, 2]
    assert [r["bars_in_touch"] for r in rows] == [3, 2]
    assert [r["bar_index"] for r in rows] == [100, 150]
    assert [r["label"] for r in rows] == [LABEL_REJECT, LABEL_BREAK]
    # latência = barra do evento − âncora
    assert rows[0]["label_event_bar"] == 103
    assert rows[0]["latencia_bars"] == 3
    assert rows[1]["label_event_bar"] == 152
    assert rows[1]["latencia_bars"] == 2
    # lado de origem: preço veio de cima nas duas âncoras
    assert rows[0]["lado"] == rows[1]["lado"] == "acima"
    # força: REJECT afastou p/ cima, BREAK cruzou p/ baixo (mesmo lado origem)
    assert rows[0]["reaction_atr"] >= 0.5
    assert rows[1]["reaction_atr"] >= 0.5


def test_only_diagonals_horizontais_ignoradas():
    m15 = _bars()
    src = ZoneMapSource(_zonemap(), m15.index)
    rows = iter_touches(m15, src)
    assert rows and all(r["zone_kind"] == "diagonal" for r in rows)
    assert all(r["zone_id"] != "H0" for r in rows)


def test_warmup_gate_descarta_ancora_cedo():
    m15 = _bars()
    src = ZoneMapSource(_zonemap(), m15.index)
    rows = iter_touches(m15, src, warmup=120)
    assert [r["bar_index"] for r in rows] == [150]


def test_label_bate_com_resolve_label_independente():
    from VisionMap.python.labels import N_LABEL_BARS, resolve_label

    m15 = _bars()
    src = ZoneMapSource(_zonemap(), m15.index)
    rows = iter_touches(m15, src)
    closes = m15["close"].to_numpy(dtype=float)
    highs = m15["high"].to_numpy(dtype=float)
    lows = m15["low"].to_numpy(dtype=float)
    from VisionMap.python.market_data import atr

    atr14 = atr(m15, 14).to_numpy(dtype=float)
    for r in rows:
        i = r["bar_index"]
        lab, ev = resolve_label(
            r["zone_price"], i, (closes, highs, lows),
            n_bars=N_LABEL_BARS, atr14=float(atr14[i]),
        )
        assert lab == r["label"]
        assert ev == r["label_event_bar"]
        side = _origin_side(closes[i], closes[i - 1], r["zone_price"])
        assert r["lado"] == ("acima" if side > 0 else "abaixo")


def test_touch_xy_time_ancoras_do_espaco_da_imagem():
    """Fallback de relógio: x linear no time_scale (mantido p/ mapas s/ âncoras)."""
    zm = _zonemap()
    t_left = pd.Timestamp(zm["time_scale"]["start"]).value
    t_right = pd.Timestamp(zm["time_scale"]["end"]).value
    x0, y0 = touch_xy_time(t_left, 4000.0, zm)     # preço = b -> y = 0
    x1, _ = touch_xy_time(t_right, 4000.0, zm)
    _, y1 = touch_xy_time(t_left, 3400.0, zm)      # a=-1, b=4000 -> y = 600
    assert (x0, y0) == (0.0, 0.0)
    assert x1 == 1000.0
    assert y1 == 600.0


def test_fit_x_by_bar_recupera_reta_das_ancoras():
    """3 âncoras colineares no índice -> slope/intercept exatos, resíduo ~0."""
    idx = pd.date_range("2026-11-20", periods=300, freq="15min")
    slope, intercept = 4.0, 100.0
    anchors = [
        (slope * i + intercept, idx[i]) for i in (10, 100, 290)
    ]
    fit = fit_x_by_bar(anchors, idx)
    assert fit is not None
    assert fit.slope == pytest.approx(slope, rel=1e-9)
    assert fit.intercept == pytest.approx(intercept, abs=1e-6)
    assert fit.max_resid < 1e-6
    assert fit.n_anchors == 3


def test_fit_x_by_bar_ancora_fora_do_indice_e_descartada():
    """Âncora fora do M15 (antes/depois) não entra; <2 válidas -> None."""
    idx = pd.date_range("2026-11-20", periods=100, freq="15min")
    assert fit_x_by_bar([], idx) is None
    assert fit_x_by_bar([(10.0, "2026-09-01T00:00:00+00:00")], idx) is None
    misto = [(10.0, idx[5]), (20.0, "2026-09-01T00:00:00+00:00")]
    assert fit_x_by_bar(misto, idx) is None
    ok = fit_x_by_bar(misto + [(30.0, idx[15])], idx)
    assert ok is not None and ok.n_anchors == 2


def test_fit_x_by_bar_bar_shift():
    """S3.4: bar_shift=+4 mantém slope, corta intercept 4×slope.

    Equivale a x_imagem(j) = fit_sem_shift(j − 4) — o relógio da imagem
    está 1h atrás do broker; âncora cuja posição+4 sai do índice é
    descartada (pausa do fim de semana não é ts+1h — é índice).
    """
    idx = pd.date_range("2026-11-20", periods=300, freq="15min")
    slope, intercept = 4.0, 100.0
    anchors = [(slope * i + intercept, idx[i]) for i in (10, 100, 280)]
    base = fit_x_by_bar(anchors, idx)
    shift = fit_x_by_bar(anchors, idx, bar_shift=4)
    assert base is not None and shift is not None
    assert shift.slope == pytest.approx(base.slope, rel=1e-9)
    assert shift.intercept == pytest.approx(
        base.intercept - 4 * base.slope, abs=1e-6)
    j = 150.0
    assert (shift.slope * j + shift.intercept
            == pytest.approx(base.slope * (j - 4) + base.intercept))
    # 297+4=301 > 299 -> fora do índice: só sem shift entra (4 âncoras)
    com_fim = anchors + [(999.0, idx[297])]
    assert fit_x_by_bar(com_fim, idx).n_anchors == 4
    assert fit_x_by_bar(com_fim, idx, bar_shift=4).n_anchors == 3


def test_touch_xy_usa_bar_index_e_price_scale():
    """x vem do fit por bar_index; y continua (price-b)/a do zonemap."""
    zm = _zonemap()
    fit = XFit(0.977895712, -1207.26324, 0.73, 10)
    x, y = touch_xy(1290, 3600.0, zm, fit)
    assert x == pytest.approx(0.977895712 * 1290 - 1207.26324)
    assert y == pytest.approx(400.0)          # (3600-4000)/(-1)


def test_touch_point_fora_do_roi_devolve_none():
    zm = _zonemap()
    zm["roi"] = {"x0": 0, "y0": 0, "x1": 1137, "y1": 552}
    m15 = _bars()
    src = ZoneMapSource(zm, m15.index)
    rows = iter_touches(m15, src)
    r = rows[0]                                # barra 100, wick low 3598.5
    # x = 5*100 = 500, y = (3598.5-4000)/(-1) = 401.5 -> dentro
    assert touch_point(r, zm, XFit(5.0, 0.0, 0.0, 2), 1191, 576) == (500.0, 401.5)
    # intercept joga x para 1200 > x1=1137 -> fora
    assert touch_point(r, zm, XFit(5.0, 700.0, 0.0, 2), 1191, 576) is None
    # preço cujo y = 600 > y1=552 -> fora (margem de tempo da imagem)
    r_low = dict(r, zone_price=3400.0, wick_price=3400.0)
    assert touch_point(r_low, zm, XFit(5.0, 0.0, 0.0, 2), 1191, 576) is None


def test_wick_bar_episodio_maior_penetracao():
    """POSITIVO (§3): pivo = barra do episódio que mais fura a linha.

    Âncora 100 só encosta (low 3599.5); barra 101 fura até 3590 -> wick
    nela; `bar_index`/label continuam na âncora (semântica inalterada).
    """
    m15 = _bars_pierce()
    src = ZoneMapSource(_zonemap(), m15.index)
    rows = iter_touches(m15, src)
    r = rows[0]
    assert r["bar_index"] == 100
    assert r["bars_in_touch"] == 3
    assert r["wick_bar"] == 101
    assert r["wick_price"] == 3590.0


def test_touch_point_no_pivo_e_fallback_sem_wick():
    """POSITIVO: x/y do marcador = ponta do wick; NEGATIVE: linha antiga do
    catálogo sem `wick_*` mantém o comportamento pré-§3 (interseção)."""
    zm = _zonemap()
    m15 = _bars_pierce()
    src = ZoneMapSource(zm, m15.index)
    rows = iter_touches(m15, src)
    r = rows[0]
    fit = XFit(5.0, 0.0, 0.0, 2)
    # x = 5*101 = 505; y = (3590-4000)/(-1) = 410.0
    assert touch_point(r, zm, fit, 1191, 576) == (505.0, 410.0)
    old = {"bar_index": 100, "zone_price": 3600.0}
    assert touch_point(old, zm, fit, 1191, 576) == (500.0, 400.0)


def test_render_com_fit_marca_na_ponta_do_wick():
    """POSITIVO: com fit, o marcador sai em x=5*wick_bar, y=wick_price."""
    zm = _zonemap()
    m15 = _bars()
    src = ZoneMapSource(zm, m15.index)
    rows = iter_touches(m15, src)              # bar_index 100 e 150
    fit = XFit(5.0, 0.0, 0.0, 2)               # x = 5*i -> 500 e 750
    img = np.full((600, 1100, 3), 30, dtype=np.uint8)
    out = render_touch_overlay(zm, img, rows, fit=fit)
    assert out.shape == img.shape
    # wick low 3598.5 -> y = 401.5 -> cy = round(401.5) = 402 (par)
    assert out[402, 500].tolist() != img[402, 500].tolist()
    assert out[402, 750].tolist() != img[402, 750].tolist()


def test_render_com_fit_fora_da_imagem_nao_desenha():
    """NEGATIVE: fit que joga x fora do gráfico -> só a legenda muda."""
    zm = _zonemap()
    m15 = _bars()
    src = ZoneMapSource(zm, m15.index)
    rows = iter_touches(m15, src)
    fit = XFit(5.0, 5000.0, 0.0, 2)            # x >= 5500 >> 1100
    img = np.full((600, 1100, 3), 30, dtype=np.uint8)
    out = render_touch_overlay(zm, img, rows, fit=fit)
    changed = np.argwhere((out != img).any(axis=2))
    assert changed.size > 0                    # legenda sempre é desenhada
    assert int(changed[:, 0].max()) < 40       # e NENHUM marcador abaixo dela


def test_write_catalog_header_e_linhas(tmp_path):
    m15 = _bars()
    src = ZoneMapSource(_zonemap(), m15.index)
    rows = iter_touches(m15, src)
    path = write_catalog(rows, tmp_path)
    text = path.read_text(encoding="utf-8").strip().splitlines()
    assert text[0].split(",") == AUDIT_COLUMNS
    assert len(text) == 1 + len(rows)


def test_render_touch_overlay_marca_toques():
    zm = _zonemap()
    m15 = _bars()
    src = ZoneMapSource(zm, m15.index)
    rows = iter_touches(m15, src)
    img = np.full((600, 1100, 3), 30, dtype=np.uint8)
    out = render_touch_overlay(zm, img, rows)
    assert out.shape == img.shape
    assert (out != img).any()


def test_colunas_inclinacao_angle_price_rising_ratio():
    """POSITIVO: angle_deg/ratio do mapa viram coluna; <0 => price_rising."""
    zm = _zonemap()
    zm["diagonals"][0]["angle_deg"] = -45.0
    zm["diagonals"][0]["ratio"] = 1.0
    m15 = _bars()
    src = ZoneMapSource(zm, m15.index)
    rows = iter_touches(m15, src)
    assert rows and all(r["angle_deg"] == -45.0 for r in rows)
    assert all(r["price_rising"] is True for r in rows)
    assert all(r["ratio"] == 1.0 for r in rows)


def test_colunas_inclinacao_sem_angle_ficam_vazias():
    """NEGATIVE: mapa sem angle_deg -> colunas vazias (gate nao restringe)."""
    m15 = _bars()
    src = ZoneMapSource(_zonemap(), m15.index)
    rows = iter_touches(m15, src)
    assert rows and all(r["angle_deg"] == "" for r in rows)
    assert all(r["price_rising"] == "" for r in rows)
    assert all(r["ratio"] == 1.0 for r in rows)   # ratio existe no mapa


# ----------------------------------------------------------------------
# kinds (pedido 2026-12-27 — toggle Diagonais/Horizontais no Dashboard)
# ----------------------------------------------------------------------
def test_kinds_default_so_diagonal():
    """default (ou kinds explícito) = comportamento antigo: só D0."""
    m15 = _bars()
    src = ZoneMapSource(_zonemap(), m15.index)
    rows = iter_touches(m15, src, kinds=("diagonal",))
    assert rows and all(r["zone_kind"] == "diagonal" for r in rows)
    assert [r["zone_id"] for r in rows] == ["D0", "D0"]
    # sem kinds nenhum = mesmo resultado (default preservado)
    assert [r["bar_index"] for r in iter_touches(m15, src)] == [100, 150]


def test_kinds_ambos_episodios_dos_dois_kinds():
    """POSITIVO: H0 e D0 no MESMO preço -> episódios dos 2 kinds, iguais."""
    m15 = _bars()
    src = ZoneMapSource(_zonemap(), m15.index)
    rows = iter_touches(m15, src, kinds=("diagonal", "horizontal"))
    assert [(r["zone_kind"], r["zone_id"]) for r in rows] == [
        ("diagonal", "D0"), ("horizontal", "H0"),
        ("diagonal", "D0"), ("horizontal", "H0"),
    ]
    # episódio/lado/label/wick iguais aos da diagonal (preço constante)
    assert [r["n_toque_na_zona"] for r in rows] == [1, 1, 2, 2]
    assert [r["bars_in_touch"] for r in rows] == [3, 3, 2, 2]
    assert [r["label"] for r in rows] == [
        LABEL_REJECT, LABEL_REJECT, LABEL_BREAK, LABEL_BREAK]
    assert all(r["lado"] == "acima" for r in rows)


def test_kinds_somente_horizontal():
    m15 = _bars()
    src = ZoneMapSource(_zonemap(), m15.index)
    rows = iter_touches(m15, src, kinds=("horizontal",))
    assert rows and all(r["zone_kind"] == "horizontal" for r in rows)
    assert [r["zone_id"] for r in rows] == ["H0", "H0"]
    assert [r["n_toque_na_zona"] for r in rows] == [1, 2]


def test_kinds_invalido_levanta_value_error():
    m15 = _bars()
    src = ZoneMapSource(_zonemap(), m15.index)
    with pytest.raises(ValueError, match="kinds invalido"):
        iter_touches(m15, src, kinds=("vertical",))
    with pytest.raises(ValueError, match="kinds vazio"):
        iter_touches(m15, src, kinds=())
    assert set(TOUCH_KINDS) == {"diagonal", "horizontal"}


def test_parse_kinds_default_e_csv():
    """POSITIVO: None/branco → default; csv → tupla na ordem dada."""
    assert parse_kinds(None) == ("diagonal",)
    assert parse_kinds("") == ("diagonal",)
    assert parse_kinds("  ") == ("diagonal",)
    assert parse_kinds("diagonal,horizontal") == ("diagonal", "horizontal")
    assert parse_kinds("horizontal") == ("horizontal",)


def test_parse_kinds_erros():
    """NEGATIVE: kind desconhecido e entrada vazia no csv → ValueError."""
    with pytest.raises(ValueError, match="kinds invalido"):
        parse_kinds("vertical")
    with pytest.raises(ValueError, match="kinds invalido"):
        parse_kinds("diagonal,")
    with pytest.raises(ValueError, match="kinds invalido"):
        parse_kinds(",")


def test_touch_legend_sem_horizontal_mantem_legenda_antiga():
    """NEGATIVE: só diagonais -> base EXATA byte a byte (overlay antigo unchanged)."""
    m15 = _bars()
    src = ZoneMapSource(_zonemap(), m15.index)
    rows = iter_touches(m15, src)
    legend = touch_legend(rows, {"buy": 1, "sell": 1, "none": 0}, drawn=2)
    assert legend == (
        "toques=2/2 BUY=1 SELL=1 toque=0 | "
        "cheio=reject X=break vazado=toque puro")
    assert "D=" not in legend and "H=" not in legend


def test_touch_legend_com_horizontal_ganha_d_e_h():
    m15 = _bars()
    src = ZoneMapSource(_zonemap(), m15.index)
    rows = iter_touches(m15, src, kinds=("diagonal", "horizontal"))
    legend = touch_legend(rows, {"buy": 2, "sell": 2, "none": 0}, drawn=4)
    assert legend.startswith("toques=4/4 BUY=2 SELL=2 toque=0 |")
    assert legend.endswith("| D=2 H=2")


def test_touch_legend_somente_horizontal_zera_d():
    m15 = _bars()
    src = ZoneMapSource(_zonemap(), m15.index)
    rows = iter_touches(m15, src, kinds=("horizontal",))
    legend = touch_legend(rows, {"buy": 1, "sell": 1, "none": 0}, drawn=2)
    assert legend.endswith("| D=0 H=2")
