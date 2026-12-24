# C3-V — Validation Audit (Decision Capture)

**Data:** 2026-12-18  
**Auditor:** Stream A (opencode, sessão C3-V)  
**Missão:** `C3-V — PythonAI Decision Capture / Validation, Persistence & Integrity Audit`  
**Escopo auditado (somente):** `PythonAI/db/models.py`, `PythonAI/db/migrations/0003_ai_decision_capture.sql`, `PythonAI/db/session.py`, `PythonAI/db/repository.py`, `PythonAI/api/ai_contract.py`, `PythonAI/api/routes/ai.py`, `PythonAI/strategies/aurum/decision.py`, `PythonAI/api/app.py`, `PythonAI/tests/test_db_decision_capture.py` (+ testes direcionados de contrato/endpoint).  
**Fora de escopo (não alterado):** MQL5, Dashboard, VisionMap, lógica BUY/SELL/HOLD, AURUM engine thresholds/gates/risk, treino.

---

## A. Estado da missão

**REPROVADA / PENDENTE (não aprovada).**

Motivos bloqueadores:
- SQLAlchemy **não está declarado** em manifesto do projeto e **não está instalado** no venv `PythonAI/.venv`; o teste DB fica em skip (importorskip) — persistência real **não foi executada**.
- Migração 0003 **não foi executada** contra Postgres/DB de teste real (sem SQLAlchemy/driver/infra PG no ambiente auditado; migration é SQL Postgres, não exercitada por runner).
- Idempotência/rollback/integridade JSON/falhas de DB **não comprovados** por teste real de DB (apenas análise estática).
- Achados contratuais/semânticos: `features_hash == idempotency_key` (não é hash de features/snapshot), `decision_id == idempotency_key` (conceitos colapsados), `context_complete` ignora campos de execução ausentes, normalização temporal assume UTC para datetimes naive (risco de ambiguidade).

Nenhuma correção de código foi aplicada (ver §13/§G).

## B. Dependências

| Item | Evidência | Estado |
|---|---|---|
| Manifesto PythonAI (`requirements.txt`/`pyproject.toml`/`setup.*`/`Pipfile`) | Ausentes em `PythonAI/` e raiz; busca por `sqlalchemy` em manifests = vazio | **SQLAlchemy NÃO declarado** |
| SQLAlchemy no venv | `pip show sqlalchemy` => not found | **Ausente** |
| Driver PostgreSQL no venv | `pip show psycopg` / `psycopg2` => not found | **Ausente** |
| Python venv | `Python 3.12.10` (`PythonAI/.venv`) | OK |
| httpx | instalado `0.29.0` (endpoint test roda) | OK |
| fastapi/pydantic | `fastapi 0.168.3`, `pydantic 2.14.4` | OK |

Diagnóstico: o skip é **correto** dado o ambiente (`pytest.importorskip("sqlalchemy")`), mas a missão falha no critério "SQLAlchemy/dependências resolvidos" e "testes DB executados sem skip". Como não há declaração de dependência, **não instalei nada** (regra §4: não adicionar dependências sem aprovação).

## C. Estado inicial / final do worktree (Git)

### Inicial = Final (inalterado por esta auditoria)
`git status --short` (idêntico no início e no fim):
- Modificados (pré-existentes): `Docs/status/HANDOFF-HEUR-GATES-2026-12-17.md`, `MQL5/Config/RobotConfig.mqh`, `PythonAI/api/ai_contract.py`, `PythonAI/api/app.py`, `PythonAI/api/mt5_client.py`, `PythonAI/api/routes/ai.py`, `PythonAI/backtesting/data_loader.py`, `PythonAI/db/models.py`, `PythonAI/strategies/aurum/decision.py`, `PythonAI/strategies/aurum/engine.py`, `VisionMap/python/artifacts/zone_decisions.csv`, `VisionMap/python/artifacts/zone_decisions_tester.csv`, `VisionMap/python/tests/test_no_lookahead.py`, `VisionMap/study/diagonais/INDEX.md`, `build-ea.ps1`, `i.md`.
- Untracked (pré-existentes): `Docs/research/`, `Docs/status/BACKLOG-EXECUCAO-2026-12-18.md`, `Docs/status/M1-T4-TIME-NORMALIZATION.md`, `Docs/status/R6-DATA-CAPTURE-INSTRUMENTATION-2026-12-18.md`, `PythonAI/backtesting/sr_compare.py`, `PythonAI/db/migrations/0003_ai_decision_capture.sql`, `PythonAI/db/repository.py`, `PythonAI/db/session.py`, `PythonAI/marketdata/`, `PythonAI/strategies/sr/`, `PythonAI/tests/test_data_loader_marketdata.py`, `PythonAI/tests/test_db_decision_capture.py`, `PythonAI/tests/test_marketdata_*.py`, `PythonAI/tests/test_sr_*.py`, `VisionMap/study/diagonais/*` etc.
- Alterações próprias desta auditoria: **apenas** `Docs/research/C3-V-VALIDATION-AUDIT.md` (este ficheiro).
- 4 ficheiros do stash **não alterados**: `VisionMap/python/heur_gates.py`, `VisionMap/python/sweep_gates.py`, `VisionMap/python/tests/test_heur_gates.py`, `dica.txt`.

Stash preservado (não tocado): `stash@{0}: opencode-temp-resolve-c3` (contém os 4 ficheiros acima), mais `stash@{1..3}`.

## D. Auditoria do modelo de dados (V2)

### `PythonAI/db/models.py` (AIDecision)
Campos C3 presentes: `decision_id`, `run_id`, `features_hash`, `bar_time_m5/m15/h1` (nullable), `gates_json`, `context_json`, `context_complete` (bool, default False), `missing_fields_json`, `provenance` (default `captured`), `signal_id`, `execution_id`, `idempotency_key`. OK estruturalmente.

Observações:
- `idempotency_key` tem `index=True` e `UniqueConstraint("idempotency_key", name="uq_ai_decisions_idempotency_key")` no `__table_args__` **e** migration cria unique index com mesmo nome — redundante mas compatível.
- `decision_id` é indexado mas **não unique**; no contrato recebe o mesmo valor do `idempotency_key` (ver §F). Conceitos distintos no spec, colapsados na implementação.
- `bar_time_m5/m15/h1` são `String(64)` (não DateTime) — armazena ISO string; coerência depende do produtor.
- `gates_json/context_json/missing_fields_json` como `Text` (JSON serializado string) — aceitável; sem validação de schema.
- `provenance` default `captured` (fixo) — não distingue `reconstructed`/`unavailable`; execução payload usa `provenance: "unavailable"` no JSON mas persistência grava `resp.provenance` (`captured`).
- Campos de TradeRecord adicionados (MAE/MFE/slippage/spread/ids/provenance/missing_fields_json): todos nullable/default seguro (`unknown`/`''`) — **não fabricam valores**. OK.

### `PythonAI/db/migrations/0003_ai_decision_capture.sql`
- Postgres-oriented (`alter table if exists`, `add column if not exists`, `create unique index if not exists`, `double precision`, `boolean`).
- Idempotente para reexecução (IF NOT EXISTS). Boa prática.
- Adiciona colunas com `not null default ''/false` em `ai_decisions` — não destrói dados, mas atribui default a linhas existentes (semântica aceitável para backfill, porém "default não fabrica"? para flags `context_complete=false` é seguro; para `provenance='captured'` pode rotular linhas antigas incorretamente).
- Não remove/renomeia colunas, sem DROP/TRUNCATE. OK.
- Não compatível diretamente com SQLite (tipos/DDL) — mas projeto não declara target DB runner; testes usam `create_all`.

## E. Migration (V3) — NÃO VALIDADA EM DB REAL

| Verificação | Resultado |
|---|---|
| Executada em DB de teste limpa | **NÃO EXECUTADO** (sem SQLAlchemy/PG) |
| Aplicada sobre schema anterior | **NÃO EXECUTADO** |
| Compatibilidade sequência (0001 gann, 0002 supabase, 0003) | Estática: 0003 só faz ADD COLUMN/INDEX IF NOT EXISTS em `ai_decisions`/`trade_records`; 0001 cria gann_*, 0002 cria trade_history — **sem colisão aparente**. Não prova execução. |
| Índices/UNIQUE criados | Estática: sim. Real: não comprovado. |
| UNIQUE funciona | **NÃO COMPROVADO** |
| Rastreabilidade "já aplicada" | **Não existe** mecanismo de tracking de migration (env.py é placeholder; sem Alembic funcional). |
| Risco destruição dados | Baixo por inspeção (somente ADD/INDEX). |

## F. Persistência / testes DB (V4) — NÃO EXECUTADOS

Teste `PythonAI/tests/test_db_decision_capture.py`: **SKIPPED** (`1 skipped in 0.13s`) por `pytest.importorskip("sqlalchemy")` — esperado dado ambiente.

Cobertura do teste existente (inspeção): cobre inserção + idempotência mesma chave (1 linha). **Não cobre**: decisões distintas, valores ausentes/null explícitos (spread/slippage/MAE/MFE/execution_id), integridade JSON round-trip, isolamento contra tabelas operacionais reais, falhas de constraint/timeout/commit/serialização, nem confirmação de que campos novos (bar_time_m5/m15/h1, gates/context/missing/provenance/signal/execution/run_id/features_hash) persistem e leem corretamente.

Execução real pedida (A-F): **bloqueada** por dependência ausente não declarada.

## G. Falhas de DB / fail-safe (V5)

Análise estática:
- `persist_decision_best_effort()` captura `Exception` amplo, retorna string erro; **nunca levanta** para o caller. Bom para não quebrar fluxo.
- `session_scope()` faz `rollback` em exceção e `close` no finally. Bom.
- Route `/ai/decision`: calcula `resp = make_decision(request)` **antes** de persistir; em erro de persistência só anota `missing_fields` + `context_complete=False` via `model_copy`; **não altera** `action/confidence/entry/sl/tp/rr/reason/idempotency_key`. **Decisão de trading preservada.** Bom.
- Route tem `try/except Exception: pass` externo — mesmo erro inesperado na anotação não quebra resposta.
- App bootstrap DB: `create_all` sob try/except, só printa. Não bloqueia API.
- Riscos encontrados:
  - `print(f"[db] bootstrap skipped: {exc}")` pode vazar detalhe de infra (não credencial explícita, mas info de erro) em stdout.
  - `save_decision()` faz `session.rollback()` ao capturar `IntegrityError` e depois consulta; isso descarta trabalho pendente anterior na mesma sessão (uso atual é single-save; risco teórico).
  - `persist_decision_best_effort()` importa dentro da função (ok) e engloba tudo; retorna `db_import_error`/`db_persist_error:{type}` — não expõe credenciais.
  - Não há timeout por operação além de `pool_timeout` no engine (connect); sem timeout de statement.
  - `create_all` no startup **não aplica migration 0003** em DB existente; pode divergir de schema real (risco operacional).

## H. Contrato API (V6)

Campos adicionados na response (opcionais/novos): `bar_time_m5/m15/h1`, `run_id`, `decision_id`, `features_hash`, `context_complete`, `missing_fields`, `gates`, `context`, `provenance`, `execution`. Campos anteriores preservados. Request mantém campos anteriores e adiciona novos opcionais com defaults (`extra="forbid"` mantido — quebra clientes que enviem campos desconhecidos, mas não quebra clientes antigos válidos).

Compatibilidade: **parcialmente compatível para trás** (response aditiva; request aditiva com defaults). Sem quebra óbvia para consumidores existentes.

Achados:
- `decision_id = idempotency_key` (mesmo valor). Spec pede verificar se são conceitos diferentes — aqui **não são**.
- `features_hash = idempotency_key = hash(symbol, bar_time, direction, entry_price, model_version)`. **Não é hash de features/snapshot/gates/contexto**; nome enganoso face ao requisito R6 ("features_hash reprodutível a partir do snapshot").
- `provenance` resposta sempre `captured`; execução `provenance` é `unavailable` (inconsistência interna).
- `context_complete` considera só run_id + bar_time_m5/m15/h1; ignora spread/slippage/mae_mfe/execution_id ausentes (mas estes ficam em `missing_fields`) — ambíguo.
- Falha de persistência torna `context_complete=false` mesmo quando contexto MTF estava completo (efeito colateral de metadata, não de decisão).

## I. Segurança temporal / no-lookahead (V7)

- `bar_time`/m5/m15/h1: aceites como `datetime` ou string; parse substitui `.` e espaço. Sem validação "barra fechada", sem rejeição de futuro, sem validação de monotonia m5<=m15<=h1, sem verificação de formação de vela.
- `_iso()` assume UTC quando tzinfo ausente (`replace(tzinfo=timezone.utc)`) — **normalização implícita perigosa** (naive local seria rotulado UTC). Não confirma timezone real Exness/servidor.
- O teste de contrato passa `tzinfo=timezone.utc` (bom), mas nada força isso no runtime.
- Não há evidência de uso de candle futuro; também não há guarda que impeça. **Incompleto para comprovar no-lookahead**.

## J. Correlação DECISION -> SIGNAL -> EXECUTION (V8)

- `decision_id`/idempotency_key gerados deterministicamente pelo motor; `run_id`/`signal_id` vêm do request (pass-through). `execution_id` sempre `None`.
- Não fabrica IDs (além do determinístico). Boa.
- Não associa por proximidade temporal. Boa.
- Estados incompletos representados (`execution_id=None`, execution fields null, missing_fields). Parcialmente bom.
- Mas falta cadeia persistida/signal/execution real (C4/C3 futuro) e falta teste de correlação.

## K. Testes / regressão (V9)

Comando (venv PythonAI):
- `pytest PythonAI/tests/test_aurum_decision_contract.py PythonAI/tests/test_ai_decision_endpoint.py PythonAI/tests/test_db_decision_capture.py -q` => **10 passed, 1 skipped, 1 warning** (3.87s). Skip = `test_db_decision_capture.py` (SQLAlchemy ausente). Warning = StarletteDeprecationWarning sobre httpx/testclient.
- `pytest PythonAI/tests/test_db_decision_capture.py -vv` => **1 skipped** (SQLAlchemy).
- Suíte completa `pytest PythonAI/tests -q` (timeout 20min; terminou) => **347 passed, 1 skipped, 2 failed, 1 warning** em 151.06s.

Falhas na suíte completa (não relacionadas a C3, mas presentes no worktree/estado atual):
1. `PythonAI/tests/test_gann_map.py::test_update_finds_reference_anchor_on_real_m15` — assert `3570.683 == 3426.481 ± 0.5`
2. `PythonAI/tests/test_gann_map.py::test_grid_covers_reference_levels_within_half_step` — `ref 3560.0 fora da grade (dist=10.68)`

Essas falhas são fora do escopo C3 (gann_map); não foram introduzidas por esta auditoria (nenhuma mudança de código). Impactam o critério "suíte completa terminar sem falhas não justificadas" => **não satisfeito**.

## L. Correções aplicadas

**Nenhuma.** Nenhum ficheiro de código/configuração foi alterado por esta auditoria. Apenas este relatório foi criado.

## M. Critérios de aprovação (veredito)

1. SQLAlchemy/deps resolvidos — **FALHOU** (não declarado, ausente).
2. Testes DB executados sem skip — **FALHOU** (skipped).
3. Migration validada em DB isolada — **FALHOU** (não executada).
4. Inserção/leitura reais — **NÃO COMPROVADO**.
5. Idempotência comprovada — **NÃO COMPROVADO** (teste skip; lógica parece ok estaticamente).
6. Falhas DB não alteram decisões — **APROVADO por análise estática** (código preserva action); sem teste de falha simulada.
7. Contrato API compatível — **APROVADO com ressalvas** (aditivo; `features_hash/decision_id` semântica fraca).
8. Timestamps causalmente válidos — **FALHOU/NÃO COMPROVADO** (naive->UTC implícito; sem guardas closed-bar/futuro/ordem MTF).
9. Correlação IDs consistente — **PARCIAL** (pass-through; sem cadeia real; decision_id==idempotency_key).
10. Testes direcionados passam — **APROVADO** (10 passed, 1 skipped).
11. Suíte completa sem falhas não justificadas — **FALHOU** (2 falhas gann_map pré-existentes/fora de C3; 1 skip DB).
12. Nenhuma decisão operacional modificada — **APROVADO** (sem alteração de lógica AURUM/BUY/SELL/HOLD).

## N. Artefactos

| Artefacto | SHA-256 |
|---|---|
| `PythonAI/db/models.py` | `C6616FE65BEA4EEF9CBFB6BD45931CE859FBFC49DF1123110418EC8326378503` |
| `PythonAI/db/migrations/0003_ai_decision_capture.sql` | `DF57C4DAD3A594761D592F29F1A26E4666B79F968227CF7AC50AA0D81D45E20A` |
| `PythonAI/db/session.py` | `F09B952B42542C0498ED3258DB619CF9557291D3E120248C249F678412D7F078` |
| `PythonAI/db/repository.py` | `59E691CA0387708184C8415B595AB05032DCBB51260BF0514A957B691F37E873` |
| `PythonAI/api/ai_contract.py` | `9F37942C9AC56B746BDADF1299A80E7E879E36AE5EAB222C40371E6730EF8978` |
| `PythonAI/api/routes/ai.py` | `9E47AF1C79C86705320A494D6984FDEFB7A89CBFAD85B7B0AABD28877EA0F455` |
| `PythonAI/strategies/aurum/decision.py` | `0A9D3784D717109C85180F754FC17EECCC8D84269BDA11FC05DF19E8FDBF64D2` |
| `PythonAI/api/app.py` | `3DD2170AA6E81D353960E9C6070FABAA0E23EC9BE2F46298C395BFA77E877153` |
| `PythonAI/tests/test_db_decision_capture.py` | `697A33E3AD4FD53FF2CFF4FC32C7F305FDAE98588F6FA1D840A6451597CEF765` |

## O. Recomendações técnicas (sem implementar)

1. Declarar dependência DB (SQLAlchemy + driver) no manifesto aprovado do projeto; só então instalar no venv e reexecutar V4.
2. Fazer `features_hash` representar hash real do snapshot/features (não idempotency_key); separar semanticamente `decision_id` de `idempotency_key`.
3. Validar/recusar timestamps naive ou exigir timezone explícita; validar ordem causal `bar_time_m5/m15/h1` e "barra fechada" (sem futuro/formação).
4. Adicionar testes DB reais: insert+read campos completos, idempotência por constraint, decisões distintas, JSON round-trip, NULLs, falhas DB simuladas (commit/constraint/conexão) garantindo ação inalterada.
5. Tratar `context_complete/provenance` com semântica inequívoca (MTF completo vs captura completa; provenance capturado vs indisponível).
6. Adicionar runner/mecanismo de tracking de migration (ou documentar create_all vs SQL migrations).
