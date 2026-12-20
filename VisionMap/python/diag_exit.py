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
"""
from __future__ import annotations

import argparse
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


def _main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Confere EXIT_TABLE embutida contra os CSVs do estudo")
    ap.add_argument("--check", nargs="+", required=True,
                    metavar="CSV", help="CSVs do diag_leg_study")
    args = ap.parse_args(argv)
    rebuilt = build_table(args.check)
    if rebuilt == EXIT_TABLE:
        print(f"OK: {len(rebuilt)} células batem com os CSVs")
        return 0
    print("DIVERGÊNCIA entre EXIT_TABLE e os CSVs:", file=sys.stderr)
    for key in sorted(set(rebuilt) | set(EXIT_TABLE)):
        a, b = EXIT_TABLE.get(key), rebuilt.get(key)
        if a != b:
            print(f"  {key}: embutida={a} csv={b}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(_main())
