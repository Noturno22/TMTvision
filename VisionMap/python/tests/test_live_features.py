"""Paridade features ao vivo (Opção A) × walker — data-contracts §4."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from VisionMap.python.feature_builder import FEATURE_COLUMNS
from VisionMap.python.live_features import (
    M15_MIN_BARS,
    LiveFeatureService,
    Mt5BarsProvider,
    StaticBarsProvider,
    drop_forming_bar,
    resolve_closed_index,
)
from VisionMap.python.zone_sources import ZoneMapSource, build_source
from VisionMap.python.zone_walker import iter_rows


def _m15(n=300, seed=7, start="2026-06-01") -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = 3600.0 + np.cumsum(rng.normal(0.0, 0.9, n))
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    high = np.maximum(open_, close) + rng.uniform(0.3, 2.5, n)
    low = np.minimum(open_, close) - rng.uniform(0.3, 2.5, n)
    return pd.DataFrame(
        {
            "open": open_, "high": high, "low": low, "close": close,
            "volume": rng.integers(900, 5000, n).astype(float),
        },
        index=pd.date_range(start, periods=n, freq="15min"),
    )


def _h1_from(m15: pd.DataFrame) -> pd.DataFrame:
    agg = m15.resample("1h").agg(
        {"open": "first", "high": "max", "low": "min",
         "close": "last", "volume": "sum"}
    ).dropna()
    # H1 de open t fecha em t+1h (semântica do feature_builder)
    agg.index = agg.index + pd.Timedelta(hours=1)
    return agg


def _zonemap(m15: pd.DataFrame) -> dict:
    t0 = m15.index[0]
    t1 = m15.index[-1]
    mid = float(m15["close"].iloc[len(m15) // 2])
    return {
        "$schema": "visionmap.zonemap.v1",
        "version": 1,
        "source": "test",
        "created_at": "2026-06-01T00:00:00Z",
        "image_size": {"w": 100, "h": 100},
        "roi": {"x0": 0, "y0": 0, "x1": 100, "y1": 100},
        "chart_center": {"pixel_x": 50.0, "left": "a", "right": "b",
                         "vertical": None},
        "price_scale": {
            "min": mid - 50, "max": mid + 50, "step": 10.0,
            "y_top": 0, "y_bottom": 100,
            "a": -1.0, "b": mid + 50.0,
        },
        "time_range": {
            "start": t0.isoformat(), "end": (t1 + pd.Timedelta(minutes=15)).isoformat(),
        },
        "time_scale": {
            "start": t0.isoformat(), "end": t1.isoformat(),
            "x_left": 0, "x_right": 1000,
            "step_px": 10.0, "step_bars": 10.0,
        },
        "horizontals": [
            {"id": "H0", "price": mid, "pixel_y": 50, "support_px": 80,
             "confidence": 0.9},
            {"id": "H1", "price": mid + 8.0, "pixel_y": 40, "support_px": 80,
             "confidence": 0.9},
        ],
        "verticals": [],
        "diagonals": [
            {
                "id": "D0", "anchor": "top",
                "from": {"x": 0, "y": 20}, "to": {"x": 1000, "y": 80},
                "ratio": 2.0, "ratio_estimated": False, "angle_deg": 30.0,
                "support_px": 70, "confidence": 0.9,
            },
        ],
        "zones": [],
        "validation": {
            "ref_levels_matched": 1, "ref_levels_total": 1,
            "match_rate": 1.0, "passed": True,
        },
    }


@pytest.fixture()
def env(tmp_path: Path):
    m15 = _m15()
    h1 = _h1_from(m15)
    zm = _zonemap(m15)
    zm_path = tmp_path / "zonemap_ref.json"
    zm_path.write_text(json.dumps(zm), encoding="utf-8")
    provider = StaticBarsProvider(m15, h1)
    service = LiveFeatureService(zm_path, provider, max_dist_atr=6.0)
    source = build_source(zm_path, m15)
    return {
        "m15": m15, "h1": h1, "zm": zm, "zm_path": zm_path,
        "provider": provider, "service": service, "source": source,
    }


def test_parity_with_walker(env):
    """Features do serviço vivo == linhas do walker (mesma barra × zona)."""
    m15, source = env["m15"], env["source"]
    rows = list(iter_rows(
        m15, env["h1"], source, labeling=False, warmup=0, max_dist_atr=6.0,
    ))
    assert rows, "walker não gerou linhas"
    # escolhe uma barra no meio com zona acionável
    target = next(r for r in rows if 50 <= r["bar_index"] <= len(m15) - 50)
    i = int(target["bar_index"])
    # bar_time = open da barra seguinte (formando) -> resolve a barra i (fechada)
    bar_time = m15.index[i + 1]

    live = env["service"].score_rows(
        symbol="XAUUSD", bar_time=bar_time, zone_ids=[target["zone_id"]],
    )
    assert live, "serviço vivo não retornou linhas"
    row = next(r for r in live if r["zone_id"] == target["zone_id"])
    assert row["bar_index"] == i

    for col in FEATURE_COLUMNS:
        a, b = target[col], row["features"][col]
        if isinstance(a, float) and isinstance(b, float):
            if math.isnan(a) and math.isnan(b):
                continue
            assert b == pytest.approx(a, rel=1e-9, abs=1e-9), col
        else:
            assert b == a, col


def test_parity_multiple_zones_same_bar(env):
    m15, source = env["m15"], env["source"]
    rows = list(iter_rows(
        m15, env["h1"], source, labeling=False, warmup=0, max_dist_atr=6.0,
    ))
    by_bar: dict[int, list[dict]] = {}
    for r in rows:
        by_bar.setdefault(int(r["bar_index"]), []).append(r)
    multi = {i: rs for i, rs in by_bar.items() if len(rs) >= 2 and 40 <= i <= 200}
    assert multi, "nenhuma barra com >=2 zonas acionáveis"
    i, expected = next(iter(multi.items()))

    live = env["service"].score_rows(
        symbol="XAUUSD", bar_time=m15.index[i + 1],
    )
    assert live is not None
    assert len(live) == len(expected)
    for exp in expected:
        got = next(r for r in live if r["zone_id"] == exp["zone_id"])
        for col in FEATURE_COLUMNS:
            a, b = exp[col], got["features"][col]
            if isinstance(a, float) and isinstance(b, float) \
                    and math.isnan(a) and math.isnan(b):
                continue
            if isinstance(a, float) and isinstance(b, float):
                assert b == pytest.approx(a, rel=1e-9, abs=1e-9), \
                    f"{exp['zone_id']}.{col}"
            else:
                assert b == a, f"{exp['zone_id']}.{col}"


def test_out_of_map_range_returns_empty(env):
    m15 = env["m15"]
    far = m15.index[-1] + pd.Timedelta(days=365)
    assert env["service"].score_rows(symbol="XAUUSD", bar_time=far) == []


def test_unavailable_provider_returns_none(tmp_path: Path):
    class _Boom:
        def m15(self, symbol, count):
            raise ConnectionError("sem MT5")

        def h1(self, symbol, count):
            raise ConnectionError("sem MT5")

    zm_path = tmp_path / "zm.json"
    zm_path.write_text(json.dumps(_zonemap(_m15(n=50))), encoding="utf-8")
    svc = LiveFeatureService(zm_path, _Boom())
    assert svc.score_rows(symbol="X", bar_time=pd.Timestamp("2026-06-02")) is None


def test_zone_ids_filter_keeps_confluence_from_all_lines(env):
    """Filtrar por H0 não zera a confluência das outras linhas da barra."""
    m15, source = env["m15"], env["source"]
    rows = list(iter_rows(
        m15, env["h1"], source, labeling=False, warmup=0, max_dist_atr=6.0,
    ))
    # acha barra onde H0 e H1 (ou D0) estão ambas acionáveis
    by_bar: dict[int, set[str]] = {}
    for r in rows:
        by_bar.setdefault(int(r["bar_index"]), set()).add(r["zone_id"])
    both = [i for i, ids in by_bar.items() if "H0" in ids and len(ids) >= 2]
    assert both, "nenhuma barra com H0 + outra zona"
    i = both[len(both) // 2]

    live_all = env["service"].score_rows(symbol="X", bar_time=m15.index[i])
    live_h0 = env["service"].score_rows(
        symbol="X", bar_time=m15.index[i], zone_ids=["H0"],
    )
    assert live_h0 and len(live_h0) == 1 and live_h0[0]["zone_id"] == "H0"
    full = next(r for r in live_all if r["zone_id"] == "H0")
    assert live_h0[0]["features"]["confluence_count"] == \
        full["features"]["confluence_count"]


def test_resolve_closed_index_prefers_previous_when_bar_time_is_forming():
    times = pd.date_range("2026-06-01", periods=10, freq="15min")
    forming_open = times[-1]  # open da barra em formação
    # bar_time == open da formação → última fechada é a anterior,
    # mesmo que a própria barra "formando" já exista no índice (tester).
    idx_forming = resolve_closed_index(times, forming_open)
    assert idx_forming == len(times) - 2

    # sem a barra formando no frame (ao vivo) o resultado é o mesmo
    closed = times[:-1]
    idx = resolve_closed_index(closed, forming_open)
    assert idx == len(closed) - 1
    assert closed[idx] == times[-2]

    # bar_time exatamente no open de uma barra fechada → resolve a anterior
    idx2 = resolve_closed_index(times, times[3])
    assert idx2 == 2

    assert resolve_closed_index(times, times[0]) is None
    assert resolve_closed_index(times, times[0] - pd.Timedelta(minutes=1)) is None


def test_drop_forming_bar_removes_unclosed():
    df = _m15(n=20, start="2026-06-01")
    now = df.index[-1] + pd.Timedelta(minutes=5)  # barra ainda aberta
    out = drop_forming_bar(df, minutes=15, now=now)
    assert len(out) == len(df) - 1
    now2 = df.index[-1] + pd.Timedelta(minutes=20)  # já fechou
    out2 = drop_forming_bar(df, minutes=15, now=now2)
    assert len(out2) == len(df)


def test_service_never_returns_null_feature_columns(env):
    m15 = env["m15"]
    live = env["service"].score_rows(
        symbol="X", bar_time=m15.index[120],
    )
    assert live
    for row in live:
        for col in FEATURE_COLUMNS:
            assert col in row["features"]
            assert row["features"][col] is not None


#-- cache de frames (live_features._fetch_frames) ----------------------------

class _CountingProvider:
    """Provider que conta chamadas de m15 (h1 acompanha na mesma taxa).

    Repassa os 3 `*_range` (janela ancorada F2 §6): `m15_range` conta em
    `m15_calls` — os testes de cache contam por ali.
    """

    def __init__(self, inner):
        self._inner = inner
        self.m15_calls = 0

    def m15(self, symbol, count):
        self.m15_calls += 1
        return self._inner.m15(symbol, count)

    def h1(self, symbol, count):
        return self._inner.h1(symbol, count)

    def m5(self, symbol, count):
        return self._inner.m5(symbol, count)

    def m15_range(self, symbol, date_from, date_to):
        self.m15_calls += 1
        return self._inner.m15_range(symbol, date_from, date_to)

    def h1_range(self, symbol, date_from, date_to):
        return self._inner.h1_range(symbol, date_from, date_to)

    def m5_range(self, symbol, date_from, date_to):
        return self._inner.m5_range(symbol, date_from, date_to)


def _service_with_counter(env, **kwargs):
    counting = _CountingProvider(env["provider"])
    svc = LiveFeatureService(env["zm_path"], counting, max_dist_atr=6.0, **kwargs)
    return svc, counting


def test_frame_cache_serves_historical_bars(env):
    """Barra histórica: 2 chamadas de score_rows => 1 fetch do provider."""
    svc, counting = _service_with_counter(env)
    bar = env["m15"].index[len(env["m15"]) // 2]
    assert svc.score_rows(symbol="X", bar_time=bar) is not None
    assert svc.score_rows(symbol="X", bar_time=bar) is not None
    assert counting.m15_calls == 1


def test_frame_cache_refetches_when_new_bar_closes(env):
    """Barra nova fecha => bar_time > última do cache => fetch novo."""
    svc, counting = _service_with_counter(env)
    m15 = env["m15"]
    last = m15.index[-1]
    assert svc.score_rows(symbol="X", bar_time=last) is not None
    nxt = last + pd.Timedelta(minutes=15)
    svc.score_rows(symbol="X", bar_time=nxt)  # fora do mapa -> [], mas refaz
    assert counting.m15_calls == 2


def test_frame_cache_hits_on_repeated_calls_of_same_closed_bar(env):
    """Padrão tester/ao vivo: mesma barra fechada repetida => 1 fetch só."""
    svc, counting = _service_with_counter(env)
    last = env["m15"].index[-1]
    for _ in range(3):
        assert svc.score_rows(symbol="X", bar_time=last) is not None
    assert counting.m15_calls == 1


def test_frame_cache_expires_by_ttl(env, monkeypatch):
    """TTL zerado => mesmo barra histórica refaz o fetch na 2a chamada."""
    monkeypatch.setattr("VisionMap.python.live_features.FRAMES_TTL_SEC", 0.0)
    svc, counting = _service_with_counter(env)
    bar = env["m15"].index[len(env["m15"]) // 2]
    assert svc.score_rows(symbol="X", bar_time=bar) is not None
    assert svc.score_rows(symbol="X", bar_time=bar) is not None
    assert counting.m15_calls == 2


def test_prewarm_bypasses_frame_cache(env):
    """prewarm sempre busca frames novos (allow_cache=False)."""
    svc, counting = _service_with_counter(env)
    assert svc.prewarm(symbol="X")
    assert svc.prewarm(symbol="X")
    assert counting.m15_calls == 2


def test_symbol_guard_allows_canonical_variants(env):
    """XAUUSD/XAUUSDm/XAUUSDc compartilham o mesmo zonemap."""
    svc = LiveFeatureService(env["zm_path"], env["provider"],
                             max_dist_atr=6.0, symbol="XAUUSD")
    bar = env["m15"].index[len(env["m15"]) // 2]
    for sym in ("XAUUSD", "XAUUSDm", "XAUUSDc"):
        assert svc.score_rows(symbol=sym, bar_time=bar)


def test_symbol_guard_fail_closed_on_mismatch(env):
    """Simbolo fora do zonemap nunca recebe niveis/precos de outro par."""
    svc, counting = _service_with_counter(env, symbol="XAUUSD")
    bar = env["m15"].index[len(env["m15"]) // 2]
    assert svc.score_rows(symbol="EURUSDm", bar_time=bar) == []
    assert svc.r1_signal(symbol="EURUSDm", bar_time=bar) is None
    assert counting.m15_calls == 0


def test_mt5_csv_fallback_rejects_other_symbol(tmp_path, monkeypatch):
    """Fallback CSV so e usado apenas para o simbolo do proprio arquivo."""
    path = tmp_path / "XAUUSD_M15.csv"
    _m15().to_csv(path)
    monkeypatch.setattr(Mt5BarsProvider, "_api",
                        lambda self: (_ for _ in ()).throw(ConnectionError("no mt5")))
    provider = Mt5BarsProvider(csv_m15=path)
    assert len(provider.m15("XAUUSDm", 150)) >= 150
    with pytest.raises(ConnectionError):
        provider.m15("EURUSDm", 150)


#-- janela ancorada em bar_time (F2 §6 / D1–D6 do HANDOFF-F2-CORRECAO) -------

def _rows_equal(a: list[dict], b: list[dict]) -> None:
    """Igualdade EXATA entre duas listas de linhas de `score_rows`."""
    assert len(a) == len(b)
    for ra, rb in zip(a, b):
        assert ra["zone_id"] == rb["zone_id"]
        assert ra["bar_index"] == rb["bar_index"]
        for col in FEATURE_COLUMNS:
            x, y = ra["features"][col], rb["features"][col]
            if isinstance(x, float) and isinstance(y, float) \
                    and math.isnan(x) and math.isnan(y):
                continue
            assert x == y, f"{ra['zone_id']}.{col}: {x!r} != {y!r}"


def test_T1_frame_purity_same_bar_time_across_clocks(env):
    """T1 — pureza: mesmo `bar_time` com relógios diferentes => idêntico.

    Serviço A = dados completos (tester: a janela vai até o eod, com barras
    DEPOIS de `bar_time`); serviço B = dados truncados no relógio de
    `bar_time` (vivo na hora). `score_rows` devolve linhas bit-idênticas —
    prova que a causalidade do builder (features ≤ i) mantém o frame puro.
    """
    m15, h1 = env["m15"], env["h1"]
    bar_time = m15.index[120]

    svc_a = LiveFeatureService(
        env["zm_path"], StaticBarsProvider(m15, h1), max_dist_atr=6.0)
    m15_b = m15[m15.index < bar_time]
    h1_b = h1[h1.index < bar_time + pd.Timedelta(hours=1)]
    svc_b = LiveFeatureService(
        env["zm_path"], StaticBarsProvider(m15_b, h1_b), max_dist_atr=6.0)

    rows_a = svc_a.score_rows(symbol="X", bar_time=bar_time)
    rows_b = svc_b.score_rows(symbol="X", bar_time=bar_time)
    assert rows_a, "servico A (tester) sem linhas"
    assert rows_b, "servico B (vivo truncado) sem linhas"
    _rows_equal(rows_a, rows_b)


def test_T2_reanchor_never_serves_tail_after_prewarm(env):
    """T2 — reancoragem: a cauda do prewarm cobre `bar_time` (last ≥
    bar_time) mas `anchors=None` ≠ âncora => NÃO serve: refaz via
    `m15_range` e devolve as mesmas features de um serviço sem prewarm."""
    svc, counting = _service_with_counter(env)
    bar_time = env["m15"].index[120]

    assert svc.prewarm(symbol="X")              # cauda em cache (count)
    rows_pre = svc.score_rows(symbol="X", bar_time=bar_time)
    assert rows_pre
    assert counting.m15_calls == 2              # cauda 1 + range ancorado 1

    fresh = LiveFeatureService(
        env["zm_path"], env["provider"], max_dist_atr=6.0)
    rows_fresh = fresh.score_rows(symbol="X", bar_time=bar_time)
    assert rows_fresh
    _rows_equal(rows_pre, rows_fresh)


def test_T3_anchor_stable_within_day(env):
    """T3 — estável no dia: 2 `bar_time`s do mesmo dia => âncoras iguais =>
    1 fetch (hit) e primeiro elemento do frame idêntico; dia seguinte =>
    âncoras diferentes => refetch."""
    svc, counting = _service_with_counter(env)
    m15 = env["m15"]
    day2 = [t for t in m15.index
            if t.normalize() == pd.Timestamp("2026-06-02")]
    day3 = [t for t in m15.index
            if t.normalize() == pd.Timestamp("2026-06-03")]
    assert len(day2) >= 4 and day3, "fixture sem barras nos dias 2/3"

    b1 = day2[0]                               # 00:00 do dia 2
    b2 = day2[len(day2) // 2]                  # meio do dia 2
    assert svc.score_rows(symbol="X", bar_time=b1) is not None
    first_same_day = svc._frames["X"][2].index[0]
    assert svc.score_rows(symbol="X", bar_time=b2) is not None
    assert counting.m15_calls == 1             # mesmo dia => hit
    assert svc._frames["X"][2].index[0] == first_same_day

    assert svc.score_rows(symbol="X", bar_time=day3[0]) is not None
    assert counting.m15_calls == 2             # dia seguinte => refetch


def test_T4_mt5_range_csv_parity(tmp_path: Path, monkeypatch):
    """T4 — paridade CSV: live fora do ar => `m15_range` devolve exatamente
    o slice `[from, to)` do MESMO CSV (mesmo corte do live); janela <
    `M15_MIN_BARS` re-lança a exceção do live; proveniência vira `csv`."""
    m15 = _m15(n=400, seed=3, start="2026-06-01")
    csv = tmp_path / "XAUUSD_M15.csv"
    pd.DataFrame({
        "date": m15.index.strftime("%Y.%m.%d"),
        "time": m15.index.strftime("%H:%M"),
        "open": m15["open"].to_numpy(),
        "high": m15["high"].to_numpy(),
        "low": m15["low"].to_numpy(),
        "close": m15["close"].to_numpy(),
        "volume": m15["volume"].to_numpy().astype(int),
    }).to_csv(csv, index=False)

    class _StubApi:
        TIMEFRAME_M15 = 15
        TIMEFRAME_H1 = 60
        TIMEFRAME_M5 = 5

        @staticmethod
        def symbol_info(symbol):
            return None

        @staticmethod
        def last_error():
            return (0, "ok")

    # stub do _api (evita init do MT5 no teste) + live derrubado
    monkeypatch.setattr(Mt5BarsProvider, "_api", lambda self: _StubApi())

    def _down(self, symbol, timeframe, date_from, date_to):
        raise ConnectionError("terminal fora do ar")

    monkeypatch.setattr(Mt5BarsProvider, "_fetch_range", _down)

    prov = Mt5BarsProvider(csv_m15=csv)
    lo, hi = m15.index[50], m15.index[250]
    got = prov.m15_range("X", lo, hi)
    exp = m15[(m15.index >= lo) & (m15.index < hi)]
    assert list(got.index) == list(exp.index)
    assert len(got) == 200 and len(got) >= M15_MIN_BARS
    assert prov.provenance["m15"] == "csv"

    # janela curta (< M15_MIN_BARS) => re-lança a exceção do live
    with pytest.raises(ConnectionError):
        prov.m15_range("X", lo, lo + pd.Timedelta(minutes=15 * 5))
