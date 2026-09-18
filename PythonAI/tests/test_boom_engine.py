import numpy as np
import pandas as pd

import strategies.boom.engine as eng
from strategies.aurum.confirmation import SignalCandidate
from strategies.aurum.order import ExitModel
from strategies.aurum.structure import Zone
from strategies.boom.clock import tuple_marks
from strategies.boom.verdict import BoomVerdict


def _frames(n=40):
    idx = pd.date_range("2024-01-04 23:00", periods=n, freq="5min")
    m5 = pd.DataFrame(
        {"open": 101.0, "high": 103.0, "low": 100.6, "close": 101.0, "volume": 1.0},
        index=idx,
    )
    h1 = pd.DataFrame({"close": 101.0}, index=idx[:6])
    m15 = pd.DataFrame({"high": 102.0, "low": 99.0}, index=idx[:12])
    return h1, m15, m5


def _zone(m5):
    return Zone(direction="bull", bottom=99.5, top=100.5, sl_level=99.0,
                created=m5.index[0])


def _patch(monkeypatch, m5):
    zone = _zone(m5)
    monkeypatch.setattr(eng, "compute_bias_series",
                        lambda h1: pd.DataFrame({"direction": ["bull"] * len(h1)}, index=h1.index))
    monkeypatch.setattr(eng, "_h1_state_at_m5",
                        lambda bias, idx: np.array(["bull"] * len(idx)))
    monkeypatch.setattr(eng, "find_fvgs", lambda m15: [zone])
    monkeypatch.setattr(eng, "choose_zone",
                        lambda zones, direction, prev_close, now=None, max_age_bars=48: zone)
    monkeypatch.setattr(eng, "confirm_signal",
                        lambda window, z: SignalCandidate(
                            direction="long",
                            entry_time=window.index[-1] + pd.Timedelta(minutes=5),
                            entry_price=100.0,
                        ))
    monkeypatch.setattr(eng, "atr", lambda df, period: pd.Series(1.0, index=df.index))
    monkeypatch.setattr(eng, "build_exit",
                        lambda *a, **k: ExitModel("long", 100.0, 99.0, 102.0, 2.0, True))
    return zone


def test_run_boom_emits_in_postboom_window(monkeypatch):
    h1, m15, m5 = _frames()
    _patch(monkeypatch, m5)
    marks = tuple_marks([(0, 30)])

    trades = eng.run_boom(h1, m15, m5, marks, wait_min=5, window_end_min=15,
                          ema_cross=False)

    assert len(trades) == 3          # 00:35, 00:40, 00:45 in [5,15] after mark
    trade = trades[0]
    assert trade.direction == "long"
    assert trade.outcome == "hit"          # highs reach tp 102 before sl 99
    assert trade.pnl_r == 2.0
    assert trade.verdict.technique == "boom_clock_marks"
    assert trade.verdict.postboom is True
    assert trade.verdict.mark == 30
    assert trade.verdict.signal == "bullish"
    assert abs(trade.verdict.confidence - (2.0 / 3.0)) < 1e-9


def test_run_boom_ema_cross_emits_in_postboom_window(monkeypatch):
    h1, m15, m5 = _frames()
    _patch(monkeypatch, m5)
    # fresh EMA9/21 bullish crossover fires on each postboom bar;
    # close 101.0 > ema9 100.3 keeps the alignment gate closed-open
    monkeypatch.setattr(eng, "_ema_cross", lambda series, direction: direction == "up")
    monkeypatch.setattr(eng, "_ema", lambda series, period: 100.3 if period == 9 else 100.2)
    marks = tuple_marks([(0, 30)])

    trades = eng.run_boom(h1, m15, m5, marks, wait_min=5, window_end_min=15,
                          ema_cross=True)

    # entry 101.0, extreme low 100.6, sl 100.35, risk 0.65,
    # tp floor 101.975 reached by swing high 102.0 -> rr 1.54 >= 1.5
    assert len(trades) >= 1
    trade = trades[0]
    assert trade.direction == "long"
    trade = trades[0]
    assert trade.direction == "long"
    assert trade.sl == 100.35
    assert trade.tp == 102.0
    assert trade.rr >= 1.5
    assert trade.outcome == "hit"
    assert trade.verdict.postboom is True


def test_run_boom_ema_cross_skips_when_not_aligned(monkeypatch):
    h1, m15, m5 = _frames()
    _patch(monkeypatch, m5)
    # close 101.0, ema9/21 above it -> bearish orientation, not a bullish cross
    monkeypatch.setattr(eng, "_ema", lambda series, period: 101.5)

    marks = tuple_marks([(0, 30)])
    trades = eng.run_boom(h1, m15, m5, marks, wait_min=5, window_end_min=15,
                          ema_cross=True)

    assert trades == []


def test_ema_cross_requires_fresh_crossover():
    flat = pd.Series([100.0] * 27)
    jump = pd.concat([flat, pd.Series([110.0])], ignore_index=True)
    repeated = pd.concat([jump, pd.Series([110.0])], ignore_index=True)
    assert eng._ema_cross(jump, "up") is True
    assert eng._ema_cross(repeated, "up") is False
    assert eng._ema_cross(flat, "down") is False


def test_run_boom_skips_outside_window(monkeypatch):
    h1, m15, m5 = _frames()
    _patch(monkeypatch, m5)
    marks = tuple_marks([(12, 0)])        # noon; nothing near 00:30

    assert eng.run_boom(h1, m15, m5, marks) == []


def test_verdict_rows_mapping():
    verdict = BoomVerdict(
        asset="XAUUSD", timeframe="M5", technique="boom_clock_marks",
        timestamp="2024-01-05 00:25", mark=30, direction="long",
        signal="bullish", confidence=0.5, postboom=True,
    )
    trade = eng.BoomTrade(
        entry_time=pd.Timestamp("2024-01-05 00:25"), direction="long",
        entry_price=100.0, sl=99.0, tp=101.5, rr=1.5,
        verdict=verdict, outcome="na", pnl_r=None,
    )
    rows = eng.verdict_rows([trade])
    assert rows[0]["technique"] == "boom_clock_marks"
    assert rows[0]["outcome"] == "na"
    assert rows[0]["pnl_r"] == ""


def test_mark_for_picks_next_upcoming_mark():
    marks = tuple_marks([(0, 30), (1, 15)])
    assert eng._mark_for(pd.Timestamp("2024-01-05 00:20"), marks) == 30
    assert eng._mark_for(pd.Timestamp("2024-01-05 01:00"), marks) == 75
    assert eng._mark_for(pd.Timestamp("2024-01-05 00:30"), marks) == 30


def test_write_verdicts_roundtrip(tmp_path):
    verdict = BoomVerdict(
        asset="XAUUSD", timeframe="M5", technique="boom_clock_marks",
        timestamp="2024-01-05 00:25", mark=30, direction="short",
        signal="bearish", confidence=0.4, postboom=True,
    )
    trade = eng.BoomTrade(
        entry_time=pd.Timestamp("2024-01-05 00:25"), direction="short",
        entry_price=100.0, sl=101.0, tp=99.0, rr=1.5,
        verdict=verdict, outcome="miss", pnl_r=-1.0,
    )
    out = tmp_path / "verdicts.csv"
    eng.write_verdicts(eng.verdict_rows([trade]), out)
    text = out.read_text(encoding="utf-8")
    assert "boom_clock_marks" in text
    assert "outcome" in text
    assert "-1.0" in text
