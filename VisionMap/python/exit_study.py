"""Fase 2 — experimento de saida: "a saida ideal e OUTRA DIAGONAL"? (PLANO-APRENDIZADO-DIRECAO-SAIDA-R1-20261228 §2 / §Fase 2).

Compara 4 candidatos de alvo x 3 stops sobre a MESMA populacao de entradas
R1 (`r1_entry_study`, gates D36 + piso 6.0), com first-touch em 96 barras e
spread 0.20 — ainda sem tocar no default de producao (§Fase 2: sem veredito;
`DECISIONS.md` intacto; o veredito entra so via sweep/D24 na Fase 5).

Alvos (preco; risco = `stop_atr * ATR` da entrada):
  ``p50``   — quantil p50 do MFE (`diag_exit.exit_for`; sem guarda MIN_RR, D37);
  ``linha`` — 1a linha de QUALQUER `kind` alem de MIN_RR*risk (=`_tp_beyond`, atual);
  ``diag``  — 1a DIAGONAL alem de MIN_RR*risk (hipothese central);
  ``min``   — o mais proximo entre ``diag`` e ``p50`` SUJEITO a guarda
              MIN_RR; se o mais proximo falhar a guarda, cai para ``diag``
              (que ja passa por construcao) e entao para ``p50``; nenhum
              passa -> linha infeasible p/ essa combinacao.

Stops (ATR):
  ``linha`` — |entry - sl| do sinal (SL_ATR_MULT alem da linha, producao);
  ``mae50`` — ``stop_atr`` da celula p50 (`diag_exit`);
  ``min``   — min(linha, mae50).

Empate intra-barra = **SL primeiro** (espelho do `simulate`, que testa
`hit_sl` antes de `hit_tp`); timeout fecha no `close` da barra `i+96`
(mesmo criterio de `MAX_HOLD_BARS`). Regras documentadas no relatorio:
both_bar vira stop (consistente com producao), entradas com <96 barras ate
o fim dos dados = right-censored (contadas a parte).

Uso:
    python -m VisionMap.python.exit_study --entries <csv> --m15 <csv> \
        [--spread 0.20] [--out-trades <csv>]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.backtest_compare import MAX_HOLD_BARS, MIN_RR
from VisionMap.python.zone_walker import _load_ohlcv

#: stops candidatos -> coluna do stop_atr no dataset de entradas
STOP_COLS = {"linha": "stp_linha_atr", "mae50": "stp_p50_atr",
             "min": "stp_min_atr"}
#: alvos candidatos (+ baseline = sl/tp proprios do sinal hmin)
TARGETS = ("p50", "linha", "diag", "min")
BASELINE = "hmin"


def _parse_lines(s) -> list[tuple[str, float]]:
    """`lines_ahead` -> [(kind, price), ...] (vazio se ausente)."""
    if not isinstance(s, str) or not s:
        return []
    out: list[tuple[str, float]] = []
    for part in s.split("|"):
        bits = part.split(":")
        if len(bits) != 4:
            continue
        kind, _zid, _d_atr, price = bits
        try:
            out.append((kind, float(price)))
        except ValueError:
            continue
    return out


def _beyond(lines: list[tuple[str, float]], entry: float, direction: int,
            need: float, kinds: tuple[str, ...] | None = None) -> float | None:
    """1a linha alem de `need` (distancia MINIMa alem de MIN_RR*risk).

    Espelho de `_tp_beyond` (preco absoluto): `direction*(pz-entry) >= need`;
    `kinds` restringe o tipo (None = qualquer). `need` ja em preco
    (MIN_RR * risk).
    """
    cands = [pz for kind, pz in lines
             if (kinds is None or kind in kinds)
             and direction * (pz - entry) >= need]
    if not cands:
        return None
    return min(cands) if direction > 0 else max(cands)


def _t_min(t_diag: float | None, t_p50: float | None, entry: float,
           direction: int, need: float) -> float | None:
    """Regra do candidato ``min`` (guarda MIN_RR, ver modulo)."""
    cands = [p for p in (t_diag, t_p50) if p is not None]
    if not cands:
        return None
    near = min(cands, key=lambda p: abs(p - entry))
    if direction * (near - entry) >= need:
        return near
    if t_diag is not None and direction * (t_diag - entry) >= need:
        return t_diag
    if t_p50 is not None and direction * (t_p50 - entry) >= need:
        return t_p50
    return None


def _walk(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray,
          i: int, direction: int, target: float, stop: float,
          walk: int = MAX_HOLD_BARS) -> tuple[str, float, int, bool]:
    """First-touch com SL PRIMEIRO (espelho do `simulate`).

    Retorna `(reason, exit_price, bars, censored)`; `reason` ∈
    target|stop|timeout; `censored` = dados acabaram antes de `walk` barras.
    """
    n = len(closes)
    j1 = min(i + walk, n - 1)
    for j in range(i + 1, j1 + 1):
        hit_s = lows[j] <= stop if direction > 0 else highs[j] >= stop
        if hit_s:
            return "stop", float(stop), j - i, False
        hit_t = highs[j] >= target if direction > 0 else lows[j] <= target
        if hit_t:
            return "target", float(target), j - i, False
    # so o timeout com dados insuficientes e right-censored
    return ("timeout", float(closes[j1]), j1 - i,
            (i + walk) > (n - 1))


def _angle_band(angle) -> str:
    if angle is None or (isinstance(angle, float) and np.isnan(angle)):
        return "n/a"
    a = abs(float(angle))
    return "<30" if a < 30 else ("30-45" if a < 45 else "45+")


def row_trades(row: pd.Series, highs: np.ndarray, lows: np.ndarray,
               closes: np.ndarray, spread: float) -> list[dict]:
    """Todas as combinacoes viaveis de uma entrada (baseline + 4x3)."""
    i = int(row["bar_index"])
    direction = 1 if row["direcao"] == "buy" else -1
    entry = float(row["entry"])
    atr = float(row["atr14"])
    if not (atr > 0) or i >= len(closes):
        return []
    lines = _parse_lines(row.get("lines_ahead", ""))
    diag_lines = [(k, pz) for k, pz in lines if k == "diagonal"]
    tgt_p50_atr = row.get("tgt_p50_atr")
    t_p50 = (entry + direction * float(tgt_p50_atr) * atr
             if pd.notna(tgt_p50_atr) and float(tgt_p50_atr) > 0 else None)
    base: dict = {
        "bar_index": i, "timestamp": row["timestamp"],
        "zonemap": row["zonemap"], "zone_id": row["zone_id"],
        "zone_kind": row["zone_kind"], "direcao": row["direcao"],
        "conf_band": ("low" if int(row["conf_score"]) <= 1 else
                      ("mid" if int(row["conf_score"]) == 2 else "high")),
        "angle_band": _angle_band(row.get("angle_deg")),
    }
    out: list[dict] = []

    def _emit(stop_name: str, target_name: str, stop_atr: float,
              target_px: float) -> None:
        risk = stop_atr * atr
        if not (risk > 0) or not np.isfinite(risk):
            return
        stop_px = entry - direction * risk
        reason, exit_px, bars, censored = _walk(
            highs, lows, closes, i, direction, target_px, stop_px)
        r_gross = direction * (exit_px - entry) / risk
        r_net = r_gross - spread / risk
        ret_atr = direction * (exit_px - entry) / atr
        out.append({**base, "stop": stop_name, "target": target_name,
                    "reason": reason, "bars": bars, "censored": censored,
                    "ret_atr": ret_atr, "r_gross": r_gross, "r_net": r_net,
                    "risk_price": risk})

    #-- baseline: sl/tp proprios do sinal (hmin/p50, producao) --------------
    _emit("linha", BASELINE, float(row["stp_linha_atr"]), float(row["tp"]))

    for stop_name, col in STOP_COLS.items():
        stop_atr = row.get(col)
        if pd.isna(stop_atr) or not (float(stop_atr) > 0):
            continue
        stop_atr = float(stop_atr)
        need = MIN_RR * stop_atr * atr
        t_linha = _beyond(lines, entry, direction, need)
        t_diag = _beyond(diag_lines, entry, direction, need)
        t_min = _t_min(t_diag, t_p50, entry, direction, need)
        for target_name, t_px in (("p50", t_p50), ("linha", t_linha),
                                  ("diag", t_diag), ("min", t_min)):
            if t_px is None:
                continue
            _emit(stop_name, target_name, stop_atr, float(t_px))
    return out


def evaluate(df: pd.DataFrame, m15: pd.DataFrame,
             spread: float = 0.20) -> pd.DataFrame:
    highs = m15["high"].to_numpy(float)
    lows = m15["low"].to_numpy(float)
    closes = m15["close"].to_numpy(float)
    trades: list[dict] = []
    for _, row in df.iterrows():
        trades.extend(row_trades(row, highs, lows, closes, spread))
    return pd.DataFrame(trades)


def aggregate(t: pd.DataFrame) -> pd.DataFrame:
    """Metricas por (stop, target): n, desfechos, bars, netR, PF, maxDD."""
    rows = []
    for (stop, target), g in t.groupby(["stop", "target"], sort=False):
        vc = g["reason"].value_counts()
        n_t = int(vc.get("target", 0))
        n_s = int(vc.get("stop", 0))
        n_to = int(vc.get("timeout", 0))
        closed = n_t + n_s
        net = g["r_net"].to_numpy(float)
        pos = float(net[net > 0].sum())
        neg = float(-net[net < 0].sum())
        pf = (pos / neg) if neg > 0 else float("inf")
        cum = np.cumsum(net)
        maxdd = float((np.maximum.accumulate(cum) - cum).max()) if len(cum) else 0.0
        rows.append({
            "stop": stop, "target": target, "n": len(g),
            "target_%": round(100.0 * n_t / len(g), 1) if len(g) else 0.0,
            "stop_%": round(100.0 * n_s / len(g), 1) if len(g) else 0.0,
            "timeout_%": round(100.0 * n_to / len(g), 1) if len(g) else 0.0,
            "censored": int(g["censored"].sum()),
            "med_bars": float(g["bars"].median()) if len(g) else 0.0,
            "avg_ret_atr": float(g["ret_atr"].mean()) if len(g) else 0.0,
            "netR": float(net.sum()),
            "PF": round(pf, 2) if np.isfinite(pf) else float("inf"),
            "maxDD": maxdd,
            "exp_R": float(net.mean()) if len(g) else 0.0,
        })
    out = pd.DataFrame(rows)
    if len(out):
        # baseline primeiro, depois candidatos ordenados por netR
        out["_k"] = (out["target"] == BASELINE).astype(int)
        out = out.sort_values(["_k", "netR"], ascending=[False, False]
                              ).drop(columns="_k").reset_index(drop=True)
    return out


def md_table(metrics: pd.DataFrame) -> str:
    cols = ["stop", "target", "n", "target_%", "stop_%", "timeout_%",
            "censored", "med_bars", "avg_ret_atr", "netR", "PF", "maxDD",
            "exp_R"]
    head = ("| stop | target | n | tgt% | stop% | to% | cens | med bars | "
            "avg ret_atr | netR | PF | maxDD | exp R |\n"
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    lines = [head]
    for _, r in metrics[cols].iterrows():
        pf = r["PF"]
        pf_s = "inf" if not np.isfinite(pf) else f"{pf:.2f}"
        lines.append(
            f"| {r['stop']} | {r['target']} | {r['n']} | {r['target_%']} "
            f"| {r['stop_%']} | {r['timeout_%']} | {r['censored']} "
            f"| {r['med_bars']:.0f} | {r['avg_ret_atr']:.3f} "
            f"| {r['netR']:.2f} | {pf_s} | {r['maxDD']:.2f} "
            f"| {r['exp_R']:.3f} |")
    return "\n".join(lines)


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        description="Fase 2 - experimento de saida (4 alvos x 3 stops, "
                    "first-touch 96, spread 0.20)")
    ap.add_argument("--entries", required=True)
    ap.add_argument("--m15", required=True)
    ap.add_argument("--spread", type=float, default=0.20)
    ap.add_argument("--out-trades", default=None,
                    help="CSV por-trade (todas as combinacoes) p/ auditoria")
    a = ap.parse_args(argv)

    df = pd.read_csv(a.entries)
    m15 = _load_ohlcv(a.m15)
    # alinhamento: bar_index do dataset de entradas indexa o MESMO m15
    if int(df["bar_index"].max()) >= len(m15):
        print(f"ERRO: bar_index {int(df['bar_index'].max())} >= "
              f"{len(m15)} barras do m15", file=sys.stderr)
        return 1

    trades = evaluate(df, m15, spread=a.spread)
    if a.out_trades:
        outp = Path(a.out_trades)
        outp.parent.mkdir(parents=True, exist_ok=True)
        trades.to_csv(outp, index=False, encoding="utf-8")
        print(f"trades: {len(trades)} linhas -> {outp}", file=sys.stderr)

    split_at = str(pd.to_datetime(df["timestamp"]).median()).split(".")[0]
    print(f"populacao: {len(df)} entradas | spread={a.spread} | "
          f"split temporal (mediana) = {split_at}", file=sys.stderr)

    def _section(title: str, t: pd.DataFrame) -> None:
        print(f"\n### {title}\n", file=sys.stderr)
        print(md_table(aggregate(t)), file=sys.stderr)

    _section("Completo", trades)
    for kind in ("diagonal", "horizontal"):
        _section(f"zone_kind = {kind}",
                 trades[trades["zone_kind"] == kind])
    _section(f"janela 1 (timestamp <= {split_at})",
             trades[trades["timestamp"] <= split_at])
    _section(f"janela 2 (timestamp > {split_at})",
             trades[trades["timestamp"] > split_at])

    #-- condicional rapido: baseline + top-2 por netR no completo -----------
    m_full = aggregate(trades)
    tops = list(m_full.head(3).itertuples(index=False))
    for m in tops:
        sel = trades[(trades["stop"] == m.stop)
                     & (trades["target"] == m.target)]
        cells = (sel.groupby(["direcao", "conf_band"])
                 .agg(n=("r_net", "size"), netR=("r_net", "sum"),
                      PF=("r_net", lambda s: (s[s > 0].sum()
                                              / -s[s < 0].sum())
                          if (s[s < 0].sum() < 0) else float("inf")))
                 .reset_index())
        print(f"\n### Condicional {m.stop}/{m.target} "
              f"(direcao x banda conf)\n", file=sys.stderr)
        print("| direcao | conf | n | netR | PF |", file=sys.stderr)
        print("|---|---|---|---|---|", file=sys.stderr)
        for c in cells.itertuples(index=False):
            pf = c.PF
            pf_s = "inf" if not np.isfinite(pf) else f"{pf:.2f}"
            print(f"| {c.direcao} | {c.conf_band} | {c.n} "
                  f"| {c.netR:.2f} | {pf_s} |", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
