import pandas as pd

from backtesting.data_loader import synthetic_ohlc
from build_dataset import build_dataset


def test_build_dataset_resamples(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    m5 = synthetic_ohlc(start="2024-01-01 00:00", bars=300, frequency="5min", seed=3)
    m5.to_csv(data_dir / "XAUUSD_M5.csv")
    out = tmp_path / "out"
    result = build_dataset(str(data_dir), str(out))
    assert set(result.keys()) == {"M5", "M15", "H1"}
    assert len(result["M15"]) == 100
    assert len(result["H1"]) == 25
    assert (out / "XAUUSD_M15.csv").exists()
    assert (out / "XAUUSD_H1.csv").exists()
    assert result["H1"]["close"].iloc[-1] == m5["close"].iloc[-1]