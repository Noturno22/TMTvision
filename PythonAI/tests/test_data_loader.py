import pandas as pd

from backtesting.data_loader import load_mt5_csv, synthetic_ohlc


def _write_mt5_csv(path):
    path.write_text(
        "DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL,VOL,SPREAD\n"
        "2024.01.05,00:30,100.0,100.5,99.8,100.2,1000,100,5\n"
        "2024.01.05,00:35,100.2,100.7,100.0,100.4,1000,100,5\n",
        encoding="utf-8",
    )


def test_load_mt5_csv_header(tmp_path):
    p = tmp_path / "XAUUSD_M5.csv"
    _write_mt5_csv(p)
    df = load_mt5_csv(p)
    assert list(df.index) == [
        pd.Timestamp("2024-01-05 00:30"),
        pd.Timestamp("2024-01-05 00:35"),
    ]
    assert df["close"].tolist() == [100.2, 100.4]
    assert df["volume"].tolist() == [100, 100]


def test_synthetic_ohlc_grows():
    df = synthetic_ohlc(bars=100, trend=0.0002, vol=0.0008, seed=1)
    assert len(df) == 100
    assert df["close"].iloc[-1] > df["close"].iloc[0]
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]