"""Resolve `outcome`/`correct` das decisões do scoreboard (laço de aprendizado).

Fecha o elo documentado no `PLAN-EVOLUCAO.md` P0.3 passo 3: N barras M15
depois de cada decisão da API, o desfecho é calculado com o MESMO
`labels.resolve_label()` do treino — nunca reimplementado em MQL5.

Regras:
- elegível = `outcome` vazio ∧ `bar_time` parseável ∧ janela completa
  decorrida (`bar_time + (N_LABEL_BARS + GRACE_BARS) * 15min <= agora`);
- o índice âncora é o mesmo do scoring ao vivo (`resolve_closed_index` —
  paridade com `LiveFeatureService.score_rows`); a janela de labels precisa
  estar 100% disponível no histórico senão a linha fica para a próxima rodada;
- diagonal: preço da zona **congelado** no momento da decisão (aproximação
  v1 documentada — recomputar diagonal por barra é melhoria futura);
- `correct = (action==REJECT ∧ outcome==REJECT) ∨ (action==NONE ∧ outcome!=REJECT)`;
- idempotente; reescrita atômica (tmp + `scoreboard.replace_with_retry`) e
  `update_scoreboard`
  em seguida → `VisionMap/output/scoreboard/zone_scores.{json,csv}`.

Cabeçalhos antigos (sem `bar_time`) são migrados por
`scoreboard.ensure_columns` (coluna vazia = linha inelegível permanente —
timestamp de wall-clock não mapeia barra histórica do Strategy Tester).

Uso:
    python -m VisionMap.python.resolve_outcomes [--dry-run] [--decisions PATH]

No servidor o loop chama `run_once()` (ver `PythonAI/api/app.py`).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python import scoreboard
from VisionMap.python.labels import N_LABEL_BARS, resolve_label

GRACE_BARS = 2                 # margem além do horizonte p/ janela completa
BAR_MINUTES = 15               # M15
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parents[1] / "output" / "scoreboard"
DEFAULT_M15_COUNT = 30000      # ~312 dias de M15 p/ decisões antigas
ATR_WARMUP_BARS = 14           # linhas antes de `since` p/ ATR(14) não-NaN
CUT_MARGIN_DAYS = 2            # margem padrão do corte do frame
CUT_STEP_DAYS = 3              # recuo do corte p/ atravessar o fim de semana


def parse_bar_time(raw) -> datetime | None:
    """ISO → datetime aware (UTC se naive). None se vazio/inválido."""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def outcome_horizon() -> timedelta:
    """Janela mínima antes de resolver: N_LABEL_BARS + GRACE_BARS M15."""
    return timedelta(minutes=BAR_MINUTES * (N_LABEL_BARS + GRACE_BARS))


def is_overdue(bar_time: datetime, now: datetime | None = None) -> bool:
    now = now or datetime.now(timezone.utc)
    if bar_time.tzinfo is None:
        bar_time = bar_time.replace(tzinfo=timezone.utc)
    return now >= bar_time + outcome_horizon()


def default_fetch(symbol: str, since: datetime | None = None) -> pd.DataFrame:
    """M15 fechado via MT5 (padrão do repo); fallback CSV do dataset.

    Símbolo passa por `scoreboard.canonical_symbol` (XAUUSDc → XAUUSDm,
    §8.14). Duas salvaguardas do warmup do ATR(14) — sem elas o resolver
    trava para sempre em `sem_atr`:
    - se o frame tem menos de `ATR_WARMUP_BARS` linhas antes de `since`
      (símbolo novo no terminal), completa com o CSV canônico (desde
      2025-07);
    - o corte padrão (`since` − 2 dias) pode secar um fim de semana —
      decisão de seg 01:30 corta na sáb e só restam ~10 linhas (dom
      23:00 → seg) — então o corte recua em passos de 3 dias até restar
      warmup suficiente (ou esgotar o frame).
    """
    from VisionMap.python.live_features import Mt5BarsProvider
    from VisionMap.python.market_data import load_mt5_csv

    symbol = scoreboard.canonical_symbol(symbol)
    csv_m15 = _ROOT / "dataset" / "XAUUSD_M15.csv"
    df: pd.DataFrame | None = None
    try:
        df = Mt5BarsProvider(csv_m15=csv_m15).m15(symbol, DEFAULT_M15_COUNT)
    except Exception:
        if str(symbol).upper() not in {"XAUUSD", "XAUUSDM"}:
            raise
        if not csv_m15.is_file():
            raise
        df = load_mt5_csv(csv_m15)
    if since is None:
        return df
    since_ts = pd.Timestamp(since)
    if since_ts.tzinfo is not None:
        since_ts = since_ts.tz_localize(None)
    if df is None or df.empty:
        return df
    if csv_m15.is_file() and int((df.index < since_ts).sum()) < ATR_WARMUP_BARS:
        df = pd.concat([load_mt5_csv(csv_m15), df]).sort_index()
        df = df[~df.index.duplicated(keep="last")]
    cut = since_ts - pd.Timedelta(days=CUT_MARGIN_DAYS)
    kept = df[df.index >= cut]
    while int((kept.index < since_ts).sum()) < ATR_WARMUP_BARS \
            and cut > df.index.min():
        cut = max(cut - pd.Timedelta(days=CUT_STEP_DAYS), df.index.min())
        kept = df[df.index >= cut]
    return kept


def _write_rows(path: Path, rows: list[dict]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=list(scoreboard.DECISION_FIELDS),
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)
    scoreboard.replace_with_retry(tmp, path)


def resolve_file(
    path=None,
    *,
    fetch=None,
    now: datetime | None = None,
    dry_run: bool = False,
    output_dir=None,
) -> dict:
    """Preenche outcomes elegíveis em `path` (idempotente). Retorna stats."""
    from VisionMap.python.live_features import _naive, resolve_closed_index
    from VisionMap.python.market_data import atr as _atr

    now = now or datetime.now(timezone.utc)
    path = Path(path) if path is not None else scoreboard.DEFAULT_DECISIONS
    fetch = fetch or default_fetch
    stats = {
        "total": 0, "resolvidas": 0, "janela_aberta": 0, "sem_bar_time": 0,
        "sem_historico": 0, "janela_incompleta": 0, "sem_zona_price": 0,
        "sem_atr": 0,
    }
    if not path.exists():
        return stats
    if not dry_run:
        scoreboard.ensure_columns(path)
    rows = scoreboard.load_rows(path)
    stats["total"] = len(rows)

    pending: list[tuple[int, datetime]] = []
    for n, row in enumerate(rows):
        if str(row.get("outcome") or "").strip():
            continue
        bt = parse_bar_time(row.get("bar_time"))
        if bt is None:
            stats["sem_bar_time"] += 1
            continue
        if not is_overdue(bt, now):
            stats["janela_aberta"] += 1
            continue
        pending.append((n, bt))
    if not pending:
        return stats

    min_bt: dict[str, datetime] = {}
    for n, bt in pending:
        sym = scoreboard.canonical_symbol(rows[n].get("symbol") or "XAUUSD")
        min_bt[sym] = min(min_bt.get(sym, bt), bt)
    frames: dict[str, pd.DataFrame] = {}
    for sym, bt0 in min_bt.items():
        try:
            frames[sym] = fetch(sym, since=bt0)
        except Exception as exc:  # noqa: BLE001 — sem dados = sem resolve
            print(f"[resolve] sem histórico p/ {sym}: {exc}", file=sys.stderr)

    arrays_cache: dict[str, tuple[tuple, pd.DataFrame]] = {}
    changed = 0
    for n, bt in pending:
        row = rows[n]
        sym = scoreboard.canonical_symbol(row.get("symbol") or "XAUUSD")
        df = frames.get(sym)
        if df is None or df.empty:
            stats["sem_historico"] += 1
            continue
        i = resolve_closed_index(df.index, bt)
        if i is None or i < 0:
            stats["sem_historico"] += 1
            continue
        if i + N_LABEL_BARS > len(df) - 1:
            stats["janela_incompleta"] += 1
            continue
        try:
            zone_price = float(str(row.get("zone_price") or ""))
        except ValueError:
            zone_price = math.nan
        if not math.isfinite(zone_price):
            stats["sem_zona_price"] += 1
            continue
        if sym not in arrays_cache:
            arrays_cache[sym] = (
                (
                    df["close"].to_numpy(dtype=float),
                    df["high"].to_numpy(dtype=float),
                    df["low"].to_numpy(dtype=float),
                ),
                df,
            )
        arrays, frame = arrays_cache[sym]
        atr_i = float(_atr(frame, 14).iloc[i])
        if not (atr_i > 0.0):
            stats["sem_atr"] += 1
            continue
        label, _event_bar = resolve_label(
            zone_price, i, arrays, atr14=atr_i,
        )
        action = str(row.get("action") or "").strip().upper()
        correct = (
            (action == "REJECT" and label == "REJECT")
            or (action == "NONE" and label != "REJECT")
        )
        row["outcome"] = label
        row["correct"] = "True" if correct else "False"
        changed += 1

    stats["resolvidas"] = changed
    if changed and not dry_run:
        _write_rows(path, rows)
        out = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
        scoreboard.update_scoreboard(path, out)
    return stats


def run_once() -> dict:
    """Entrada do loop da API (PythonAI/api/app.py) — erros propagam p/ o loop."""
    return resolve_file()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--decisions", default=str(scoreboard.DEFAULT_DECISIONS))
    ap.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    ap.add_argument("--dry-run", action="store_true",
                    help="avalia e imprime stats sem escrever nada")
    args = ap.parse_args(argv)
    stats = resolve_file(
        args.decisions, dry_run=args.dry_run, output_dir=args.output_dir,
    )
    print(json.dumps(stats, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
