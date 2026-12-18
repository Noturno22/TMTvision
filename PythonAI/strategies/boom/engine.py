"""BOOM walk-forward engine — post-boom trend entry that emits scored verdicts.

Mirrors `strategies/aurum/engine.py` for the shared 4 layers (H1 bias, M15
FVG, M5 confirmation, order model). What is new for BOOM:

- the gate is the **full post-boom cycle** (`in_postboom_window_until_next_mark`): the boom
  (CLOCK.md mark) fires, we wait a few minutes, then ride the dominant
  H1 trend until the next mark;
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
from strategies.boom.clock import (
    in_postboom_window_capped,
    in_postboom_window_until_next_mark,
)
from strategies.boom.confluence import (
    DETECT_BARS, sweep_recent, poc_mitigated, volatility_moment, ob_retracement,
)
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
MIN_RR = 1.5   # mirrors InpBoomMinRR default (MQL5/Config/RobotConfig.mqh)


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
    high_prob: int = 0   # cycle gate: bool for ema_cross/classic; count 0..4 for confluence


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
    """Most recent mark at/before `close_t`, as minutes-of-day. With full
    post-boom coverage every bar belongs to the boom that just fired; the
    verdict must score that boom (not the next one)."""
    cur = close_t.hour * 60 + close_t.minute
    return min(marks, key=lambda m: (cur - m) % DAY_MINUTES)


def _last_mark_ts(close_t, marks) -> pd.Timestamp:
    """Datetime of the most recent mark at/before `close_t` (walk back minute
    by minute until the minute-of-day matches a mark). Used for the
    one-entry-per-mark gate that must not collide across calendar days."""
    target = _mark_for(close_t, marks)
    t = close_t.replace(second=0, microsecond=0)
    for back in range(DAY_MINUTES):
        mm = (t.hour * 60 + t.minute - back) % DAY_MINUTES
        if mm == target:
            return t - pd.Timedelta(minutes=back)
    return close_t.replace(second=0, microsecond=0)


def _sma(series: pd.Series, period: int) -> float:
    """Simple MA over the closed series up to the last row (MQL5 SmaValue mirror)."""
    values = series.to_numpy()
    if len(values) < period:
        return float(values[-1])
    return float(values[-period:].mean())


def _sma_cross(series: pd.Series, direction: str) -> bool:
    """True when a FRESH SMA9/SMA21 crossover happened on the newest bar."""
    fast = _sma(series, 9)
    slow = _sma(series, 21)
    prev = series.iloc[:-1]
    if len(prev) == 0:
        return False
    fast_p = _sma(prev, 9)
    slow_p = _sma(prev, 21)
    if direction == "up":
        return fast_p <= slow_p and fast > slow
    return fast_p >= slow_p and fast < slow


def _sma9_21_side(m5_close_win) -> str | None:
    """'long' if SMA9 > SMA21, 'short' if below, else None (window too short)."""
    if len(m5_close_win) < 21:
        return None
    sma9 = _sma(m5_close_win, 9)
    sma21 = _sma(m5_close_win, 21)
    if sma9 > sma21:
        return "long"
    if sma9 < sma21:
        return "short"
    return None


def _sma_at(df, period, shift: int = 1) -> float:
    """MQL5 SmaValue/SmaTouchBar mirror. The mirror window's last row iloc[-1]
    is the bar that just CLOSED at the decision time (= MQL5 m5[1], the newest
    closed bar; there is no forming bar in the window). shift=1 => SMA of
    `period` closes ENDING AT iloc[-1], exactly like SmaValue(rates, period,
    shift), which sums rates[shift..shift+period-1]. Returns 0.0 when the
    window is too small (~ n-shift < period)."""
    if len(df) < shift + period:
        return 0.0
    end = len(df) - shift + 1
    return float(df["close"].iloc[end - period:end].mean())


def _ma_touch_trigger(entry, periods, bars: int = 3) -> bool:
    """Mirror MaTouchTrigger: price straddled SMA(P1) or SMA(P2) on any of the
    last `bars` CLOSED entry bars (a 'toque de média')."""
    if len(entry) < bars + 1:
        return False
    for s in range(1, bars + 1):
        for p in periods:
            sma = _sma_at(entry, p, s)
            if sma <= 0.0:
                continue
            lo = float(entry["low"].iloc[-s])
            hi = float(entry["high"].iloc[-s])
            if lo <= sma <= hi:
                return True
    return False


def _ma_fresh_cross(entry, cand_dir: str, periods) -> bool:
    """Mirror FreshCross/MaCrossTrigger over CLOSED bars: fresh SMA(fast)xSMA(21)
    cross at the decision bar (shift 1 vs shift 2) for any fast in `periods`."""
    if len(entry) < 23:
        return False
    for fast in periods:
        f1 = _sma_at(entry, fast, 1)
        sf1 = _sma_at(entry, 21, 1)
        f2 = _sma_at(entry, fast, 2)
        sf2 = _sma_at(entry, 21, 2)
        if f1 <= 0.0 or sf1 <= 0.0 or f2 <= 0.0 or sf2 <= 0.0:
            continue
        if cand_dir == "long":
            if f2 <= sf2 and f1 > sf1:
                return True
        else:
            if f2 >= sf2 and f1 < sf1:
                return True
    return False


def _m1_hh_supreme(entry, cand_dir: str, bars: int = 3) -> bool:
    """Mirror M1HhSupreme: last `bars` CLOSED entry bars print HH (long) /
    LL (short) — 'movimentos de alo mais alto em M1 depois de tudo'."""
    if len(entry) < bars + 1:
        return False
    if cand_dir == "long":
        for s in range(0, bars - 1):
            if float(entry["high"].iloc[-s - 1]) <= float(entry["high"].iloc[-s - 2]):
                return False
        return True
    for s in range(0, bars - 1):
        if float(entry["low"].iloc[-s - 1]) >= float(entry["low"].iloc[-s - 2]):
            return False
    return True


def _confluence_signals(analysis, close_t, analysis_minutes: int = 15) -> list:
    """List of valid confluence signals as-of `close_t` (each string aids the
    final analysis). Top-down mirror: the whole OR-gate runs on the ANALYSIS
    timeframe bars (H1), not on the entry timeframe — the entry TF only times
    the trade inside the (already-bounded) post-boom window.

    The sweep lookback is scaled to the analysis period so a "recent" event is
    measured in analysis bars (M5 baseline 15 min, H1 -> 180 min), keeping the
    same sweep detector meaningful on H1.
    """
    valid = []
    abars = analysis.loc[analysis.index <= close_t].iloc[-DETECT_BARS:] \
        if (analysis.index <= close_t).any() else analysis
    now = close_t.to_pydatetime()
    ratio = max(1, analysis_minutes // 5)
    if sweep_recent(abars, now, lookback_minutes=15 * ratio):
        valid.append("sweep")
    if poc_mitigated(abars, now):
        valid.append("poc")
    if volatility_moment(abars, now, expansion_mult=1.5):
        valid.append("vol")
    if ob_retracement(abars.iloc[-12:], now):
        valid.append("ob")
    return valid


def _momentum_ok(closes, i) -> bool:
    """Mirror BoomStrategyEngine.MomentumOk: decision bar momentum has
    absorbed vs the window 3 bars earlier (mom_last < 60% of mom_prev)."""
    if i < 6:
        return False
    close_i = float(closes[i])
    close_i3 = float(closes[i - 3])
    close_i6 = float(closes[i - 6])
    mom_last = abs(close_i - close_i3)
    mom_prev = abs(close_i3 - close_i6)
    if mom_prev <= 0.0:
        return False
    return mom_last < 0.6 * mom_prev


def _high_prob(m15_zones, direction, closes, i, close_t, max_zone_age_bars) -> bool:
    """Millisecond-cycle gate: EMA-cross path is high-probability only when a
    valid M15 FVG zone lies in the direction AND M5 momentum is absorbed.
    Mirrors BoomStrategyEngine.EvaluateEmaCross."""
    decision_close = float(closes[i])
    zone = choose_zone(m15_zones, direction, decision_close, now=close_t,
                       max_age_bars=max_zone_age_bars)
    return zone is not None and _momentum_ok(closes, i)


def run_boom(h1, m15=None, m5=None, marks=None, wait_min: int = 5,
             max_zone_age_bars: int = 48, ema_cross: bool = False,
             confluence: bool = False, window_max: int = 0,
             outcome_bars: int = DEFAULT_OUTCOME_BARS,
             entry=None, analysis=None, context=None,
             entry_minutes: int = M5_MINUTES, analysis_minutes: int = M15_MINUTES,
             min_confluence: int = 1, min_sl_atr_mult: float = 0.0,
             min_rr: float = MIN_RR, ob_mitigated: bool = True,
             ma_touch: bool = True, ma_touch_periods=None, ma_touch_bars: int = 3,
             ma_cross: bool = True, ma_cross_fast=(9, 3),
             m1_hh: bool = True, m1_hh_bars: int = 3) -> list:
    """Generate scored BOOM trades over the given timeframes.

    Timeframes: ``analysis`` (default legacy ``m15``) feeds the Wyckoff/bias/
    FVG/target context, ``entry`` (default legacy ``m5``) is the bar the entry
    trigger is evaluated on and the clock is derived from; ``context`` is
    optional and, when given, supplies the ATR used for the stop buffer /
    minimum stop. The new-style call is therefore
    ``run_boom(h1, marks=..., analysis=h1, entry=m1, entry_minutes=1)``; the
    legacy ``run_boom(h1, m15, m5, marks)`` keeps the previous behaviour.

    Entry occurs in the post-boom cycle `[mark + wait, next mark)` when
    `window_max <= 0` (mirrors MQL5 `IsPostBoomWindowUntilNextMark`), or in the
    bounded slice `[mark + wait, mark + window_max)` when `window_max > 0`
    (mirrors MQL5 `InpBoomWindowMaxMin`); `marks` is a tuple of minutes-of-day
    (see `boom.clock.tuple_marks`).

    `ema_cross=True`: trigger is the SMA9/SMA21 entry-TF alignment in the
    analysis-TF bias direction, SL beyond the decision-bar extreme + ATR buffer.
    `ema_cross=False` (default): classic FVG zone + entry confirmation path.
    `confluence=True`: gate of the post-boom signals (sweep, POC, volatility,
    OB retracement); side from SMA9x21 on the entry TF; at least
    `min_confluence` signals must be valid; `high_prob` = signal count.
    `min_confluence` defaults to 1 and `min_sl_atr_mult` to 0.0 (both legacy /
    no-op); the EA wiring (`InpBoomMinConfluence=2`, `InpBoomMinSlAtrMult=1.0`,
    `InpBoomMinRR=1.5`) must be passed explicitly to mirror live behaviour.
    """
    assert not (confluence and ema_cross), "confluence and ema_cross are exclusive"
    if analysis is None:
        analysis = m15
    if entry is None:
        entry = m5
    if h1 is None or analysis is None or entry is None:
        raise ValueError("run_boom requires analysis+entry (or legacy h1/m15/m5)")

    h1_bias = compute_bias_series(h1, ma="sma", fast=21, slow=210)
    entry_dir = _h1_state_at_m5(h1_bias, entry.index)
    analysis_zones = find_fvgs(analysis)
    entry_atr_series = atr(entry, 5)
    ctx_atr_series = atr(context, 5) if context is not None else None

    trades = []
    traded_marks = set()
    for i in range(len(entry)):
        open_t = entry.index[i]
        close_t = open_t + pd.Timedelta(minutes=entry_minutes)

        if window_max > 0:
            marks_gate = in_postboom_window_capped(close_t.to_pydatetime(), marks,
                                                   wait_min, window_max)
        else:
            marks_gate = in_postboom_window_until_next_mark(close_t.to_pydatetime(),
                                                            marks, wait_min)
        if not marks_gate:
            continue
        curr_mark_ts = _last_mark_ts(close_t, marks)
        if curr_mark_ts in traded_marks:
            continue

        window = entry.iloc[max(0, i - MOMENTUM_WINDOW): i + 1]
        if window.shape[0] < 7:
            continue

        atr_e = float(entry_atr_series.iloc[i])
        if not atr_e > 0.0:
            continue
        if ctx_atr_series is not None and ctx_atr_series.shape[0] > i:
            atr_ctx = float(ctx_atr_series.iloc[i])
        else:
            atr_ctx = atr_e
        if not atr_ctx > 0.0:
            atr_ctx = atr_e
        min_risk = min_sl_atr_mult * atr_ctx
        sl_buffer = 0.25 * atr_ctx

        def _min_sl(cand_dir, entry_px, sl):
            risk = entry_px - sl if cand_dir == "long" else sl - entry_px
            if min_risk > 0.0 and risk < min_risk:
                risk = min_risk
                sl = entry_px - min_risk if cand_dir == "long" else entry_px + min_risk
            return sl, risk

        recent = analysis.loc[
            (analysis.index >= close_t - pd.Timedelta(minutes=analysis_minutes * TARGET_LOOKBACK_M15))
            & (analysis.index <= close_t)
        ]

        if confluence:
            # top-down: side comes from the ANALYSIS-TF bias (H1), not from the
            # entry TF; the entry TF only times the trade in the boom window.
            if entry_dir[i] == "neutral":
                continue
            direction = "bull" if entry_dir[i] == "bull" else "bear"
            cand_dir = "long" if direction == "bull" else "short"
            signals = _confluence_signals(analysis, close_t, analysis_minutes)
            if len(signals) < min_confluence:
                continue
            if ma_cross and not _ma_fresh_cross(entry.iloc[max(0, i - 60): i + 1],
                                                cand_dir, ma_cross_fast):
                continue
            if ma_touch and not _ma_touch_trigger(entry.iloc[max(0, i - 260): i + 1],
                                                  tuple(ma_touch_periods or (50, 210)),
                                                  ma_touch_bars):
                continue
            if ob_mitigated and not ob_retracement(
                    analysis.loc[analysis.index <= close_t].iloc[-12:], close_t.to_pydatetime()) == cand_dir:
                continue
            entry_px = float(window["close"].iloc[-1])
            if cand_dir == "long":
                sl = min(window["low"].iloc[-2], window["low"].iloc[-1]) - sl_buffer
            else:
                sl = max(window["high"].iloc[-2], window["high"].iloc[-1]) + sl_buffer
            sl, risk = _min_sl(cand_dir, entry_px, sl)
            if risk <= 0.0:
                continue
            if cand_dir == "long":
                target_swings = sorted(float(x) for x in recent["high"].tolist())
                tp_floor = entry_px + min_rr * risk
                tp = next((s for s in target_swings if s > entry_px and s >= tp_floor), tp_floor)
            else:
                target_swings = sorted(float(x) for x in recent["low"].tolist())
                tp_floor = entry_px - min_rr * risk
                tp = next((s for s in reversed(target_swings) if s < entry_px and s <= tp_floor), tp_floor)
            rr = (tp - entry_px) / risk if cand_dir == "long" else (entry_px - tp) / risk
            if rr < min_rr:
                continue
            if m1_hh and not _m1_hh_supreme(entry.iloc[max(0, i - 8): i + 1],
                                            cand_dir, m1_hh_bars):
                continue
            exit_model = BoomExit(direction=cand_dir, entry=entry_px, sl=sl, tp=tp, rr=rr)
            high_prob = len(signals)  # count of valid signals (0..4)
            entry_price = entry_px
        elif ema_cross:
            # classic and EMA-cross paths require the analysis-TF bias direction
            if entry_dir[i] == "neutral":
                continue
            direction = "bull" if entry_dir[i] == "bull" else "bear"
            cand_dir = "long" if direction == "bull" else "short"
            ema_win = entry["close"].iloc[max(0, i - 60): i + 1]
            sma9 = _sma(ema_win, 9)
            close1 = float(window["close"].iloc[-1])
            if cand_dir == "long":
                if not (_sma_cross(ema_win, "up") and close1 > sma9):
                    continue
            else:
                if not (_sma_cross(ema_win, "down") and close1 < sma9):
                    continue

            entry_px = close1
            entry_price = entry_px
            if cand_dir == "long":
                extreme = min(window["low"].iloc[-2], window["low"].iloc[-1])
                sl = extreme - sl_buffer
            else:
                extreme = max(window["high"].iloc[-2], window["high"].iloc[-1])
                sl = extreme + sl_buffer
            sl, risk = _min_sl(cand_dir, entry_px, sl)
            if risk <= 0.0:
                continue

            if direction == "bull":
                target_swings = sorted(float(x) for x in recent["high"].tolist())
                tp_floor = entry_px + min_rr * risk
                tp = next((s for s in target_swings if s > entry_px and s >= tp_floor), tp_floor)
            else:
                target_swings = sorted(float(x) for x in recent["low"].tolist())
                tp_floor = entry_px - min_rr * risk
                tp = next((s for s in reversed(target_swings) if s < entry_px and s <= tp_floor), tp_floor)
            rr = (tp - entry_px) / risk if cand_dir == "long" else (entry_px - tp) / risk
            if rr < min_rr:
                continue
            exit_model = BoomExit(
                direction=cand_dir,
                entry=entry_px,
                sl=sl,
                tp=tp,
                rr=rr,
            )
            high_prob = _high_prob(analysis_zones, direction,
                                   entry["close"].to_numpy(), i, close_t,
                                   max_zone_age_bars)
        else:
            # classic FVG path also requires the analysis-TF bias direction
            if entry_dir[i] == "neutral":
                continue
            prev_close = float(window["close"].iloc[-2])
            direction = "bull" if entry_dir[i] == "bull" else "bear"
            cand_dir = "long" if direction == "bull" else "short"
            high_prob = False   # millisecond-cycle gate; set on EMA-cross path
            zone = choose_zone(analysis_zones, direction, prev_close, now=close_t,
                               max_age_bars=max_zone_age_bars)
            if zone is None:
                continue

            cand = confirm_signal(window, zone)
            if cand is None:
                continue

            if entry_dir[i] == "bull":
                target_swings = sorted(float(x) for x in recent["high"].tolist())
            else:
                target_swings = sorted(float(x) for x in recent["low"].tolist())

            exit_model = build_exit(
                direction=cand.direction,
                entry=cand.entry_price,
                zone_top=zone.top,
                zone_bottom=zone.bottom,
                sl_level=zone.sl_level,
                atr5=atr_ctx,
                target_swings=target_swings,
            )
            if not exit_model.accept:
                continue
            cand_dir = cand.direction
            direction = "bull" if cand_dir == "long" else "bear"
            entry_price = cand.entry_price

        outcome_win = entry.iloc[i + 1: i + 1 + outcome_bars]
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
            high_prob=high_prob,
        ))
        traded_marks.add(curr_mark_ts)
    return trades


def verdict_rows(trades) -> list:
    """Flat rows (verdict fields + outcome + pnl_r) for the scoreboard CSV."""
    rows = []
    for trade in trades:
        row = trade.verdict.to_row()
        row["outcome"] = trade.outcome
        row["pnl_r"] = "" if trade.pnl_r is None else trade.pnl_r
        row["high_prob"] = int(trade.high_prob)
        rows.append(row)
    return rows


def write_verdicts(rows, path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(BoomVerdict.__dataclass_fields__) + ["outcome", "pnl_r", "high_prob"]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
