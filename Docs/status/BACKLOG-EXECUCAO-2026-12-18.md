# QUAN5 / PythonAI ? Backlog de Execu??o (Diagn?stico + Plano)

**Data:** 2026-12-18  
**Autor:** STREAM A (CEO, opencode)  
**Escopo:** PythonAI + VisionMap + Docs (sem MQL5, sem Dashboard).  
**Fontes de verdade:** inspe??o do reposit?rio + `AGENTS.md` + `Docs/Architecture.md` + `Docs/RiskRules.md` + `VisionMap/DECISIONS.md`.

> Este documento converte a arquitetura/avalia??o em backlog execut?vel. **Nenhum c?digo novo do backlog foi implementado nesta etapa** (ver nota de estado real). Sem dados/m?tricas inventadas: onde falta evid?ncia, estado = `PENDENTE-DADOS`.

---

## 0. Nota de estado real (transpar?ncia)

- Sess?o anterior (mesmo dia, autorizada pelo usu?rio) iniciou c?digo de contrato: `PythonAI/strategies/aurum/decision.py`, `PythonAI/api/ai_contract.py`, `POST /ai/decision` em `PythonAI/api/routes/ai.py`, modelos DB em `PythonAI/db/models.py`, testes `PythonAI/tests/test_aurum_decision_contract.py` e `PythonAI/tests/test_ai_decision_endpoint.py`. **N?o commitado/pushado**; su?te PythonAI: 198 passed, 1 skipped (httpx ausente no venv) ? evid?ncia local desta sess?o.
- O backlog abaixo trata esses itens como *iniciados/n?o integrados* (falta DB wiring real, migra??es, frescor de dados, idempotency store, hardening AURUM).

---

## 1. Diagn?stico real do reposit?rio

### 1.1 Governan?a / limites (evid?ncia)
- `AGENTS.md` ?1/?1.1/?3/?6: stream A dona `VisionMap/**, dataset/**, PythonAI/**, Docs/status/HEUR-GATES*...`; **MQL5 pausado** para B (?n?o edita MQL5/**, n?o compila MetaEditor, n?o roda tester/MT5?); Dashboard stream C (Dilla). Exce??o Fortuna n?o altera pausa por designa??o; commits mistos s? com pedido. Push s? quando usu?rio pedir.
- `Docs/Architecture.md`: camadas MQL5 / PythonAI / DB / Dashboard; fluxo BOOM?RiskEngine?TradeEngine.
- `Docs/RiskRules.md`: RiskEngine autoridade final (DD di?rio/semanal, perdas consecutivas, cooldown, stop de equity, margem, lotes).

### 1.2 M?dulos implementados (evid?ncia por caminho)
| ?rea | Estado | Evid?ncia |
|---|---|---|
| AURUM indicadores/bias/clock/structure/confirm/order/engine (determin?stico) | Implementado (b?sico) | `PythonAI/strategies/aurum/{indicators,bias,clock,structure,confirmation,order,engine}.py` |
| AURUM decis?o HOLD-fail-safe (contrato) | Iniciado (n?o integrado) | `PythonAI/strategies/aurum/decision.py`, `PythonAI/api/ai_contract.py` |
| API FastAPI + bridge file EA | Implementado | `PythonAI/api/app.py`, `api/bridge.py`, `api/routes/{status,control,config,history,logs,source,ai}.py` |
| `/ai/score` VisionMap (zona) | Implementado | `PythonAI/api/routes/ai.py` (score, cache modelo, guardrails drift/stale/pin) |
| `/ai/decision` AURUM | Iniciado | `PythonAI/api/routes/ai.py` (`make_decision`, persist best-effort) |
| Loader OHLC MT5 CSV + sint?tico | Implementado (m?nimo) | `PythonAI/backtesting/data_loader.py` |
| Backtester (SL/TP/spread/slip/BE) | Implementado (b?sico) | `PythonAI/backtesting/backtester.py` |
| Walk-forward chunks OOS | Implementado (b?sico) | `PythonAI/backtesting/walk_forward.py` |
| Report m?tricas | Implementado | `PythonAI/backtesting/report.py`, `analytics/performance.py` |
| SMC/BOOM structure context | Implementado (BOOM) | `PythonAI/strategies/boom/{structure_context,confluence,decision,engine}.py` |
| VisionMap pipeline/gates/modelo | Implementado/maduro | `VisionMap/python/*`, testes `VisionMap/python/tests` (214 passed hist?rico) |
| DB models (ORM) | Iniciado (n?o wired) | `PythonAI/db/models.py` (`AIDecision, TradeRecord, ModelMetric`) |
| DB migrations | Incompleto/placeholder | `PythonAI/db/migrations/env.py` (placeholder), `0001_gann_scoreboard.sql` (gann only) |
| Testes PythonAI | Existem (198 pass/1 skip) | `PythonAI/tests/test_*.py` (aurum, backtester, walk_forward, boom, bridge, api routes indireto etc.) |

### 1.3 M?dulos incompletos / gaps
- **Data quality/freshness**: sem validador OHLC/duplicados/gaps/timezone/frescor/vela aberta/consist?ncia MTF; `data_loader.py` n?o valida qualidade.
- **SMC formal**: `aurum/structure.py` tem piv?s/FVG/sweep/BOS simples; faltam defini??es matem?ticas congeladas, CHoCH, OB, equal highs/lows, premium/discount, mitigation, invalida??o, testes anti-lookahead por conceito.
- **AURUM engine**: `run_aurum()` retorna `Trade` (backtest) e n?o decis?o de protocolo completa (clock_status, m15_structure, m5_confirmation, invalidation_reason, data_timestamp, reasoning_summary, decision_id, confidence calibrada). Regras de unanimidade impl?citas, n?o auditadas como contrato.
- **DB**: sem `engine/session` factory, sem Alembic config funcional, sem reposit?rio, sem idempotency constraint real, sem migration para `ai_decisions/trade_records/model_metrics`.
- **Backtest realismo**: sem comiss?o/swap XAUUSD spec, sem slippage model por sess?o, sem Monte Carlo/stress formal, sem split in/out documentado por per?odo, sem reconcilia??o com specs de s?mbolo.
- **ML**: inexistente para AURUM (s? VisionMap); sem calibra??o/probabilidade real.
- **Seguran?a/ops**: bridge/control sem auth/nonce (arquivo local); sem health endpoint completo; credenciais/config local em `Config/dashboard_config.json` (paths m?quina).

### 1.4 Contratos/interfaces existentes
- `POST /ai/score` req/resp: `VisionMap/python/schemas.py` (`ScoreRequest/ScoreResponse`).
- `POST /ai/decision` req/resp: `PythonAI/api/ai_contract.py` (`aurum.decision_request.v1` / `aurum.decision_response.v1`).
- Bridge file EA: `PythonAI/api/bridge.py` (status/control, commandId echo, stale handling).
- MQL5 IA: `MQL5/Core/Interfaces/IAIDecisionLayer.mqh` (fora de escopo de edi??o; pausa).
- Risk veto: `MQL5/Engines/RiskEngine.mqh` (autoridade final; pausa).

### 1.5 Duplica??o / d?vida t?cnica
- Duplica??o conceitual SMC: `aurum/structure.py` vs `boom/structure_context.py`/`boom/confluence.py` (regras diferentes, mesmos nomes). Risco: diverg?ncia silenciosa.
- `PythonAI/db/models.py` continha placeholder `# SQLAlchemy ORM models.` antes; agora iniciado mas desalinhado com migra??es (migra??o existente ? gann_scoreboard, n?o decis?es).
- Persist?ncia `/ai/decision` ? best-effort por env `QUAN5_DB_URL` sem session factory/migration ? n?o confi?vel para auditoria.
- `api/routes/ai.py` mistura VisionMap score + AURUM decision (ok por ora) mas cresce em responsabilidade.
- Config `dashboard_config.json` com paths absolutos de m?quina/local.
- Sem `pyproject`/`requirements` pinado no root PythonAI (deps impl?citas no venv).

### 1.6 Integra??es j? iniciadas
- PythonAI?EA por arquivos (bridge) ? implementado.
- PythonAI?VisionMap model artifacts ? implementado.
- PythonAI?Postgres ? **n?o integrado** (s? ORM esqueleto; sem migrations/engine).
- PythonAI?MT5 execu??o de decis?o ? **n?o iniciado** (EA pausado).

### 1.7 Depend?ncias entre componentes
- Data Quality -> SMC/AURUM/backtest/ML (bloqueante).
- DB migrations/wiring -> persist?ncia audit?vel do `/ai/decision`.
- SMC formal -> AURUM determin?stico confi?vel.
- AURUM determin?stico + backtest OOS -> baseline aprovada.
- Baseline aprovada -> ML.
- Contrato decis?o congelado + EA autorizado -> integra??o MQL5.

### 1.8 D?vida t?cnica relevante
- Sem valida??o de frescor/timezone Exness no caminho de decis?o.
- Sem idempotency persistida (s? hash determin?stico no payload).
- Sem testes de integra??o Postgres.
- Falta normaliza??o de timezone/vela aberta (risco lookahead operacional).
- `RiskRules.md` e crit?rios de promo??o de gates (VisionMap) coexistem; crit?rios de promo??o ?real? precisam de fonte ?nica (conflito potencial a resolver).

---

## 2. Arquitetura atual vs pretendida

| Camada | Atual (evid?ncia) | Pretendida | Gap |
|---|---|---|---|
| Market data | CSV loader simples (`data_loader.py`) | Pipeline validado XAUUSD (OHLC/tempo/frescor/MTF/origem) | valida??es + freshness gate + timezone Exness |
| SMC | Piv?s/FVG/sweep/BOS b?sicos (`aurum/structure.py`) | SMC determin?stico formal (BOS/CHoCH/BSL/SSL/EQH/EQL/OB/FVG/imbalance/premium-discount/mitigation) | spec matem?tica + testes no-lookahead |
| Decision engine | `run_aurum` (trades) + `decision.py` (contrato m?nimo) | AURUM 4-pilares un?nime => decis?o protocolo completa | objeto decis?o audit?vel + unanimidade expl?cita |
| Contrato | `/ai/decision` v1 iniciado | contrato congelado, versionado, idempotente | idempotency store, compat, valida??o frescor/dados |
| Risco/execu??o | RiskEngine MQL5 (pausado p/ integra??o) | MQL5 consome inten??o e veta por risco (autoridade final) | integra??o EA (bloqueada por pausa AGENTS ?1.1) |
| Persist?ncia | ORM esqueleto + migra??o gann | Postgres audit?vel (decis?es/erros/modelos/m?tricas) | migrations+engine+repo+testes integra??o |
| Backtest | backtester/walk-forward b?sico | OOS/walk-forward com custos XAUUSD realistas + stress/MC | specs s?mbolo, comiss?o/slip, MC/stress, relat?rio promo??o |
| ML | VisionMap separado; AURUM sem ML | ML s? ap?s baseline aprovada | feature/label causal + calibra??o + drift |
| Observabilidade | status/logs b?sicos | health/lat?ncia/qualidade dados/estado modelo | endpoint health + logs estruturados |

## 3. Backlog por milestone (com tarefas)

Legenda prioridade: C=Critical, H=High, M=Medium, L=Low. Estados: Pending/In Progress/Blocked.  
Agentes: PyAI=PythonAI Agent, AUR=AURUM Strategy Agent, QR=Quant Research Agent, DBA=Database Agent, QA=QA/Security Agent, TL=Tech Lead.

### MILESTONE 0 ? Auditoria t?cnica (conclu?da nesta entrega)
Crit?rio de aceite: relat?rio com caminhos/evid?ncias/gaps/deps/riscos. **Evid?ncia:** este documento.

| ID | Milestone | Tarefa | Resp. | Pri | Depend?ncias | Ficheiros | Crit?rio de aceita??o | Evid?ncia | Estado |
|---|---|---|---|---|---|---|---|---|---|
| M0-T1 | M0 | Inventariar m?dulos/contratos/testes/integra??es | TL+PyAI | C | - | repo inteiro | lista com caminhos + estado real | sec.1 | Done |
| M0-T2 | M0 | Mapear d?vidas, duplica??es e depend?ncias | TL | C | M0-T1 | sec.1.5-1.8 | deps e riscos expl?citos | sec.1.5-1.8,4,8 | Done |

### MILESTONE 1 ? Data Quality e Market Data Pipeline
Crit?rio de aceite (milestone): dados inv?lidos/stale/futuros => HOLD/nunca BUY/SELL; rejei??es com raz?o; testes automatizados.

| ID | Milestone | Tarefa | Resp. | Pri | Depend?ncias | Ficheiros | Crit?rio de aceita??o | Evid?ncia | Estado |
|---|---|---|---|---|---|---|---|---|---|
| M1-T1 | M1 | Definir spec `MarketBar`/dataset (OHLCV, spread, tz, source, is_closed) | PyAI | C | M0 | `PythonAI/marketdata/__init__.py` (novo), `PythonAI/backtesting/data_loader.py` | schema ?nico documentado; loader retorna campos obrigat?rios | doc + teste unit | Done (2026-12-18, parcial: MarketBar+from_mapping; loader n?o alterado) |
| M1-T2 | M1 | Validador OHLC (high>=low, open/close dentro, pre?os>0, volume>=0) | PyAI | C | M1-T1 | `PythonAI/marketdata/validator.py` (novo) | cada viola??o retorna raz?o estruturada; inv?lido nunca passa | testes unit (casos positivos/negativos) | Done (2026-12-18) |
| M1-T3 | M1 | Valida??o cronol?gica (ordem estrita, duplicados, gaps por timeframe) | PyAI | C | M1-T1 | `marketdata/validator.py` | dup/gap/timestamp inv?lido detectados com ?ndice/ts | testes unit | Done (2026-12-18) |
| M1-T4 | M1 | Normaliza??o temporal + timezone Exness/servidor (config) | PyAI+TL | C | M1-T1 | `marketdata/time_normalize.py` (novo), `Docs/status/M1-T4-TIME-NORMALIZATION.md` (doc) | timestamps consistentes; convers?o documentada; sem hardcode silencioso | testes unit + doc | Done (2026-12-18) |
| M1-T5 | M1 | Freshness gate (max age por TF) + candle aberta | PyAI | C | M1-T4 | `marketdata/freshness.py` (novo) | stale/open candle => `HOLD` reason=`data_stale|candle_open` | testes unit | Pending |
| M1-T6 | M1 | Consist?ncia M5/M15/H1 (alinhamento, sem futuro) | PyAI | H | M1-T3,M1-T4 | `marketdata/mtf_align.py` (novo) | desalinhamento/futuro detectado; nunca usa barra futura | testes unit + propriedade no-lookahead | Pending |
| M1-T7 | M1 | Integrar gate no `/ai/decision` e no engine | PyAI | C | M1-T2..T6 | `PythonAI/api/ai_contract.py`, `api/routes/ai.py`, `strategies/aurum/decision.py` | dado inv?lido/stale => HOLD com raz?o t?cnica | testes endpoint/unit | Pending |
| M1-T8 | M1 | Proveni?ncia de dados (source, hash/intervalo) | PyAI | H | M1-T1 | `marketdata/provenance.py` (novo), `db/models.py` (campo) | decis?o registra origem/freshness | teste integra??o leve | Pending |
| M1-T9 | M1 | Falhas de alimenta??o (missing feed) => HOLD | PyAI+QA | C | M1-T5 | `api/ai_contract.py` | exce??o/feed ausente => HOLD reason=`data_unavailable` | teste | Pending |

### MILESTONE 2 ? PostgreSQL e Decision Contract
Crit?rio de aceite: migrations up/down/clean; persist?ncia correta; sem duplicados por idempotency; falha DB n?o derruba decis?o (fail-safe) mas ? registrada; testes integra??o.

| ID | Milestone | Tarefa | Resp. | Pri | Depend?ncias | Ficheiros | Crit?rio de aceita??o | Evid?ncia | Estado |
|---|---|---|---|---|---|---|---|---|---|
| M2-T1 | M2 | Config DB (env `QUAN5_DB_URL`, pool, timeout) | DBA+PyAI | C | M0 | `PythonAI/db/session.py` (novo), `api/config.py` (somente leitura compat) | conecta/desconecta limpo; timeout configur?vel | teste unit (sqlite) + doc env | Pending |
| M2-T2 | M2 | Migrations versionadas para decis?es/metrics/trades | DBA | C | M2-T1 | `PythonAI/db/migrations/` (alembic real ou SQL versionado documentado) | roda em DB limpa e existente; inclui 0001 gann + 0002 decisions | teste integra??o PG | Pending |
| M2-T3 | M2 | Constraint idempotency (unique symbol+idempotency_key ou decision_id) | DBA | C | M2-T2 | migration + `db/models.py` | duplicado n?o cria 2a linha; retorna conflito tratado | teste integra??o | Pending |
| M2-T4 | M2 | Reposit?rio persist?ncia (save_decision, save_error, list) | PyAI | C | M2-T1,M2-T2 | `PythonAI/db/repository.py` (novo) | grava decis?o/erro; transa??o at?mica | testes integra??o | Pending |
| M2-T5 | M2 | Integrar `/ai/decision` com repo (best-effort->configur?vel) | PyAI | H | M2-T4,M1-T7 | `api/routes/ai.py`, `api/ai_contract.py` | decis?o v?lida persiste; falha DB => resposta HOLD-safe? (definir: decis?o calculada retorna, erro logado) documentado | teste | Pending |
| M2-T6 | M2 | Versionar modelo + proveni?ncia no registro | PyAI | H | M2-T4 | `db/models.py`, `api/ai_contract.py` | campos model_version/data_timestamp/source persistidos | teste | Pending |
| M2-T7 | M2 | Testes integra??o Postgres (CI/local) | QA | C | M2-T2 | `PythonAI/tests/integration/test_db_decisions.py` (novo) | clean DB + rerun migrations + dup + failover | evid?ncia pytest | Pending |

### MILESTONE 3 ? Formaliza??o matem?tica do SMC
Crit?rio de aceite: determin?stico, sem futuro, eventos com candles/n?veis justificativos, testes pos/neg/no-repaint.

| ID | Milestone | Tarefa | Resp. | Pri | Depend?ncias | Ficheiros | Crit?rio de aceita??o | Evid?ncia | Estado |
|---|---|---|---|---|---|---|---|---|---|
| M3-T1 | M3 | Spec SMC (defini??o matem?tica/params/confirma/invalida??o) | AUR+QR | C | M1-T1 | `Docs/status/SMC-SPEC-2026-12-18.md` (novo) | 1 se??o por conceito (12) com f?rmula e exemplos | doc revisado TL | Pending |
| M3-T2 | M3 | Implementar swings HH/HL/LH/LL + BOS/CHoCH | AUR | C | M3-T1,M1-T3 | `PythonAI/strategies/aurum/structure.py` (refatorar) | mesmo input => mesmo output; sem barra futura | testes unit | Pending |
| M3-T3 | M3 | Liquidez BSL/SSL, equal highs/lows, sweep | AUR | C | M3-T2 | `strategies/aurum/structure.py` | sweep confirmado s? ap?s candle de varredura fechado; n?veis registrados | testes unit | Pending |
| M3-T4 | M3 | OB/FVG/imbalance/premium-discount/mitigation | AUR | H | M3-T2 | `strategies/aurum/structure.py` | evento carrega candles/n?veis; invalida??o expl?cita | testes unit | Pending |
| M3-T5 | M3 | Harness anti-lookahead/no-repaint SMC | QA+QR | C | M3-T2..T4 | `PythonAI/tests/test_smc_no_lookahead.py` (novo) | mutar barras futuras n?o altera eventos passados | teste | Pending |
| M3-T6 | M3 | Casos positivos/negativos por conceito | QA | H | M3-T2..T4 | `PythonAI/tests/test_smc_*.py` | >=1 pos + >=1 neg por conceito | pytest | Pending |

### MILESTONE 4 ? AURUM Deterministic Engine
Crit?rio de aceite: 4 pilares audit?veis, unanimidade expl?cita, HOLD em falta/conflito/dado inv?lido, reproduz?vel.

| ID | Milestone | Tarefa | Resp. | Pri | Depend?ncias | Ficheiros | Crit?rio de aceita??o | Evid?ncia | Estado |
|---|---|---|---|---|---|---|---|---|---|
| M4-T1 | M4 | Contrato de decis?o completo (campos protocolo) | PyAI | C | M2-T6,M1-T7 | `api/ai_contract.py`, `strategies/aurum/decision.py` | todos campos obrigat?rios presentes; HOLD default | teste schema | Pending |
| M4-T2 | M4 | Hardening CLOCK (Exness/UTC, sess?es, rollover, baixa liquidez) | AUR | H | M1-T4 | `strategies/aurum/clock.py` | janelas configur?veis; fora janela => HOLD reason | testes | Pending |
| M4-T3 | M4 | Hardening H1 Bias (tend?ncia/neutral/conflito) | AUR | H | M3-T2 | `strategies/aurum/bias.py` | estado neutro expl?cito; conflito => HOLD | testes | Pending |
| M4-T4 | M4 | Hardening M15 structure + M5 confirmation | AUR | C | M3-T3,M3-T4 | `strategies/aurum/structure.py`, `confirmation.py` | confirma s? com estrutura v?lida; invalida??o documentada | testes | Pending |
| M4-T5 | M4 | Engine un?nime audit?vel (CLOCK+H1+M15+M5) | AUR+PyAI | C | M4-T1..T4 | `strategies/aurum/engine.py` | cada pilar retorna pass/fail+raz?o; 1 falta => HOLD | testes cen?rios | Pending |
| M4-T6 | M4 | C?lculo SL/TP/entry com spec XAUUSD | QR+PyAI | H | M4-T5 | `strategies/aurum/order.py`, `marketdata/symbol_spec.py` (novo) | RR/n?veis consistentes com tick/point | testes | Pending |
| M4-T7 | M4 | Testes de regime (tend?ncia/lateral/transi??o/dados inv?lidos) | QA | C | M4-T5 | `PythonAI/tests/test_aurum_regimes.py` (novo) | matriz de cen?rios passa; sem BUY/SELL em inv?lido | pytest | Pending |

### MILESTONE 5 ? Backtesting e Valida??o Out-of-Sample
Crit?rio de aceite: custos realistas, sem lookahead, OOS/walk-forward executados com dados reais; sem dados => `PENDENTE-DADOS`.

| ID | Milestone | Tarefa | Resp. | Pri | Depend?ncias | Ficheiros | Crit?rio de aceita??o | Evid?ncia | Estado |
|---|---|---|---|---|---|---|---|---|---|
| M5-T1 | M5 | XAUUSD spec (point/tick/contract/comiss?o/swap) versionada | QR | C | M1-T1 | `Config/xauusd_spec.json` (novo) ou doc+loader | valores rastre?veis ? fonte; usados no backtest | doc + teste | Pending |
| M5-T2 | M5 | Custos realistas no backtester (spread/slip/commission) | QR | C | M5-T1 | `backtesting/backtester.py` | PnL muda com custos; sem custo zero default silencioso | testes | Pending |
| M5-T3 | M5 | Walk-forward OOS formal (janelas, warmup, report) | QR | C | M5-T2,M4-T5 | `backtesting/walk_forward.py`, `run_validation.py` | janelas reprodut?veis; sem vazamento | teste + relat?rio | Pending |
| M5-T4 | M5 | M?tricas completas (PF,Sharpe,DD,WR,Expectancy,n,avgW/L,RF,MAE/MFE) | QR | H | M5-T2 | `analytics/performance.py`, `backtesting/report.py` | f?rmulas testadas; NA expl?cito | testes unit | Pending |
| M5-T5 | M5 | Stress/Monte Carlo (quando aplic?vel) | QR | M | M5-T3 | `backtesting/monte_carlo.py` (novo) | distribui??o DD/ru?na reportada | relat?rio | Pending |
| M5-T6 | M5 | Relat?rio promo??o (fonte ?nica de crit?rios) | TL+QR | H | M5-T3 | `Docs/status/PROMOTION-CRITERIA.md` (novo) | resolve conflito crit?rios; limiares aprovados | doc (DECIS?O pendente usu?rio) | Blocked (aprova??o) |
| M5-T7 | M5 | Execu??o com dados reais XAUUSD | QR | C | M5-T3,M1-T9 | `dataset/` (fonte) | resultados s? com dataset real versionado | relat?rio; sen?o `PENDENTE-DADOS` | Blocked (dados) |

### MILESTONE 6 ? Prepara??o para Machine Learning (CONDICIONADO)
Crit?rio de aceite: s? inicia ap?s M1-M5 aprovados; ML n?o substitui baseline.

| ID | Milestone | Tarefa | Resp. | Pri | Depend?ncias | Ficheiros | Crit?rio de aceita??o | Evid?ncia | Estado |
|---|---|---|---|---|---|---|---|---|---|
| M6-T1 | M6 | Gate de entrada ML (checklist baseline) | TL | C | M5-T6,M5-T7 | `Docs/status/ML-GATE.md` | baseline aprovada documentada | doc | Blocked |
| M6-T2 | M6 | Feature engineering causal (sem leakage) | PyAI+QR | H | M6-T1 | `PythonAI/ml/` | features com timestamp dispon?vel <= decis?o | testes no-lookahead | Blocked |
| M6-T3 | M6 | Treino walk-forward + calibra??o prob. | QR | H | M6-T2 | `PythonAI/ml/` | Brier/calibra??o reportada; compara com baseline | relat?rio | Blocked |
| M6-T4 | M6 | Drift monitor + pauseAI | PyAI | H | M6-T3 | `api/routes/ai.py`, `ml/` | drift => alerta/pauseAI; sem auto-promo??o | teste | Blocked |


## 4. Responsabilidades, paralelismo e caminho cr?tico

### 4.1 Respons?veis
- **Tech Lead (TL):** arquitetura, contratos, resolu??o de conflitos de crit?rios, aprova??o de mudan?as de interface, integra??o.
- **PythonAI Agent (PyAI):** data pipeline, `/ai/decision`, hardening AURUM (c?digo), integra??o DB no app, observabilidade.
- **AURUM Strategy Agent (AUR):** spec SMC + implementa??o structure/clock/bias/confirmation, unanimidade.
- **Quant Research Agent (QR):** specs XAUUSD, custos, m?tricas, walk-forward/MC/stress, valida??o OOS.
- **Database Agent (DBA):** migrations, schema, ?ndices, idempotency, integridade/backup.
- **QA/Security Agent (QA):** testes (unit/integration/no-lookahead), seguran?a (idempotency/replay/TTL), auditoria.

### 4.2 Paralelismo seguro
- **Paralelo (ap?s M0):** M1-T1..T6 (PyAI) || M2-T1..T2 (DBA) || M3-T1 spec (AUR+QR).
- **Paralelo:** M3-T2..T4 (AUR) || M2-T3..T4 (DBA/PyAI) || M5-T1 (QR).
- **Sequencial:** M1-T7 depende M1-T2..T6; M4 depende M3+M1; M5-T3 depende M4-T5+M5-T2; M6 depende M5 aprovado.

### 4.3 Caminho cr?tico
`M1-T1 -> M1-T2/T3/T4/T5 -> M1-T7 -> M3-T1 -> M3-T2 -> M3-T3/T4 -> M3-T5 -> M4-T5 -> M4-T7 -> M5-T2 -> M5-T3 -> M5-T7 (PENDENTE-DADOS) -> M5-T6 (aprova??o) -> M6`.

DB ? trilha paralela cr?tica para auditoria: `M2-T1 -> M2-T2 -> M2-T3 -> M2-T4 -> M2-T7`.

### 4.4 Mapa por agente (resumo)
- PyAI: M1-T1/T2/T3/T5/T6/T7/T8/T9, M2-T1/T4/T5/T6, M4-T1/T5/T6, M6-T2/T4.
- AUR: M3-T1/T2/T3/T4, M4-T2/T3/T4/T5.
- QR: M3-T1/M3-T5 apoio, M4-T6, M5-T1..T5/T7, M6-T2/T3.
- DBA: M2-T1/T2/T3/T7.
- QA: M1-T9, M2-T7, M3-T5/T6, M4-T7, revis?o seguran?a.
- TL: M0, M5-T6, M6-T1, decis?es de contrato/crit?rio.

## 5. Crit?rios de aceita??o por milestone (consolidado)

- **M0:** diagn?stico com caminhos/evid?ncias; sem c?digo.
- **M1:** inv?lido/stale/futuro/vela aberta => HOLD (nunca BUY/SELL); raz?es t?cnicas; testes cobrindo falhas; timestamps consistentes M5/M15/H1. Sem dataset real => valida??o marcada `PENDENTE-DADOS`.
- **M2:** decis?o v?lida persiste 1x; duplicado bloqueado; inv?lida rejeitada; DB down n?o quebra resposta (falha logada); migrations ok em DB limpa e existente; testes integra??o PG.
- **M3:** 12 conceitos com spec matem?tica + params + confirma??o + invalida??o; determin?stico; sem lookahead/repaint; eventos trazem candles/n?veis; testes pos/neg por conceito.
- **M4:** AURUM un?nime (CLOCK+H1+M15+M5) audit?vel; falta/conflicto/dado inv?lido => HOLD; decis?o com campos protocolo completos; testes tend?ncia/lateral/transi??o/inv?lido.
- **M5:** backtest com custos XAUUSD realistas; OOS/walk-forward reproduz?vel; m?tricas completas; stress/MC quando aplic?vel; nenhum resultado promovido sem dados reais/custos fundamentados (`PENDENTE-DADOS` at? evid?ncia).
- **M6 (condicionado):** s? ap?s M1-M5 aprovados; ML com features causais, walk-forward, calibra??o, drift->pause; compara contra baseline; sem auto-promo??o.

## 6. Plano de testes e evid?ncias

| Camada | Teste | Evid?ncia |
|---|---|---|
| Data quality | unit: OHLC inv?lido, dup, gap, tz, stale, candle aberta, futuro | `pytest PythonAI/tests/test_marketdata_*.py` |
| Contrato | unit: schema request/response, HOLD fail-safe, TTL/idempotency | `test_aurum_decision_contract.py` (existe) + novos |
| API | integra??o leve: `/ai/decision` 200 HOLD/BUY/SELL, 422 schema | `test_ai_decision_endpoint.py` (existe) |
| DB | integra??o PG: migration limpa/existente, insert, dup, falha conex?o | `tests/integration/test_db_decisions.py` + log CI |
| SMC | unit pos/neg + no-lookahead por conceito | `test_smc_*.py` |
| AURUM | cen?rios regimes + unanimidade + conflito | `test_aurum_regimes.py` |
| Backtest | unit determinismo/custos/m?tricas; walk-forward sem vazamento | `test_backtester.py`, `test_walk_forward.py`, novos |
| Seguran?a | replay/idempotency, TTL expirado, dado stale | testes dedicados |
| Regress?o | su?te completa | `.\PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests -q` |

Evid?ncia por tarefa: sa?da pytest + caminho do relat?rio/artefato + commit hash. Sem dados reais: anexar `PENDENTE-DADOS`.

## 6.1 Pend?ncia de infra de testes (separada)

| ID | Tarefa | Resp. | Pri | Depend?ncias | Ficheiros | Crit?rio de aceita??o | Evid?ncia | Estado |
|---|---|---|---|---|---|---|---|---|
| QA-INF-T1 | Instalar `httpx` no `.venv` PythonAI e des-skipar `test_ai_decision_endpoint.py` | QA/PyAI | M | - | `PythonAI/.venv` (deps), `PythonAI/tests/test_ai_decision_endpoint.py` | teste endpoint roda (n?o skip) e suite passa | pytest -q | Pending |

**Nota:** aus?ncia de `httpx` no venv causa skip em `PythonAI/tests/test_ai_decision_endpoint.py` (1 skipped). N?o misturar com M1-T3.

## 7. Riscos t?cnicos e decis?es dependentes de aprova??o

| Risco/Decis?o | Impacto | Mitiga??o | Dono decis?o |
|---|---|---|---|
| Dataset XAUUSD real (M1/M5/M15/H1) n?o versionado no repo | bloqueia M5-T7/M6 | declarar `PENDENTE-DADOS`; usar sint?tico s? para testes | Usu?rio/TL |
| Crit?rios de promo??o conflitantes (RiskRules vs gates VisionMap vs curr?culo) | promo??o amb?gua | M5-T6 criar `PROMOTION-CRITERIA.md` (fonte ?nica) | Usu?rio/TL |
| Timezone/hor?rio servidor Exness (DST) | sinais/clock errados | M1-T4 parametrizar + testes; n?o hardcode | TL/QR |
| SMC subjetivo | overfit/disputa | M3-T1 spec matem?tica antes de c?digo | TL+AUR |
| MQL5 pausado (AGENTS ?1.1) | sem execu??o real | n?o editar MQL5; contrato pronto + handoff p/ stream B | Usu?rio |
| Duplica??o `aurum/structure` vs `boom/*` | diverg?ncia | consolidar por spec (M3), manter compat via testes | TL |
| DB n?o dispon?vel em dev | persist?ncia n?o audit?vel | SQLite para unit, PG para integra??o; fail-safe | DBA |
| Repaint/lookahead | backtest inv?lido | testes muta??o-futuro (M3-T5/M1-T6) | QA |
| Confian?a n?o calibrada | risco mal comunicado | ML s? p?s-baseline; confidence calibrada/rotulada | QR |

## 8. Primeira tarefa concreta a executar

**M1-T1 + M1-T2 (em um PR l?gico, PythonAI apenas):** criar `PythonAI/marketdata/` com `MarketBar` schema + `validate_ohlc()` retornando raz?es estruturadas, e testes `PythonAI/tests/test_marketdata_validator.py` (casos positivos/negativos).  
**Crit?rio de aceite:** OHLC inv?lido (high<low, open fora, pre?o<=0, volume<0, NaN) ? rejeitado com raz?o; v?lido passa; nenhum sinal gerado.  
**Evid?ncia:** `pytest PythonAI/tests/test_marketdata_validator.py -q` verde.  
**Depend?ncias:** nenhuma. **Sem tocar:** MQL5, Dashboard, VisionMap.

---
*Backlog gerado por inspe??o real; n?o inventa m?tricas/resultados de trading.*

## 9. Propostas (pesquisa S/R-zonas-diagonais, 2026-12-18) â€” NÃƒO IMPLEMENTADO

> Origem: `Docs/research/SUPPORT-RESISTANCE-ZONES-DIAGONALS.md` (auditoria, sem cÃ³digo). **Nenhum item abaixo estÃ¡ Done.** SÃ³ executar apÃ³s aprovaÃ§Ã£o humana (Â§6 do relatÃ³rio) e designaÃ§Ã£o de stream.

| ID | Tarefa (proposta) | Resp. | Pri | DependÃªncias | Ficheiros alvo (previstos) | CritÃ©rio de aceite | EvidÃªncia esperada | Estado |
|---|---|---|---|---|---|---|---|---|
| SR-P1 | Definir contrato de dados S/R (SRLevel/ZoneBand/DiagonalLine/TouchEvent/SRMap) + convenção tempo/TF/fonte | PyAI/TL | A | aprovação §6.1-§6.3 | `PythonAI/marketdata/` ou `PythonAI/strategies/sr/` (novo), `Docs/` spec | spec + dataclasses + testes de schema/serialização; sem lookahead por contrato | `PythonAI/strategies/sr/contracts.py` + `PythonAI/tests/test_sr_contracts.py` (7) | Done |
| SR-P2 | Detector de pivôs confirmados (generalizar `_pivots`) com `confirm_delay=right` e teste no-lookahead | PyAI/QA | A | SR-P1 | `PythonAI/strategies/aurum/structure.py` ou módulo SR novo, testes | pivô só emitido após confirmação; mutação futura não altera pivôs passados | `PythonAI/strategies/sr/pivots.py` + `PythonAI/tests/test_sr_pivots.py` (9, inclui no-lookahead/mutação futura/incremental) | Done |
| SR-P3 | NÃ­veis horizontais S/R por clusterizaÃ§Ã£o (ATR/pontos) + score/toques/recÃªncia | PyAI | A | SR-P2, Â§6.4 | mÃ³dulo SR novo, testes | clusters determinÃ­sticos; tolerÃ¢ncia parametrizada; top-N estÃ¡vel | `PythonAI/strategies/sr/levels.py` + `PythonAI/tests/test_sr_levels.py` (7) | Done (2026-12-18, verificado) |
| SR-P4 | Zonas (banda ATR) + lifecycle (active/mitigated/invalid/expired) | PyAI | A | SR-P3 | mÃ³dulo SR novo, testes | transiÃ§Ãµes determinÃ­sticas; sem apagar histÃ³rico de avaliaÃ§Ã£o | `PythonAI/strategies/sr/lifecycle.py` + `PythonAI/tests/test_sr_lifecycle.py` (7) | Done (2026-12-18, verificado) |
| SR-P5 | IntegraÃ§Ã£o opt-in no AURUM/engine (flag) sem mudar default | AUR/ PyAI | B | SR-P3/SR-P4, M3-T1 | `PythonAI/strategies/aurum/*`, testes | default idÃªntico; flag on altera sÃ³ caminho SR; suite verde | `PythonAI/strategies/aurum/engine.py` + `PythonAI/tests/test_sr_engine_integration.py` (3) | Done (2026-12-18, verificado) |
| SR-P6 | Backtest comparativo baseline vs S/R (sintÃ©tico determinÃ­stico; real = PENDENTE-DADOS) | QA | B | SR-P5, M1-T5 | `PythonAI/backtesting/*`, testes | mÃ©tricas hit-rate/false-break/RR/drawdown reportadas; sem regressÃ£o default | relatÃ³rio + pytest | Proposed |
| SR-P7 | Diagonais de preÃ§o (2 pivÃ´s + 3Âº toque / Theil-Sen) â€” fase 2 | PyAI | C | SR-P2, Â§6.5 | mÃ³dulo SR novo, testes | sem repaint; tolerÃ¢ncia ATR; score/resÃ­duo; teste no-lookahead | unit + mutation-future | Proposed |
| SR-P8 | MTF confluÃªncia (H1/M15 nÃ­veis projetados em M5/M1) | PyAI | C | SR-P3, M1-T5 | mÃ³dulo SR novo | alinhamento por tempo normalizado; sem inversÃ£o HTF<-LTF | integration test | Proposed |
| SR-P9 | Validar loader/backtest com marketdata (OHLC/cronologia/tempo) â€” conecta M1-T2/T3/T4 ao backtest | PyAI | B | M1-T2,T3,T4 | `PythonAI/backtesting/data_loader.py`, testes | CSV invÃ¡lido rejeitado com razÃ£o; sintÃ©tico permanece vÃ¡lido | `PythonAI/tests/test_data_loader_marketdata.py` (10) + `test_data_loader.py` (2) + suÃ­te `308 passed, 1 skipped` | Done |

**Notas:** SR-P9 complementa M1 (ponte loader<->validador). Diagonais VisionMap (imagem) permanecem domÃ­nio separado; qualquer unificaÃ§Ã£o exige contrato de precedÃªncia (Â§6.1).
