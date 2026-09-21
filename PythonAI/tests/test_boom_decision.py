import pytest

from strategies.boom.decision import (
    BoomAction,
    decide,
    fvg_mitigated,
    rsi,
    sma,
    weighted_avg,
)


def test_decide_continue_when_retraction_holds():
    action = decide(
        direction="long", mitigated=False, rsi14=60.0,
        sma9=100.0, sma21=99.5, sma210=95.0, close=101.0,
    )
    assert action == BoomAction.CONTINUE


def test_decide_wait_when_neutral():
    action = decide(
        direction="short", mitigated=False, rsi14=52.0,
        sma9=100.0, sma21=99.0, sma210=97.0, close=99.8,
    )
    assert action == BoomAction.WAIT


def test_decide_retreat_when_mitigated_and_against():
    action = decide(
        direction="long", mitigated=True, rsi14=40.0,
        sma9=100.0, sma21=99.0, sma210=97.0, close=99.0,
    )
    assert action == BoomAction.RETREAT


def test_decide_no_retreat_when_mitigated_but_rsi_still_for():
    action = decide(
        direction="long", mitigated=True, rsi14=55.0,
        sma9=100.0, sma21=99.0, sma210=97.0, close=100.2,
    )
    assert action == BoomAction.WAIT


def test_rsi_extremes():
    closes = [100.0 + i for i in range(20)]          # all gains
    assert rsi(closes, 14) == 100.0
    closes = [100.0 - i for i in range(20)]          # all losses
    assert rsi(closes, 14) == 0.0


def test_rsi_flat_series():
    closes = [10.0] * 30
    assert rsi(closes, 14) == 100.0                  # avg_loss == 0


def test_rsi_wilder_smoothed():
    ups = [1.0] * 14 + [-0.5] * 14  # mixed gains/losses → Wilder RSI in 50-90 band
    closes = []
    close = 100.0
    for up in ups:
        closes.append(close)
        close += up
    val = rsi(closes, 14)
    assert 50.0 <= val < 100.0


def test_sma_period_average():
    closes = [float(i) for i in range(30)]
    val = sma(closes, 9)
    assert val == pytest.approx(25.0)          # mean of 21..29


def test_sma_short_series_returns_last():
    closes = [1.0, 2.0, 3.0]
    assert sma(closes, 9) == 3.0


def test_fvg_mitigated_long():
    assert fvg_mitigated([99.0, 100.5], [100.4, 102.0], 100.0, 101.0, "long")
    assert not fvg_mitigated([100.5, 103.0], [101.0, 104.0], 100.0, 101.0, "long")


def test_fvg_mitigated_short():
    assert fvg_mitigated([100.0, 101.5], [100.5, 102.0], 100.0, 101.0, "short")
    assert not fvg_mitigated([98.0, 100.0], [99.0, 100.4], 100.0, 101.0, "short")


def test_weighted_avg():
    entries = [100.0, 101.0, 102.0]
    lots = [1.0, 2.0, 1.0]
    assert weighted_avg(entries, lots) == pytest.approx(101.0)
