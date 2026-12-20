# Plano — Fechar o laço de aprendizado do VisionMap (Fase A → E)

> Sessão 2026-12-19 (stream A / VisionMap+API). Retomar com «minha vez» +
> checklist do AGENTS.md §5 (git pull, status, handoff, anunciar em dica.txt).
> Estado anterior gravado em `dica.txt` (sessão 2026-12-18) e
> `Colaboradores/CEO/README.md`.

## STATUS (2026-12-19 — C1/C2/C4 feitos, C2 não promoveu; pendente restart+commit)

- **Fase A COMPLETA e COMMITADA** — `83e1dc3` (sem push).
- **Fase B VALIDADA AO VIVO** — 21/21 resolvidas, `zone_scores.json` ok, guard `blocked=false` (handoff §2.1).
- **Fase C (código + C2 + C4) FEITA (não commitada):**
  - C1/C3: `consume_request()` + `--consume-request` em `VisionMap/python/run_weekly_retrain.py` (ack apaga; erro/SystemExit -> attempts+1, max 3 -> abandona; `main_fn` injetável p/ teste); `_retrain_loop` no lifespan (`PythonAI/api/app.py`, 300s, `to_thread`, `resumeAI` ao consumir). Suítes: VisionMap 253 + PythonAI 201.
  - C2 (dry-run, sem promover): `--dataset datasets/fase5/zone_dataset_20261219.csv` (schema completo 25 feat; 20261217 falta colunas Fase 2a). Gate PASS mas `promote=False` (acc 0.7363->0.7149 = -2.14pp, tol 0.5pp FAIL; F1_REJECT 0.6806->0.7182 = +3.77pp OK) => candidato v3 NÃO promovido, v2 ativa. Rodada real desnecessária. Audit: `artifacts/weekly_retrain_audit_c2dry.jsonl`.
  - C4: `DECISIONS.md` D32 registrado (treino=walker; scoreboard=avaliação/drift/guard; pause/resume/attempts; dataset=schema completo).
- **Pendente operacional:** reiniciar API (porta 8000, instância única, NÃO derrubar a viva sem combinar) para carregar `_retrain_loop`; commit só quando usuário pedir.
- **Fase D (D0) CONCLUÍDA (2026-12-19, Fase 5 do PLANO-VISIONMAP-TUDO):**
  - `time_range` do `zonemap_bigmap.json` = 2022-09-19 → 2029-04-13
    (**~79 meses ≥ 6** ✓); validação REF **16/16 passed**.
  - Quality: H=16 com `support_px` 925/925 (**100% da ROI**, gate ≥50% ✓)
    e `confidence`/`line_quality` 1.0; D=13 com support 500–1009 px
    (≥47% da diagonal, gate ≥30% ✓), conf 1.0, razões Gann exatas
    (0.5/1/2, ±26.57°/45°/63.43°); V=8 com support 474–509/512 (92–99%),
    conf 0.924–0.992; nodes=147; zones=[] (não bloqueia — walker gerou
    23.256 linhas do bigmap no fase5).
  - Alinhamento re-checado **sobre a imagem original**: 0 linhas fora —
    todas as H/D/V assentadas nas linhas desenhadas do print.
  - **Conferência visual (com o usuário):** `VisionMap/output/overlays/bigmap_at__2030.overlay.png`
    — numericamente pronto; falta o usuário olhar a imagem.
  - D1 já executado pela payoff (walker 16 fontes + retrain dry-run +
    backtest modo C PASS — ver §Fase 5 do `PLANO-TREINO-DIAGONAIS-AULA.md`).
- **Regressão v3 investigada (2026-12-19):** −2,14pp **não é regressão
  do modelo** — comparação cross-dataset no `promotion_check` (baseline
  56,1% → 50,4%); margin sobre baseline **melhorou** 17,57 → 21,13pp,
  F1_REJECT +3,77pp, controle no dataset antigo = −0,10pp. Análise
  completa: `Docs/status/ANALISE-REGRESSAO-V3-20261219.md` (correção
  da métrica do gate = decisão do usuário).

## Contexto / problema constatado

- `zone_decisions.csv` (artifacts): **15.696 linhas, 0 com `outcome`/`correct`**
  — log da API/score-bridge funciona (escrita), mas **nenhum código resolve
  outcomes** (`zone_walker.py` só gera dataset; o passo do `PLAN-EVOLUCAO.md:181`
  — "após 40 barras, preencher com `labels.resolve_label()`" — nunca foi
  implementado; P0.3 ficou só na metade: log ✓, resolução ✗).
- `zone_scores.json` nunca gerado → `hit_rate`/`reject_precision` por zona vazios.
- `guard_status` (`PythonAI/api/routes/ai.py:71`) já espera outcomes
  (`DRIFT_MIN_OUTCOMES=20` → `no_outcomes` bloqueia IA) — com 0 resolved hoje.
- `retrain.py` + `run_weekly_retrain.py` implementados mas: audit só tem 1
  dry-run (17/12), `weekly_retrain_audit.jsonl` nunca existiu — retrain semanal
  nunca rodou; ele retrina no dataset estático do walker (correto por design:
  ver decisão D-new abaixo).
- CSV não tem coluna `bar_time` — só `timestamp` (wall-clock). Em **tester** o
  wall-clock não mapeia barra histórica → linhas antigas são **permanentemente
  inelegíveis**.

## Decisões do usuário (2026-12-19)

1. **Resolver: API + CLI** — loop leve no lifespan (padrão `score_bridge`) +
   `python -m VisionMap.python.resolve_outcomes` manual.
2. **Fase 5: auto-zonemap → REVISADO** — antes de gerar 12 mapas mensais,
   extrair `magic/bigmap até 2030.png` (D0); se `time_range` cobrir ≥6 meses,
   fonte única destrava a Fase 5 (ver Fase D).
3. **`zone_decisions.csv` continua trackeado no git** (decisão do usuário;
   diffs grandes aceitos — commitar só em mudanças de schema/dados da stream A).
4. **Seção "Riscos" removida** do plano (não importante); a única checagem
   operacional virou tarefa A0.

## Desenho (resumo técnico)

- `correct = (action==REJECT ∧ outcome==REJECT) ∨ (action==NONE ∧ outcome≠REJECT)`
  (`PLAN-EVOLUCAO.md:183-184`).
- Elegível = `outcome` vazio ∧ `bar_time` parseável ∧
  `bar_time + N_LABEL_BARS(40)×15min + margem ≤ agora`.
- Diagonais v1: preço da zona **congelado** no momento da decisão (aproximação
  documentada no docstring; melhoria futura = recomputar diagonal por barra).
- Decisão de design a registrar em `DECISIONS.md` (reler FIM do arquivo antes —
  próximo número livre D30+, cuidado: Fase C planejava D30/D31):
  **treino = dataset do walker regenerado; scoreboard = avaliação/drift/guard,
  não vira linha de treino.**

---

## Fase A — `bar_time` + `resolve_outcomes` (elo que falta)

| # | Tarefa | Arquivo |
|---|---|---|
| A0 | Conferir se o guard já está bloqueando hoje (`no_outcomes` com 15.696 linhas sem `bar_time`) | status da API / `guard_status` |
| A1 | Adicionar `bar_time` a `DECISION_FIELDS` (após `timestamp`) | `VisionMap/python/scoreboard.py` |
| A2 | Gravar `bar_time` do `ScoreRequest` no log (fallback `now`) | `PythonAI/api/routes/ai.py::_score_row` |
| A3 | Normalizar CSV atual: coluna `bar_time` vazia nas linhas antigas (inelegíveis permanentes) — migração one-shot dentro do resolver | `resolve_outcomes.py` |
| A4 | **Novo** `VisionMap/python/resolve_outcomes.py`: elegível → carrega M15 (mesmo caminho do walker) → índice `i` da barra fechada ≤ `bar_time` → `atr14` → `labels.resolve_label(zone_price, i, …)` → `outcome`/`outcome_bar`/`correct` → reescrita **atômica** (tmp+rename), idempotente → `scoreboard.update_scoreboard` → `output/scoreboard/zone_scores.{json,csv}`. Flags: `--dry-run`, `--since` | CLI `python -m VisionMap.python.resolve_outcomes` |
| A5 | Loop no lifespan da API (padrão `score_bridge`: asyncio task, ~60s, roda só se houver elegíveis, try/except nunca derruba, cancel no shutdown) | `PythonAI/api/app.py` |
| A6 | `guard_status`: `no_outcomes` conta apenas linhas **elegíveis** (com `bar_time`) — senão o CSV antigo bloqueia a IA para sempre | `PythonAI/api/routes/ai.py` |
| A7 | Testes (~10): REJECT sintético resolve (positivo); `action=NONE`×`outcome=REJECT` → `correct=False` (negativo); barra futura (<40 barras) intocada; sem `bar_time` pula; idempotência (2ª rodada = 0 mudanças); CSV pré-coluna `bar_time` não quebra; `zone_scores.json` nasce com `hit_rate`; guard sem `no_outcomes` quando resolved ≥1; `--dry-run` não escreve | `tests/test_resolve_outcomes.py` + ajuste `tests/test_ai_route.py` |

**Ordem:** A0 → A1+A2 → A3+A4 → A5 → A6 → A7.
**Aceite A:** ≥99% das decisões *elegíveis* resolvidas em ≤41 barras;
`zone_scores.json` existe com `hit_rate > 0`; guard sem `no_outcomes` quando
houver dados elegíveis; idempotente.

---

## Fase B — validação com dados reais

- B1: rodar resolver no CSV atual → esperado **0 elegíveis** (confirmar, registrar 1 linha em `dica.txt`).
- B2: com próximas barras do tester/demo (score bridge já provado, 175 requests): cobertura ≥99% em ≤41 barras.
- B3: `zone_scores.*` visíveis no status (`guard_status` já retorna `resolved`/`hit_rate`).

## Fase C — retrain de verdade

- C1: consumir `retrain_request.json` (o guard já escreve via `_request_pause_and_retrain`) → se existir → rodar `run_weekly_retrain.py` + ack.
- C2: 1ª rodada real: `python -m VisionMap.python.run_weekly_retrain --refresh-dataset --dry-run` (dataset `zone_dataset_20261218.csv`) → audit; depois rodada real (promoção protegida `--min-hours 168`).
- C3: cadência semanal via CLI (usuário/CEO agenda) + disparo automático quando `retrain_request.json` aparecer.
- C4: decisão de design em `DECISIONS.md` (reler fim; próximo D30+).

## Fase D — Fase 5 desbloqueada (revisada)

- **D0 (barato, fazer junto):** extrair `magic/bigmap até 2030.png` com
  `zone_extractor` → checar `time_range` (precisa cobrir ≥6 meses do histórico
  p/ walk-forward), quality (`support_px`, sem linhas fantasma) + conferência
  visual com overlay. Sem gate REF_LEVELS (é outro mapa) — usar `line_quality`.
- **D1 (se bigmap cobrir):** fonte única → `zone_walker --zonemap <bigmap.json>
  --since 2025-12-15` → merge c/ aula (`zone_dataset_merged_*`) → `retrain
  --dry-run` → gate econômico modo C (`backtest_compare`). **Sem 12 mapas auto.**
- **D2 (fallback, só se bigmap falhar/janela curta):** concluir
  `auto_zonemap.py` + testes (já iniciado, untracked) → 12 mapas mensais
  (avisar `TREINO:` antes, ~10-12min, §7.1) → walker multi (Fase C parte 1 já
  pronta) → merge → retrain. Auto-zonemap também fica como evolução futura
  (gerar mapas novos sem desenhar à mão), independentemente do D1.
- D3: `DECISIONS` D30 (multi-zonemap) + D31 (auto-extremos) — já planejados
  pela sessão anterior; reles antes de escrever.

## Fase E — validações Fase 3 (pendências externas)

- 1 semana em demo com guard vivo (M3), latência MT5 via `latency_ms` no
  scoreboard, MetaEditor 0 erros (**pedir designação** — stream B pausada;
  usuário já designou A p/ bridge R1, compilação pendente).

---

## Ordem de execução e commits

1. **Fase A** completa → commit `[VISIONMAP]` + `[API]` (tudo stream A; suíte
   verde antes: 222+ VisionMap / 201+ PythonAI; documentação junto §4).
   Stage só dos arquivos alterados (sem `git add -A`; CSV sujo das outras
   streams intocado). `git pull` antes de commitar (§3.1).
2. B (validação com dados do tester) — sem commit salvo se não mudar código.
3. C (retrain real) — commit se houver mudança (audit é artefato).
4. **D0 pode rodar em paralelo** (extração é barata, ~segundos); D1 depende do
   resultado do D0.
5. E: aguardar designação/usuário.

## Comandos de verificação

```powershell
# suítes
.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q
.\PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests -q

# resolver (novo)
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.resolve_outcomes --dry-run

# retrain
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.run_weekly_retrain --refresh-dataset --dry-run

# extração bigmap (D0)
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.zone_extractor "magic\bigmap até 2030.png" --out $env:TEMP\zm_big2030.json
```

## Critérios de aceite globais

- [ ] ≥99% das decisões elegíveis resolvidas em ≤41 barras
- [ ] `zone_scores.json` vivo com `hit_rate > 0` e aparece no status
- [ ] guard: sem `no_outcomes` com dados; `ai_drift` dispara se `hit_rate < floor`
- [ ] 1 retrain real auditado (dry-run + promoção protegida)
- [ ] Fase 5 destravada (dataset >6 meses; `retrain --dry-run` roda sem recusar)
- [ ] Suítes verdes (VisionMap 222+ / PythonAI 201+)

## Fora de escopo / não fazer

- Não mexer em `grid_auto` (decisão congelada) nem relaxar `MIN_TRAIN_MONTHS`.
- Não treinar com linhas do scoreboard (só avaliação/drift — D-new).
- Não commitar `magic/**` (stream B) nem working tree sujo das outras streams.
- Push só quando o usuário pedir (§3.6).
