"""Tabela de saída condicionada da R1 (D37) — MFE/MAE em ATR por célula.

A distribuição vem do estudo de pernas (`diag_leg_study`, horizonte 40
barras) sobre **620 episódios de toque em diagonal** de 2 fontes
(`VisionMap/output/escala/{bigmap,big_view}/diag_leg_study.csv`, gerado em
2026-12-19 — ver `Docs/status/ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md`
§7). Chave = **(direção do trade, banda de `conf_score`)**:

- `low` = conf 0-1, `mid` = conf 2; `high` (conf >= 3) fica DE FORA da
  tabela: n=7 no estudo, muito abaixo de `MIN_N`.
- **`label` (REJECT/BREAK) NÃO é chave**: só se resolve depois da janela
  de label — usá-la em tempo de entrada seria lookahead. Os números por
  label ficam apenas como análise (ANALISE §7.1).
- Zonas horizontais ficam com a saída de linha (o estudo só mediu
  diagonais); sem spec calibrado, o chamador faz fallback para a saída de
  linha (população de sinais idêntica ao baseline).

Variantes (`VARIANT_SPEC`): quantil do MFE vira alvo, quantil do MAE vira
stop, medidos no MESMO horizonte de 40 barras do estudo.

**Barras/hit-rate:** qualquer métrica de «barras até o alvo/stop» ou
hit-rate deste estudo deve ser derivada das colunas **first-touch**
(`tt_target_bars`/`tt_stop_bars`/`outcome_96`, walk 96) do
`diag_leg_study`, NÃO de `mfe_bar` (que é a barra do extremo, não do
primeiro toque — p50 first-touch 12–16 vs 18–25 do extremo). A tabela de
quantis abaixo (MFE/MAE em ATR) permanece a base do alvo/stop (D37/D38);
ver `Docs/status/ANALISE-INCLINACAO-PERNAS-20261220.md` §9.

Uso:
    from VisionMap.python.diag_exit import exit_for
    spec = exit_for("sell", conf_score, "p50")   # -> ExitSpec | None

CLI (regenera e confere a tabela embutida contra os CSVs de origem):
    python -m VisionMap.python.diag_exit --check \
        VisionMap/output/escala/bigmap/diag_leg_study.csv \
        VisionMap/output/escala/big_view/diag_leg_study.csv

CLI Fase 4 (confere EXIT_COND_TABLE contra entradas R1 + M15 causais):
    python -m VisionMap.python.diag_exit --check-cond \
        --entries VisionMap/output/r1_entries_20261228.csv \
        --m15 <XAUUSD_M15_merged.csv>
"""
from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

#: amostra mínima por célula para a célula entrar na tabela
MIN_N = 30

#: variante -> (coluna do alvo, coluna do stop) nos CSVs do estudo
VARIANT_SPEC: dict[str, tuple[str, str]] = {
    "p50": ("mfe_p50", "mae_p50"),
    "tgt75": ("mfe_p75", "mae_p50"),   # alvo p75, stop p50
    "p75": ("mfe_p75", "mae_p75"),
}

#: Fase 4: variantes condicionais (lookup em chave L3->L2->L1->L0)
COND_VARIANTS: tuple[str, ...] = ("cond", "cond_line")

#: todas as variantes aceitas em exit_variant (dist/hmin/hdist/scale/cond)
VALID_EXIT_VARIANTS = frozenset(VARIANT_SPEC) | frozenset(COND_VARIANTS)

#: peso do prior (pai) no encolhimento bayesiano linear da tabela condicional
COND_K_PRIOR = 30


@dataclass(frozen=True)
class ExitSpec:
    """Saída esperada do toque, em múltiplos de ATR14 na barra de entrada."""

    target_atr: float
    stop_atr: float
    n: int
    variant: str

    @property
    def rr(self) -> float:
        return self.target_atr / self.stop_atr


#: (direcao, band) -> quantis do estudo (ANALISE §7.1, n total 620)
#: valores regeneráveis via CLI --check (arredondados em 4 casas)
EXIT_TABLE: dict[tuple[str, str], dict[str, float | int]] = {
    ("buy", "low"): {
        "n": 261, "mfe_p50": 3.2078, "mfe_p75": 4.9208,
        "mae_p50": 2.1997, "mae_p75": 4.3818,
    },
    ("buy", "mid"): {
        "n": 42, "mfe_p50": 3.0302, "mfe_p75": 5.9845,
        "mae_p50": 2.2010, "mae_p75": 4.6040,
    },
    ("sell", "low"): {
        "n": 222, "mfe_p50": 4.0397, "mfe_p75": 6.0289,
        "mae_p50": 1.2675, "mae_p75": 2.4667,
    },
    ("sell", "mid"): {
        "n": 41, "mfe_p50": 4.0344, "mfe_p75": 6.4787,
        "mae_p50": 1.8755, "mae_p75": 2.5868,
    },
}


def band_of(conf_score: int) -> str | None:
    """Banda da célula; `None` para conf >= 3 (high, n insuficiente)."""
    if conf_score <= 1:
        return "low"
    if conf_score == 2:
        return "mid"
    return None


def exit_for(direcao: str, conf_score: int,
             variant: str = "p50") -> ExitSpec | None:
    """Spec da saída para (direcao, banda); `None` se não há célula.

    `direcao` é o lado do TRADE ("buy"/"sell"); `none`/lado desconhecido,
    banda high ou variante inválida -> `None` (chamador usa saída de linha).
    """
    if variant not in VARIANT_SPEC:
        raise ValueError(f"variante desconhecida: {variant!r}")
    if direcao not in ("buy", "sell"):
        return None
    band = band_of(int(conf_score))
    if band is None:
        return None
    row = EXIT_TABLE.get((direcao, band))
    if row is None:
        return None
    col_t, col_s = VARIANT_SPEC[variant]
    return ExitSpec(
        target_atr=float(row[col_t]),
        stop_atr=float(row[col_s]),
        n=int(row["n"]),
        variant=variant,
    )


def build_table(csv_paths: list[str | Path]) -> dict[tuple[str, str], dict]:
    """Reconstrói a tabela a partir dos CSVs do estudo (pooled, sem label).

    Células com `n < MIN_N` ou sem trades (`none`) ficam de fora.
    """
    import pandas as pd

    if not csv_paths:
        raise ValueError("informe ao menos 1 CSV do diag_leg_study")
    df = pd.concat(
        [pd.read_csv(p).assign(_src=str(p)) for p in csv_paths],
        ignore_index=True,
    )
    df = df[df["direcao"].isin(["buy", "sell"])]
    df["band"] = df["conf_score"].map(band_of)
    df = df[df["band"].notna()]
    table: dict[tuple[str, str], dict] = {}
    for (direcao, band), g in df.groupby(["direcao", "band"]):
        n = int(len(g))
        if n < MIN_N:
            continue
        table[(str(direcao), str(band))] = {
            "n": n,
            "mfe_p50": round(float(g["mfe_atr"].quantile(0.50)), 4),
            "mfe_p75": round(float(g["mfe_atr"].quantile(0.75)), 4),
            "mae_p50": round(float(g["mae_atr"].quantile(0.50)), 4),
            "mae_p75": round(float(g["mae_atr"].quantile(0.75)), 4),
        }
    return table


# ---------------------------------------------------------------------------
# Fase 4 — tabela de saída condicional (adição opt-in; EXIT_TABLE acima intacta)
# ---------------------------------------------------------------------------
#: tabela condicional full-sample embutida — regenerável via
#: `exit_table_model` / verificável por `--check-cond`. NUNCA usar em
#: backtest OOS (usar tabelas por fold de `fit_walkforward_tables`).
# BEGIN EXIT_COND_TABLE
EXIT_COND_TABLE: dict[tuple, dict[str, float | int]] = {
    (): {'n': 1584, 'mfe_p50': 0.8273, 'mae_p50': 0.5029},
    ('buy', 'low'): {'n': 475, 'mfe_p50': 0.8372, 'mae_p50': 0.4628},
    ('buy', 'low', '45+'): {'n': 34, 'mfe_p50': 0.9166, 'mae_p50': 0.405},
    ('buy', 'low', '<30'): {'n': 112, 'mfe_p50': 0.8502, 'mae_p50': 0.4905},
    ('buy', 'low', '<30', 'horizontal'): {'n': 105, 'mfe_p50': 0.8524, 'mae_p50': 0.4953},
    ('buy', 'low', 'n/a'): {'n': 329, 'mfe_p50': 0.815, 'mae_p50': 0.4527},
    ('buy', 'low', 'n/a', 'diagonal'): {'n': 78, 'mfe_p50': 0.8823, 'mae_p50': 0.5325},
    ('buy', 'low', 'n/a', 'horizontal'): {'n': 251, 'mfe_p50': 0.8057, 'mae_p50': 0.4362},
    ('buy', 'mid'): {'n': 97, 'mfe_p50': 0.8094, 'mae_p50': 0.459},
    ('buy', 'mid', '<30'): {'n': 37, 'mfe_p50': 0.764, 'mae_p50': 0.4942},
    ('buy', 'mid', '<30', 'horizontal'): {'n': 35, 'mfe_p50': 0.7489, 'mae_p50': 0.5095},
    ('buy', 'mid', 'n/a'): {'n': 57, 'mfe_p50': 0.821, 'mae_p50': 0.4501},
    ('buy', 'mid', 'n/a', 'horizontal'): {'n': 47, 'mfe_p50': 0.8284, 'mae_p50': 0.4472},
    ('sell', 'low'): {'n': 809, 'mfe_p50': 0.7996, 'mae_p50': 0.5279},
    ('sell', 'low', '45+'): {'n': 65, 'mfe_p50': 1.1873, 'mae_p50': 0.5849},
    ('sell', 'low', '45+', 'horizontal'): {'n': 56, 'mfe_p50': 1.4718, 'mae_p50': 0.5818},
    ('sell', 'low', '<30'): {'n': 135, 'mfe_p50': 0.6626, 'mae_p50': 0.5043},
    ('sell', 'low', '<30', 'horizontal'): {'n': 111, 'mfe_p50': 0.6671, 'mae_p50': 0.5065},
    ('sell', 'low', 'n/a'): {'n': 609, 'mfe_p50': 0.7965, 'mae_p50': 0.5282},
    ('sell', 'low', 'n/a', 'diagonal'): {'n': 72, 'mfe_p50': 1.0521, 'mae_p50': 0.5325},
    ('sell', 'low', 'n/a', 'horizontal'): {'n': 537, 'mfe_p50': 0.7945, 'mae_p50': 0.5282},
    ('sell', 'mid'): {'n': 170, 'mfe_p50': 0.9021, 'mae_p50': 0.5177},
    ('sell', 'mid', '<30'): {'n': 35, 'mfe_p50': 1.0118, 'mae_p50': 0.5627},
    ('sell', 'mid', 'n/a'): {'n': 125, 'mfe_p50': 0.7935, 'mae_p50': 0.4513},
    ('sell', 'mid', 'n/a', 'horizontal'): {'n': 111, 'mfe_p50': 0.7648, 'mae_p50': 0.4273},
}
# END EXIT_COND_TABLE


@dataclass(frozen=True)
class CondExitSpec:
    """Saída condicional em múltiplos de ATR14, com rastreio do nível casado."""

    target_atr: float
    stop_atr: float
    n: int
    variant: str
    level: str
    key_used: tuple

    @property
    def rr(self) -> float:
        return self.target_atr / self.stop_atr


def cond_band_of(conf_score) -> str | None:
    """Banda de confluência da Fase 4: low (<=1), mid (==2), high (>=3).

    Diferente de `band_of` (D37), inclui `high` — célula válida na chave
    condicional desde que tenha `n >= MIN_N` após o fit.
    """
    if conf_score is None:
        return None
    try:
        cs = float(conf_score)
    except (TypeError, ValueError):
        return None
    if math.isnan(cs):
        return None
    if cs <= 1:
        return "low"
    if cs == 2:
        return "mid"
    return "high"


def angle_band_of(angle) -> str:
    """Banda de `|angle_deg|`: `<30`, `30-45`, `45+` ou `n/a` (ausente/NaN).

    Mesmas fronteiras de `exit_study._angle_band`, tolerante a `""`/None/NaN
    vindos do CSV (horizontais têm `angle_deg` vazio -> `n/a`).
    """
    if angle is None:
        return "n/a"
    try:
        a = abs(float(angle))
    except (TypeError, ValueError):
        return "n/a"
    if math.isnan(a):
        return "n/a"
    return "<30" if a < 30 else ("30-45" if a < 45 else "45+")


def parse_lines_ahead(text) -> list[tuple[str, float]]:
    """Lê `kind:zid:dist_atr:price|...` (`lines_ahead` do CSV) -> `[(kind, price)]`."""
    if text is None:
        return []
    s = str(text).strip()
    if not s or s.lower() == "nan":
        return []
    out: list[tuple[str, float]] = []
    for part in s.split("|"):
        fields = part.split(":")
        if len(fields) != 4:
            continue
        try:
            price = float(fields[3])
        except (TypeError, ValueError):
            continue
        if math.isfinite(price):
            out.append((fields[0], price))
    return out


def kind_alvo_of(lines_kind: list[tuple[str, float]], entry: float,
                 direction: int, risk: float, *,
                 min_rr: float = 1.5) -> str:
    """`kind` da 1ª linha à frente além de `entry + direction*min_rr*risk`.

    `lines_kind` são pares `(kind, price)` em qualquer ordem; o mais próximo
    que atinge a distância mínima ganha (empate desempatado por `kind`, logo
    independente da ordem de entrada). Sem linha qualificada -> `"sem_linha"`.
    """
    if direction not in (1, -1) or not (risk > 0) or math.isnan(risk):
        return "sem_linha"
    entry_f = float(entry)
    need = float(min_rr) * float(risk)
    cands: list[tuple[float, str]] = []
    for kind, price in lines_kind:
        try:
            pz = float(price)
        except (TypeError, ValueError):
            continue
        if math.isfinite(pz) and direction * (pz - entry_f) >= need:
            cands.append((pz, str(kind)))
    if not cands:
        return "sem_linha"
    return min(cands, key=lambda t: (direction * t[0], t[1]))[1]


def _cond_key_levels(direcao: str, conf_band: str, angle_band: str,
                     kind_alvo: str) -> list[tuple[tuple, str]]:
    return [
        ((direcao, conf_band, angle_band, kind_alvo), "L3"),
        ((direcao, conf_band, angle_band), "L2"),
        ((direcao, conf_band), "L1"),
        ((), "L0"),
    ]


def cond_exit_for(direcao: str, conf_score, angle_deg, kind_alvo,
                  variant: str = "cond", *, stp_linha_atr: float,
                  table: dict | None = None) -> CondExitSpec | None:
    """Spec condicional com backoff L3->L2->L1->L0.

    `table=None` usa `EXIT_COND_TABLE`; `table={}` explícito NUNCA cai na
    embutida (retorna `None` -> fallback). `cond` usa
    `stop = min(stp_linha_atr, mae_p50)`; `cond_line` usa `stp_linha_atr`.
    Se alvo/stop resultantes não forem finitos e > 0 (ex.: `mae_p50 == 0`),
    devolve `None` para o chamador cair no fallback.
    """
    if variant not in COND_VARIANTS:
        raise ValueError(f"variante condicional desconhecida: {variant!r}")
    if direcao not in ("buy", "sell"):
        return None
    cb = cond_band_of(conf_score)
    if cb is None:
        return None
    try:
        stp_line = float(stp_linha_atr)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(stp_line) or stp_line <= 0:
        return None
    tbl = EXIT_COND_TABLE if table is None else table
    if not tbl:
        return None
    ab = angle_band_of(angle_deg)
    ka = "sem_linha" if kind_alvo is None else str(kind_alvo)
    for key, lvl in _cond_key_levels(direcao, cb, ab, ka):
        row = tbl.get(key)
        if row is None:
            continue
        target_atr = float(row["mfe_p50"])
        stop_atr = (stp_line if variant == "cond_line"
                    else min(stp_line, float(row["mae_p50"])))
        if not (math.isfinite(target_atr) and math.isfinite(stop_atr)):
            return None
        if target_atr <= 0 or stop_atr <= 0:
            return None
        return CondExitSpec(
            target_atr=target_atr, stop_atr=stop_atr, n=int(row["n"]),
            variant=variant, level=lvl, key_used=key,
        )
    return None


def _as_bool_mask(s):
    import numpy as np
    import pandas as pd

    if s.dtype == object or str(s.dtype).startswith("string"):
        true_vals = {"true", "1", "sim", "yes"}
        return s.fillna(False).map(
            lambda v: v is True or v == 1
            or (isinstance(v, str) and v.strip().lower() in true_vals)
        ).to_numpy(dtype=bool)
    return s.fillna(False).to_numpy(dtype=bool)


def build_cond_table(df_labels, *, min_n: int = MIN_N,
                     k_prior: float = COND_K_PRIOR) -> dict[tuple, dict]:
    """Constrói a tabela condicional L0–L3 com MIN_N em todo nível e raiz.

    Filtro: `censored == False`, `direcao` em buy/sell e `mfe_pre_stop_atr`/
    `mae_pre_tgt_atr` finitos e >= 0 (exclui censuras e NaNs). Raiz `()` só
    existe se `n_root >= min_n` (senão `{}`). Todo nó entra sse seu `n` bruto
    do grupo `>= min_n`; backoff do L3 procura L2 -> L1 -> L0 presentes, L2
    procura L1 -> L0 e L1 procura L0. Encolhimento usa o valor float64 NÃO
    arredondado do pai; arredondamento a 4 casas só na publicação.
    """
    import numpy as np
    import pandas as pd

    if min_n < 1 or k_prior < 0:
        raise ValueError(f"min_n/k_prior inválidos: {min_n!r}, {k_prior!r}")
    required = {"direcao", "mfe_pre_stop_atr", "mae_pre_tgt_atr"}
    missing = required - set(df_labels.columns)
    if missing:
        raise ValueError(f"colunas ausentes em df_labels: {sorted(missing)}")

    mfe_num = pd.to_numeric(df_labels["mfe_pre_stop_atr"], errors="coerce")
    mae_num = pd.to_numeric(df_labels["mae_pre_tgt_atr"], errors="coerce")
    mask = df_labels["direcao"].isin(("buy", "sell")).to_numpy(dtype=bool, copy=True)
    mask &= np.isfinite(mfe_num.to_numpy(float))
    mask &= np.isfinite(mae_num.to_numpy(float))
    mask &= (mfe_num.to_numpy(float) >= 0)
    mask &= (mae_num.to_numpy(float) >= 0)
    if "censored" in df_labels.columns:
        mask &= ~_as_bool_mask(df_labels["censored"])

    sub = df_labels.loc[mask].reset_index(drop=True)
    n_total = len(sub)
    if n_total < min_n:
        return {}

    mfe_arr = pd.to_numeric(sub["mfe_pre_stop_atr"]).to_numpy(float)
    mae_arr = pd.to_numeric(sub["mae_pre_tgt_atr"]).to_numpy(float)

    if "conf_band" in sub.columns and "conf_score" not in sub.columns:
        cbs = sub["conf_band"].astype(str).tolist()
    else:
        cbs = [cond_band_of(v) for v in sub["conf_score"].tolist()]
    dirs = sub["direcao"].astype(str).tolist()
    keep = [cb is not None for cb in cbs]
    if not all(keep):
        sub = sub.loc[keep].reset_index(drop=True)
        mfe_arr = mfe_arr[keep]
        mae_arr = mae_arr[keep]
        cbs = [cb for cb, ok in zip(cbs, keep) if ok]
        dirs = [d for d, ok in zip(dirs, keep) if ok]
    if "angle_band" in sub.columns and "angle_deg" not in sub.columns:
        abs_ = sub["angle_band"].astype(str).tolist()
    else:
        raw_ang = sub["angle_deg"].tolist() if "angle_deg" in sub.columns \
            else [None] * len(sub)
        abs_ = [angle_band_of(a) for a in raw_ang]
    kas = (sub["kind_alvo"].fillna("sem_linha").astype(str).tolist()
           if "kind_alvo" in sub.columns else ["sem_linha"] * len(sub))

    def _public(v: dict) -> dict:
        return {
            "n": int(v["n"]),
            "mfe_p50": round(float(v["mfe"]), 4),
            "mae_p50": round(float(v["mae"]), 4),
        }

    def _fit_node(idxs: list[int], parent: dict | None) -> dict:
        n = len(idxs)
        q_mfe = float(pd.Series(mfe_arr[idxs]).quantile(0.5))
        q_mae = float(pd.Series(mae_arr[idxs]).quantile(0.5))
        if parent is None:
            return {"n": n, "mfe": q_mfe, "mae": q_mae}
        mfe = (n * q_mfe + k_prior * parent["mfe"]) / (n + k_prior)
        mae = (n * q_mae + k_prior * parent["mae"]) / (n + k_prior)
        return {"n": n, "mfe": mfe, "mae": mae}

    root_idx = list(range(len(sub)))
    internal: dict[tuple, dict] = {(): _fit_node(root_idx, None)}
    out: dict[tuple, dict] = {(): _public(internal[()])}

    levels = [
        (list(zip(dirs, cbs)), lambda k: [()]),
        (list(zip(dirs, cbs, abs_)), lambda k: [k[:2], ()]),
        (list(zip(dirs, cbs, abs_, kas)), lambda k: [k[:3], k[:2], ()]),
    ]
    for keys, anc_fn in levels:
        groups: dict[tuple, list[int]] = {}
        for pos, k in enumerate(keys):
            groups.setdefault(k, []).append(pos)
        for key in sorted(groups.keys()):
            idxs = groups[key]
            if len(idxs) < min_n:
                continue
            parent = None
            for anc in anc_fn(key):
                if anc in internal:
                    parent = internal[anc]
                    break
            internal[key] = _fit_node(idxs, parent)
            out[key] = _public(internal[key])
    return out


def format_cond_table_literal(table: dict) -> str:
    """Serializa `table` como atribuição Python determinística e exata."""
    header = "EXIT_COND_TABLE: dict[tuple, dict[str, float | int]] = "
    if not table:
        return header + "{}\n"
    lines = [header + "{"]
    for key in sorted(table.keys()):
        row = table[key]
        lines.append(
            f"    {key!r}: {{'n': {int(row['n'])}, "
            f"'mfe_p50': {float(row['mfe_p50'])!r}, "
            f"'mae_p50': {float(row['mae_p50'])!r}}},"
        )
    lines.append("}")
    return "\n".join(lines) + "\n"


def _main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Confere EXIT_TABLE e EXIT_COND_TABLE embutidas contra os dados")
    ap.add_argument("--check", nargs="+", required=False,
                    metavar="CSV", help="CSVs do diag_leg_study (tabela D37)")
    ap.add_argument("--check-cond", action="store_true",
                    help="regera a tabela condicional de saída (--entries/--m15)")
    ap.add_argument("--entries", default=None,
                    help="CSV de r1_entry_study (ex.: r1_entries_20261228.csv)")
    ap.add_argument("--m15", default=None,
                    help="CSV M15 usado na geração das entradas (p/ labels)")
    args = ap.parse_args(argv)
    if not args.check and not args.check_cond:
        ap.error("informe --check e/ou --check-cond")

    rc = 0
    if args.check:
        rebuilt = build_table(args.check)
        if rebuilt == EXIT_TABLE:
            print(f"OK: {len(rebuilt)} células batem com os CSVs")
        else:
            print("DIVERGÊNCIA entre EXIT_TABLE e os CSVs:", file=sys.stderr)
            for key in sorted(set(rebuilt) | set(EXIT_TABLE)):
                a, b = EXIT_TABLE.get(key), rebuilt.get(key)
                if a != b:
                    print(f"  {key}: embutida={a} csv={b}", file=sys.stderr)
            rc = 1

    if args.check_cond:
        if not args.entries or not args.m15:
            ap.error("--check-cond exige --entries e --m15")
        import pandas as pd

        from VisionMap.python.exit_table_model import attach_exit_labels
        from VisionMap.python.zone_walker import _load_ohlcv

        m15 = _load_ohlcv(args.m15)
        df = pd.read_csv(args.entries)
        labeled = attach_exit_labels(df, m15)
        rebuilt_c = build_cond_table(labeled)
        if rebuilt_c == EXIT_COND_TABLE:
            print(f"OK: {len(rebuilt_c)} células condicionais batem com {args.entries}")
        else:
            print("DIVERGÊNCIA entre EXIT_COND_TABLE e o dataset de entradas:",
                  file=sys.stderr)
            for key in sorted(set(rebuilt_c) | set(EXIT_COND_TABLE)):
                a, b = EXIT_COND_TABLE.get(key), rebuilt_c.get(key)
                if a != b:
                    print(f"  {key}: embutida={a} csv={b}", file=sys.stderr)
            rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(_main())
