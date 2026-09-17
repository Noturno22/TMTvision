import pandas as pd
import pytest

from backtesting.walk_forward import oos_chunks
from backtesting.data_loader import synthetic_ohlc


def _six_days_hourly():
    return synthetic_ohlc(start="2024-01-01 00:00", bars=6 * 24, frequency="1h", seed=7)


def test_oos_chunks_structure():
    df = _six_days_hourly()
    chunks = oos_chunks(df, chunk_days=2, warmup_days=1)
    assert len(chunks) == 3
    first_warm, first_oos = chunks[0]
    assert first_oos.index.min().normalize() == pd.Timestamp("2024-01-02")
    assert first_warm.index.max() < first_oos.index.min()


def test_oos_chunks_first_segment_after_warmup():
    df = _six_days_hourly()
    _warm, seg = oos_chunks(df, chunk_days=2, warmup_days=1)[0]
    assert not seg.empty
    assert seg.index.min().normalize() == pd.Timestamp("2024-01-02")


def test_oos_chunks_requires_warmup_smaller_than_chunk():
    df = _six_days_hourly()
    with pytest.raises(ValueError):
        oos_chunks(df, chunk_days=1, warmup_days=1)