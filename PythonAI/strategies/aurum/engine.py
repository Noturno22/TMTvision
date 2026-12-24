import pandas as pd
from dataclasses import dataclass

from strategies.aurum.bias import compute_bias_series
from strategies.aurum.clock import is_clock_beat
from strategies.aurum.confirmation import confirm_signal
from strategies.aurum.indicators import atr
from strategies.aurum.order import build_exit
from strategies.aurum.structure import choose_zone, find_fvgs

M5_MINUTES = 5
M15_MINUTES = 15
H1_MINUTES = 60
MOMENTUM_WINDOW = 10
TARGET_LOOKBACK_M15 = 24


@dataclass
class Trade:
    entry_time: pd.Timestamp
    direction: str
    entry_price: float
    sl: float
    tp: float
    rr: float


def _h1_state_at_m5(h1_bias: pd.DataFrame, m5_index: pd.DatetimeIndex):
    directions = h1_bias["direction"].to_numpy()
    close_idx = h1_bias.index + pd.Timedelta(minutes=H1_MINUTES)
    state = pd.DataFrame(
        {"direction": directions, "h1_close": close_idx},
    ).drop_duplicates("h1_close").sort_values("h1_close")
    keys = pd.DataFrame({"open_t": m5_index})
    joined = pd.merge_asof(keys, state, left_on="open_t", right_on="h1_close", direction="backward")
    return joined["direction"].fillna("neutral").to_numpy()


def _in_session(close_t: pd.Timestamp, sessions: list[tuple[int, int]] | None) -> bool:
    if not sessions:
        return True
    h = close_t.hour + close_t.minute / 60.0
    for start, end in sessions:
        if start <= end:
            if start <= h < end:
                return True
        else:
            if h >= start or h < end:
                return True
    return False


def _sr_allows_zone(zone, sr_levels, tolerance: float = 0.0) -> bool:
    """Optional SR confluence filter (SR-P5). Default path: sr_levels None => True."""
    if sr_levels is None:
        return True
    if not sr_levels:
        return False
    tol = float(tolerance)
    for lvl in sr_levels:
        # zone overlaps level band (expanded by tolerance) or is within tolerance
        if zone.bottom <= lvl.upper + tol and zone.top >= lvl.lower - tol:
            return True
    return False


def run_aurum(
    h1,
    m15,
    m5,
    marks,
    tolerance_minutes: int = 0,
    max_zone_age_bars: int = 48,
    sessions: list[tuple[int, int]] | None = None,
    min_rr: float = 1.5,
    mom_ratio: float = 0.6,
    min_gap_atr: float = 0.0,
    sr_levels=None,
    sr_tolerance: float = 0.0,
):
    h1_bias = compute_bias_series(h1)
    m5_dir = _h1_state_at_m5(h1_bias, m5.index)
    m15_zones = find_fvgs(m15)
    m15_atr = atr(m15, 14)
    m5_atr_series = atr(m5, 5)

    trades = []
    for i in range(len(m5)):
        open_t = m5.index[i]
        close_t = open_t + pd.Timedelta(minutes=M5_MINUTES)
        if not is_clock_beat(close_t, marks, tolerance_minutes):
            continue
        if not _in_session(close_t, sessions):
            continue
        if m5_dir[i] in ("neutral",):
            continue
        window = m5.iloc[max(0, i - MOMENTUM_WINDOW) : i + 1]
        if window.shape[0] < 7:
            continue
        prev_close = float(window["close"].iloc[-2])
        zone = choose_zone(m15_zones, "bull" if m5_dir[i] == "bull" else "bear", prev_close, now=close_t, max_age_bars=max_zone_age_bars)
        if zone is None:
            continue
        if min_gap_atr > 0:
            zone_atr = float(m15_atr.loc[m15_atr.index <= close_t].iloc[-1]) if (m15_atr.index <= close_t).any() else 0.0
            if zone_atr <= 0 or (zone.top - zone.bottom) < min_gap_atr * zone_atr:
                continue
        # SR-P5: optional confluence; default sr_levels=None keeps legacy behavior.
        if not _sr_allows_zone(zone, sr_levels, tolerance=sr_tolerance):
            continue
        cand = confirm_signal(window, zone, mom_ratio=mom_ratio)
        if cand is None:
            continue
        if m5_atr_series.iloc[i] <= 0:
            continue

        recent_m15 = m15.loc[(m15.index >= close_t - pd.Timedelta(minutes=M15_MINUTES * TARGET_LOOKBACK_M15)) & (m15.index <= close_t)]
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
            atr5=float(m5_atr_series.iloc[i]),
            target_swings=target_swings,
            min_rr=min_rr,
        )
        if not exit_model.accept:
            continue
        trades.append(
            Trade(
                entry_time=cand.entry_time,
                direction=cand.direction,
                entry_price=cand.entry_price,
                sl=exit_model.sl,
                tp=exit_model.tp,
                rr=exit_model.rr,
            )
        )
    return trades