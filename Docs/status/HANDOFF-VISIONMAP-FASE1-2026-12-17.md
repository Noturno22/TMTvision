# HANDOFF — VisionMap Fase 1 (2026-12-17)

> Para continuar em outra sessão. Estado real, decisões tomadas, próximos passos.
> Suite: **35 passed** (~30s) com `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q`

## O que foi feito nesta sessão

### Etapa 1 — baseline + performance
- Bug corrigido: `ZoneMapSource` comparava `time_range` ("...Z" aware) × barras
  naive → `TypeError`. Fix: `_naive_ts()` em `zone_sources.py` (remove tz SEM
  converter, dígitos intactos). Regressão em `tests/test_zone_sources.py`.
- Otimizações (15,6s → 5,9s p/ 480 barras; 12m passou de 15,7→~6 min):
  - `resolve_label` aceita tupla `(closes, highs, lows)` (matou 58k `df[col]/s`)
  - `touch_stats`: janela 50 derivada da de 200 (1ª `prices_at` só)
  - `touch_fractions`: `prices_at` vetorial 1× por zona (não 1×/toque)
  - walker: `bar_features`+`confluence` calculados 1×/barra (não por zona)
- Flag `--since` no walker (H1 mantido integral p/ warmup do bias).

### Etapa 2 — dataset 12 meses (GATE PASSOU)
- `VisionMap/python/datasets/zone_dataset_20261217.csv` — **207.616 linhas**,
  2025-12-15→2026-12-15 (gitignored) + `dataset_manifest.json`.
- Gate inicial FALHOU (N=20: NONE 88,9% / BREAK 3,3%). Sondagens → decisão:
  - **`N_LABEL_BARS = 40`** (labels.py) + **`MAX_DIST_ATR = 6.0`** (zone_walker)
    — só emite zona ≤6·ATR do preço (acionável). Resultado:
    **REJECT 36,7% · BREAK 16,2% · NONE 47,1%** ✓ (tudo 5–80%).
  - Manifest grava `n_label_bars`, `max_dist_atr`, `source_counts`.

### Etapa 3 — testes
- Novos: `tests/test_features.py` (dist_atr/dir_to_zone, touch_count conhecido,
  session, in_range, h1_bias, manifest) + `tests/test_zone_sources.py`.
- **35 passed**. Nota: spec §9 "zona acima → dist_atr > 0" contradiz fórmula
  §4.1 `(price−zone)/atr` — implementação segue a fórmula (zona acima → <0).

### Etapa 4 — backtest comparativo
- `VisionMap/python/backtest_compare.py` → relatório
  `Docs/status/BACKTEST-COMPARE-20261217.md` + `.json`.
- **Resultado atual (Modo A SEM gate de confluência — fiel ao Gann real):**

| | A fixo | B-teto (oracle) | B-heurística |
|---|---|---|---|
| trades | 1496 | 2134 | 2978 |
| WR | 32,0% | 41,7% | 30,1% |
| PF | 1,00 | 1,61 | 0,99 |
| Total R | -1,69 | **+764** | -27,14 |
| exp/trade | -0,00 | 0,36 | -0,01 |

- **Critério §7 (B-heur ≥ A) ainda NÃO passou.** Sweep 1 (9 variantes só com
  dist/touch/bias/ema): PF 1,00–1,05, nada vence. Acho: falta CONFIRMAÇÃO
  (a regra A exige vela de reaction; heurística entra só por proximidade).
- A confluência ≥2 NÃO é regra do Gann (Gann só soma `3+min(2,Conf)` na
  confiança; gate ≥2 é do BOOM) → `--min-confluence` default = 0.

### Desacoplamento (D15 — pedido do usuário: NENHUM vínculo c/ estratégia antiga)
- Novo `VisionMap/python/market_data.py`: `atr`, `ema`, `bias_direction`
  (réplica SMA21/210), `load_mt5_csv` — vendiados.
- Novo `VisionMap/python/ref_levels.py`: REF_LEVELS (26 níveis) copiados.
- Imports removidos: `strategies.*`, `backtesting.*`, `tests.test_gann_map`
  em feature_builder, labels, backtest_compare, zone_walker, conftest,
  zone_extractor, prototype_zone_extractor, sweep_heuristic.
- `reaction()` embutido em `backtest_compare._reaction` (8 linhas, sem import).

## PRÓXIMOS PASSOS (ordem)

1. **Fechar o critério §7** — `VisionMap/python/sweep_heuristic.py` já está
   salvo no repo (sweep 2: variantes COM confirmação `_reaction` + A com
   min_confluence 0/1/2). Rodar:
   `.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.sweep_heuristic`
   - Se alguma variante "R*" vence A → aplicar em `gen_mode_heuristic` e
     regenerar relatório (`python -m VisionMap.python.backtest_compare --since 2025-12-15`)
   - Se nada vencer → registrar em DECISIONS: heurística simples não captura
     o teto (oracle +764R prova que há sinal) → **justifica o modelo Fase 2**;
     ajustar critério do PLAN-MASTER com essa evidência.
2. **Auditoria manual de 20 amostras** (Etapa 5, não feita): sortear 20 linhas
   do CSV, conferir features+label à mão. Sugerido: script rápido lendo o CSV.
3. **Atualizar docs** (Etapa 6, parcial):
   - `DECISIONS.md`: registrar D13 (convenções features), D14 (filtro 6·ATR),
     D15 (autocontenção), D7 ajustado (N=40), D6 resolvido (ambos os sources
     entram, `source_counts` no manifest).
   - `PLAN-MASTER.md`: header ainda diz "Fase 1 não iniciada" → atualizar;
     marcar checkboxes com evidência.
   - `fase1-walker-features.md` §9: corrigir linha do `test_dist_atr_signal`.
4. **Commit** — nada commitado ainda nesta sessão (arquivos novos: backtest_compare,
   sweep_heuristic, market_data, ref_levels, tests novos, relatório em Docs/status,
   + edits em zone_walker/feature_builder/labels/zone_sources/conftest/
   zone_extractor/prototype). Cuidado: o git status tem MUITAS mudanças
   pré-existentes não relacionadas (TMT deletado, engines MQL5 etc.) —
   stagear SÓ VisionMap/ + Docs/status/BACKTEST-COMPARE-*.

## Comandos úteis

```powershell
# testes
.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q
# dataset (12 meses)
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.zone_walker --since 2025-12-15
# backtest comparativo
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.backtest_compare --since 2025-12-15
# sweep da heurística (pendente)
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.sweep_heuristic
```

## Parâmetros congelados (Fase 1)

- `N_LABEL_BARS=40`, `TOL_ATR_MULT=0.25`, `BREAK/REJECT_ATR_MULT=0.5`
- `MAX_DIST_ATR=6.0`, `DEFAULT_WARMUP=850`
- Backtest: `SL=0.5·ATR`, `MIN_RR=1.5`, `MAX_HOLD=96 barras`, 1 posição/vez
- Período: 2025-12-15 → 2026-12-15 (12 meses M15)
