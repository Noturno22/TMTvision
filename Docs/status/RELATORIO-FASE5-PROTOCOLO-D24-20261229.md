# Fase 5 — Validação e promoção (protocolo D24) · 2026-12-29

> **Veredito:** `NAO_PROMOVER` — nenhum candidato das Fases 2/3/4 passou os
> critérios D24 contra a receita ativa re-medida. **`DEFAULT_*` inalterados**,
> **`VisionMap/DECISIONS.md` intacto (D54 é o último veredito)**, nada commitado.
> Protocolo: `Docs/status/PLANO-APRENDIZADO-DIRECAO-SAIDA-R1-20261228.md`
> (§Fase 5) + `VisionMap/DECISIONS.md` D24.

## 1. Registro honesto das Fases 2/3/4 (sem afrouxar critério)

| Fase | Hipótese | Resultado | Ação |
|---|---|---|---|
| 2 | Trocar saída `hmin/p50` por 4 alvos × 3 stops (first-touch 96, spread 0,20) | **NENHUMA** variante passa `netR + PF + DD` sem reduzir `n` em ≥2 janelas; melhor geral `min/linha` 273,98R vs 257,38R piora DD nas 2 (78,3 vs 68,9; 34,8 vs 32,6); "outra diagonal" instável (vence Janela1 131,86 vs 63,28, perde Janela2 140,04 vs 194,10 = −28%) | não promover. `Docs/status/ANALISE-SAIDA-PROXIMA-DIAGONAL-20261228.md` |
| 3 | Classificador causal de direção (LightGBM, embargo 97 em `bar_index`) | **`INSUFICIENTE`**: 0 barras contestadas por construção de `_reaction`; AUC OOF 0,5705 mas decis não monotônicos e filtro `p≥0,5` negativo (−7,14R ind. / −11,54R `max_open=1`) | não integrar. `Docs/status/RELATORIO-DIRECAO-FASE3-20261228.md` |
| 4 | Tabela condicional de saída `(direcao, conf_band, angle_band, kind_alvo)` com backoff + shrinkage | **`nao_promover`** (`chosen=None`, `promote_default=False`): 10 folds OOF `2026-03..2026-12`, embargo ≥97, spread 0,20, piso 6,0, 5 mapas × 4 braços; nenhum braço passa os 4 critérios nos 3 recortes (C1/C3 perdem ~36% do `n`; C2 piora DD 51,98 vs 38,44 na Janela A; fallback 77,9%/95,4%; todos FRÁGIL 1-trade) | não promover. `Docs/status/RELATORIO-TABELA-SAIDA-FASE4-20261228.md` |

Consequência D24: **não há braço candidato** a submeter a sweep/promoção. A
tabela `EXIT_COND_TABLE` (25 células full-sample) permanece embutida em
`diag_exit.py` apenas como referência / `--check-cond`; **nunca** é usada no
OOS nem promovida a default.

## 2. Re-medida da receita ativa (mesmo harness, spread 0,20, `same_dataset`)

Comando:
```
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.backtest_compare ^
  --m15 dataset/XAUUSD_M15.csv --h1 dataset/XAUUSD_H1.csv --m5 dataset/XAUUSD_M5.csv ^
  --zonemap VisionMap/python/zones/zonemap_ref.json --spread 0.20 --min-risk-usd 6.0 ^
  --no-model --no-overlay --report Docs/status/BACKTEST-FASE5-RECEITA-ATIVA-20261229.md
```

Configuração congelada ativa: `DEFAULT_HEUR_GATES=(ma_cross, ltf)` (D36),
`--exit hmin --exit-variant p50` (D38), piso causal `min_risk_usd=6.0`
(D50/D51), `max_open=1`, spread `0.20` na entrada.

| Métrica (B-heurística, líquida) | Valor |
|---|---:|
| Trades / sinais | 137 / 253 |
| Win rate | 40,88% |
| Profit factor (R) | 1,50 |
| Total R (líquido / bruto / custos) | +41,06 / +44,09 / −3,04 |
| Expectativa (R/trade) | +0,30 |
| Max drawdown (R) | 13,04 |
| Dias+ / dias | 14 / 19 (73,7%) |

Fonte: `Docs/status/BACKTEST-FASE5-RECEITA-ATIVA-20261229.{md,json}`.
`A_fixo` = 0 trades; `B_teto_oracle` (look-ahead por construção, **nunca**
sistema final) = 127 trades / PF 1,46 / +35,88R.

### OOS por ano/mês e metades (entradas, `r_net`)

| Recorte | n | netR (R) | PF | Win% |
|---|---:|---:|---:|---:|
| 2026 (único ano com trades) | 137 | +41,06 | 1,498 | 40,9% |
| 2026-11 | 22 | +17,47 | 2,425 | 45,5% |
| 2026-12 | 115 | +23,59 | 1,336 | 40,0% |
| H1 `<= 2026-12-07 14:45` | 69 | +30,69 | 1,770 | 43,5% |
| H2 `> 2026-12-07 14:45` | 68 | +10,37 | 1,243 | 38,2% |

**Limitação honesta:** `zonemap_ref.json` cobre `2025-11-25 → 2025-12-20`
(time_range do mapa desenhado) e todas as entradas caem em nov/dez/2026 —
**não há OOS multi-anual nesta re-medida**: é a mesma janela do mapa, com
degradação visível entre metades (+30,69R → +10,37R; PF 1,77 → 1,24). O OOS
real com múltiplos mapas/folds está no relatório da Fase 4 (10 folds
`2026-03..2026-12`, B0_hmin n833 / +155,39R / PF 1,264 / DD 38,44R), que
também não promoveu nenhum braço.

### No-lookahead

Features e sinais da R1 usam só barras `≤ i`, `zones_at(i)` e gates
`ma_cross`/`ltf` causais (barra M5 fechada mapeada só por fechamento);
labels de 40 barras e `B_teto_oracle` são usados apenas como teto diagnóstico.
Suíte completa: **`.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q` → 490 passed**
(133,44 s), incluindo os testes de no-lookahead e de paridade
`signal_r1 ↔ gen_mode_heuristic`.

## 3. Critério D24 e estado do `ai_drift` (D54)

- **Ganho marginal claro** (`netR ↑` + `PF ↑` + `DD ↓` sem queda de `n`):
  **nenhum** candidato das Fases 2/3/4 o satisfaz → nenhum veredito novo em
  `DECISIONS.md`, nenhuma promoção em `DEFAULT_EXIT_MODE` /
  `DEFAULT_EXIT_VARIANT` / `DEFAULT_HEUR_GATES`.
- **D54 (`ai_drift` aceito provisoriamente):** critério 1 de reabertura
  (receita v3+ que passe `promotion_check same_dataset` no dado fresco)
  **NÃO satisfeito**; critério 2 (hit_rate ≥ piso na janela rolante do EA
  vivo) segue **congelado** enquanto `MQL5/**` está pausada. Não mascarar.
- **Probe `/ai/guard`:** API `:8000` sem listener no momento desta re-medida
  (0 processos python; PIDs 3600/1016 da pausa não estão mais rodando — não
  foram mortos nesta sessão). Sem impacto na Fase 5 (backtest offline).

## 4. Entrega visual da Fase 4 (pedido 09:22, concluída em disco)

`VisionMap/output/fase4_*_20261229.png` (8 PNGs, gerados às 09:54–10:00 por
`%TEMP%\opencode\plot_fase4_report.py`): `fase4_tabela_saida_PAINEL`,
`fase4_diagonais_quadrante_D55`, 4 `fase4_overlay_mapa_*` e 2
`fase4_velas_traces_*`, além de `fase4_overlays/`. Conteúdo do painel de
relação diagonais × quadrante D55: o quadrante D55 decide **direção de
entrada** em toques de diagonal (LTA/LTB × lado de chegada), camada distinta
da tabela de saída da Fase 4; nas diagonais da Fase 4, `kind_alvo` é só
etiqueta da linha-alvo (≈72% dos labels são horizontais) e a Fase 4
`nao_promover` não valida nem reprova o quadrante D55.

## 5. Estado final / retomada

- **Nada commitado** (commit só com PEDIDO explícito do usuário, §3/§4).
- `VisionMap/DECISIONS.md` intacto (D54); defaults `hmin`/`p50`,
  `DEFAULT_HEUR_GATES` e `EXIT_TABLE` intactos; `live_features.py` não editado
  nesta Fase 5 (`M` pre-existente, sujo alheio intacto).
- Arquivos novos desta Fase 5:
  `Docs/status/BACKTEST-FASE5-RECEITA-ATIVA-20261229.{md,json}`,
  `Docs/status/RELATORIO-FASE5-PROTOCOLO-D24-20261229.md` (este).
- Próximo passo só mediante direção do usuário: (a) registrar veredito novo em
  `DECISIONS.md` (D55+) exige teste causal com ganho marginal sob protocolo
  D24; (b) wiring/HFT/MQL5 seguem pausados; (c) stage seletivo + commit
  `[VISIONMAP]` sob PEDIDO.
