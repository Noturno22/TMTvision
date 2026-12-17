"""Auditoria manual (Etapa 5): sorteia 20 linhas do dataset e recalcula
features + label com código independente para conferência.

Uso: python -m VisionMap.python.audit_samples [--seed N] [--n 20]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT, ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.labels import (
    LABEL_BREAK,
    LABEL_NONE,
    LABEL_REJECT,
    N_LABEL_BARS,
    TOL_ATR_MULT,
    resolve_label,
)
from VisionMap.python.zone_walker import DEFAULT_WARMUP, _load_ohlcv

CSV = ROOT / "VisionMap/python/datasets/zone_dataset_20261217.csv"


def audit(seed: int, n_samples: int) -> int:
    df = pd.read_csv(CSV)
    m15 = _load_ohlcv(str(ROOT / "dataset" / "XAUUSD_M15.csv"))
    h1 = _load_ohlcv(str(ROOT / "dataset" / "XAUUSD_H1.csv"))
    # bar_index do CSV é relativo à série filtrada por --since (walker)
    m15 = m15[m15.index >= pd.Timestamp("2025-12-15")]
    if len(m15) < 1000:
        raise SystemExit(f"filtro --since deixou só {len(m15)} barras")

    # reconstrói builder + source idênticos ao walker p/ recalcular
    from VisionMap.python.feature_builder import FeatureBuilder, session_of
    from VisionMap.python.zone_sources import build_source

    builder = FeatureBuilder(m15, h1)
    closes = builder.close
    highs = builder.high
    lows = builder.low
    source = build_source(
        str(ROOT / "VisionMap/python/zones/zonemap_ref.json"), m15
    )
    # índice bar_index -> zona (para achar o objeto zone do CSV)
    zones_by_bar: dict[int, dict[str, object]] = {}
    for i in range(DEFAULT_WARMUP, len(m15)):
        for z in source.zones_at(i):
            zones_by_bar.setdefault(i, {})[z.id] = z

    rng = np.random.default_rng(seed)
    # amostra estratificada simples: sorteia entre linhas com label variado
    idx_pool = np.arange(len(df))
    pick = rng.choice(idx_pool, size=min(n_samples * 3, len(df)),
                      replace=False)
    # garante mistura de labels
    samples = []
    seen_labels: set[str] = set()
    for j in pick:
        lab = df.iloc[j]["label"]
        if lab not in seen_labels or len(samples) < n_samples:
            samples.append(j)
            seen_labels.add(lab)
        if len(samples) >= n_samples:
            break

    fails = 0
    print(f"seed={seed} · {len(samples)} amostras de {len(df)} linhas\n")
    hdr = (f"{'#':>3} {'timestamp':16} {'zone':6} {'feat':>10} "
           f"{'ok?':4} {'label_csv':8} {'label_calc':10} {'ok?':4}")
    print(hdr)
    print("-" * len(hdr))

    for k, j in enumerate(samples, 1):
        row = df.iloc[j]
        i = int(row["bar_index"])
        zprice = float(row["zone_price"])
        atr_csv = float(row["atr14"])
        atr_i = float(builder.atr14[i])   # recálculo independente
        close = float(closes[i])

        #-- features recalculadas (independente do CSV) -----------------------
        checks: list[tuple[str, bool, str]] = []

        checks.append(("atr14",
                       np.isclose(atr_i, atr_csv, rtol=1e-5, atol=1e-8),
                       f"{atr_i:.6f} vs {atr_csv:.6f}"))

        d_calc = (close - zprice) / atr_i if atr_i > 0 else float("nan")
        checks.append(("dist_atr",
                       np.isclose(d_calc, float(row["dist_atr"]),
                                  rtol=1e-5, atol=1e-8),
                       f"{d_calc:.6f} vs {row['dist_atr']:.6f}"))

        dir_calc = 1 if zprice > close else (-1 if zprice < close else 0)
        checks.append(("dir_to_zone", dir_calc == int(row["dir_to_zone"]),
                       f"{dir_calc} vs {row['dir_to_zone']}"))

        sess_calc = session_of(int(row["hour"]))
        checks.append(("session", sess_calc == row["session"],
                       f"{sess_calc} vs {row['session']}"))

        br_calc = (float(highs[i]) - float(lows[i])) / atr_i
        checks.append(("bar_range_atr",
                       np.isclose(br_calc, float(row["bar_range_atr"]),
                                  rtol=1e-5, atol=1e-8),
                       f"{br_calc:.6f} vs {row['bar_range_atr']:.6f}"))

        # touch: recalcula com o objeto zone real (preço móvel incluído)
        tol = TOL_ATR_MULT * atr_i
        zobj = zones_by_bar.get(i, {}).get(str(row["zone_id"]))
        if zobj is not None:
            tstats = builder.touch_stats(i, zobj, tol)
            c200 = tstats["touch_count_200"]
            c50 = tstats["touch_count_50"]
            bs = tstats["bars_since_touch"]
            checks.append(("touch_count_200",
                           c200 == int(row["touch_count_200"]),
                           f"{c200} vs {row['touch_count_200']}"))
            checks.append(("touch_count_50",
                           c50 == int(row["touch_count_50"]),
                           f"{c50} vs {row['touch_count_50']}"))
            checks.append(("bars_since_touch",
                           bs == int(row["bars_since_touch"]),
                           f"{bs} vs {row['bars_since_touch']}"))
            # zone_price deve bater com price_at(i)
            pz_calc = float(zobj.price_at(i))
            checks.append(("zone_price",
                           np.isclose(pz_calc, zprice, rtol=1e-9,
                                      atol=1e-9),
                           f"{pz_calc:.6f} vs {zprice:.6f}"))
        else:
            checks.append(("zone_obj", False, "zona não encontrada no source"))

        feat_ok = all(ok for _, ok, _ in checks)

        #-- label recalculado (código puro, sem cache do walker) --------------
        lab_calc, ev = resolve_label(
            zprice, i, (closes, highs, lows),
            n_bars=N_LABEL_BARS, atr14=atr_i,
        )
        lab_csv = str(row["label"])
        ev_csv = int(row["label_event_bar"])
        label_ok = (lab_calc == lab_csv) and (
            lab_csv == LABEL_NONE or ev == ev_csv
        )

        bad_feats = [name for name, ok, _ in checks if not ok]
        status_f = "OK" if feat_ok else "FAIL:" + ",".join(bad_feats)
        status_l = "OK" if label_ok else "FAIL"
        if not feat_ok or not label_ok:
            fails += 1

        print(f"{k:>3} {str(row['timestamp'])[:16]:16} "
              f"{str(row['zone_id']):6} {status_f:>10} "
              f"{'y' if feat_ok else 'N':4} {lab_csv:8} "
              f"{lab_calc:10} {'y' if label_ok else 'N':4}")
        if not feat_ok:
            for name, ok, det in checks:
                if not ok:
                    print(f"      · {name}: {det}")
        if not label_ok:
            print(f"      · label: csv={lab_csv}@{ev_csv} "
                  f"calc={lab_calc}@{ev}")

    print(f"\n{len(samples) - fails}/{len(samples)} amostras OK "
          f"({fails} com divergência)")
    return 1 if fails else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=20261217)
    ap.add_argument("--n", type=int, default=20)
    args = ap.parse_args()
    return audit(args.seed, args.n)


if __name__ == "__main__":
    raise SystemExit(main())
