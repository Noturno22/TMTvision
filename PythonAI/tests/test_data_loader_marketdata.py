import pandas as pd
import pytest

from backtesting.data_loader import DataLoadError, load_mt5_csv


def _write(path, text):
    path.write_text(text, encoding="utf-8")
    return path


def _base_csv():
    return (
        "DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL,VOL,SPREAD\n"
        "2024.01.05,00:30,100.0,100.5,99.8,100.2,1000,100,5\n"
        "2024.01.05,00:35,100.2,100.7,100.0,100.4,1000,100,5\n"
        "2024.01.05,00:40,100.4,100.9,100.2,100.6,1000,100,5\n"
    )


def test_load_mt5_csv_valid_ohlc_and_chronology(tmp_path):
    p = _write(tmp_path / "ok.csv", _base_csv())
    df = load_mt5_csv(p, timeframe="M5")
    assert len(df) == 3
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]
    assert df.index.is_monotonic_increasing
    assert df.index.tz is None


def test_load_mt5_csv_rejects_invalid_ohlc(tmp_path):
    bad = (
        "DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL,VOL,SPREAD\n"
        "2024.01.05,00:30,100.0,99.0,99.8,100.2,1000,100,5\n"
    )
    p = _write(tmp_path / "bad.csv", bad)
    with pytest.raises(DataLoadError) as e:
        load_mt5_csv(p, timeframe="M5")
    err = e.value
    # validator checks high<low before high<open; both are true here, so reason is deterministic
    assert err.reason == "high_below_low"
    assert err.index == 0
    assert err.source == str(p)
    assert "2024-01-05" in (err.timestamp or "")


def test_load_mt5_csv_rejects_duplicate_timestamp(tmp_path):
    bad = (
        "DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL,VOL,SPREAD\n"
        "2024.01.05,00:30,100.0,100.5,99.8,100.2,1000,100,5\n"
        "2024.01.05,00:30,100.2,100.7,100.0,100.4,1000,100,5\n"
    )
    p = _write(tmp_path / "dup.csv", bad)
    with pytest.raises(DataLoadError) as e:
        load_mt5_csv(p, timeframe="M5")
    assert e.value.reason == "duplicate_timestamp"
    assert e.value.index == 1


def test_load_mt5_csv_rejects_out_of_order_after_sort_detects_gap_semantics(tmp_path):
    # out of order but same spacing becomes valid after sort; loader sorts then validates.
    bad = (
        "DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL,VOL,SPREAD\n"
        "2024.01.05,00:35,100.2,100.7,100.0,100.4,1000,100,5\n"
        "2024.01.05,00:30,100.0,100.5,99.8,100.2,1000,100,5\n"
    )
    p = _write(tmp_path / "ooo.csv", bad)
    df = load_mt5_csv(p, timeframe="M5")
    assert list(df.index) == [pd.Timestamp("2024-01-05 00:30"), pd.Timestamp("2024-01-05 00:35")]


def test_load_mt5_csv_rejects_timestamp_gap(tmp_path):
    bad = (
        "DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL,VOL,SPREAD\n"
        "2024.01.05,00:30,100.0,100.5,99.8,100.2,1000,100,5\n"
        "2024.01.05,00:45,100.4,100.9,100.2,100.6,1000,100,5\n"
    )
    p = _write(tmp_path / "gap.csv", bad)
    with pytest.raises(DataLoadError) as e:
        load_mt5_csv(p, timeframe="M5")
    assert e.value.reason == "timestamp_gap"
    assert e.value.index == 1


def test_load_mt5_csv_rejects_unparseable_timestamp_no_silent_drop(tmp_path):
    bad = (
        "DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL,VOL,SPREAD\n"
        "2024.01.05,00:30,100.0,100.5,99.8,100.2,1000,100,5\n"
        "BAD,DATE,100.2,100.7,100.0,100.4,1000,100,5\n"
    )
    p = _write(tmp_path / "badts.csv", bad)
    with pytest.raises(DataLoadError) as e:
        load_mt5_csv(p, timeframe="M5")
    assert e.value.reason == "unparseable_timestamp"
    assert e.value.index == 1


def test_load_mt5_csv_naive_timestamp_no_utc_assumption(tmp_path):
    p = _write(tmp_path / "naive.csv", _base_csv())
    df = load_mt5_csv(p, timeframe="M5", source_tz=None)
    # remains naive; loader must not localize/convert
    assert df.index.tz is None
    assert df.index[0] == pd.Timestamp("2024-01-05 00:30")


def test_load_mt5_csv_accepts_aware_timestamps(tmp_path):
    p = _write(
        tmp_path / "aware.csv",
        "timestamp,open,high,low,close,volume\n"
        "2024-01-05T00:30:00+00:00,100.0,100.5,99.8,100.2,100\n"
        "2024-01-05T00:35:00+00:00,100.2,100.7,100.0,100.4,100\n",
    )
    df = load_mt5_csv(p, timeframe="M5")
    assert len(df) == 2
    assert str(df.index.tz) in ("UTC", "UTC+00:00", "tzutc()")


def test_load_mt5_csv_rejects_invalid_source_tz_name(tmp_path):
    p = _write(tmp_path / "tz.csv", _base_csv())
    with pytest.raises(DataLoadError) as e:
        load_mt5_csv(p, timeframe="M5", source_tz="Mars/Phobos")
    assert "unknown_timezone" in e.value.reason


def test_load_mt5_csv_validate_false_keeps_legacy_shape(tmp_path):
    bad = (
        "DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL,VOL,SPREAD\n"
        "2024.01.05,00:30,100.0,99.0,99.8,100.2,1000,100,5\n"
    )
    p = _write(tmp_path / "legacy.csv", bad)
    df = load_mt5_csv(p, validate=False)
    assert len(df) == 1
    assert df.index[0] == pd.Timestamp("2024-01-05 00:30")


def test_load_mt5_csv_does_not_silently_fix_prices(tmp_path):
    bad = (
        "DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL,VOL,SPREAD\n"
        "2024.01.05,00:30,100.0,100.5,101.0,100.2,1000,100,5\n"
    )
    p = _write(tmp_path / "nofix.csv", bad)
    with pytest.raises(DataLoadError) as e:
        load_mt5_csv(p, timeframe="M5")
    # high(100.5) < low(101.0) is caught first by validator (deterministic)
    assert e.value.reason == "high_below_low"
