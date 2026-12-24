from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from marketdata.bar import MarketBar
from marketdata.time_normalize import TimeNormalizationError, normalize_timestamp
from marketdata.validator import ValidationResult, validate_chronology, validate_ohlc


class DataLoadError(ValueError):
    """Structured loader rejection with enough context to audit the bad bar."""

    def __init__(
        self,
        *,
        source: str,
        reason: str,
        index: int | None = None,
        timestamp: str | None = None,
        column: str | None = None,
    ):
        self.source = source
        self.reason = reason
        self.index = index
        self.timestamp = timestamp
        self.column = column
        parts = [f"source={source}", f"reason={reason}"]
        if index is not None:
            parts.append(f"index={index}")
        if timestamp is not None:
            parts.append(f"timestamp={timestamp}")
        if column is not None:
            parts.append(f"column={column}")
        super().__init__("invalid_market_data: " + " ".join(parts))


def _coerce_timestamp(value: Any, *, source: str, index: int) -> datetime:
    ts = pd.Timestamp(value)
    if pd.isna(ts):
        raise DataLoadError(source=source, reason="invalid_timestamp", index=index, timestamp=str(value))
    py = ts.to_pydatetime()
    # pandas may return Timestamp subclass; normalize naive/aware without assuming UTC.
    if isinstance(py, datetime):
        # Preserve tzinfo when present; naive stays naive.
        if py.tzinfo is timezone.utc:
            # keep aware UTC as-is (explicit, not an assumption)
            return py
        return py
    raise DataLoadError(source=source, reason="invalid_timestamp_type", index=index, timestamp=str(value))


def _bars_from_df(df: pd.DataFrame, *, source: str) -> list[MarketBar]:
    bars: list[MarketBar] = []
    for i, (idx, row) in enumerate(df.iterrows()):
        ts = _coerce_timestamp(idx, source=source, index=i)
        try:
            norm = normalize_timestamp(ts)
        except TimeNormalizationError as e:
            raise DataLoadError(source=source, reason=str(e), index=i, timestamp=ts.isoformat()) from e
        # norm.status is recorded by normalizer; naive_unknown_timezone is allowed (no UTC assumption).
        _ = norm
        def _num(col: str) -> Any:
            if col not in row:
                return None
            v = row[col]
            if pd.isna(v):
                # Missing/blank numeric cell: treat as absent (None) so optional
                # volume stays optional; required OHLC None/NaN will be rejected
                # by validate_ohlc with an explicit reason.
                return None
            # numpy scalar -> python scalar
            if hasattr(v, "item"):
                try:
                    return v.item()
                except Exception:
                    return v
            return v

        bar = MarketBar(
            timestamp=ts,
            open=_num("open"),
            high=_num("high"),
            low=_num("low"),
            close=_num("close"),
            volume=_num("volume"),
        )
        bars.append(bar)
    return bars


def _validate_bars(bars: list[MarketBar], *, source: str, timeframe: str | None = None) -> None:
    for i, bar in enumerate(bars):
        res = validate_ohlc(bar)
        if not res.ok:
            raise DataLoadError(source=source, reason=res.reason, index=i, timestamp=bar.timestamp.isoformat())

    if timeframe is not None:
        # chronology validation is index-aware; pass timestamps+bars in order as loaded then sorted check below
        chrono = validate_chronology(bars, timeframe)
        if not chrono.ok:
            ts = chrono.timestamp
            raise DataLoadError(source=source, reason=chrono.reason, index=chrono.index, timestamp=ts)

    # When timeframe unknown we still reject duplicate/non-monotonic timestamps explicitly.
    if timeframe is None and len(bars) > 1:
        for i in range(1, len(bars)):
            prev = bars[i - 1].timestamp
            cur = bars[i].timestamp
            # safe compare only when same awareness; mixed is error from normalizer/compare contract.
            try:
                from marketdata.time_normalize import safe_compare

                cmp = safe_compare(cur, prev)
            except TimeNormalizationError as e:
                raise DataLoadError(source=source, reason=f"unsafe_timestamp_compare:{e}", index=i, timestamp=cur.isoformat()) from e
            if cmp == 0:
                raise DataLoadError(source=source, reason="duplicate_timestamp", index=i, timestamp=cur.isoformat())
            if cmp < 0:
                raise DataLoadError(
                    source=source,
                    reason=f"non_monotonic_timestamp:prev={prev.isoformat()}",
                    index=i,
                    timestamp=cur.isoformat(),
                )


def load_mt5_csv(
    path,
    *,
    validate: bool = True,
    timeframe: str | None = None,
    source_tz: str | None = None,
) -> pd.DataFrame:
    """Load MT5 CSV as a DataFrame indexed by timestamps.

    Compatibility: default return shape is the same (OHLCV DataFrame, datetime index, sorted).
    Safety: when validate=True (default), bars are checked via marketdata (OHLC + chronology/order).
    No silent dropping/correction of invalid bars; invalid input raises DataLoadError with source/index/reason.
    `source_tz` is accepted for explicitness but naive MT5 timestamps are not assumed UTC.
    """
    source = str(path)
    df = pd.read_csv(path)
    df.columns = [str(c).lower().strip() for c in df.columns]

    parsed = pd.Series(dtype="datetime64[ns]")
    drop = []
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
            raise DataLoadError(source=source, reason="no_datetime_column", column=",".join(df.columns))

    # Reject unparseable timestamps explicitly (no silent NaT rows).
    bad_ts = parsed.isna()
    if bad_ts.any():
        bad_i = int(np.flatnonzero(bad_ts.to_numpy())[0])
        raw = df.iloc[bad_i][drop[0]] if len(drop) == 1 else None
        raise DataLoadError(source=source, reason="unparseable_timestamp", index=bad_i, timestamp=str(raw))

    df = df.drop(columns=drop)
    if "vol" in df.columns and "volume" not in df.columns:
        df = df.rename(columns={"vol": "volume"})
    keep = ["open", "high", "low", "close", "volume"]
    df = df[[c for c in keep if c in df.columns]].copy()
    if "volume" not in df.columns:
        df["volume"] = np.nan

    # Preserve parsed timestamps as-is (naive remains naive; no UTC assumption).
    index = pd.DatetimeIndex(pd.to_datetime(parsed)).rename(None)
    df.index = index
    df = df.sort_index()

    if validate:
        # Explicitly surface source_tz: we do NOT guess; we only record/normalize metadata.
        if source_tz is not None:
            # validate the tz name is known; do not apply to naive timestamps as UTC assumption.
            from marketdata.time_normalize import resolve_timezone

            try:
                resolve_timezone(source_tz)
            except TimeNormalizationError as e:
                raise DataLoadError(source=source, reason=str(e)) from e
        bars = _bars_from_df(df, source=source)
        _validate_bars(bars, source=source, timeframe=timeframe)
    return df


def synthetic_ohlc(
    start: str = "2024-01-01 00:00",
    bars: int = 1000,
    frequency: str = "5min",
    trend: float = 0.0002,
    vol: float = 0.0008,
    seed: int = 1,
    base: float = 2000.0,
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = base
    rows = []
    for step in range(bars):
        shock = trend + rng.normal(0.0, vol)
        o = close
        c = close * (1.0 + shock)
        hi = max(o, c) * (1.0 + abs(rng.normal(0.0, vol * 0.5)))
        lo = min(o, c) * (1.0 - abs(rng.normal(0.0, vol * 0.5)))
        rows.append((o, hi, lo, c, 100.0))
        close = c
    index = pd.date_range(start, periods=bars, freq=frequency)
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=index)
    return df