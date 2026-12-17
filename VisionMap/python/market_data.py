"""Dados de mercado + indicadores autocontidos do VisionMap.

Nenhum import de estratégia antiga (D15): `atr`/`ema`/bias e o loader de
CSV MT5 são implementações locais — o VisionMap é um subsystema fechado.
O bias replica a semântica SMA fast/slow usada pelo pipeline do VisionMap
(direção `bull`/`bear`/`neutral` com dead-zones), sem depender de
`PythonAI/strategies`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# dead-zones do bias (valores congelados do pipeline atual)
BIAS_DEAD_ATR_RATIO = 0.0005
BIAS_DEAD_ZONE = 0.10
PRICE_DEAD_ZONE = 0.05


def ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def atr(df: pd.DataFrame, period: int) -> pd.Series:
    high = df["high"]
    low = df["low"]
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()


def bias_direction(df: pd.DataFrame, fast: int = 21,
                   slow: int = 210) -> pd.Series:
    """Direção do bias SMA fast/slow: 'bull' / 'bear' / 'neutral'.

    Réplica causal da semântica usada pelo feature builder (H1 bias):
    - d = SMA(fast) - SMA(slow); neutro se |d| < 0.10*ATR14
      ou |close - SMA(fast)| < 0.05*ATR14 ou ATR <= 0
    """
    close = df["close"]
    fast_ma = close.rolling(fast).mean()
    slow_ma = close.rolling(slow).mean()
    a = atr(df, 14)
    d = fast_ma - slow_ma
    neutral = (
        (a <= 0)
        | (d.abs() < BIAS_DEAD_ZONE * a)
        | ((close - fast_ma).abs() < PRICE_DEAD_ZONE * a)
    )
    direction = pd.Series("neutral", index=df.index, dtype="object")
    direction[(d > 0) & ~neutral] = "bull"
    direction[(d < 0) & ~neutral] = "bear"
    return direction


def load_mt5_csv(path) -> pd.DataFrame:
    """Carrega OHLCV exportado do MT5 (date/time ou coluna datetime)."""
    df = pd.read_csv(path)
    df.columns = [str(c).lower().strip() for c in df.columns]

    parsed = pd.Series(dtype="datetime64[ns]")
    drop: list[str] = []
    if "date" in df.columns and "time" in df.columns:
        dts = df["date"].astype(str) + " " + df["time"].astype(str)
        parsed = pd.to_datetime(dts, format="%Y.%m.%d %H:%M", errors="coerce")
        if parsed.isna().any():
            parsed = pd.to_datetime(dts, errors="coerce")
        drop = ["date", "time"]
    else:
        for c in df.columns:
            candidate = pd.to_datetime(df[c], errors="coerce")
            if candidate.notna().mean() > 0.9:
                parsed, drop = candidate, [c]
                break
        if not drop:
            raise ValueError(
                f"no datetime column found in {path}; columns={list(df.columns)}"
            )

    df = df.drop(columns=drop)
    if "vol" in df.columns and "volume" not in df.columns:
        df = df.rename(columns={"vol": "volume"})
    keep = ["open", "high", "low", "close", "volume"]
    df = df[[c for c in keep if c in df.columns]].copy()
    if "volume" not in df.columns:
        df["volume"] = np.nan
    df.index = pd.DatetimeIndex(parsed).rename(None)
    return df.sort_index()
