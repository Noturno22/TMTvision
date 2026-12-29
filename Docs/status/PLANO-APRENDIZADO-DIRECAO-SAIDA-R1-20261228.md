# PLANO — Aprender direção e saída ideal na R1 (escala MFE/MAE → alvo/stop/RR) — 2026-12-28

> Stream A (CEO/opencode). Pedido do usuário (2026-12-28): transformar a
> distribuição MFE/MAE em **alvo/stop/RR no sinal R1** com escala de
> episódios, e fazer a IA **aprender sozinha a direção e a saída ideal**
> — hipótese a testar: **a saída ideal costuma ser outra diagonal**.
> **Só plano (§4.1 AGENTS.md): nenhum código alterado, nenhum veredito novo
> em `DECISIONS.md`, nada commitado.** Veredito entra só depois de sweep /
> backtest (protocolo D24).

## 0. Esclarecimento: "modelo bloqueado?"

- `GET /ai/guard` devolve `blocked=true` por `ai_drift` (hit_rate 0,59 < piso
  0,7363 na janela `resolved[-100:]`, idade ~10d) — **não é kill-switch**:
  `/score` nunca emite `ai_drift`, logo o EA não bloqueia trading por causa
  disso (`DECISIONS.md` D54, auditoria de consumidores).
- Causa raiz: (1) v3 do classificador zona→label foi **genuinamente pior**
  que v2 no dataset fresco (acc 0,7205→0,7082, F1 0,6789→0,6517, gate
  interno falhou em 2 folds), então não há via de promoção; (2) a janela de
  100 decisões está **congelada** em 17/12 (sem EA vivo gerando/resolvendo
  linhas novas), então o hit_rate não se move.
- Consequência para este plano: "aprender sozinha" exige **nova receita**
  (direção + saída) que passe `promotion_check same_dataset` no dado fresco
  (critério 1 de reabertura da D54), e **EA vivo** para o critério 2.
  Manter `blocked=true` honesto — **não** afrouxar piso/janela (D54).

## 1. Estado atual (base sobre a qual o plano se apoia)

| Peça | Hoje | Limite para o pedido |
|---|---|---|
| `signal_r1.heuristic_signal_at` | lado = `d=(close-lv)/ATR` + `_reaction`; prioridade por `touch_stats` + `conf_score` (`diag_confluence`); gates `ma_cross ∧ ltf` (D36) | direção é heurística de lado, não aprendida; `label` (REJECT/BREAK, janela 40 barras) **não** pode entrar na decisão (lookahead) |
| `diag_exit.EXIT_TABLE` | quantis MFE/MAE 40 barras de **n=620** por `(direção, banda conf)`; `p50` default | população (toques) ≠ entradas R1; MFE = excursão máxima (não atingível antes do stop); só 4 células, `high` fora (`n=7`) |
| `backtest_compare._make_signal` | `EXIT_MODES={linha,dist,hmin,hdist,scale}`, default `hmin/p50`; `SL_ATR_MULT=0.5`, `MIN_RR=1.5`, `MAX_HOLD_BARS=96`; `_tp_beyond` = 1ª linha **de qualquer tipo** além de `MIN_RR*risk` | não distingue diagonal de horizontal; alvo dist em ATR ignora a próxima linha; alvo longo reduz n de trades (`max_open=1`: 133→76 no D37) |
| `diag_leg_study` | walk 96 (`WALK_BARS`), `outcome_96` first-touch, `angle_deg`/`price_rising`/`ratio`, `tt_target_bars`/`tt_stop_bars` | ainda não registra **geometria da próxima diagonal/horizontal** no instante do toque |
| Classificador v2 (`/ai/score`, D35) | 25 features → label de 40 barras; usado só como gate da zona do sinal R1 | não decide direção nem alvo/stop |
| Evidência de inclinação (620 episódios) | `along-slope` **rejeitado** (16,9% vs 33,9% quebra); `|angle|` monotônico em win (59,7→69,8→86,7%); heterogeneidade por diagonal (D2 ruim, D10/D3 fortes) | inclinação serve como **feature de confiança**, nunca como override fixo de direção (D41) |
| Baseline a bater | R1 `hmin/p50` + `ma_cross,ltf`, sem custos: 137 trades, WR 40,9%, PF 1,55, +44,09R, maxDD 12,45R; diagonais 39t/46,2%/PF 1,86 (+17,80R) | re-medir **com spread 0,20** antes de qualquer conclusão |

Referências: `Docs/status/ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md` §4/§7,
`Docs/status/ANALISE-INCLINACAO-PERNAS-20261220.md` §1-§4/§9,
`Docs/status/HANDOFF-TOUCH-AUDIT-GRANDE-M15-20261225.md` §2/§8.11,
`Docs/status/BACKTEST-R1-DIAGONAIS-HORIZONTAIS-20261227.md`,
`VisionMap/python/{signal_r1,diag_exit,diag_leg_study,backtest_compare}.py`.

## 2. Hipótese central ("a saída ideal é outra diagonal") — como provar antes de codar

Hipótese: no toque de uma diagonal, o movimento esperado termina na
**próxima diagonal do leque** (não numa distância fixa em ATR nem na
horizontal mais próxima), com stop curto na própria linha/diagonal adjacente.

Teste offline (Fase 2) sobre o catálogo escalado, **mesma população**,
comparando alvos candidatos com `first-touch` em 96 barras e custo 0,20:

1. `p50` MFE em ATR (atual `diag_exit`);
2. 1ª linha de qualquer `kind` além de `MIN_RR*risk` (atual `_tp_beyond`);
3. **1ª diagonal** além de `MIN_RR*risk` (hipótese);
4. `min(1ª diagonal, p50 MFE)` com guarda `MIN_RR`.

E stops: `SL_ATR_MULT` de linha (atual, ~0,5–1,5 ATR) × `mae_p50` ×
`min(linha, mae_p50)`. Métricas: `outcome_96` (target/stop/both/timeout),
barras até first-touch, `ret_atr` e netR após spread. **Critério de aceite:**
a variante vence o baseline atual em netR **e** PF **e** drawdown, sem
reduzir o número de entradas por hold longo, em >=2 janelas/out-of-sample.

## 3. Fases (ordem obrigatória — análise → dados → experimento → código → veredito)

### Fase 1 — Escala de episódios (dados, sem mudar regra de produção)
1. Merge read-only MT5 até 24/12 (dataset canônico fecha 20/12; `merge_mt5.py`
   existente) — canônicos intactos.
2. `touch_audit` + `diag_leg_study` (horizonte 40, `WALK_BARS=96`) sobre a
   janela inteira do M15 (**~33,7k barras**, 2025-07-18 → 2026-12-24) ×
   todas as fontes de zonas válidas (`zonemap_ref`, `bigmap`, `big_view`,
   `minmap_m15big`, `zonemap_auto_*` da fase5), e XAUUSD M5/M30/H1 +
   EURUSD quando houver mapa calibrado.
3. Estender o CSV do estudo (colunas **aditivas**, causal na barra `i`):
   - `next_diag_id`, `next_diag_dist_atr`, `next_diag_price_at_i`,
     `next_horiz_dist_atr` (próxima diagonal/horizontal à frente de `entry`,
     calculada com `zones_at(i)` — sem pivô futuro);
   - `angle_deg`, `price_rising`, `ratio`, `dist_entry_atr`, `conf_score`,
     `rsi_ok/fvd_ok/poc_ok/sweep_ok`, `touch_count_50/200`,
     `bars_since_touch`, `ma_cross`, `ltf`.
4. **Gerar também o dataset na população real de entradas R1** (sinais de
   `gen_mode_heuristic` + gates D36), não só toques de diagonal: corrige o
   gap documentado em `ANALISE-DIAGONAIS` §7.3 ("toques ≈ mas ≠ entradas R1").
5. Meta de amostra: **>= ~500 episódios por célula de decisão**
   (direção × banda conf × faixa `|angle|`), não só no agregado; tudo com
   `TREINO:` em `dica.txt` antes de rodar (>10 min).

### Fase 2 — Experimento da saída ("outra diagonal") — ainda sem tocar no default
- Rodar a comparação §2 e uma **tabela condicional escalada**:
  `(direção, banda conf, faixa |angle|, kind do alvo)` com `MIN_N` e
  shrinkage para células raras; alvo = quantil do MFE **first-touch 96**
  condicionado a não ter tocado stop antes (corrige viés de excursão máxima);
  stop = `min(SL de linha, mae_p50)` ou o que vencer no experimento.
- Saída = relatório `Docs/status/ANALISE-SAIDA-PROXIMA-DIAGONAL-<data>.md`
  com números por célula e a recomendação honesta (inclusive "não venceu").

### Fase 3 — Aprender DIREÇÃO (modelo causal, sem lookahead)
- Problema: hoje o lado vem da geometria + `_reaction`; o classificador v2
  prevê `label` de 40 barras (futuro) e só serve de gate de zona (D35).
- Nova receita candidata: **classificador binário de direção** com features
  **estritamente causais na barra `i`** (§Fase 1.3), target =
  `sign(first-touch ret com a saída calibrada da Fase 2)` ou
  `target antes do stop` (nunca `label` nem retorno futuro de janela de label).
- Baselines a bater, no **mesmo dataset e mesmos folds temporais**
  (walk-forward mensal, `promotion_check same_dataset`, spread 0,20):
  (a) lado+lado da linha atual; (b) `|angle|` como confiança; (c) v2 atual.
- Integração prevista (só se passar): `signal_r1` recebe scores de direção
  opcionais e escolhe entre os candidatos `below`/`above` por
  `P(direção correta) × RR esperado`, mantendo paridade
  `signal_r1 ↔ gen_mode_heuristic` (`tests/test_signal_r1.py`) e
  `gates` AND sem trocar lado. `/ai/score` segue servindo o gate de zona D35.

### Fase 4 — Aprender SAÍDA IDEAL (tabela/modelo de quantis condicionais)
- Substituir `EXIT_TABLE` estática de 620 episódios/40 barras pela tabela
  escalada da Fase 2 (`diag_exit.build_table` regenerável com `--check`),
  chave causal (sem `label`, sem dados futuros), com `MIN_N` e fallback para
  saída de linha em células sem amostra.
- `RR = target_atr / stop_atr`, guarda `MIN_RR=1.5`, `MAX_HOLD_BARS=96`,
  e penalidade explícita de hold longo (`max_open=1`).
- Se a hipótese "outra diagonal" vencer: novo `exit_mode="diag"` (TP = 1ª
  diagonal à frente, SL = linha/diagonal adjacente) ou extensão de `hmin`
  restringindo `_tp_beyond` a `kind=="diagonal"`; teste de paridade e
  negativo (sem diagonal à frente → fallback de linha).

### Fase 5 — Validação e promoção (protocolo D24)
1. `sweep_gates` + `backtest_compare` com spread 0,20 contra o baseline
   re-medido; **out-of-sample** por ano/mês (não só in-sample) e checagem de
   no-lookahead (features só até `i`, zonas válidas em `i`).
2. Só com ganho marginal claro em netR + PF + DD (e sem queda de n):
   registrar **veredito novo** em `VisionMap/DECISIONS.md` (append-only,
   próximo número livre, reler o FIM antes) e promover em
   `DEFAULT_EXIT_MODE` / `DEFAULT_HEUR_GATES` se aplicável.
3. Desbloqueio do `ai_drift` (D54): uma receita v3+ que passe
   `promotion_check same_dataset` no dado fresco satisfaz o **critério 1**;
   o critério 2 (hit_rate ≥ piso na janela rolante) depende de EA vivo —
   enquanto MQL5 estiver pausada, documentar como congelado, não mascarar.

### Fase 6 — Wiring, testes e documentação (após vereditos)
- Arquivos previstos: `diag_leg_study.py`, `diag_exit.py`,
  `backtest_compare.py`, `signal_r1.py`, `live_features.py`,
  `sweep_gates.py`, `PythonAI/api/routes/zonemap.py` (/touches expõe o
  alvo/tipo de saída), novos `VisionMap/python/{direction_model,exit_study}.py`
  se a receita exigir; testes positivos **e** negativos por behavior novo.
- Suítes: `pytest VisionMap/python/tests -q`, `pytest PythonAI/tests -q`,
  `cd Dashboard; npm run build` (quando tocar na UI). Stage seletivo,
  nunca `git add -A`; sujo alheio intacto; commit só com pedido.

## 4. Riscos e critérios de aceite (resumo)

| Risco | Mitigação / critério |
|---|---|
| Lookahead (`label` 40b, MFE pós-stop, pivô futuro) | só features da barra `i`; `zones_at(i)`; `first-touch` antes do stop; teste de no-lookahead |
| População toques ≠ entradas R1 | escala + calibração também sobre sinais R1 reais + gates |
| Sobreajuste (muitas células / sweeps) | `MIN_N`, shrinkage, splits temporais, promoção só com ganho marginal em custo real |
| Alvo longo trava `max_open=1` | comparar netR **e** hold/n de trades; preferir `hmin`/`scale` quando empatar |
| Janela de drift congelada / sem EA vivo | explicitar no handoff; não afrouxar piso (D54); critério 1 de reabertura via nova receita |
| Alienação do git (working tree sujo de outras sessões) | `sync.ps1` antes de começar e antes de commitar; stage só dos arquivos da stream |

## 5. Ordem de execução na retomada («minha vez»)

1. `.\sync.ps1` + `git status` (sujo alheio intacto) + anúncio `STREAM A`.
2. **Fase 1** (dados/escala, com `TREINO:` no `dica.txt`).
3. **Fase 2** (provar ou refutar "outra diagonal") → documento de análise.
4. **Fase 3/4** (direção + saída causais) → **Fase 5** (sweep/backtest/D24).
5. **Fase 6** só depois de veredito gravado em `DECISIONS.md` e pedido de commit.
