# HANDOFF — Laco de aprendizado (Fase A) — 2026-12-19

> Stream A (VisionMap + API). Plano completo: `VisionMap/PLAN-LACO-APRENDIZADO.md`.
> Sessao salva a pedido do usuario ("salve tudo vamos continuar depois").
> **Nada commitado nesta fase** — arquivos prontos, aguardando pedido do usuario.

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

## 3. Regras de design (nao mudar sem analise)

- `correct = (action==REJECT ∧ outcome==REJECT) ∨ (action==NONE ∧ outcome≠REJECT)`.
- Elegivel = `outcome` vazio ∧ `bar_time` parseavel ∧ `now >= bar_time + 630min`.
- Ancora do resultado via `resolve_closed_index` (paridade com `LiveFeatureService`).
- Diagonal v1: preco da zona **congelado** na decisao (aproximacao documentada).
- Reescrita atomica (tmp + `os.replace`); idempotente; CSV antigo inelegivel.
- `DECISIONS.md`: veredito so apos sweep (D30+; cuidado — Fase C planejava D30/D31).

## 4. Proximos passos (ordem exata)

1. **Pedir commit ao usuario** (§3 — push so quando pedir). Stage SO dos
   arquivos da Fase A: `PythonAI/api/app.py`,
   `PythonAI/api/routes/ai.py`, `VisionMap/python/scoreboard.py`,
   `VisionMap/python/resolve_outcomes.py`,
   `VisionMap/python/tests/{test_resolve_outcomes,test_ai_route,test_scoreboard_contract}.py`,
   `VisionMap/PLAN-LACO-APRENDIZADO.md`,
   `VisionMap/python/artifacts/zone_decisions.csv` (migracao — diff grande,
   aceito), `dica.txt`. NAO: `DECISIONS.md`, `ref_levels.py`,
   `test_zone_extractor.py`, `auto_zonemap*`, `zones/**`, `magic/**`
   (sessao paralela Fase 5). Mensagem: `[VISIONMAP] Fase A laco de
   aprendizado: bar_time + resolve_outcomes + guard honesto + loop API`.
2. **Fase B — validar ao vivo**: subir a API, rodar tester/demo; novas
   decisoes passam a logar `bar_time`; apos 630min rodar resolver e ver
   `resolvidas > 0` + `zone_scores.json` nascer.
3. **Fase C — retrain real**: `retrain_request.json` →
   `train_reject.py` + gate estatistico/economico (`backtest_compare`).
4. **Fase D — bigmap**: `zones/zonemap_bigmap.json` ja extraido pela
   sessao paralela (00:13) — validar `time_range` antes de destravar
   merge/walk-forward (Fase 5 do plano de treino).
5. Registro de decisao de produto em `DECISIONS.md` (reler FIM; provavel
   D30+): "treino = dataset do walker; scoreboard = avaliacao/drift/guard".

## 5. Ambiente / estado git (2026-12-19 ~00:45)

- API **morte** (porta 8000 fechada); loop do resolver so roda com API viva.
- Sessao paralela (Fase 5 payoff) ativa/interrompida: gerou
  `zones/zonemap_bigmap.json` + `auto_zonemap.py` + `test_auto_zonemap.py`
  — NAO commitar/mexer daqui (stream A mas outra sessao).
- `zone_decisions.csv` migrado (19 cols), 15.696 linhas, sujo junto com
  linhas novas do tester da outra sessao.
- Nenhum commit desta fase; working tree mistura Fase A + Fase 5.
