# HANDOFF — Laco de aprendizado (Fase A + B) — 2026-12-19

> Stream A (VisionMap + API). Plano completo: `VisionMap/PLAN-LACO-APRENDIZADO.md`.
> **Fase A commitada: `83e1dc3`** (pedido do usuario 2026-12-19 01:20,
> stage do §4.1, sem push). **Fase B validada ao vivo** (resultado §2.1).

## 1. O que e

Fechar o elo que faltava do aprendizado: o log de decisoes
(`zone_decisions.csv`) gravava mas **nunca resolvia** `outcome`/`correct`
(15.696 linhas, 0 resolved → guard `no_outcomes` bloquearia a IA com
qualquer dado elegivel, e `zone_scores.json` nunca existiu). Fase A
implementa: `bar_time` no log, resolver de outcomes (API + CLI), guard
honesto + `GET /ai/guard`, e loop do resolver no lifespan da API.

## 2. O que foi feito (Fase A COMPLETA — A0..A7)

| # | Status | Onde |
|---|---|---|
| A0 | OK | `guard_status` era **codigo morto** (nunca plugado); API offline (porta 8000 fechada) |
| A1 | OK | `VisionMap/python/scoreboard.py`: `DECISION_FIELDS` + `bar_time` (2o campo), `ensure_columns()` (migra atomico tmp+`os.replace`), chamado por `append_decision` |
| A2 | OK | `PythonAI/api/routes/ai.py::_score_row`: loga `"bar_time"` do `ScoreRequest` (fallback `""`) |
| A3 | OK | **Migração real executada**: CSV de artifacts agora tem 19 cols (header `timestamp,bar_time,symbol,...`); 15.696 linhas antigas com `bar_time` vazio = **inelegiveis permanentes** |
| A4 | OK | Novo `VisionMap/python/resolve_outcomes.py`: `parse_bar_time`, `outcome_horizon` ((40+2)×15min), `is_overdue`, `default_fetch` (Mt5BarsProvider → fallback CSV M15), `resolve_file`/`run_once`, CLI `python -m VisionMap.python.resolve_outcomes [--dry-run]` |
| A5 | OK | `PythonAI/api/app.py`: `resolve_task` no lifespan (60s, `to_thread`, cancel no shutdown) → `run_once` + `ai_routes.refresh_guard(act=True)` |
| A6 | OK | `ai.py`: `guard_status` honesto (conta `eligible`/`overdue`/`resolved`; `no_outcomes` so com `overdue>=20` e `resolved==0`); `refresh_guard` + cache; rota **`GET /ai/guard`** (read-only); atuacao automatica (`pauseAI` + `retrain_request.json`) **so em `ai_drift`**, 1x por episodio (`_GUARD_DRIFT_ACTED`) |
| A7 | OK | Suítes verdes: **VisionMap 248 passed** (+26), **PythonAI 201 passed**. Testes novos: `test_resolve_outcomes.py` (13), guard em `test_ai_route.py` (4), migracao em `test_scoreboard_contract.py` (3) |

Dry-run real: `{"total": 15696, "resolvidas": 0, "sem_bar_time": 15696, ...}`
— 0 resolvidas e **esperado** (CSV antigo sem `bar_time`; elegiveis so as
linhas novas gravadas a partir de agora com `bar_time` preenchido).

### 2.1 Fase B — validacao ao vivo (2026-12-19 01:24–02:05) — ACEITE OK

- API subida, instancia unica com codigo da Fase A; loop do resolver
  (60s) ativo no lifespan.
- **21/21 decisoes novas com `bar_time` RESOLVIDAS** (100% ≥ 99% do
  aceite; 16 `correct=True`, 5 `False` = aprendizado real). Lotes em
  01:23/01:49/01:51 — 7 zonas por request do EA ao vivo; `bar_time` fixo
  em `2026-12-17T23:45` = ultima barra fechada (mercado fechado, sabado).
- **`zone_scores.json` nasceu** (01:24, 34 zonas): D10/H10/H11/H8
  `hit_rate` 1.0; D7/H12/H9 `n=1` miss. `zone_scores.csv` junto.
- **`GET /ai/guard` vivo e honesto**: `eligible=21 overdue=0 resolved=21
  hit_rate=0.762 ≥ floor=0.736 → blocked=false` (drift avaliado, sem
  alerta; `hit_rate` so aparece com ≥20 resolved = `DRIFT_MIN_OUTCOMES`).
- B1 dry-run no CSV antigo: 0 elegiveis (15.696 sem `bar_time`).
- **ACHADO:** 1x `[resolve] failed WinError 5` (`os.replace` .tmp→CSV
  negado) ~01:26, na janela em que DUAS instancias de uvicorn estiveram
  vivas (start duplo da sessao + restart as 01:51:38). Com instancia
  unica nao repetiu em ~35min. Risco residual: append do score-bridge ×
  replace atomico do resolver. Fix proposto (se repetir): retry curto no
  replace (3×/50ms). Sem mudanca de codigo nesta fase (§plano: B sem
  commit se nao mudar codigo).

## 3. Regras de design (nao mudar sem analise)

- `correct = (action==REJECT ∧ outcome==REJECT) ∨ (action==NONE ∧ outcome≠REJECT)`.
- Elegivel = `outcome` vazio ∧ `bar_time` parseavel ∧ `now >= bar_time + 630min`.
- Ancora do resultado via `resolve_closed_index` (paridade com `LiveFeatureService`).
- Diagonal v1: preco da zona **congelado** na decisao (aproximacao documentada).
- Reescrita atomica (tmp + `os.replace`); idempotente; CSV antigo inelegivel.
- `DECISIONS.md`: veredito so apos sweep (D30+; cuidado — Fase C planejava D30/D31).

## 4. Proximos passos (ordem exata)

1. ~~Pedir commit ao usuario~~ **FEITO: `83e1dc3`** (2026-12-19 01:24,
   stage do §4.1 exato, suites 248+201 verdes antes, sem push).
2. ~~Fase B — validar ao vivo~~ **FEITO: aceite OK** (§2.1 — 21/21
   resolvidas, `zone_scores.json` nasceu, guard `blocked=false`).
   Docs desta fase (handoff/PLAN/README/dica) atualizadas e **nao
   commitadas** (plano: B sem commit se nao mudar codigo) — entram no
   proximo pedido de commit.
3. **Fase C — retrain real: ANÁLISE FEITA (2026-12-19 02:35), código
   NÃO começou** — bloco completo de análise em `dica.txt` 02:35.
   Síntese do desenho acordado:
   - Consumidor **não existe** (só o guard escreve `retrain_request.json`
     + `pauseAI`); `train_retrain.py` citado antes é stale — a maquina é
     `run_weekly_retrain.py` + `retrain.py`.
   - **`consume_request()`** em `run_weekly_retrain.py` (sem dependência
     da API): audit gravado → **ack** (apaga request); exceção
     (`SystemExit` incluído — walkforward sem folds) → `attempts+1` no
     request, **máx 3** → abandona (apaga); dataset =
     `RETRAIN_DATASET = zone_dataset_20261217.csv` (12 meses, gate PASS
     17/12) — **`--refresh-dataset` do plano NÃO funciona** com o
     zonemap_ref atual (time_range 25nov–20dez → ~20 dias → SystemExit;
     `find_latest_dataset` pegaria os curtos). Flag CLI:
     `--consume-request`.
   - **`_retrain_loop`** no lifespan de `app.py` (300s, `to_thread`,
     padrão score_bridge/resolve, cancel no shutdown): chama
     `consume_request`; ao consumir (`done`/`abandoned`) emite
     `resumeAI` via `ctx.bridge` (o guard pausou em `ai_drift`).
   - Testes (~5) em `test_run_weekly_retrain.py`: absent / done+ack /
     retry (attempts) / abandoned (3ª falha) / flag `--consume-request`.
   - Depois: **C2** dry-run + rodada real `--dataset
     zone_dataset_20261217.csv` (aviso `TREINO:` antes — walkforward+perm
     pesado; a1ª real só inicia o paper gate 168h, promoção na 2ª).
   - **C4**: `DECISIONS.md` — rele o FIM na hora (próximo D30+, cuidado
     sessão paralela): "treino = dataset do walker; scoreboard =
     avaliação/drift/guard" + semântica pause/resume/attempts.
4. **Fase D — bigmap**: `zones/zonemap_bigmap.json` ja extraido pela
   sessao paralela (00:13) — validar `time_range` antes de destravar
   merge/walk-forward (Fase 5 do plano de treino).
5. Registro de decisao de produto em `DECISIONS.md` (= C4 acima).

## 5. Ambiente / estado git (2026-12-19 ~02:40 — sessao salva)

- **Commit Fase A: `83e1dc3`** (11 arquivos, stage do §4.1 + este
  handoff; suites 248+201 verdes antes; **sem push** §3.6).
- **Fase C: analise feita, ZERO codigo alterado** (bloco dica.txt
  02:35). Docs desta sessao (handoff/PLAN/README/dica) sujos,
  **nao commitados** ate o pedido do usuario.
- API **viva** (porta 8000, instancia unica PID 13440/1036 criada
  01:51:38 pelo usuario/sessao externa — nao mexer; se morrer,
  reiniciar: `cd PythonAI; .\.venv\Scripts\python.exe -m uvicorn
  api.app:app --host 127.0.0.1 --port 8000`; na ferramenta, soltar via
  `Invoke-CimMethod Win32_Process Create` p/ desanexar da shell).
- `zone_decisions.csv`: 15.717 linhas, 21 com `bar_time` resolvidas;
  continua sujo com linhas novas do EA ao vivo (commitar no proximo
  pedido, junto com as docs).
- Working tree mistura docs Fase B/C + Fase 5 (auto_zonemap*, zones/**,
  ref_levels, test_zone_extractor, DECISIONS.md, PLANO-TREINO,
  live_features/test_signal_r1 da sessao paralela) + magic/** — NAO
  commitar/mexer daqui.
- Sessao paralela Paridade R1 ativa: `HANDOFF-PARIDADE-R1-20261219.md` +
  `BACKTEST-COMPARE-20261219.{md,json}` (untracked, commit delas).
