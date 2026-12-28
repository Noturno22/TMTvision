import numpy as np
import pandas as pd

from VisionMap.python import heur_gates
from VisionMap.python.heur_gates import apply_gates, build_gate_contexts
from VisionMap.python.wyckoff import WyckoffPhase, precompute_phases


def _make_m15(rows):
    idx = pd.date_range("2026-01-01", periods=len(rows), freq="15min")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=idx)


def _make_m5_from_closes(values):
    # one M5 bar per value, aligned so each falls inside sequential M15 windows
    idx = pd.date_range("2026-01-01", periods=len(values), freq="5min")
    rows = []
    for v in values:
        o = v - 0.2
        rows.append([o, max(o, v) + 0.1, min(o, v) - 0.1, v, 10])
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=idx)


def _accumulation_m15():
    rows = []
    for c in (96.4, 96.2, 95.4):
        rows.append([c, c + 0.4, c - 0.4, c, 25])
    rows.append([95.4, 95.8, 91.0, 92.2, 90])  # SC
    rows.append([92.2, 93.6, 92.0, 93.4, 30])
    rows.append([93.4, 94.0, 93.0, 93.8, 30])
    rows.append([91.2, 91.4, 90.9, 91.3, 26])  # ST
    rows.append([91.3, 91.6, 90.6, 91.4, 60])  # SPRING
    rows.append([91.4, 92.8, 92.0, 92.6, 26])
    rows.append([92.6, 93.2, 92.0, 93.0, 26])
    a = [91.6, 93.4, 91.8, 92.35, 28]
    mid = [92.35, 93.1, 92.7, 93.2, 28]
    b = [92.2, 93.8, 92.4, 93.6, 30]
    for _ in range(5):
        rows += [a, mid, b]
    rows.append([93.8, 95.2, 93.2, 94.8, 40])  # SOS
    rows.append([94.8, 96.6, 94.6, 96.0, 40])
    return _make_m15(rows)


def test_wyckoff_accum_blocks_then_markup_allows():
    m15 = _accumulation_m15()
    # M5: keep low during range then break above range on last bars
    m5 = _make_m5_from_closes([92.0] * (len(m15) * 3 - 6) + [95.2, 95.2, 95.2, 95.3, 95.3, 95.3])
    atr = np.full(len(m15), 1.2)
    ctxs = build_gate_contexts(m15, atr, ("wyckoff_accum",), m5=m5)
    # during/after accumulation build-up the phase should be ACCUMULATION at some bar
    phases = precompute_phases(m15, m5)
    assert WyckoffPhase.ACCUMULATION.value in set(map(str, phases))
    # find an accumulation bar and a markup bar
    acc_i = next(i for i, p in enumerate(phases) if str(p) == WyckoffPhase.ACCUMULATION.value)
    assert apply_gates(("wyckoff_accum",), ctxs, acc_i, 1) is False
    # markup bars (if any) must not be blocked by wyckoff_accum
    markups = [i for i, p in enumerate(phases) if str(p) == WyckoffPhase.MARKUP.value]
    for i in markups:
        assert apply_gates(("wyckoff_accum",), ctxs, i, 1) is True


def test_wyckoff_range_blocks_accum_and_dist_only():
    m15 = _accumulation_m15()
    m5 = _make_m5_from_closes([92.0] * (len(m15) * 3))
    atr = np.full(len(m15), 1.2)
    ctxs = build_gate_contexts(m15, atr, ("wyckoff_range",), m5=m5)
    phases = precompute_phases(m15, m5)
    for i, p in enumerate(phases):
        allowed = apply_gates(("wyckoff_range",), ctxs, i, 1)
        if str(p) in (WyckoffPhase.ACCUMULATION.value, WyckoffPhase.DISTRIBUTION.value):
            assert allowed is False
        else:
            assert allowed is True


def test_wyckoff_gate_is_causal_future_m5_does_not_change_past():
    m15 = _accumulation_m15()
    m5 = _make_m5_from_closes([92.0] * (len(m15) * 3))
    phases_a = precompute_phases(m15, m5).copy()
    # mutate future M5 far after last M15 close
    m5b = m5.copy()
    m5b.iloc[-1, m5b.columns.get_loc("close")] = 999.0
    m5b.iloc[-1, m5b.columns.get_loc("high")] = 999.5
    phases_b = precompute_phases(m15, m5b).copy()
    # last M15 bar maps to last M5 bar so it may change; earlier bars must not
    assert list(phases_a[:-1]) == list(phases_b[:-1])


def test_wyckoff_thresholds_threaded_and_defaults_preserved():
    """Params do detector chegam ao gate; defaults = constantes (retro-compat)."""
    m15 = _accumulation_m15()
    m5 = _make_m5_from_closes([92.0] * (len(m15) * 3 - 6)
                              + [95.2, 95.2, 95.2, 95.3, 95.3, 95.3])
    atr = np.full(len(m15), 1.2)

    # 1) retro-compat: explicitar os defaults muda nada
    a = precompute_phases(m15, m5)
    b = precompute_phases(m15, m5, min_touches=2, range_atr_mult=1.5,
                          flat_atr_mult=0.02, tol_atr_mult=0.25)
    assert list(a) == list(b)
    assert WyckoffPhase.ACCUMULATION.value in set(map(str, a))

    # 2) strict impossivel (min_touches=99) mata ACCUMULATION: param chega
    #    ao detector (o contrario do default que acusa no fixture sintetico)
    strict = precompute_phases(m15, m5, min_touches=99)
    assert WyckoffPhase.ACCUMULATION.value not in set(map(str, strict))

    # 3) relaxado absurdo: nao-UNKNOWN nunca diminui vs default (por barra,
    #    range_valid relaxado ⊇ default e o resto do replay e identico)
    def _non_unknown(ps):
        return sum(1 for p in ps if str(p) != WyckoffPhase.UNKNOWN.value)

    relaxed = precompute_phases(m15, m5, min_touches=1, range_atr_mult=1e9,
                                flat_atr_mult=1e9, tol_atr_mult=1e9)
    assert _non_unknown(relaxed) >= _non_unknown(a)

    # 4) build_gate_contexts repassa os params: strict = gate nunca bloqueia
    ctxs = build_gate_contexts(m15, atr, ("wyckoff_accum",), m5=m5,
                               wyckoff_min_touches=99)
    for i in range(len(m15)):
        assert apply_gates(("wyckoff_accum",), ctxs, i, 1) is True


def test_ctx_cache_reuses_wyckoff_phase_ctx(monkeypatch):
    m15 = _accumulation_m15()
    m5 = _make_m5_from_closes([92.0] * (len(m15) * 3 - 6)
                              + [95.2, 95.2, 95.2, 95.3, 95.3, 95.3])
    atr = np.full(len(m15), 1.2)
    real = heur_gates.WyckoffPhaseCtx
    calls = []

    def _counted(*args, **kwargs):
        calls.append((args, kwargs))
        return real(*args, **kwargs)

    monkeypatch.setattr(heur_gates, "WyckoffPhaseCtx", _counted)
    cache = {}
    kw = dict(m5=m5, wyckoff_min_touches=1, wyckoff_range_atr=1.5,
              wyckoff_flat_atr=0.20, wyckoff_tol_atr=1.00)
    a = build_gate_contexts(m15, atr, ("wyckoff_accum",), ctx_cache=cache, **kw)
    b = build_gate_contexts(m15, atr, ("wyckoff_accum", "wyckoff_range"),
                            ctx_cache=cache, **kw)
    assert len(calls) == 1
    assert a["_wyckoff"] is b["_wyckoff"]
    assert list(a["_wyckoff"].phases) == [
        str(p) for p in precompute_phases(m15, m5, min_touches=1,
                                          range_atr_mult=1.5,
                                          flat_atr_mult=0.20,
                                          tol_atr_mult=1.00)]


def test_ctx_cache_invalidates_on_params_or_frame_change(monkeypatch):
    m15 = _accumulation_m15()
    m5 = _make_m5_from_closes([92.0] * (len(m15) * 3))
    atr = np.full(len(m15), 1.2)
    real = heur_gates.WyckoffPhaseCtx
    calls = []

    def _counted(*args, **kwargs):
        calls.append(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(heur_gates, "WyckoffPhaseCtx", _counted)
    cache = {}
    a = build_gate_contexts(m15, atr, ("wyckoff_accum",), m5=m5,
                            wyckoff_min_touches=1, ctx_cache=cache)
    b = build_gate_contexts(m15, atr, ("wyckoff_accum",), m5=m5,
                            wyckoff_min_touches=2, ctx_cache=cache)
    assert len(calls) == 2
    assert a["_wyckoff"] is not b["_wyckoff"]
    m15b = m15.copy()
    m15b.iloc[-1, m15b.columns.get_loc("close")] += 0.01
    c = build_gate_contexts(m15b, atr, ("wyckoff_accum",), m5=m5,
                            wyckoff_min_touches=2, ctx_cache=cache)
    assert len(calls) == 3
    assert c["_wyckoff"] is not b["_wyckoff"]
