# ANALISE §4.1 — Fase 3: modelo causal de DIREÇÃO (antes do código)

> Stream A (CEO/opencode) — 2026-12-28. Análise pré-código exigida por
> `AGENTS.md` §4.1 e `PLANO-APRENDIZADO-DIRECAO-SAIDA-R1-20261228.md` §Fase 3.
> **Só análise: nenhum código alterado/criado ainda, nenhum veredito em
> `DECISIONS.md` (D54 segue último).** Contexto: Fase 2 concluída em
> `Docs/status/ANALISE-SAIDA-PROXIMA-DIAGONAL-20261228.md` (nenhuma variante
> de saída promovida — a saída de produção `hmin/p50` continua a régua).

## 1. Problema

Hoje o **lado** (buy/sell) da R1 vem da geometria: `d=(close−lv)/ATR` escolhe
o lado (prioridade `below`/buy) e `_reaction` confirma a vela
(`signal_r1.heuristic_signal_at` / `gen_mode_heuristic`). Não há probabilidade
aprendida de o lado estar certo. A Fase 3 quer um **classificador binário
causal** que estime `P(direção correta)` por candidato e, no futuro (Fase 5,
só se passar), permita escolher entre os candidatos `below`/`above` por
`P(direção correta) × RR esperado` **sem trocar os gates AND (D36)** e sem
quebrar a paridade `signal_r1 ↔ gen_mode_heuristic`.

Restrições do plano (congeladas): features **estritamente causais na barra
`i`**; target nunca `label` (REJECT/BREAK de 40 barras, futuro — D35 segue
só como gate de zona); walk-forward mensal + `promotion_check same_dataset`;
baselines (a) lado da linha atual, (b) `|angle|` como confiança, (c) v2 atual.

## 2. Alternativas de dataset (decisão principal)

| # | População | Prós | Contras |
|---|---|---|---|
| **A** | Só os vencedores R1 (1586 linhas de `r1_entries_20261228.csv`) | Já existe; 0 custo de geração | **Só o lado escolhido pela regra** → não treina escolha below/above; inferência no outro lado é off-distribution; viés de seleção da própria regra geométrica |
| **B — ESCOLHIDA** | **Todos os candidatos elegíveis** (melhor candidato por lado por barra, pós-filtro R1 + reação + gates + piso) | É exatamente o que a integração pontua (`P×RR` entre below/above); treina os dois lados; vencedores R1 são subconjunto (`is_rule_pick`) → A é derivável de B; distribuição = de deployment | Precisa gerador novo (estender `r1_entry_study`, ~90% do código de features reaproveitado) |
| **C** | 1 linha por barra, label = qual lado atingiu alvo primeiro (2–3 classes) | "Direção" pura | Exige codificar features dos 2 lados lado-a-lado; empata com janelas independentes (os dois lados podem "vencer" em 96 barras); mais frágil para `P(direção correta)×RR` |

**Decisão: B.** Motivo: a integração prevista no plano pontua candidatos
individuais; treinar só no vencedor (A) nunca ensina o contrafactual.

## 3. Definição operacional (congelada antes de codar)

1. **Candidato elegível por barra `i` e lado `s`** (espelho exato de
   `gen_mode_heuristic`, para que `is_rule_pick` seja honesto):
   - melhor candidato do lado `s` = `max/min` por `(conf, d)` (mesmo
     tie-break da regra; **um por lado por barra**, máx. 2 linhas/barra);
   - filtros de candidato: `|d| ≤ HEUR_MAX_DIST_ATR`, horizontal exige
     toque recente (`touch_count_50 ≥ 1 ∧ bars_since_touch ≤ 12`),
     diagonal não (regra atual);
   - `_reaction` do lado `s` passa (sem reação não há sinal possível);
   - `gates D36` avaliados **na direção do candidato** (`apply_gates`) e
     piso `filter_min_risk` (6.0) → colunas `gates_ok`/`min_risk_ok`;
     **população de treino = `eligible = gates_ok ∧ min_risk_ok`**;
   - `is_rule_pick` = o candidato que `gen_mode_heuristic` escolheria
     (below-first; gates aplicados só no final, como na regra).
2. **Label** (plano: "target antes do stop"): `y = 1` se o first-touch 96
   com a **saída de produção do candidato** (`_make_signal` hmin/p50 — a
   Fase 2 não promoveu nada, então a régua continua a atual) terminar em
   `target`, `0` se `stop`. **Timeout/censurados são EXCLUÍDOS** do treino e
   da avaliação de classificação (mantidos no CSV com `outcome_96` para
   métricas de pick que usam `r_net` com timeout no close). Empate
   intra-barra = SL primeiro (idem `simulate`/`exit_study`).
3. **Features (allowlist — causais, barra `i`):** `zone_kind`, `direcao`,
   `conf_score`, `rsi_ok/fvd_ok/poc_ok/sweep_ok`, `touch_count_50/200`,
   `bars_since_touch`, `angle_deg`, `price_rising`, `ratio`,
   `dist_entry_atr`, `next_diag_dist_atr`, `next_horiz_dist_atr`,
   `tgt_p50_atr`, `stp_p50_atr`, `stp_linha_atr`, `stp_min_atr`, `rr`,
   `atr14` + derivadas de `lines_ahead`: `n_lines_ahead`,
   `first_line_dist_atr` (já coberto por `next_*` se não houver).
4. **Denylist (vazamento futuro / não-estacionário):** `tt_target_bars`,
   `tt_stop_bars`, `outcome_96`, `horizon`, `mfe_*`, `mae_*`, `ret_atr`,
   `mfe_bar`, `mae_bar`, preços crus (`level/entry/sl/tp/tp2`),
   `timestamp/bar_index` (só para split), `zonemap/zone_id` (cardinalidade
   alta e proxy de tempo — fontes auto aparecem só no fim da amostra),
   `lines_ahead` string (vira as derivadas numéricas).
5. **Splits:** expanding mensal com embargo — reutilizar a lógica de
   `model.walkforward_splits`, mas **`EMBARGO_BARS = 96+1 = 97`** (o label
   olha 96 barras à frente; o default 41 do classificador de zona NÃO
   serve). `min_train_months = 6` → ~11 folds de teste (2025-07→2026-12).
6. **Modelo (hiperparâmetros congelados, espelho de `model.py`):**
   LightGBM binário, `n_estimators=500`, `lr=0.05`, early stop 50 na cauda
   de 10% do treino (nunca no teste), `random_state=42`, sem peso de
   classe (reportar base rate), calibração Platt/isotonic via
   `calibration.py` (fit só no fold de treino).

## 4. Baselines (mesmos folds, mesmo dataset)

| # | Baseline | Operationalização |
|---|---|---|
| (a) | **Lado da linha atual** | Nas barras **contestadas** (os 2 lados elegíveis) a regra sempre escolhe `below`/buy → baseline de escolha = "sempre buy". Linha-a-linha: acurácia de prever sempre 1 para `is_rule_pick` e 0 para o outro (= base rate do vencedor) |
| (b) | **`\|angle\|` como confiança** | Escolha: candidato com maior `\|angle_deg\` (sem ângulo dos dois → fallback (a)); probabilidade: taxa empírica de `P(win)` por faixa `<30 / 30-45 / 45+` do fold de treino (fallback = base rate do treino) |
| (c) | **v2 atual** | Score = `P(REJECT)` do booster ativo `artifacts/zone_model_v2.txt` para (zona, direção) — exige as 25 `FEATURE_COLUMNS` do `FeatureBuilder` por candidato (`bar_features`+`confluence_features`+`build_row`, espelho de `zone_walker.iter_rows`; requer `--h1` merged) + calibrador do `latest.json`; escolha = maior `P(REJECT)` |

## 5. Métricas e critério de aceite (Fase 3)

Por fold de teste (mês) e agregado OOF (soma dos folds):

- **Primária — decisão (barras contestadas, n reportado):** win-rate e
  **netR (spread 0,20, exit próprio do candidato, timeout no close)** da
  escolha do modelo × (a) × (b) × (c).
- **Secária — probabilidade (linhas elegíveis resolvidas):** AUC,
  acurácia@0.5, Brier/ECE (reuso `calibration.py`), base rate por fold.
- **Aceite para seguir ao wiring/Fase 5:** no agregado OOF o modelo vence
  (a) em netR **e** win-rate nas contestadas (n ≥ 100) **e** vence (b) e
  (c) em AUC agregado, sem fold com catástrofe (netR da escolha < 0 em
  ≥1 fold seria sinal de instabilidade → reportar). **Falhou → relatório
  honesto, sem integração** (Fase 4 e seguem independentes).
- Promoção em si (mudar `signal_r1`/default) = **só Fase 5, protocolo D24**
  (sweep OOS, ganho marginal netR+PF+DD sem queda de n).

## 6. Riscos e mitigações

| Risco | Mitigação |
|---|---|
| Vazamento de futuro nas features | allowlist/denylist §3.4 + teste que falha se coluna de desfecho/vazamento entrar no `X` |
| Embargo curto (label 96 barras) | `EMBARGO_BARS=97` no split (teste: treino termina ≥97 barras antes do teste) |
| Poucas barras contestadas (poder estatístico) | reportar n por fold; aceite exige n agregado ≥100; se <100 → conclusão "insuficiente", não "venceu" |
| `is_rule_pick` divergir da regra real | teste de paridade: dataset modo `winners` ≡ `entry_rows` (mesmas barras/zonas/lados) |
| Overfit com ~2–3k linhas / 18 features | hiperparâmetros congelados, early stop, sem tuning por fold, splits temporais |
| Base rate baixo (~25–35%) | reportar acurácia vs base rate (espelho do gate +10pp do classificador de zona) |
| (c) v2 requer H1/features extras | `--h1` merged já existe em TEMP; se indisponível → baseline (c) marcada `skipped` e registrado (nunca silencioso) |

## 7. Etapas de implementação (após este documento)

1. `r1_entry_study.py`: modo `--candidates` (adição) — `candidate_rows()`
   com colunas novas `side`, `rule_pick`, `gates_ok`, `min_risk_ok`,
   `eligible` + features v2 (`FEATURE_COLUMNS`) quando `--h1`;
   **teste de paridade** winners ≡ modo candidatos filtrado.
2. Run `TREINO:` no `dica.txt` → `VisionMap/output/r1_candidates_20261228.csv`.
3. `VisionMap/python/direction_model.py` (novo): splits com embargo 97,
   treino LightGBM, baselines (a)/(b)/(c), métricas §5, CLI.
4. Testes: no-lookahead das features, embargo, paridade dos baselines,
   smoke de 1 fold com fixture sintética.
5. Run `TREINO:` → resultado → apêndice no relatório da Fase 2 ou handoff
   próprio → decisão: segue wiring (Fase 5) ou para aqui.
6. **Fase 4** (tabela condicional de saída) independente deste modelo —
   roda em seguida conforme PLANO §Fase 4.

---

## 8. Apêndice pós-run (2026-12-28) — execução real e veredito

> Não altera as §§1–7 congeladas acima. Relatório completo gerado pelo módulo:
> `Docs/status/RELATORIO-DIRECAO-FASE3-20261228.md`; métricas JSON e OOF em
> `VisionMap/output/direction_model_20261228_metrics.json` e
> `VisionMap/output/direction_model_20261228_oof.csv`.

- **Implementação/verificação:** `VisionMap/python/direction_model.py` + 11 testes em
  `test_direction_model.py` (allowlist/no-lookahead, embargo 97 em barras M15 atravessando
  fim de semana, SL-primeiro/timeout/censura, baselines a/b/c e mapeamento do meta, critério
  `insuficiente`, smoke OOF com prova de calibrador só em `tr_val`). Suíte VisionMap
  verde. CSV dataset B `r1_candidates_20261228.csv` (4339 linhas) com **paridade 100%**
  em `rule_pick ∧ eligible` = 1586 linhas de `entry_rows` (`r1_entries_20261228.csv`).
- **Achado estrutural (a causa do `n=0` contestadas):** em `backtest_compare._reaction`,
  buy exige `l <= lv+tol ∧ c > lv ∧ c >= o` e sell exige `h >= lv-tol ∧ c < lv ∧ c <= o`.
  Na mesma barra `o`/`c` são iguais para todos os zonemaps → buy e sell na mesma barra só
  coexistiriam com `c == o` (doji exato). Resultado real: **0 barras com os 2 lados** já
  entre os 4339 candidatos pré-gates (4339 pares `(zonemap, bar_index)` únicos). Logo o
  modelo nunca tem escolha below×above a fazer na R1 atual — a reação da vela já fixou o lado.
- **Embargo:** reforço por `bar_index` (`min(bar_index_te) - max(bar_index_tr) >= 97`) foi
  essencial — `model.walkforward_splits` (só tempo) deixaria gaps de 12 barras em 2026-06 e
  31 barras em 2026-11 nos elegíveis. No run real, gaps por fold ficaram em **100–580** barras.
- **Resultado OOF (10 folds, testes 2026-03 → 2026-12; 1586 elegíveis, 1550 resolvidos):**
  - Primária (contestadas): **n = 0** (<100) → **`status = insuficiente`**, `accept=False`,
    `promote=False`, `comparison="same_dataset"`. Nada vai para `DECISIONS.md` (D54 último).
  - Secundária (1383 OOF resolvidos, base rate 0,295): AUC `model` **0,5705** (raw 0,5668)
    vs `baseline_b` 0,5239, `baseline_a` 0,5265 (constante por fold, >0,5 só por drift de base
    rate entre meses) e `baseline_c` **0,4775** (`P(REJECT)` do v2 ≈ aleatório para TP antes
    de SL; Brier 0,60 pois `P(REJECT)` é score de zona, não prob. de alvo). Modelo vence (b) e
    (c) em AUC (`model_beats_b_auc=True`, `model_beats_c_auc=True`), **mas**:
    - **Calibração por decis não-monotônica nas caudas:** o decil mais baixo de `p_model`
      (`p` médio 0,007) realiza **35,3%** de alvo (+72,7R), enquanto o decil superior
      (`p` médio 0,511) realiza também **35,3%** (+7,3R); folds variam de AUC 0,22 (2026-04)
      a 0,94 (2026-09, n=49). Com Platt centrado no base rate (~0,27), `p_model >= 0,5`
      retém só 50 sinais (3,5%) com **netR negativo** (-7,14R independente, PF 0,81;
      -11,54R em `max_open=1`, PF 0,64, n=40), contra `baseline_a` (todas as OOF elegíveis)
      +234,82R independente (+58,89R em `max_open=1`, n=633, PF 1,12, maxDD 45,34R).
- **Decisão (§5, §6 e PLANO §Fase 3/§4):** **NÃO integrar** ao `signal_r1`, **NÃO** alterar
  defaults e **NÃO** levar filtro de direção à Fase 5 como candidato aprovado — o critério
  primário congelado é inaplicável por construção (0 contestadas) e nem o filtro de qualidade
  exploratório (limiar 0,5 a priori) mostrou ganho OOS (`netR` negativo, n colapsado). Um
  eventual estudo futuro de filtro de qualidade exigiria critério próprio congelado pré-teste
  e passaria só por D24. **Seguir direto para Fase 4** (tabela de saída condicional), que é
  independente e continua no caminho de validação Fase 4 → Fase 5.
