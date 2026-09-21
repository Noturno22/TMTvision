import pandas as pd
from dataclasses import dataclass

from strategies.aurum.indicators import ema, atr, vwap_session

DEAD_ATR_RATIO = 0.0005
SPIKE_ATR_RATIO = 0.02
BIAS_DEAD_ZONE = 0.10
PRICE_DEAD_ZONE = 0.05


@dataclass
class Bias:
    direction: str
    regime: str
    below_vwap: bool
    preference: str | None


def compute_bias_series(df: pd.DataFrame, ma: str = "ema",
                        fast: int = 20, slow: int = 50) -> pd.DataFrame:
    """Return the bias series. `ma="ema"` is the AURUM default (frozen);
    `ma="sma"` is used by the BOOM engine (SMA next/close fast versus slow)."""
    cols = df[["close"]].copy()
    if ma == "sma":
        cols["e20"] = df["close"].rolling(fast).mean()
        cols["e50"] = df["close"].rolling(slow).mean()
    else:
        cols["e20"] = ema(df["close"], fast)
        cols["e50"] = ema(df["close"], slow)
    cols["atr"] = atr(df, 14)
    cols["vwap"] = vwap_session(df)

    a = cols["atr"]
    d = cols["e20"] - cols["e50"]
    neutral = (
        (a <= 0)
        | (d.abs() < BIAS_DEAD_ZONE * a)
        | ((cols["close"] - cols["e20"]).abs() < PRICE_DEAD_ZONE * a)
    )
    direction = pd.Series("neutral", index=df.index, dtype="object")
    direction[(d > 0) & ~neutral] = "bull"
    direction[(d < 0) & ~neutral] = "bear"

    denom = cols["close"].replace(0, pd.NA)
    rel = a / denom
    movement = cols["close"].diff().abs().rolling(14).mean()
    dead = (rel < DEAD_ATR_RATIO) | (movement == 0)
    regime = pd.Series("normal", index=df.index, dtype="object")
    regime[dead] = "dead"
    regime[rel > SPIKE_ATR_RATIO] = "spike"

    below = (cols["close"] < cols["vwap"]).fillna(False)
    preference = pd.Series(pd.NA, index=df.index, dtype="object")
    preference[(direction == "bull") & below] = "long"
    preference[(direction == "bear") & ~below] = "short"

    return cols.assign(
        direction=direction, regime=regime, below_vwap=below, preference=preference
    )


def compute_bias(df: pd.DataFrame) -> Bias:
    s = compute_bias_series(df).iloc[-1]
    return Bias(
        direction=str(s["direction"]),
        regime=str(s["regime"]),
        below_vwap=bool(s["below_vwap"]),
        preference=None if pd.isna(s["preference"]) else str(s["preference"]),
    )