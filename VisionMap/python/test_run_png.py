"""Registra um run do tester MT5 como PNG visual (curva de equity + resumo).

Le o log do agent MetaTester, isola a secao de um teste (por janela de
timestamps ou a ultima secao), reconstrói a curva de equity a partir dos
pares open/close de deals e gera um PNG com grafico + metricas.

Uso:
  python -m VisionMap.python.test_run_png --log <agent.log> --name runA_score0
      [--deposit 1000] [--out VisionMap/output/test_runs]

O fechamento de cada posicao vem das linhas
  "stop loss|take profit triggered #<ticket> ... [#<deal> <dir> <lots> <sym> at <px>]"
A abertura vem de "deal #<n> <dir> <lots> <sym> at <px> done" cujo #<n>
nao e deal de fechamento. P&L = (fim-inicio) * lots * K * dir, com K
calibrado para bater com o "final balance" do proprio log (contas cent:
K ~ 1.0).
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

SECTION_START = re.compile(r"testing of Experts\S+ from (\S+ \S+) to (\S+ \S+) started")
INPUT_LINE = re.compile(r"^\s*(Inp\w+)=(\S+)\s*$")
DEAL_OPEN = re.compile(r"deal #(\d+) (buy|sell) ([\d.]+) \S+ at ([\d.]+) done")
DEAL_CLOSE = re.compile(
    r"(stop loss|take profit|close by|modified) triggered #(\d+) (buy|sell) ([\d.]+) "
    r"\S+ [\d.]+ sl: [\d.]+ tp: [\d.]+ \[#(\d+) (buy|sell) ([\d.]+) \S+ at ([\d.]+)\]"
)
DEAL_ANY = re.compile(r"deal #(\d+) (buy|sell) ([\d.]+) \S+ at ([\d.]+) done")
DEAL_CLOSE_EA = re.compile(
    r"CTrade::OrderSend: market (buy|sell) ([\d.]+) position #(\d+) \S+ \[done at ([\d.]+)\]"
)
INITIAL = re.compile(r"initial deposit ([\d.]+) (\w+), leverage (\S+)")
FINAL = re.compile(r"final balance ([\d.]+) (\w+)")
PASSED = re.compile(r"Test passed in (\S+)")
SYMPER = re.compile(r"(\S+),(\w+): \d+ minutes OHLC|(\S+),(\w+): .* ticks")
INVALID_STOPS = re.compile(r"\[Invalid stops\]")


def split_sections(lines: list[str]) -> list[list[str]]:
    sections: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        if SECTION_START.search(line) and current:
            sections.append(current)
            current = [line]
        else:
            current.append(line)
    if current:
        sections.append(current)
    return sections


def parse_section(lines: list[str], meta_only: bool = False) -> dict:
    meta: dict = {"inputs": {}}
    opens: dict[int, tuple] = {}
    closes: list[dict] = []
    close_deals: set[int] = set()
    pending_close = False
    invalid_stops = 0

    for line in lines:
        m = SECTION_START.search(line)
        if m:
            meta["from"], meta["to"] = m.group(1), m.group(2)
        if meta_only:
            m = INITIAL.search(line)
            if m:
                meta["deposit"] = float(m.group(1))
                meta["currency"] = m.group(2)
                meta["leverage"] = m.group(3)
            m = re.search(r"Tester\s+(\S+),(\w+)(?: \([^)]*\))?: \d+ minutes OHLC", line)
            if m:
                meta["symbol"], meta["period"] = m.group(1), m.group(2)
            continue
        m = INITIAL.search(line)
        if m:
            meta["deposit"] = float(m.group(1))
            meta["currency"] = m.group(2)
            meta["leverage"] = m.group(3)
        m = FINAL.search(line)
        if m:
            meta["final"] = float(m.group(1))
        m = PASSED.search(line)
        if m:
            meta["elapsed"] = m.group(1)
        if INVALID_STOPS.search(line):
            invalid_stops += 1
        m = re.search(r"Tester\s+(\S+),(\w+)(?: \([^)]*\))?: \d+ minutes OHLC", line)
        if m:
            meta["symbol"], meta["period"] = m.group(1), m.group(2)
        m = re.search(r"Tester\s+  (Inp\w+)=(\S+)", line)
        if m:
            meta["inputs"][m.group(1)] = m.group(2)
        m = DEAL_CLOSE.search(line)
        if m:
            ticket = int(m.group(2))
            close_deals.add(int(m.group(5)))
            tm = re.search(r"(\d{4}\.\d{2}\.\d{2} \d{2}:\d{2}:\d{2})", line)
            closes.append(
                {
                    "ticket": ticket,
                    "dir": m.group(3),
                    "lots": float(m.group(4)),
                    "close_px": float(m.group(8)),
                    "close_time": tm.group(1) if tm else None,
                    "reason": m.group(1),
                }
            )
            pending_close = True
            continue
        m = DEAL_CLOSE_EA.search(line)
        if m:
            tm = re.search(r"(\d{4}\.\d{2}\.\d{2} \d{2}:\d{2}:\d{2})", line)
            closes.append(
                {
                    "ticket": int(m.group(3)),
                    "dir": m.group(1),
                    "lots": float(m.group(2)),
                    "close_px": float(m.group(4)),
                    "close_time": tm.group(1) if tm else None,
                    "reason": "ea_close",
                }
            )
            # EA close NAO tem linha "deal #M done" propria - nao marcar
            # pending (engoliria o proximo OPEN deal e corromperia o pareamento)
            continue
        m = DEAL_ANY.search(line)
        if m:
            n = int(m.group(1))
            if pending_close:
                close_deals.add(n)
                pending_close = False
            elif n not in close_deals:
                tm = re.search(r"(\d{4}\.\d{2}\.\d{2} \d{2}:\d{2}:\d{2})", line)
                opens[n] = {
                    "dir": m.group(2),
                    "lots": float(m.group(3)),
                    "open_px": float(m.group(4)),
                    "open_time": tm.group(1) if tm else None,
                }

    meta["invalid_stops"] = invalid_stops
    # pareia fechamentos com aberturas pelo ticket da posicao
    trades = []
    for c in closes:
        o = opens.get(c["ticket"])
        if not o:
            continue
        sign = 1 if o["dir"] == "buy" else -1
        raw = (c["close_px"] - o["open_px"]) * c["lots"] * sign
        trades.append({**o, **c, "raw": raw})
    meta["trades"] = trades
    meta["unmatched_closes"] = sum(1 for c in closes if c["ticket"] not in opens)
    return meta


def calibrate(trades: list[dict], target_net: float) -> float:
    total_raw = sum(t["raw"] for t in trades)
    if abs(total_raw) < 1e-9:
        return 1.0
    return target_net / total_raw


def build_png(meta: dict, out_path: Path, label: str) -> dict:
    deposit = meta.get("deposit", 1000.0)
    final = meta.get("final", deposit)
    trades = meta["trades"]
    k = calibrate(trades, final - deposit)

    # curva de equity por fechamento (ordenado pelo tempo do fechamento)
    trades_sorted = sorted(trades, key=lambda t: t["close_time"] or "")
    bal = deposit
    xs, ys = [], [deposit]
    wins = losses = 0
    gross_w = gross_l = 0.0
    peak, max_dd = deposit, 0.0
    for t in trades_sorted:
        pnl = t["raw"] * k
        bal += pnl
        if pnl >= 0:
            wins += 1
            gross_w += pnl
        else:
            losses += 1
            gross_l += -pnl
        peak = max(peak, bal)
        max_dd = max(max_dd, peak - bal)
        xs.append(t["close_time"])
        ys.append(bal)

    n = len(trades_sorted)
    pf = (gross_w / gross_l) if gross_l > 0 else float("inf")
    wr = (100.0 * wins / n) if n else 0.0
    net = final - deposit

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(13, 8), gridspec_kw={"height_ratios": [3, 1]}, dpi=110
    )
    import datetime as _dt

    def _p(s):
        if not s:
            return None
        for fmt in ("%Y.%m.%d %H:%M:%S", "%Y.%m.%d %H:%M"):
            try:
                return _dt.datetime.strptime(s, fmt)
            except ValueError:
                continue
        return None

    xt = [_p(x) for x in xs]
    xt = [(_p(meta.get("from")) or xt[0])] + xt
    ax1.plot(xt, ys, color="#1f77b4", lw=1.6, marker=".", ms=3)
    ax1.axhline(deposit, color="#888", lw=0.8, ls="--")
    ax1.set_title(f"{label} — equity curve (reconstruida do log do agent)")
    ax1.set_ylabel("Balance (USD)")
    ax1.grid(alpha=0.3)
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m %H:%M"))

    colors = ["#2ca02c" if t["raw"] * k >= 0 else "#d62728" for t in trades_sorted]
    ax2.bar(xt[1:], [t["raw"] * k for t in trades_sorted], color=colors, width=0.02)
    ax2.set_ylabel("P&L por trade")
    ax2.grid(alpha=0.3)
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    fig.autofmt_xdate()

    inputs = meta.get("inputs", {})
    summary = (
        f"{meta.get('symbol', '?')} {meta.get('period', '?')} | {meta.get('from', '?')} -> {meta.get('to', '?')}\n"
        f"deposit {deposit:.2f} -> final {final:.2f} (net {net:+.2f}) | leverage {meta.get('leverage', '?')}\n"
        f"trades {n} | WR {wr:.1f}% | PF {pf:.2f} | maxDD {max_dd:.2f} | K={k:.4f}\n"
        f"mode={inputs.get('InpStrategyMode', '?')} AI={inputs.get('InpAIEnabled', '?')} "
        f"scoreMin={inputs.get('InpAIScoreMin', '?')} perLegCap={inputs.get('InpMaxRiskPerLegPct', '?')}\n"
        f"invalid stops: {meta.get('invalid_stops', 0)} | elapsed {meta.get('elapsed', '?')}"
    )
    fig.text(0.01, 0.01, summary, fontsize=9, family="monospace", va="bottom")
    fig.tight_layout(rect=(0, 0.12, 1, 1))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)

    return {
        "n": n,
        "wr": wr,
        "pf": pf,
        "net": net,
        "max_dd": max_dd,
        "k": k,
        "final": final,
        "png": str(out_path),
        "invalid_stops": meta.get("invalid_stops", 0),
        "unmatched": meta.get("unmatched_closes", 0),
        "symbol": meta.get("symbol"),
        "inputs": inputs,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--log", required=True, help="log do agent MetaTester")
    ap.add_argument("--name", required=True, help="nome do run (prefixo do PNG)")
    ap.add_argument("--section", type=int, default=-1, help="indice da secao (-1 = ultima)")
    ap.add_argument("--out", default="VisionMap/output/test_runs")
    args = ap.parse_args()

    raw = Path(args.log).read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16", errors="replace")
    else:
        text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    sections = split_sections(lines)
    if not sections:
        raise SystemExit("nenhuma secao 'testing of Experts' encontrada no log")
    meta = parse_section(sections[args.section])
    # deposit/leverage/symbol vem da secao de startup (anterior a do teste)
    idx = args.section if args.section >= 0 else len(sections) + args.section
    if idx > 0:
        head = parse_section(sections[idx - 1], meta_only=True)
        for key in ("deposit", "currency", "leverage", "symbol", "period"):
            if key in head:
                meta[key] = head[key]
    if not meta.get("final"):
        raise SystemExit("secao sem 'final balance' (teste nao concluiu?)")

    out = Path(args.out) / f"{args.name}.png"
    stats = build_png(meta, out, label=args.name)
    print(
        f"PNG: {stats['png']}\n"
        f"  {stats['symbol']} trades={stats['n']} WR={stats['wr']:.1f}% "
        f"PF={stats['pf']:.2f} net={stats['net']:+.2f} maxDD={stats['max_dd']:.2f} "
        f"K={stats['k']:.4f} invalid_stops={stats['invalid_stops']} "
        f"unmatched_closes={stats['unmatched']}"
    )


if __name__ == "__main__":
    main()
