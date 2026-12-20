# HANDOFF — Testes, afinações e métrica do gate (retomada) — 2026-12-20

> Stream A (CEO/VisionMap). Sessão salva a pedido do usuário
> («salve tudo em md para continuar depois»).
> `AGENTS.md` vale (§3 git, §4 qualidade, §7.2 «minha vez»).

## 1. Onde paramos (estado git)

- **D13 bigmap: FECHADO** — commitado e pushado `b9e9b47` (overlay
  confirmado pelo usuário: «ok agora sim»).
- **Passo 2 Fortuna: commitado** `95a5058`.
- **D38 híbridos (sessão paralela):** Fase 1 fechada em código/testes,
  veredito D38 **não escrito** — outra sessão se retomou para isso
  (`HANDOFF-HIBRIDOS-D38-20261220.md`); D38 = número reservado p/ ela.
- **Nada implementado ainda desta sessão** (só leituras/análise).
- Sujo atual da stream A: `retrain.py`/`test_retrain.py` **intactos**
  (não tocados); sujo alheio: `backtest_compare`/`signal_r1`/
  `live_features` + testes (Fase 1 D38), `ref_levels` (Fortuna),
  MQL5/**, Dashboard.

## 2. Decisões/direções do usuário (2026-12-20, respostas 1–6)

1. **Overlay D13 confirmado.** Lição gravada (nunca repetir): **nunca
   declarar overlay/feature pronto sem verificar que TODOS os elementos
   pedidos estão desenhados** (erro anterior: diagonal faltando e
   resposta «quase perfeito»).
2. **«sem pedido pode fazer tudo que quiser»** — autorização genérica
   do usuário (registrada no `dica.txt`; MQL5 segue com a Fortuna §1).
3. **Híbridos:** «1 trade dos 133 é horrível, precisamos melhorar» —
   ganho do hmin/p50 é frágil; **melhorar as saídas** é direção
   (sessão D38 escreve o veredito; melhoria em seguida).
4. **Métrica do `promotion_check`: «então faça» = opção (b)** —
   reavaliar o ativo v2 no dataset novo e comparar
   candidato-vs-incumbente no **mesmo** teste (ver §3).
5. **Auditoria/feedback do usuário (§4.5 do plano):** «perfeito,
   acertou, apenas **D9#3 não acertou a direção**» — inclinação da
   diagonal indica a direção que ela pode empurrar o mercado →
   **gates ajudariam a decidir direções**; pergunta **«ele aprendeu?»**;
   agora em linhas finas precisa **marcar as pernadas até ao alvo TP**
   e estudar **reversão vs continuidade** até atingir (§4).
6. **«precisamos de testes e afinações»** — prioridade dada (§5).

## 3. Item 4 — métrica do gate: opção (b) (**FEITO 2026-12-20 — ver §9**)

**Problema** (ANALISE-REGRESSAO-V3-20261219.md §Conclusão):
`promotion_check` compara acc bruto do ativo (dataset antigo, baseline
56,1%) com acc bruto do candidato (dataset novo, baseline 50,4%) →
comparação cross-dataset enviesada; candidato melhor foi bloqueado
(margin 17,57→21,13pp, F1 +3,77pp).

**Decisão do usuário:** opção (b) — avaliar o **ativo** também no
dataset novo e comparar nos mesmos folds.

**Estado da leitura (não refazer):**
- `VisionMap/python/retrain.py`
  - `promotion_check(current, candidate)` (linha ~30): usa
    `current["meta"]["metrics"]` (acc + f1 do ativo **no dataset dele**)
    vs `candidate["summary"]` (acc_mean/f1_reject_mean/gate_pass).
  - `main()` (~66): `read_active()` → `load_dataset` →
    `select_task_rows` → `run_walkforward(df, ...)` →
    `promotion_check(active, result)` → audit → `save_artifacts` se
    promover.
  - Caller 2: `run_weekly_retrain.py:242` (mesma chamada).
- `VisionMap/python/tests/test_retrain.py` — 6 asserts de
  `promotion_check` (tolerâncias 0,5pp acc / 2,0pp f1; gate_pass).
- `model.py`: `run_walkforward(df, *, compute_perm, min_train_months,
  embargo_bars, class_weight) -> dict` (summary com accuracy_mean,
  f1_reject_mean, gate_pass); `save_artifacts(result, df, version,
  dataset_path)`; `LABEL_REJECT = "REJECT"`.

**Plano de implementação (§4.1 ok, feito):**
1. Nova função `evaluate_active_on_dataset(active, df, args) -> dict`:
   - carregar modelo ativo (`zone_model_v2` artifacts) e rodar a MESMA
     avaliação do candidato nos MESMOS folds do dataset novo
     (reaproveitar o caminho do `run_walkforward` sem permutation para
     o ativo, ou função equivalente de eval-only no model.py —
     estudar `run_walkforward` antes de codar; se não houver eval-only,
     adicionar parâmetro/função `evaluate_only(model, df)` em
     `model.py` evitando retreino).
2. `promotion_check` passa a aceitar métricas do ativo **no dataset
   novo** quando disponíveis (`current_new`): comparar
   acc/f1 candidato × ativo-novo (apples-to-apples); manter fallback
   para o modo antigo (com aviso no resultado) quando a avaliação nova
   não existir (retro-compatível com `run_weekly_retrain`).
3. Audit record ganha campo `comparison: "same_dataset" | "legacy"`.
4. Testes novos em `test_retrain.py`: positivo (ativo reavaliado no
   novo com acc menor → candidato promove mesmo com acc bruto menor)
   e negativo (ativo reavaliado igual/melhor → não promove); fallback
   legacy preservado.
5. Suíte verde (`pytest VisionMap/python/tests -q` + `pytest
   PythonAI/tests -q` se tocar em PythonAI).
6. **DECISIONS.md:** reler o FIM na hora; D38 = híbridos (sessão
   paralela) → usar **D39** se D38 já escrito, senão coordenar no
   `dica.txt` antes de numerar. Registrar: «gate de promoção compara no
   mesmo dataset (opção b) — decisão do usuário 2026-12-20».
7. Docs: ANALISE-REGRESSAO §7 (status: decisão tomada + implementada),
   README CEO.

## 4. Item 5 — feedback da auditoria + estudos pedidos

> **ESTUDOS EXECUTADOS 2026-12-20 (só análise) → resultados completos em
> `Docs/status/ANALISE-INCLINACAO-PERNAS-20261220.md`.** Resumo:
> (a) along-slope como direção = REJEITADO (quebra 33,9% vs salva 16,9%);
> inclinação serve como **confiança/filtro** (win do label 59,7→69,8→86,7%
> por faixa de ângulo; D2 = diagonal ruim); (b) perna até TP = first-touch
> mediana 12–16 barras (40 barras escondia 89 episódios); (c) reversão vs
> continuidade = **por diagonal/ângulo** (pooled 0,95x esconde 80/20 a
> 33/67). Próximos (código só com pedido): colunas angle/first-touch nos
> estudos, gate `|angle|≥30°`/filtro D2 via `TREINO:`+sweep D24 quando
> `backtest_compare` liberar (sessão D40 em voo).

- **«Ele aprendeu?»** — resposta honesta a dar na retomada: o modelo
  aprende **toque/zona → label (REJECT/BREAK/NONE)** (zona_scores),
  **não** direção de trade; direção hoje vem dos gates heurísticos e
  da lógica da R1. D9#3 (toque na diagonal D9) errou a direção →
  exatamente o gap que a inclinação da diagonal + gates cobririam
  (estudo (a): inclinação sozinha não decide — §2 da ANALISE nova).
- **Trabalhos pedidos (nova direção):**
  a) **Direção por inclinação da diagonal:** feature/gate que usa o
     slope/ratio da diagonal ativa (+ gates KEEP `ma_cross ∧ ltf`) para
     decidir BUY/SELL; avaliar em `touch_audit`/`diag_leg_study`
     (620 episódios já catalogados).
  b) **Pernadas até o TP:** em `diag_leg_study` (já calcula MFE/MAE/ret
     por pós-reação) marcar a **perna completa até o alvo TP** (linha
     alvo), não só a banda p50 — ligar com `diag_exit` (variantes
     p50/tgt75/p75).
  c) **Reversão vs continuidade:** estudar, por diagonal/direção, a
     frequência de reversão vs continuidade até o alvo (base p/ RR e
     para «até onde vai» da aula).
- Entrar como tarefa `TREINO:` no `dica.txt` quando assumir.

## 5. Item 3 — melhorar as saídas (híbrido frágil)

- hmin/p50: +41,50R vs +37,29R da linha, mas **1 trade de 133** decide
  tudo → in-sample, não promovível.
- Ideias p/ retomada (após veredito D38 da outra sessão): saídas
  condicionadas adicionais (dist×p50 com filtro de confluência),
  exigir n de trades/margem maior, walk-forward out-of-sample da
  variante, ou manter linha e usar hmin só como ferramenta.

## 6. Item 5/6 — testes e afinações (prioridade do usuário)

1. **Fix da métrica do gate** (§3 acima) + teste.
2. **Afinação/wiring dos KEEP** `ma_cross ∧ ltf` (frescor K do
   `ma_cross`, wiring no modo heurístico padrão) — tarefas `TREINO:`
   da Fortuna (§1.1), `HEUR-GATES` §próxima ação.
3. **Suítes verdes:** VisionMap 317 + PythonAI 212 (baseline atual).
4. Direção §4 (a/b/c) como próximos estudos.

## 7. Checklist de continuação

1. `.\sync.ps1` + `git status` + anunciar em `dica.txt`.
2. Ler este handoff + `Colaboradores/CEO/README.md`.
3. Item 4 (§3): implementar opção (b) em `retrain.py`/`model.py` +
   testes + suítes.
4. Reler FIM do `DECISIONS.md` → entrada da decisão (D38 é da outra
   sessão — usar o próximo livre combinando no dica).
5. Depois: item 3 (melhorar saídas) e item 4/5 (direção por inclinação
   + pernas até TP + reversão vs continuidade) via `TREINO:`.
6. Commit só com pedido (stage: `retrain.py`, `model.py`,
   `test_retrain.py`, docs, `dica.txt`, README).

## 8. Avisos

- Sessão paralela D38 ativa (escreve `DECISIONS.md` + commit da Fase 1)
  — **JÁ RESOLVIDO:** D38 escrito e commitado (`3245662` + merge
  `a4f6dce`) → esta sessão usou **D39**; não tocar
  `backtest_compare`/`signal_r1`/`live_features` (eram sujo alheio,
  já commitados).
- Fortuna com autorização geral do usuário (resposta 2) — esperar
  commits dela antes de stagear arquivos compartilhados (`dica.txt`,
  `test_zone_extractor.py`).
- `VisionMap/output/` é gitignored (overlay D13 não entra em commit).

## 9. Retomada 2026-12-20 — item 4 (opção b) CONCLUÍDO, nada commitado

> Sessão «minha vez» seguiu §7 do item 4. Usuário mandou
> «salve tudo em md para continuar depois».

### 9.1 Código (D39 implementado)

- **`VisionMap/python/model.py`** — nova
  `evaluate_booster_on_folds(booster, df, *, min_train_months,
  embargo_bars, feature_columns)` (§3 plano, avaliado antes de codar:
  `run_walkforward` não tinha eval-only): booster já treinado aplicado
  aos **mesmos** folds `walkforward_splits` do dataset novo, **sem
  retreino**; métricas por fold espelhando `train_fold` (accuracy,
  F1(REJECT) com y_pred bruto limiar 0,5, baseline = majoritária de
  `tr_fit` — igual ao candidato); `feature_columns` do meta do ativo
  (v2 = 22 colunas × fase5 = 25, subset ok); guardas BREAK/labels/
  colunas → `SystemExit`.
- **`VisionMap/python/retrain.py`** —
  `evaluate_active_on_dataset(active, df, ...)` carrega
  `lgb.Booster` + meta do ativo e devolve formato `run_walkforward`
  ou **None** (qualquer falha → aviso stderr, fallback legacy);
  `promotion_check(current, candidate, current_new=None)` — com
  `current_new` compara no mesmo dataset (`comparison:
  "same_dataset"`), sem ele mantém o antigo (`"legacy"`) — os 6
  asserts originais seguem verdes; `main()` avalia o ativo com os
  MESMOS `min_train_months`/`embargo` do candidato e grava
  `comparison` no audit record + print.
- **`VisionMap/python/run_weekly_retrain.py`** — mesma chamada
  (`r.evaluate_active_on_dataset` → `promotion_check(..., current_new)`)
  + campo `comparison` no `_build_record` (retro-compatível: falha →
  legacy).

### 9.2 Testes (novos)

- `test_retrain.py` **+4**: positivo (candidato acc 0,71 < ativo legacy
  0,7363 **promove** quando ativo no novo = 0,69 — o caso da regressão
  v3), negativo (ativo reavaliado 0,73/0,68 > candidato → bloqueia),
  fallback legacy preservado, `evaluate_active_on_dataset` sem
  artifacts → None.
- `test_model.py` **+3**: eval-only nos mesmos folds sem retreino (só
  previu nos índices de teste), ordem de `feature_columns` respeitada,
  guarda BREAK + coluna inexistente.
- **Suítes: VisionMap 326 passed + PythonAI 212 passed (1 skipped).**

### 9.3 Smoke real (read-only, caminho completo)

`evaluate_active_on_dataset(v2, fase5 zone_dataset_20261219.csv)` —
7 folds, accs 0,7240/0,7337/0,7325/0,7219/0,7524/0,7349/0,7140:

| no MESMO dataset fase5 | acc mean | F1(REJECT) | margin pp |
|---|---:|---:|---:|
| **ativo v2 reavaliado (novo)** | **0,7305** | **0,7188** | **22,69** |
| candidato v3 (ANALISE §Resultados) | 0,7149 | 0,7182 | 21,13 |

**Achado honesto:** com a opção (b), o candidato v3 **ainda não
promoveria** (acc −1,56pp > tol 0,5; F1 dentro da tol 2,0; gate PASS) —
e o «candidato é MELHOR em margin» da ANALISE era **também**
cross-dataset: os 17,57pp do v2 eram no dataset antigo; no fase5 o v2
tem 22,69pp > 21,13pp do v3. A opção (b) elimina o viés nos DOIS
sentidos; próximo retrain com dataset novo dirá a verdade.

### 9.4 Docs gravados

- `VisionMap/DECISIONS.md` → **D39** (reler o FIM antes: D38 já era o
  último; Edit tool só, nunca Set-Content).
- `Docs/status/ANALISE-REGRESSAO-V3-20261219.md` → §Status
  (2026-12-20) decisão tomada + implementada + efeito esperado.
- Este handoff §9, `dica.txt` (SESSAO SALVA), README CEO.

### 9.5 Git — commit da opção (b) (pedido do usuário na retomada 2026-12-20)

Stage exato usado (pedido na mensagem de retomada):
`VisionMap/python/model.py`, `VisionMap/python/retrain.py`,
`VisionMap/python/run_weekly_retrain.py`,
`VisionMap/python/tests/test_retrain.py`,
`VisionMap/python/tests/test_model.py`, `VisionMap/DECISIONS.md`
(D39), `Docs/status/ANALISE-REGRESSAO-V3-20261219.md`,
`Docs/status/HANDOFF-TESTES-AFINACOES-METRICA-GATE-20261220.md`,
`dica.txt`, `Colaboradores/CEO/README.md`.
NÃO incluir: MQL5/**, Dashboard/**, magic/**, `VisionMap/mapnew/`,
`_tmp_patch7.py` (alheios). Suíte verde antes do commit: VisionMap
326 passed (PythonAI 212 — não tocado nesta sessão).

### 9.6 Próximo passo exato (checklist §7 restante)

1. ~~Commit da opção (b)~~ **FEITO** (pedido do usuário na retomada;
   hash `c1274b9`).
2. Item 3 (§5): ~~melhorar as saídas do híbrido~~ — **feito pela sessão
   paralela** (D40 scale-out = ferramenta, default segue hmin/p50;
   detalhe `HANDOFF-SCALEOUT-D38-20261220.md` + ANALISE §7.6; commit
   dela pendente).
3. Item 5/6 (§4): ~~estudos~~ **ANÁLISE CONCLUÍDA** →
   `Docs/status/ANALISE-INCLINACAO-PERNAS-20261220.md`. Código seguinte
   (colunas angle/first-touch + gate `|angle|≥30°`/D2 via sweep) = com
   pedido, `TREINO:` quando `backtest_compare` liberar.
4. Afinação/wiring KEEP `ma_cross ∧ ltf` = tarefas `TREINO:` da
   Fortuna (§1.1) — não é comigo.


## 10. Item 5/6 — código + sweeps D24 (2026-12-20, sessão CEO; SALVO, nada commitado)

> Pedido do usuário: «continuar e seguir com melhorias»; parou em «salvar
> em md e parar». Detalhe completo: `ANALISE-INCLINACAO-PERNAS-20261220.md`
> §5 (status) + §8 (implementação, sweeps, stage).

1. **Código (§5.1/§5.2 do plano):** `Zone.angle_deg` propagado
   (zone_sources) + colunas `angle_deg/price_rising/ratio` no
   `touch_audit` + colunas iguais e first-touch
   (`tt_target_bars/tt_stop_bars/outcome_96`, walk 96, spec p50) no
   `diag_leg_study` + gate **`diag_angle`** (`heur_gates`,
   `ANGLE_MIN_DEG=30`, só diagonais com ângulo conhecido; exclude de ids;
   horizontais/desconhecido passam) + CLI `--angle-min`/`--diag-exclude`
   no `sweep_gates`. Testes **+10** → suíte **VisionMap 345 passed**.
2. **Sweeps (spread 0.20, 33.346 barras, hmin/p50; baseline pura
   n174/PF1,24/+28,15/14,48):** `diag_angle` isolado = **KEEP**
   (n166/PF1,28/+30,62/14,02) · `diag_angle` + **exclude D2** = **KEEP,
   melhor variante** (n162/PF1,31/+32,72/14,02 — confirmou §2.3: D2 é
   diagonal ruim) · `ma_cross,ltf` = KEEP replica D36
   (n133/PF1,51/+41,50/7,07) · `ma_cross,ltf,diag_angle` = DROP vs pure
   (n124/PF1,35/+27,30/7,76) e **pior que o par sozinho em tudo**
   (netR −14,20): **NÃO promover para `DEFAULT_HEUR_GATES`**. Relatórios
   `SWEEP-GATES-diag_angle-20261220.md`,
   `SWEEP-GATES-diag_angle-excludeD2-20261220.md`,
   `SWEEP-GATES-ma_cross_ltf_diag_angle-20261220.md`,
   `SWEEP-GATES-ma_cross_ltf-20261220-hmin.md`.
3. **Pendências:** (a) ~~sweep `diag_angle --diag-exclude D2`~~
   **FEITO** (relatório excludeD2, veredito KEEP); (b) ~~decisão D41+~~
   **FEITO — `DECISIONS.md` D41**: `diag_angle` KEEP isolado (melhor
   variante = exclude D2), **não entra em `DEFAULT_HEUR_GATES`** (combo
   DROP), default segue `ma_cross,ltf` (D36); (c) ~~`diag_exit`
   first-touch (§5.3) e cross-link §7.6 da ANALISE-DIAGONAIS~~ **FEITO
   2026-12-20** (CSVs regenerados 620 linhas + `--check` verde,
   derivação first-touch documentada em ANALISE-INCLINACAO §9 + docstring
   do `diag_exit`; cross-link = §8 da ANALISE-DIAGONAIS); (d) commit —
   **pedido do usuário 2026-12-20 («faça»)**
   (stage = ANALISE §8.3, agora com os 4 relatórios + D41).
4. **Sujo alheio intacto:** `ANALISE-DIAGONAIS`,
   `backtest_compare`/`signal_r1`/`test_backtest_compare` (sessão
   D40/Fase 2), `ref_levels`/`test_zone_extractor`/`trade_overlay`/
   `zonemap_new_estudo.json` (Fase 2 em voo), MQL5/**, Dashboard/**,
   magic/**, `mapnew/`, `_tmp_patch7.py`. (`DECISIONS.md` deixou de ser
   alheio: único sujo = D41 desta sessão, entra no stage.)
