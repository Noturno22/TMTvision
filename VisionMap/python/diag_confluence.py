"""Confluencias para diagonais (D33): RSI, POC (proxy), FVD, sweep de liquidez.

Tudo calculado de OHLCV (volume = tick volume do CSV MT5) - sem lookahead.
Usado como score/gate de ativacao de diagonal no R1 e no estudo de pernas.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def rsi14(close: np.ndarray, period: int = 14) -> np.ndarray:
    c = pd.Series(close, dtype=float)
    delta = c.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    out = 100.0 - (100.0 / (1.0 + rs))
    return out.to_numpy(dtype=float)


def fvd(close: np.ndarray, open_: np.ndarray, volume: np.ndarray, n: int = 20) -> np.ndarray:
    """Flow Volume Delta (proxy): soma sign(close-open)*volume em janela n, norm por vol total."""
    sign = np.sign(close - open_)
    vol = np.where(np.isfinite(volume), volume, 0.0)
    delta = sign * vol
    s = pd.Series(delta, dtype=float)
    num = s.rolling(n, min_periods=n).sum()
    den = pd.Series(vol, dtype=float).rolling(n, min_periods=n).sum()
    return (num / den.replace(0.0, np.nan)).to_numpy(dtype=float)


def poc_distance_atr(close: np.ndarray, high: np.ndarray, low: np.ndarray, volume: np.ndarray,
                     atr: np.ndarray, i: int, lookback: int = 200, bins: int = 30) -> float:
    """Distancia (em ATR) do close ao POC (maior volume) na janela lookback.
    POC aproximado por histograma preco-volume (tick volume proxy)."""
    lo = max(0, i - lookback + 1)
    if i - lo < 30 or i >= len(atr) or not (atr[i] > 0):
        return float("nan")
    h = high[lo:i + 1]; l = low[lo:i + 1]; v = volume[lo:i + 1]
    pmin = float(np.nanmin(l)); pmax = float(np.nanmax(h))
    if not (pmax > pmin):
        return float("nan")
    edges = np.linspace(pmin, pmax, bins + 1)
    vol_bins = np.zeros(bins, dtype=float)
    for hb, lb, vb in zip(h, l, v):
        if not (np.isfinite(vb) and vb > 0):
            continue
        a = max(float(lb), pmin); b = min(float(hb), pmax)
        if b <= a:
            idx = min(bins - 1, max(0, int((a - pmin) / (pmax - pmin) * bins)))
            vol_bins[idx] += vb
            continue
        width = b - a
        for k in range(bins):
            ov = max(0.0, min(b, edges[k + 1]) - max(a, edges[k]))
            if ov > 0:
                vol_bins[k] += vb * (ov / width)
    kmax = int(np.argmax(vol_bins))
    poc = (edges[kmax] + edges[kmax + 1]) / 2.0
    return float(abs(close[i] - poc) / atr[i])


def liquidity_sweep(high: np.ndarray, low: np.ndarray, close: np.ndarray,
                    swing_high: np.ndarray, swing_low: np.ndarray, i: int, lookback: int = 5):
    """(sweep_buy, sweep_sell): varreu swing anterior e fechou de volta."""
    lo = max(1, i - lookback)
    sh = np.nan; sl = np.nan
    for j in range(i - 1, max(-1, i - 200), -1):
        if np.isnan(sh) and np.isfinite(swing_high[j]):
            sh = float(swing_high[j])
        if np.isnan(sl) and np.isfinite(swing_low[j]):
            sl = float(swing_low[j])
        if np.isfinite(sh) and np.isfinite(sl):
            break
    sweep_buy = sweep_sell = False
    if np.isfinite(sl):
        swept = float(np.min(low[lo:i + 1])) < sl
        sweep_buy = swept and float(close[i]) > sl
    if np.isfinite(sh):
        swept = float(np.max(high[lo:i + 1])) > sh
        sweep_sell = swept and float(close[i]) < sh
    return sweep_buy, sweep_sell


def confluence_score(builder, atr: np.ndarray, i: int, direction: int) -> dict:
    """Score de confluencia para barra/direcao (+1 buy,-1 sell). Maior = melhor."""
    close = builder.close; open_ = builder.open; high = builder.high; low = builder.low
    vol = builder.volume
    rsi_arr = getattr(builder, "_rsi14", None)
    if rsi_arr is None:
        rsi_arr = rsi14(close); builder._rsi14 = rsi_arr
    rsi = float(rsi_arr[i]) if np.isfinite(rsi_arr[i]) else 50.0
    rsi_ok = (rsi <= 35.0) if direction > 0 else (rsi >= 65.0)
    fvd_arr = getattr(builder, "_fvd20", None)
    if fvd_arr is None:
        fvd_arr = fvd(close, open_, vol, 20); builder._fvd20 = fvd_arr
    fvd_v = float(fvd_arr[i]) if np.isfinite(fvd_arr[i]) else 0.0
    fvd_ok = (fvd_v > 0.05) if direction > 0 else (fvd_v < -0.05)
    poc_dist = poc_distance_atr(close, high, low, vol, atr, i)
    poc_ok = bool(np.isfinite(poc_dist) and poc_dist <= 1.0)
    sweep_buy, sweep_sell = liquidity_sweep(high, low, close, builder.swing_high, builder.swing_low, i)
    sweep_ok = sweep_buy if direction > 0 else sweep_sell
    score = int(rsi_ok) + int(fvd_ok) + int(poc_ok) + int(sweep_ok)
    return {
        "rsi14": rsi, "rsi_ok": bool(rsi_ok),
        "fvd20": fvd_v, "fvd_ok": bool(fvd_ok),
        "poc_dist_atr": poc_dist, "poc_ok": bool(poc_ok),
        "sweep_ok": bool(sweep_ok),
        "conf_score": score,
    }
