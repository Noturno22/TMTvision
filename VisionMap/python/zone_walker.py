"""Walker barra-a-barra do VisionMap (Fase 1) — contrato no-look-ahead.

Percorre o histórico M15 de barras FECHADAS e emite uma linha por zona×barra
(features + label de treino) no contrato `visionmap.dataset.v1`
(`architecture/data-contracts.md` §2).

Contrato (fase1-walker-features.md §1):
1. barra i só é avaliada depois de fechada
2. features da barra i usam APENAS barras <= i (teste: test_no_lookahead)
3. label da barra i olha i+1..i+N — só para treino; em produção não existe
4. o walker nunca usa o futuro em features

Uso:
    python -m VisionMap.python.zone_walker \\
        --m15 dataset/XAUUSD_M15.csv --h1 dataset/XAUUSD_H1.csv \\
        --zonemap VisionMap/python/zones/zonemap_ref.json \\
        --out VisionMap/python/datasets

Fase C (multi-zonemap): `--zonemap` aceita 1..N mapas — cada mapa só
emite zonas na própria janela de tempo e os ids ganham o prefixo
`<stem>:`; o manifest lista todos (`zonemaps`).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

import pandas as pd

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.feature_builder import (
    FEATURE_COLUMNS,
    FeatureBuilder,
    map_context,
)
from VisionMap.python.labels import N_LABEL_BARS, resolve_label

DATASET_COLUMNS = (
    ["timestamp", "bar_index", "zone_id", "zone_kind", "zone_price"]
    + FEATURE_COLUMNS
    + ["label", "label_event_bar", "source"]
)

DEFAULT_WARMUP = 850   # ~210 barras H1 p/ bias SMA21/210 + margem
MAX_DIST_ATR = 6.0     # só emite zona a <= 6*ATR do preço (acionável).
                       # Gate de distribuição: sem filtro NONE=88.9% (D14)


def iter_rows(
    m15: pd.DataFrame,
    h1: pd.DataFrame | None,
    source,
    *,
    n_label: int = N_LABEL_BARS,
    warmup: int = DEFAULT_WARMUP,
    labeling: bool = True,
    max_dist_atr: float = MAX_DIST_ATR,
) -> Iterator[dict]:
    """Gera as linhas zona×barra. Só emite labels com janela completa."""
    builder = FeatureBuilder(m15, h1, n_label=n_label)
    cache: dict = {}
    n = len(m15)
    i_last = n - 1 - n_label if labeling else n - 1
    times = m15.index
    close = builder.close
    arrays = (
        m15["close"].to_numpy(dtype=float),
        m15["high"].to_numpy(dtype=float),
        m15["low"].to_numpy(dtype=float),
    )
    for i in range(max(0, int(warmup)), i_last + 1):
        zones = source.zones_at(i)
        if not zones:
            continue
        lines = [(z.id, z.price_at(i), z.kind, z.ratio) for z in zones]
        step = source.step_at(i)
        atr_i = float(builder.atr14[i])
        ts = times[i].isoformat()
        bar_feats = builder.bar_features(i)
        bar_feats.update(map_context(source, builder, i))
        confluence = builder.confluence_features(i, lines)
        for z, (_lid, pz, _kind, _ratio) in zip(zones, lines):
            # filtro de acionabilidade: linha do contexto (confluence) mantém
            # todas as zonas; só a LINHA do dataset exige proximidade (D14)
            if max_dist_atr > 0 and atr_i > 0 \
                    and abs(close[i] - pz) > max_dist_atr * atr_i:
                continue
            feats = builder.build_row(
                i, z, lines,
                z.step if math.isfinite(z.step) else step, cache,
                bar_feats=bar_feats, confluence=confluence,
            )
            if labeling:
                label, ev = resolve_label(
                    pz, i, arrays, n_bars=n_label, atr14=atr_i
                )
            else:
                label, ev = "", -1
            yield {
                "timestamp": ts,
                "bar_index": i,
                "zone_id": z.id,
                "zone_kind": z.kind,
                "zone_price": pz,
                **feats,
                "label": label,
                "label_event_bar": ev,
                "source": z.source,
            }


def collect_rows(m15, h1, source, **kwargs) -> pd.DataFrame:
    """Convenience p/ testes/amostras (rows cabem em memória)."""
    rows = list(iter_rows(m15, h1, source, **kwargs))
    return pd.DataFrame(rows, columns=DATASET_COLUMNS)


def write_dataset(
    m15: pd.DataFrame,
    h1: pd.DataFrame | None,
    source,
    out_dir,
    *,
    n_label: int = N_LABEL_BARS,
    warmup: int = DEFAULT_WARMUP,
    max_dist_atr: float = MAX_DIST_ATR,
    naming_date: str | None = None,
    extra_manifest: dict | None = None,
    progress_every: int = 2000,
) -> tuple[Path, Path, dict]:
    """Grava `zone_dataset_<YYYYMMDD>.csv` + `dataset_manifest.json` streaming."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    day = naming_date or datetime.now(tz=timezone.utc).strftime("%Y%m%d")
    csv_path = out_dir / f"zone_dataset_{day}.csv"
    manifest_path = out_dir / "dataset_manifest.json"

    label_counts = {"REJECT": 0, "BREAK": 0, "NONE": 0}
    source_counts: dict[str, int] = {}
    rows = 0
    t0 = t1 = None
    last_bar = -1

    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=DATASET_COLUMNS)
        writer.writeheader()
        for row in iter_rows(
            m15, h1, source, n_label=n_label, warmup=warmup, labeling=True,
            max_dist_atr=max_dist_atr,
        ):
            writer.writerow(row)
            rows += 1
            label_counts[row["label"]] = label_counts.get(row["label"], 0) + 1
            source_counts[row["source"]] = source_counts.get(row["source"], 0) + 1
            if t0 is None:
                t0 = row["timestamp"]
            t1 = row["timestamp"]
            last_bar = int(row["bar_index"])
            if progress_every and rows % progress_every == 0:
                print(f"  ...{rows} linhas (barra {row['bar_index']})",
                      file=sys.stderr)

    total = rows or 1
    distribution = {k: round(v / total, 6) for k, v in label_counts.items()}
    manifest = {
        "schema": "visionmap.dataset.v1",
        "period": {"start": t0, "end": t1},
        "rows": rows,
        "label_distribution": distribution,
        "zonemap_version": (
            extra_manifest or {}
        ).get("zonemap_version"),
        "feature_columns": FEATURE_COLUMNS,
        "created_at": datetime.now(tz=timezone.utc).isoformat().replace(
            "+00:00", "Z"
        ),
        "n_label_bars": n_label,
        "warmup_bars": warmup,
        "max_dist_atr": max_dist_atr,
        "label_counts": label_counts,
        "source_counts": source_counts,
        "last_bar_index": int(last_bar),
    }
    if extra_manifest:
        manifest.update({k: v for k, v in extra_manifest.items()
                         if k != "zonemap_version"})
        manifest["zonemap_version"] = extra_manifest.get("zonemap_version")
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return csv_path, manifest_path, manifest


def check_label_distribution(distribution: dict, lo: float = 0.05,
                             hi: float = 0.80) -> list[str]:
    """Critério da Fase 1: cada classe em [5%, 80%]. Retorna avisos."""
    problems = []
    for name, frac in distribution.items():
        if frac < lo:
            problems.append(f"label {name} = {frac:.1%} < 5% (ajustar N/tol)")
        elif frac > hi:
            problems.append(f"label {name} = {frac:.1%} > 80% (ajustar N/tol)")
    return problems


def _load_ohlcv(path: str) -> pd.DataFrame:
    from VisionMap.python.market_data import load_mt5_csv

    return load_mt5_csv(path)


def _fetch_mt5(symbol: str, timeframe: int, count: int) -> pd.DataFrame:
    """Pull direto do MT5 (mesmo relógio do export_mt5_m5.py)."""
    from datetime import datetime as _dt

    import MetaTrader5 as mt5

    if not mt5.initialize():
        raise SystemExit(f"MT5 init falhou: {mt5.last_error()}")
    try:
        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, count)
    finally:
        mt5.shutdown()
    if rates is None or len(rates) == 0:
        raise SystemExit(f"copy_rates falhou: {mt5.last_error()}")
    idx = pd.DatetimeIndex(
        [_dt.fromtimestamp(int(t)) for t in rates["time"]]
    )
    df = pd.DataFrame(
        {
            "open": rates["open"].astype(float),
            "high": rates["high"].astype(float),
            "low": rates["low"].astype(float),
            "close": rates["close"].astype(float),
            "volume": rates["tick_volume"].astype(float),
        },
        index=idx,
    )
    return df[~df.index.duplicated(keep="last")].sort_index()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="VisionMap Fase 1 — walker + dataset")
    ap.add_argument("--m15", default=str(_ROOT / "dataset" / "XAUUSD_M15.csv"))
    ap.add_argument("--h1", default=str(_ROOT / "dataset" / "XAUUSD_H1.csv"))
    ap.add_argument("--zonemap", nargs="+", default=[str(
        Path(__file__).resolve().parent / "zones" / "zonemap_ref.json")],
        help="1..N mapas visionmap.zonemap.v1 (Fase C: N = costura por "
             "janela; ids prefixados com o stem do arquivo)")
    ap.add_argument("--out", default=str(
        Path(__file__).resolve().parent / "datasets"))
    ap.add_argument("--warmup", type=int, default=DEFAULT_WARMUP)
    ap.add_argument("--n-label", type=int, default=N_LABEL_BARS)
    ap.add_argument("--max-dist-atr", type=float, default=MAX_DIST_ATR,
                    help="filtra zonas a mais que N*ATR do preço (0 = sem filtro)")
    ap.add_argument("--symbol", default="XAUUSDm")
    ap.add_argument("--since", default=None,
                    help="recorta M15 a partir desta data (YYYY-MM-DD); "
                         "H1 é mantido integral p/ warmup do bias SMA21/210")
    ap.add_argument("--refresh", action="store_true",
                    help="busca M15/H1 direto do MT5 em vez dos CSVs")
    args = ap.parse_args(argv)

    if args.refresh:
        import MetaTrader5 as mt5

        print(f"buscando {args.symbol} M15/H1 no MT5...", file=sys.stderr)
        m15 = _fetch_mt5(args.symbol, mt5.TIMEFRAME_M15, 20000)
        h1 = _fetch_mt5(args.symbol, mt5.TIMEFRAME_H1, 5000)
    else:
        m15 = _load_ohlcv(args.m15)
        h1 = _load_ohlcv(args.h1) if args.h1 else None

    if args.since:
        cut = pd.Timestamp(args.since)
        m15 = m15[m15.index >= cut]
        if len(m15) < 1000:
            raise SystemExit(f"--since {args.since} deixa só {len(m15)} barras")

    from VisionMap.python.zone_sources import build_sources

    zonemap_paths = [p for p in args.zonemap if p and Path(p).exists()]
    if not zonemap_paths:
        raise SystemExit("zonemap obrigatório (grid_auto removido)")
    source = build_sources(zonemap_paths, m15)

    zm_metas = [
        json.loads(Path(p).read_text(encoding="utf-8"))
        for p in zonemap_paths
    ]
    if len(zm_metas) == 1:
        zm = zm_metas[0]
        zm_meta = {
            "zonemap_version": (
                f"{zm.get('$schema')}|{zm.get('created_at')}"
            ),
            "zonemap_source": zm.get("source"),
            "zonemap_validation": zm.get("validation"),
        }
    else:
        zm_meta = {
            "zonemap_version": [
                f"{zm.get('$schema')}|{zm.get('created_at')}"
                for zm in zm_metas
            ],
            "zonemap_source": [zm.get("source") for zm in zm_metas],
            "zonemap_validation": [zm.get("validation") for zm in zm_metas],
            "zonemaps": [
                {
                    "path": p,
                    "source": zm.get("source"),
                    "created_at": zm.get("created_at"),
                    "time_range": zm.get("time_range"),
                    "validation": zm.get("validation"),
                }
                for p, zm in zip(zonemap_paths, zm_metas)
            ],
        }

    print(f"M15: {len(m15)} barras {m15.index.min()} -> {m15.index.max()}",
          file=sys.stderr)
    csv_path, manifest_path, manifest = write_dataset(
        m15, h1, source, args.out,
        n_label=args.n_label, warmup=args.warmup,
        max_dist_atr=args.max_dist_atr, extra_manifest=zm_meta,
    )
    dist = manifest["label_distribution"]
    print(f"dataset: {csv_path} ({manifest['rows']} linhas)", file=sys.stderr)
    print(f"labels: {dist}", file=sys.stderr)
    print(f"fontes: {manifest['source_counts']}", file=sys.stderr)
    problems = check_label_distribution(dist)
    for p in problems:
        print(f"AVISO: {p}", file=sys.stderr)
    print(f"manifest: {manifest_path}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
