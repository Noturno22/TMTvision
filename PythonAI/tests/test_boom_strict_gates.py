"""Unit tests for the strict post-boom confirmation helpers (mirror of the
MQL5 `=== BOOM Strict Confirmation ===` gates: MaTouch / FreshCross / M1Hh)."""

import pandas as pd

import strategies.boom.engine as eng


def _bars(closes, spread=0.2):
    idx = pd.date_range("2024-01-05 00:00", periods=len(closes), freq="1min")
    return pd.DataFrame({
        "open": closes,
        "close": closes,
        "high": [c + spread for c in closes],
        "low": [c - spread for c in closes],
        "volume": [1.0] * len(closes),
    }, index=idx)


#--- MaTouchTrigger ----------------------------------------------------------

def test_ma_touch_trigger_hits_on_flat_price():
    # constant price: SMA == price, every bar straddles it.
    flat = _bars([100.0] * 60)
    assert eng._ma_touch_trigger(flat, (50, 210), bars=3) is True


def test_ma_touch_trigger_misses_when_price_stays_above_sma():
    # steady climb: SMA lags far below the last bars' lows.
    climb = _bars([100.0 + 2.0 * k for k in range(60)])
    assert eng._ma_touch_trigger(climb, (50,), bars=3) is False


def test_ma_touch_trigger_false_when_window_too_small():
    assert eng._ma_touch_trigger(_bars([100.0] * 3), (50,), bars=3) is False


#--- FreshCross ---------------------------------------------------------------

def test_ma_fresh_cross_long_on_last_bar_jump():
    # flat then a spike: SMA9 crosses above SMA21 exactly at the decision bar.
    entry = _bars([100.0] * 29 + [200.0])
    assert eng._ma_fresh_cross(entry, "long", (9, 3)) is True


def test_ma_fresh_cross_false_without_crossover():
    entry = _bars([100.0] * 30)
    assert eng._ma_fresh_cross(entry, "long", (9, 3)) is False
    assert eng._ma_fresh_cross(entry, "short", (9, 3)) is False


def test_ma_fresh_cross_false_when_window_too_small():
    assert eng._ma_fresh_cross(_bars([100.0] * 20), "long", (9,)) is False


#--- M1HhSupreme ---------------------------------------------------------------

def test_m1_hh_supreme_long_on_strictly_higher_highs():
    entry = _bars([100.0, 101.0, 102.0, 103.0])
    assert eng._m1_hh_supreme(entry, "long", bars=3) is True


def test_m1_hh_supreme_long_false_on_lower_high():
    entry = _bars([100.0, 103.0, 102.0, 104.0])  # high dips at bar -2
    assert eng._m1_hh_supreme(entry, "long", bars=3) is False


def test_m1_hh_supreme_short_on_strictly_lower_lows():
    entry = _bars([103.0, 102.0, 101.0, 100.0])
    assert eng._m1_hh_supreme(entry, "short", bars=3) is True


def test_m1_hh_supreme_short_false_on_higher_low():
    entry = _bars([103.0, 100.0, 101.0, 99.0])  # low rises at bar -2
    assert eng._m1_hh_supreme(entry, "short", bars=3) is False


def test_m1_hh_supreme_false_when_window_too_small():
    assert eng._m1_hh_supreme(_bars([100.0, 101.0]), "long", bars=3) is False
