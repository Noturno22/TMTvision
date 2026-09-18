"""BOOM walk-forward engine — post-boom trend entry that emits scored verdicts.

Mirrors `strategies/aurum/engine.py` for the shared 4 layers (H1 bias, M15
FVG, M5 confirmation, order model). What is new for BOOM:

- the gate is the **post-boom window** (`in_postboom_window`): the boom
  (CLOCK.md mark) fires, we wait a few minutes, then ride the dominant
  H1 trend;
- every accepted setup emits a `BoomVerdict` and its measured outcome, so
  the WD-GANN scoreboard can weigh the CLOCK.md technique on real results
  (`William/boom-alinhamento-wdgann.md`).

All logic here is deterministic; no LLM decides anything.
"""

import csv
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from strategies.aurum.bias import compute_bias_series
from strategies.aurum.confirmation import confirm_signal
from strategies.aurum.indicators import atr
from strategies.aurum.order import build_exit
from strategies.aurum.structure import choose_zone, find_fvgs
from strategies.boom.clock import in_postboom_window, in_postboom_until_next_mark
from strategies.boom.verdict import (
    TECHNIQUE,
    BoomVerdict,
    confidence_from_rr,
    outcome_of,
)

M5_MINUTES = 5
M15_MINUTES = 15
H1_MINUTES = 60
MOMENTUM_WINDOW = 10
TARGET_LOOKBACK_M15 = 24
DEFAULT_OUTCOME_BARS = 30
DAY_MINUTES = 24 * 60

ASSET = "XAUUSD"
TIMEFRAME = "M5"


@dataclass
class BoomTrade:
    entry_time: pd.Timestamp
    direction: str
    entry_price: float
    sl: float
    tp: float
    rr: float
    verdict: BoomVerdict
    outcome: str
    pnl_r: float | None


@dataclass
class BoomExit:
    direction: str
    entry: float
    sl: float
    tp: float
    rr: float
    accept: bool = True


def _h1_state_at_m5(h1_bias: pd.DataFrame, m5_index: pd.DatetimeIndex):
    directions = h1_bias["direction"].to_numpy()
    close_idx = h1_bias.index + pd.Timedelta(minutes=H1_MINUTES)
    state = pd.DataFrame(
        {"direction": directions, "h1_close": close_idx},
    ).drop_duplicates("h1_close").sort_values("h1_close")
    keys = pd.DataFrame({"open_t": m5_index})
    joined = pd.merge_asof(keys, state, left_on="open_t", right_on="h1_close",
                           direction="backward")
    return joined["direction"].fillna("neutral").to_numpy()


def _mark_for(close_t, marks) -> int:
    """Nearest mark at/after `close_t`, as minutes-of-day."""
    cur = close_t.hour * 60 + close_t.minute
    return min(marks, key=lambda m: (m - cur) % DAY_MINUTES)


def _ema(series: pd.Series, period: int) -> float:
    """EMA over the closed series up to the last row (MQL5 EmaValue mirror)."""
    values = series.to_numpy()
    if len(values) < period:
        return float(values[-1])
    alpha = 2.0 / (period + 1.0)
    ema = float(values[:period].mean())
    for v in values[period:]:
        ema = alpha * float(v) + (1.0 - alpha) * ema
    return ema


def _ema_cross(series: pd.Series, direction: str) -> bool:
    """True when a FRESH EMA9/EMA21 crossover happened on the newest bar."""
    fast = _ema(series, 9)
    slow = _ema(series, 21)
    prev = series.iloc[:-1]
    if len(prev) == 0:
        return False
    fast_p = _ema(prev, 9)
    slow_p = _ema(prev, 21)
    if direction == "up":
        return fast_p <= slow_p and fast > slow
    return fast_p >= slow_p and fast < slow


def run_boom(h1, m15, m5, marks, wait_min: int = 5, window_end_min: int = 15,
             max_zone_age_bars: int = 48, ema_cross: bool = True,
             outcome_bars: int = DEFAULT_OUTCOME_BARS) -> list:
    """Generate scored BOOM trades over the given timeframes.

    Entry occurs in the post-boom window [mark + wait, mark + window_end].
    `marks` is a tuple of minutes-of-day (see `boom.clock.tuple_marks`).

    `ema_cross=True` (MQL5 default `InpBoomUseEmaCross`): the trigger is the
    EMA9/EMA21 M5 alignment in the H1 bias direction and the SL is beyond the
    decision bar extreme + ATR buffer. `ema_cross=False` mirrors the classic
    FVG zone + M5 confirmation path.
    """
    h1_bias = compute_bias_series(h1)
    m5_dir = _h1_state_at_m5(h1_bias, m5.index)
    m15_zones = find_fvgs(m15)
    m5_atr_series = atr(m5, 5)

    trades = []
    for i in range(len(m5)):
        open_t = m5.index[i]
        close_t = open_t + pd.Timedelta(minutes=M5_MINUTES)

        marks_gate = (
            in_postboom_until_next_mark(close_t.to_pydatetime(), marks, wait_min)
            if ema_cross
            else in_postboom_window(close_t.to_pydatetime(), marks, wait_min, window_end_min)
        )
        if not marks_gate:
            continue
        if m5_dir[i] == "neutral":
            continue

        window = m5.iloc[max(0, i - MOMENTUM_WINDOW): i + 1]
        if window.shape[0] < 7:
            continue

        prev_close = float(window["close"].iloc[-2])
        direction = "bull" if m5_dir[i] == "bull" else "bear"
        cand_dir = "long" if direction == "bull" else "short"
        atr5 = float(m5_atr_series.iloc[i])
        if not atr5 > 0.0:
            continue

        if ema_cross:
            ema_win = m5["close"].iloc[max(0, i - 60): i + 1]
            ema9 = _ema(ema_win, 9)
            close1 = float(window["close"].iloc[-1])
            if cand_dir == "long":
                if not (_ema_cross(ema_win, "up") and close1 > ema9):
                    continue
            else:
                if not (_ema_cross(ema_win, "down") and close1 < ema9):
                    continue

            entry = close1
            if cand_dir == "long":
                extreme = min(window["low"].iloc[-2], window["low"].iloc[-1])
                sl = extreme - 0.25 * atr5
                risk = entry - sl
            else:
                extreme = max(window["high"].iloc[-2], window["high"].iloc[-1])
                sl = extreme + 0.25 * atr5
                risk = sl - entry
            if risk <= 0.0:
                continue

            recent_m15 = m15.loc[
                (m15.index >= close_t - pd.Timedelta(minutes=M15_MINUTES * TARGET_LOOKBACK_M15))
                & (m15.index <= close_t)
            ]
            if direction == "bull":
                target_swings = sorted(float(x) for x in recent_m15["high"].tolist())
                tp_floor = entry + 1.5 * risk
                tp = next((s for s in target_swings if s > entry and s >= tp_floor), tp_floor)
            else:
                target_swings = sorted(float(x) for x in recent_m15["low"].tolist())
                tp_floor = entry - 1.5 * risk
                tp = next((s for s in reversed(target_swings) if s < entry and s <= tp_floor), tp_floor)
            rr = (tp - entry) / risk if cand_dir == "long" else (entry - tp) / risk
            if rr < 1.5:
                continue
            exit_model = BoomExit(
                direction=cand_dir,
                entry=entry,
                sl=sl,
                tp=tp,
                rr=rr,
            )
            sl_level = sl
        else:
            zone = choose_zone(m15_zones, direction, prev_close, now=close_t,
                               max_age_bars=max_zone_age_bars)
            if zone is None:
                continue

            cand = confirm_signal(window, zone)
            if cand is None:
                continue

            recent_m15 = m15.loc[
                (m15.index >= close_t - pd.Timedelta(minutes=M15_MINUTES * TARGET_LOOKBACK_M15))
                & (m15.index <= close_t)
            ]
            if m5_dir[i] == "bull":
                target_swings = sorted(float(x) for x in recent_m15["high"].tolist())
            else:
                target_swings = sorted(float(x) for x in recent_m15["low"].tolist())

            exit_model = build_exit(
                direction=cand.direction,
                entry=cand.entry_price,
                zone_top=zone.top,
                zone_bottom=zone.bottom,
                sl_level=zone.sl_level,
                atr5=atr5,
                target_swings=target_swings,
            )
            if not exit_model.accept:
                continue
            cand_dir = cand.direction
            direction = "bull" if cand_dir == "long" else "bear"
            entry = cand.entry_price
            sl_level = zone.sl_level

        entry_price = entry
        outcome_win = m5.iloc[i + 1: i + 1 + outcome_bars]
        outcome = outcome_of(
            cand_dir,
            entry_price,
            exit_model.sl,
            exit_model.tp,
            list(outcome_win["high"]),
            list(outcome_win["low"]),
        )
        pnl_r = exit_model.rr if outcome == "hit" else (-1.0 if outcome == "miss" else None)

        verdict = BoomVerdict(
            asset=ASSET,
            timeframe=TIMEFRAME,
            technique=TECHNIQUE,
            timestamp=close_t.strftime("%Y-%m-%d %H:%M"),
            mark=int(_mark_for(close_t, marks)),
            direction=cand_dir,
            signal="bullish" if cand_dir == "long" else "bearish",
            confidence=confidence_from_rr(exit_model.rr),
            postboom=True,
        )
        trades.append(BoomTrade(
            entry_time=close_t,
            direction=cand_dir,
            entry_price=entry_price,
            sl=exit_model.sl,
            tp=exit_model.tp,
            rr=exit_model.rr,
            verdict=verdict,
            outcome=outcome,
            pnl_r=pnl_r,
        ))
    return trades


def verdict_rows(trades) -> list:
    """Flat rows (verdict fields + outcome + pnl_r) for the scoreboard CSV."""
    rows = []
    for trade in trades:
        row = trade.verdict.to_row()
        row["outcome"] = trade.outcome
        row["pnl_r"] = "" if trade.pnl_r is None else trade.pnl_r
        rows.append(row)
    return rows


def write_verdicts(rows, path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(BoomVerdict.__dataclass_fields__) + ["outcome", "pnl_r"]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
