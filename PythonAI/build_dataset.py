import argparse
from pathlib import Path

import pandas as pd

from backtesting.data_loader import load_mt5_csv


def resample(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    g = df.resample(rule)
    out = g.agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    out = out.dropna(subset=["open", "high", "low", "close"])
    return out


def build_dataset(data_dir: str, out_dir: str = "dataset") -> dict:
    data_dir = Path(data_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = data_dir / "XAUUSD_M5.csv"
    if not raw.exists():
        return {}
    m5 = load_mt5_csv(raw)
    out = {"M5": m5}
    for rule, name in (("15min", "M15"), ("60min", "H1")):
        out[name] = resample(m5, rule)
    for name, df in out.items():
        df.to_csv(out_dir / f"XAUUSD_{name}.csv")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Build aligned XAUUSD M5/M15/H1 datasets")
    ap.add_argument("--data-dir", default="Backtests/Data")
    ap.add_argument("--out-dir", default="dataset")
    args = ap.parse_args()
    result = build_dataset(args.data_dir, args.out_dir)
    if not result:
        raise SystemExit("XAUUSD_M5.csv not found under data-dir; export it from MT5 Exness first.")
    for name, df in result.items():
        print(f"{name}: {df.index.min()} -> {df.index.max()} ({len(df)} bars)")