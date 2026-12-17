"""Backtest comparativo da Fase 1 (fase1-walker-features.md §7).

Dois modos sobre o MESMO histórico M15:

- **A — atual (fixo):** baseline das regras atuais do EA: toque +
  `reaction()` (piercing + fecho de volta) + confluência >= limiar.
  A regra está **embutida aqui** (`_reaction`) — o VisionMap não importa
  código das estratégias antigas; a comparação é exigida pela Fase 1 §7.
- **B-teto (oracle leve):** entra quando o label FUTURO da zona seria REJECT.
  **Só mede o teto do sinal** — usa look-ahead por construção; nunca é o
  sistema final (o sistema final é o modelo da Fase 2).
- **B-heurística (causal):** sem futuro; `dist_atr` baixo + toque recente
  nas features da barra.

Saída de trades idêntica nos 3 modos (mesma máquina de SL/TP/time-stop)
para a comparação ser justa. Métricas: trades, win rate, avg RR, profit
factor (em R), drawdown máximo, expectativa.

Uso:
    python -m VisionMap.python.backtest_compare --since 2025-12-15
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.market_data import atr as atr_series
from VisionMap.python.feature_builder import FeatureBuilder
from VisionMap.python.labels import (
    LABEL_REJECT,
    N_LABEL_BARS,
    TOL_ATR_MULT,
    resolve_label,
)
from VisionMap.python.zone_sources import build_source
from VisionMap.python.zone_walker import DEFAULT_WARMUP, _fetch_mt5, _load_ohlcv

SL_ATR_MULT = 0.5          # SL alem da zona (espelho do regra atual)
MIN_RR = 1.5               # RR minimo da regra atual
MAX_HOLD_BARS = 96         # time-stop ~24h de M15
HEUR_MAX_DIST_ATR = 1.0    # zona a no max 1.0*ATR do preco (heuristica R1)
HEUR_MAX_BARS_SINCE = 12   # toque nas ultimas 12 barras (heuristica R1)
MODE_A = "A_fixo"
MODE_B_ORACLE = "B_teto_oracle"
MODE_B_HEUR = "B_heuristica"


def _reaction(o: float, h: float, l: float, c: float, level: float,
              direction: int, tol: float) -> bool:
    """Vela de reação na linha: piercing + fecho de volta.

    Regra embutida aqui (o VisionMap não importa código das estratégias
    antigas); espelha a definição usada pelas regras atuais do EA — é o
    baseline que o Modo A precisa reproduzir (fase1 §7).
    """
    if direction > 0:
        return l <= level + tol and c > level and c >= o
    return h >= level - tol and c < level and c <= o


@dataclass
class Signal:
    entry_bar: int
    direction: int          # +1 long, -1 short
    level: float            # zona tocada/alvo (SL deriva dela)
    zone_id: str
    entry: float = 0.0
    sl: float = 0.0
    tp: float = 0.0
    rr: float = 0.0


@dataclass
class Trade:
    mode: str
    direction: int
    entry_bar: int
    entry: float
    sl: float
    tp: float
    zone_id: str
    exit_bar: int
    exit_price: float
    r: float                # resultado em múltiplos de risco
    reason: str             # tp / sl / time


@dataclass
class ModeResult:
    mode: str
    n_trades: int = 0
    wins: int = 0
    win_rate: float = 0.0
    avg_rr_win: float = 0.0
    profit_factor: float = 0.0
    max_drawdown_r: float = 0.0
    expectancy_r: float = 0.0
    total_r: float = 0.0
    trades: list[Trade] = field(default_factory=list)


def _tp_beyond(lines: list[float], entry: float, risk: float,
               direction: int) -> float | None:
    """Primeira linha do mapa além de entry + MIN_RR*risk (line_beyond)."""
    need = entry + direction * MIN_RR * risk
    if direction > 0:
        cands = [lv for lv in lines if lv >= need]
        return min(cands) if cands else None
    cands = [lv for lv in lines if lv <= need]
    return max(cands) if cands else None


def _make_signal(i: int, direction: int, level: float, close: float,
                 atr_i: float, lines: list[float], zone_id: str) -> Signal | None:
    if direction > 0:
        sl = level - SL_ATR_MULT * atr_i
        risk = close - sl
    else:
        sl = level + SL_ATR_MULT * atr_i
        risk = sl - close
    if not (risk > 0):
        return None
    tp = _tp_beyond(lines, close, risk, direction)
    if tp is None:
        return None
    if direction > 0 and not (tp > close):
        return None
    if direction < 0 and not (tp < close):
        return None
    return Signal(
        entry_bar=i, direction=direction, level=level, zone_id=zone_id,
        entry=close, sl=sl, tp=tp, rr=abs(tp - close) / risk,
    )


#-- geradores de sinal -------------------------------------------------------
def gen_mode_a(m15: pd.DataFrame, source, atr: np.ndarray, *,
               min_confluence: int = 0) -> list[Signal]:
    """Regras fixas atuais: toque + reaction() (piercing + fecho de volta).

    Fiel ao GannStrategyEngine real: ele NÃO filtra por confluência (soma
    `3 + min(2, Confluence)` na confiança). `min_confluence=0` = sem gate;
    valores >0 permitem experimentar o gate (que é do BOOM, não do Gann).
    """
    n = len(m15)
    opens = m15["open"].to_numpy(float)
    highs = m15["high"].to_numpy(float)
    lows = m15["low"].to_numpy(float)
    closes = m15["close"].to_numpy(float)
    sigs: list[Signal] = []
    for i in range(DEFAULT_WARMUP, n):
        atr_i = float(atr[i])
        if not (atr_i > 0):
            continue
        zones = source.zones_at(i)
        if not zones:
            continue
        lines = [z.price_at(i) for z in zones]
        tol = TOL_ATR_MULT * atr_i
        close = float(closes[i])
        confluence = sum(1 for lv in lines if abs(lv - close) <= tol)
        if confluence < min_confluence:
            continue

        #-- LONG: linha abaixo tocada com reacao de alta (prioridade, como EA)
        best_lv = None
        best_id = None
        for z, lv in zip(zones, lines):
            if lv >= close:
                continue
            if not (lows[i] <= lv + tol and lows[i] >= lv - tol):
                continue
            if best_lv is None or lv > best_lv:
                best_lv, best_id = lv, z.id
        if best_lv is not None and _reaction(
            float(opens[i]), float(highs[i]), float(lows[i]), close,
            best_lv, +1, tol,
        ):
            sig = _make_signal(i, +1, best_lv, close, atr_i, lines, best_id)
            if sig is not None:
                sigs.append(sig)
                continue

        #-- SHORT: linha acima tocada com reacao de baixa
        best_lv = best_id = None
        for z, lv in zip(zones, lines):
            if lv <= close:
                continue
            if not (highs[i] >= lv - tol and highs[i] <= lv + tol):
                continue
            if best_lv is None or lv < best_lv:
                best_lv, best_id = lv, z.id
        if best_lv is not None and _reaction(
            float(opens[i]), float(highs[i]), float(lows[i]), close,
            best_lv, -1, tol,
        ):
            sig = _make_signal(i, -1, best_lv, close, atr_i, lines, best_id)
            if sig is not None:
                sigs.append(sig)
    return sigs


def gen_mode_oracle(m15: pd.DataFrame, source, atr: np.ndarray, *,
                    n_label: int) -> list[Signal]:
    """TETO (look-ahead): entra quando o label futuro da zona seria REJECT.

    Zona abaixo com REJECT -> LONG (bounce de suporte); zona acima -> SHORT.
    """
    n = len(m15)
    closes = m15["close"].to_numpy(float)
    arrays = (closes, m15["high"].to_numpy(float), m15["low"].to_numpy(float))
    sigs: list[Signal] = []
    for i in range(DEFAULT_WARMUP, n - n_label):
        atr_i = float(atr[i])
        if not (atr_i > 0):
            continue
        zones = source.zones_at(i)
        if not zones:
            continue
        lines = [z.price_at(i) for z in zones]
        close = float(closes[i])
        below = [(lv, z) for z, lv in zip(zones, lines) if lv < close]
        above = [(lv, z) for z, lv in zip(zones, lines) if lv > close]
        sig = None
        if below:
            lv, z = max(below, key=lambda t: t[0])      # zona abaixo mais próxima
            label, _ = resolve_label(
                lv, i, arrays, n_bars=n_label, atr14=atr_i
            )
            if label == LABEL_REJECT:
                sig = _make_signal(i, +1, lv, close, atr_i, lines, z.id)
        if sig is None and above:
            lv, z = min(above, key=lambda t: t[0])      # zona acima mais próxima
            label, _ = resolve_label(
                lv, i, arrays, n_bars=n_label, atr14=atr_i
            )
            if label == LABEL_REJECT:
                sig = _make_signal(i, -1, lv, close, atr_i, lines, z.id)
        if sig is not None:
            sigs.append(sig)
    return sigs


def gen_mode_heuristic(m15: pd.DataFrame, source, atr: np.ndarray,
                       builder: FeatureBuilder) -> list[Signal]:
    """Causal (variante vencedora R1 do sweep 2): zona a <=1.0*ATR com
    toque recente (touch_count_50 >= 1, bars_since_touch <= 12) +
    confirmacao de vela de reacao na linha (`_reaction`)."""
    n = len(m15)
    closes = builder.close
    opens = m15["open"].to_numpy(float)
    highs = m15["high"].to_numpy(float)
    lows = m15["low"].to_numpy(float)
    sigs: list[Signal] = []
    for i in range(DEFAULT_WARMUP, n):
        atr_i = float(atr[i])
        if not (atr_i > 0):
            continue
        zones = source.zones_at(i)
        if not zones:
            continue
        lines = [z.price_at(i) for z in zones]
        close = float(closes[i])
        tol = TOL_ATR_MULT * atr_i
        o, h, l, c = float(opens[i]), float(highs[i]), float(lows[i]), close

        # candidatos com d = (close-lv)/atr; filtra toque recente ANTES de
        # escolher; selecao por |d| (mais distante dentro da janela), fiel à R1
        cands = []
        for z, lv in zip(zones, lines):
            d = (close - lv) / atr_i
            if abs(d) > HEUR_MAX_DIST_ATR or d == 0.0:
                continue
            stats = builder.touch_stats(i, z, tol)
            if (stats["touch_count_50"] >= 1
                    and stats["bars_since_touch"] <= HEUR_MAX_BARS_SINCE):
                cands.append((d, lv, z))
        sig = None
        below = [t for t in cands if t[0] > 0]
        if below:
            d, lv, z = max(below, key=lambda t: t[0])  # maior d = mais distante
            if _reaction(o, h, l, c, lv, +1, tol):
                sig = _make_signal(i, +1, lv, close, atr_i, lines, z.id)
        if sig is None:
            above = [t for t in cands if t[0] < 0]
            if above:
                d, lv, z = min(above, key=lambda t: t[0])  # d mais negativo
                if _reaction(o, h, l, c, lv, -1, tol):
                    sig = _make_signal(i, -1, lv, close, atr_i, lines, z.id)
        if sig is not None:
            sigs.append(sig)
    return sigs


#-- simulador (idêntico p/ todos os modos) -----------------------------------
def simulate(mode: str, signals: list[Signal], m15: pd.DataFrame) -> ModeResult:
    """Posição única por vez; saídas: SL/TP (SL vence empate) ou time-stop."""
    n = len(m15)
    highs = m15["high"].to_numpy(float)
    lows = m15["low"].to_numpy(float)
    closes = m15["close"].to_numpy(float)
    by_bar: dict[int, Signal] = {}
    for s in signals:
        by_bar.setdefault(s.entry_bar, s)

    result = ModeResult(mode=mode)
    open_sig: Signal | None = None
    entry_bar = -1

    def _close(pos: Signal, j: int, price: float, reason: str) -> None:
        risk = pos.entry - pos.sl if pos.direction > 0 else pos.sl - pos.entry
        r = pos.direction * (price - pos.entry) / risk
        result.trades.append(Trade(
            mode=mode, direction=pos.direction, entry_bar=pos.entry_bar,
            entry=pos.entry, sl=pos.sl, tp=pos.tp, zone_id=pos.zone_id,
            exit_bar=j, exit_price=float(price), r=float(r), reason=reason,
        ))

    for i in range(n):
        #-- saídas da posição aberta (barra posterior à entrada)
        if open_sig is not None and i > entry_bar:
            d, sl, tp = open_sig.direction, open_sig.sl, open_sig.tp
            hit_sl = lows[i] <= sl if d > 0 else highs[i] >= sl
            hit_tp = highs[i] >= tp if d > 0 else lows[i] <= tp
            if hit_sl:
                _close(open_sig, i, sl, "sl")
                open_sig = None
            elif hit_tp:
                _close(open_sig, i, tp, "tp")
                open_sig = None
            elif i - entry_bar >= MAX_HOLD_BARS:
                _close(open_sig, i, float(closes[i]), "time")
                open_sig = None

        #-- nova entrada (fechamento da barra i)
        if open_sig is None and i in by_bar:
            s = by_bar[i]
            if i < n - 1:
                open_sig = s
                entry_bar = i

    # marcação a mercado do que sobrou
    if open_sig is not None:
        _close(open_sig, n - 1, float(closes[-1]), "eod")

    #-- métricas
    rs = [t.r for t in result.trades]
    result.n_trades = len(rs)
    if rs:
        wins = [r for r in rs if r > 0]
        losses = [r for r in rs if r <= 0]
        result.wins = len(wins)
        result.win_rate = len(wins) / len(rs)
        # ganhos em múltiplos de risco realizados (R por trade vencedor)
        result.avg_rr_win = float(np.mean(wins)) if wins else 0.0
        gross_w = sum(wins)
        gross_l = abs(sum(losses))
        result.profit_factor = (gross_w / gross_l) if gross_l > 0 else float("inf")
        result.total_r = float(sum(rs))
        result.expectancy_r = float(np.mean(rs))
        cum = np.cumsum(rs)
        peak = np.maximum.accumulate(cum)
        result.max_drawdown_r = float(np.max(peak - cum))
    return result


#-- relatório ----------------------------------------------------------------
def _fmt(x: float) -> str:
    if x == float("inf"):
        return "∞"
    return f"{x:.2f}"


def render_report(results: list[ModeResult], meta: dict) -> str:
    lines = [
        "# BACKTEST COMPARATIVO — VisionMap Fase 1",
        "",
        f"> Gerado: {meta['created_at']} · período {meta['period_start']} → "
        f"{meta['period_end']} · {meta['bars']} barras M15 · "
        f"warmup={meta['warmup']} · ZoneMap+grid (D6)",
        f"> Saida identica nos 3 modos: SL={SL_ATR_MULT}*ATR alem da zona, "
        f"TP=1a linha alem de {MIN_RR}*risco, time-stop={MAX_HOLD_BARS} barras, "
        f"1 posicao por vez, SL vence empate na mesma barra.",
        "",
        "⚠️ **Modo B-teto usa label futuro (look-ahead) por construção** — "
        "mede APENAS o teto do sinal das features. Nunca é o sistema final "
        "(Fase 2 = modelo sem futuro).",
        "",
        "| Métrica | A — regras fixas | B-teto (oracle) | B-heurística |",
        "|---|---|---|---|",
    ]
    order = [MODE_A, MODE_B_ORACLE, MODE_B_HEUR]
    by = {r.mode: r for r in results}

    def row(label: str, fn, suffix: str = "") -> str:
        cells = [_fmt(fn(by[m])) + suffix if m in by else "-" for m in order]
        return f"| {label} | {cells[0]} | {cells[1]} | {cells[2]} |"

    lines += [
        row("Nº trades", lambda r: r.n_trades),
        row("Win rate", lambda r: r.win_rate * 100, "%"),
        row("Avg ganho (R)", lambda r: r.avg_rr_win),
        row("Profit factor (R)", lambda r: r.profit_factor),
        row("Total R", lambda r: r.total_r),
        row("Expectativa (R/trade)", lambda r: r.expectancy_r),
        row("Max drawdown (R)", lambda r: r.max_drawdown_r),
        "",
        "## Critério da Fase 1 (§7)",
        "",
        "- **B-heurística ≥ A** → as features têm sinal sem look-ahead",
        "- B-teto ≫ A → há teto de melhoria para o modelo da Fase 2",
        "",
        "## Notas",
        "",
        f"- Sinais por modo: A={meta['signals'][MODE_A]}, "
        f"oracle={meta['signals'][MODE_B_ORACLE]}, "
        f"heuristica={meta['signals'][MODE_B_HEUR]}",
        f"- Fonte de zonas: {meta['source_counts']}",
        f"- Confluência mínima (A): {meta['min_confluence']}",
    ]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Fase 1 §7 — backtest A vs B")
    ap.add_argument("--m15", default=str(_ROOT / "dataset" / "XAUUSD_M15.csv"))
    ap.add_argument("--h1", default=str(_ROOT / "dataset" / "XAUUSD_H1.csv"))
    ap.add_argument("--zonemap", default=str(
        Path(__file__).resolve().parent / "zones" / "zonemap_ref.json"))
    ap.add_argument("--since", default=None)
    ap.add_argument("--n-label", type=int, default=N_LABEL_BARS)
    ap.add_argument("--min-confluence", type=int, default=0,
                    help="0 = sem gate (fiel ao Gann atual); >0 experimenta "
                         "gate de confluência (regra do BOOM)")
    ap.add_argument("--symbol", default="XAUUSDm")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--report", default=None,
                    help="caminho do .md do relatorio "
                         "(default: Docs/status/BACKTEST-COMPARE-<data>.md)")
    args = ap.parse_args(argv)

    if args.refresh:
        import MetaTrader5 as mt5

        m15 = _fetch_mt5(args.symbol, mt5.TIMEFRAME_M15, 20000)
        h1 = _fetch_mt5(args.symbol, mt5.TIMEFRAME_H1, 5000)
    else:
        m15 = _load_ohlcv(args.m15)
        h1 = _load_ohlcv(args.h1) if args.h1 else None
    if args.since:
        m15 = m15[m15.index >= pd.Timestamp(args.since)]

    zp = args.zonemap if Path(args.zonemap).exists() else None
    source = build_source(zp, m15)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1, n_label=args.n_label)

    print(f"M15: {len(m15)} barras {m15.index[0]} -> {m15.index[-1]}",
          file=sys.stderr)
    signals = {
        MODE_A: gen_mode_a(m15, source, atr,
                          min_confluence=args.min_confluence),
        MODE_B_ORACLE: gen_mode_oracle(m15, source, atr, n_label=args.n_label),
        MODE_B_HEUR: gen_mode_heuristic(m15, source, atr, builder),
    }
    results = [simulate(m, signals[m], m15) for m in
               (MODE_A, MODE_B_ORACLE, MODE_B_HEUR)]

    src_counts: dict[str, int] = {}
    # contagem simples de fontes ativas por barra (para o relatorio)
    for i in range(DEFAULT_WARMUP, len(m15), 96):
        for z in source.zones_at(i):
            src_counts[z.source] = src_counts.get(z.source, 0) + 1

    meta = {
        "created_at": datetime.now(tz=timezone.utc).isoformat(
            ).replace("+00:00", "Z"),
        "period_start": str(m15.index[0]),
        "period_end": str(m15.index[-1]),
        "bars": len(m15),
        "warmup": DEFAULT_WARMUP,
        "min_confluence": args.min_confluence,
        "signals": {m: len(s) for m, s in signals.items()},
        "source_counts": src_counts,
        "n_label_bars": args.n_label,
    }

    report = render_report(results, meta)
    if args.report:
        out = Path(args.report)
    else:
        day = datetime.now(tz=timezone.utc).strftime("%Y%m%d")
        out = _ROOT / "Docs" / "status" / f"BACKTEST-COMPARE-{day}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")

    json_path = out.with_suffix(".json")
    json_path.write_text(
        json.dumps(
            {
                "meta": meta,
                "results": [
                    {**{k: v for k, v in asdict(r).items() if k != "trades"},
                     "trades": [asdict(t) for t in r.trades]}
                    for r in results
                ],
            },
            ensure_ascii=False, indent=2, default=str,
        ),
        encoding="utf-8",
    )

    print(report)
    print(f"relatorio: {out}", file=sys.stderr)
    print(f"json:      {json_path}", file=sys.stderr)

    a = next(r for r in results if r.mode == MODE_A)
    bh = next(r for r in results if r.mode == MODE_B_HEUR)
    if a.n_trades == 0 and bh.n_trades == 0:
        print("AVISO: nenhum trade em A nem B-heuristica", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
