# OPERATIONAL CHECKLIST — Robô Quan5 (MT5)

Checklist do modo operacional, fiável ao código atual (branch `feature/boom-strategy`,
build BOOM-only). Fonte: `MQL5/Quan5.mq5`, `BoomStrategyEngine.mqh`, `BoomManager.mqh`,
`RiskEngine.mqh`, `RobotConfig.mqh`, `Types.mqh`.

## 1. Modo de operação

- Build é **STRATEGY_BOOM sempre** (`Quan5.mq5:68`). `InpStrategyMode` diferente de BOOM
  só liga um aviso ("BOOM-only build").
- População dos módulos (OnInit):
  - BOOM → `CBoomStrategyEngine` + `CBoomManager` (série pós-boom).
  - AURUM → `CAurumStrategyEngine` (não usado; código preservado).
  - Legacy → `CEntryStrategyEngine` (EMA/trend; não usado).
- Timeframes configurados: **análise H1** (`InpBoomAnalysisTF`, Wyckoff/bias/zonas/alvos),
  **entrada M1** (`InpBoomEntryTF`, gatilho + relógio), **contexto M5** (`InpBoomContextTF`,
  confirmação de rompimento).

## 2. Checklist por tick (OnTick — ordem exata)

- [ ] `g_market.Update()` — atualiza cotações (todo tick).
- [ ] `g_risk.CheckCircuitBreakers()` — reset diário 00:05, emergency stop 20%,
      bloqueio de DD diário, expiração de cooldown (todo tick).
- [ ] `g_trade.ManageOpenPositions()` — BE/trailing/partial. **BOOM**: gerenciamento da
      perna long DESLIGADO até a scalp bater TP.
- [ ] Gate de cadência — BOOM: só a cada barra nova de `InpBoomEntryTF` (M1).
      AURUM: M5. Legacy: `IsNewBar()`.
- [ ] Se `g_risk.IsBlocked()` → para (não avalia entrada).
- [ ] `g_boomMan.ManageOpenPositions()` (somente BOOM) — resolução da scalp, ciclo,
      decisão continue/retreat/reverse.
- [ ] Se scalp bateu TP → reativa gerenciamento da long com trailing largo
      (`InpBoomTrailAfterScalpATR`).
- [ ] `g_entry.Evaluate()` → sinal.
- [ ] Sinal != NONE → `g_risk.Approve(signal)` → lote/legs adaptativos.
- [ ] Split de entrada (BOOM): legs long/scalp/cycle (mesmo entry + SL).
- [ ] `g_boomMan.OnEntry()` — captura a série; log `EVENT_ORDER_PLACED`.

## 3. Gate de entrada BOOM (BoomStrategyEngine.Evaluate → EvaluateInternal)

- [x] **L1 — CLOCK pós-boom**: barra M1 fechada com janela após mark.
  - Path EMA/FVG: janela limitada `[InpBoomEntryWindowMin=5, InpBoomWindowMaxMin=15)`.
  - Path confluence (default real): também limitada (corrigido) — `Quan5.mq5` agora passa
    `InpBoomWindowMaxMin` para `SetConfluence` (antes `0` = full-cycle).
  - **L1 ONCE-PER-MARK**: 1 sinal principal por mark de CLOCK.md (mirror `run_boom
    traded_marks`). `EvaluateNow` (add-ons/reversais) não consome o gate.
- [x] **L2 — bias H1 (confluence e clássico)**: o lado vem do **bias do AnalysisTF (H1)**
      (SMA21/210 + dead-zones). Sinopse: análise no TOPO, entrada = timing no entry TF.
- [x] **L2' — Wyckoff**: `InpStructureGate=true` → salta zonas ACC/DIST
      (marcador `STRUCTURE_BLOCK` se bloqueado).
- [x] **L3 — confluence (default)**: OR de 4 sinais ≥ `InpBoomMinConfluence=2`, TODOS no
      **AnalysisTF (H1/análise)**:
  - sweep (análise, lookback escalado pela TF), POC (análise), momentum vol (análise),
    OrderBlock (análise).
- [ ] **L3 alt — EMA-cross**: só se `InpBoomUseEmaCross=true` (hoje `false`, confluence vence).
      L2 bias H1 (SMA21/210) + cross SMA9/21 no entry TF + FVG H1 + momentum = highProb.
- [x] **Ordem**: ATR5 entrada; SL além do extremo da barra + buffer; stop mínimo
      `InpBoomMinSlAtrMult × ATR(contexto)`; TP no swing/alvo; RR ≥ `InpBoomMinRR=1.5`.

## 4. Split de entrada (Quan5.mq5)

- 1 setup → até **3 pernas** (mesmo entry/SL), magics:
  - `BOOM_LONG_MAGIC 123456` — alvo `InpBoomLongTargetR=2.75R`.
  - `BOOM_SCALP_MAGIC 123457` — alvo `InpBoomScalpTargetR=1.0R` (proteção da long).
  - `BOOM_CYCLE_MAGIC 123458` — mini alvo `InpBoomCycleTargetR=0.3R`, só se
    `InpBoomCycleEnable && highProb && budget p/ 3ª perna`.
- `rd.adaptiveLegs` (1–3) vem do RiskEngine (fatia do orçamento), nunca o lote cheio
  repetido por perna.

## 5. RiskEngine (circuit breakers e box de capital)

- [x] **Emergency stop**: DD equity ≥ `InpStopEquityPct=20%` → shutdown até reset diário.
- [x] **DD diário**: `InpMaxDailyDrawdownPct=0.0` → **desabilitado** (trava de 10%/dia removida
      por decisão do usuário; `<= 0` skip no RiskEngine, validação aceita 0).
- [x] **DD semanal**: `InpMaxWeeklyDrawdownPct=20.0`.
- [x] **Consecutivos**: `InpMaxConsecLosses=3` → cooldown `InpCooldownMinutes=60`.
- [x] **Box por perna**: risco 1 perna a volume mínimo > `saldo×InpMaxRiskPerLegPct(5%)`
      → com `InpRiskPerLegHardBlock=true` (default) **HARD block** (regra N0); `false` =
      fallback 1 perna a min-lot (se < metade do stop-equity), senão HARD block.
- [x] **Lote**: `InpRiskPerTradePct=1.5%` do saldo; legs adaptativos; margem ≥
      `InpRiskMarginBuffer=3.0 × margem do lote`.
- [x] **Max open**: BOOM = `InpBoomMaxOpenTrades(1) + InpBoomMaxAddOns(2) [+1 cycle]`.

## 6. Pós-boom series (BoomManager — a cada barra de cadência M1)

- [x] **Scalp**: quando a perna scalp fecha → long vira protegida (BE + trailing 2 ATR)
      se a scalp ganhou; senão segue livre.
- [x] **Milissegundo-cycle**: por barra M1, dentro da janela `[windowMin, windowMax)`,
      micro-tendência SMA9/21 M1 do mesmo lado, mesmo SL; TP 0.3R.
- [x] **Decisão só perto do mark** (próximo mark ≤ 5 min):
  - `continue` → add-on (máx `InpBoomMaxAddOns=2`).
  - `retreat/reverse` → fecha série (+ reverso opcional).

## 7. Controles que NÃO filtram nada no BOOM

- **Sessões** (London/NY/Asian), **spread/ATR** (`InpMaxSpreadPips`, `InpMinATR`,
  `InpMaxATR`), **VWAP**, **NewsFilter**, **EMA 20/50/200** → todos pertencem ao
  caminho Legacy/AURUM; o engine BOOM não os consulta.

## 8. Causa raiz: por que o "post-boom cycle" libera entradas demais

Evidência do teste 2021.01.01→02.20 (100% every-tick, depósito 100k):
`4033 SIGNAL`, `1007 split entries`, `TP 1185 : SL 1732`, `final balance 3812` (−96%).

1. **Side vindo do M1, não do H1.** `Sma921Side(entryRates)` no TF de entrada: SMA9/21 M1
   inverte a cada poucas barras → o robô faz long e short no mesmo ciclo.
2. **Confluência quase sempre satisfeita no M1.** 3 dos 4 sinais (sweep/POC/vol) são
   calculados no **TF de entrada (M1)** e disparam praticamente em toda barra → o mínimo
   `conflu=2` vira porta aberta em vez de filtro. (Ordem emitida minuto a minuto — ex. no
   log: 23:35→23:39 long conflu=2.)
3. **Janela L1 no confluence é full-cycle**, não limitada a 15 min. `SetConfluence(use, 0)`
   → `m_confluenceWindowMax=0` → `IsPostBoomWindowUntilNextMark([5, próximo mark))`:
   cada um dos 32 marks vira ~40 min de superfície de entrada (grid 45 min).
4. **Sem trava de "1 entrada por mark" / cooldown no relógio.** Após o 1º sinal da janela,
   o EA reavalia a CADA barra M1 e reenvia sinal novo. Só o "max open" limita séries
   simultâneas, não a frequência de disparos.
5. **Cada sinal abre até 3 pernas** → 1007 séries ≈ 3345 ordens observadas.

**Correção aplicada (alinhada à diretriz — análise no TOPO/Wyckoff):**

- Lado = **bias do AnalysisTF (H1)** (`BiasDirection`), não mais SMA9/21 do entry TF.
- Sinais de confluência (sweep/POC/vol/OB) TODOS no **AnalysisTF (H1)**; lookback do sweep
  escalado pela TF (`m_sweepMinutes × (análise/M5)`).
- Janela L1 do confluence limitada: `Quan5.mq5` passa `InpBoomWindowMaxMin` ao
  `SetConfluence`.
- **Trava de 1 entrada por mark** (`m_lastEntryMarkTs`/`LastMarkTs`, mirror de
  `traded_marks`/`_last_mark_ts` no `run_boom`).
- DD diário de 10% removido (`InpMaxDailyDrawdownPct=0` = desabilitado).
- Python mirror atualizado (146 testes verdes) para a mesma topologia.

## 9. Régua N0–N3 — banca $100 (ANALISE-BANCA-100USD §5, confirmada pelo usuário 2026-12-20)

Regras de **operação/monitoramento** (não enum no robô — nenhuma mudança
de código é pré-requisito para começar em N0). Transição de nível =
saldo **fechado ≥ marco**; voltar abaixo rebaixa o nível.

| Nível | Faixa | Objetivo | Regra |
|---|---|---|---|
| **N0** | $100–149 | provar estabilidade | **1 posição**, alvo 1.5%, **teto efetivo 5%** (sem trade se SL implica >5%; D máx ≈ $5 em 0.01 lote); stop diário 10% intocado |
| **N1** | $150–199 | compound | 2 posições; alerta de perna 3% passa a valer como guia |
| **N2** | $200–299 | sizing fiel ao % | 2 posições; liberar 0.02 lote quando D ≤ $2 |
| **N3** | ≥$300 (3× base) | escala | 2 posições; reavaliar `InpRiskPerTradePct`/pernas só com ok |

Constantes em todos os níveis (sem mudança proposta): diário **10%**
(`InpMaxDailyDrawdownPct=10.0`, `RobotConfig.mqh:201`), semanal 20%,
equity stop 20%, 3 consec + cooldown 60min, margin buffer ×3,
`InpMinRR` 1.8.

**Conta confirmada (usuário, 2026-12-20):** alavancagem **1:500**,
contrato XAUUSD **100 oz/lote** (0.01 lote = 1 oz). Com 1:500 as 2
posições de `InpMaxOpenTrades` cabem em $100 (margem×buffer = $44,40);
1:100 bloquearia qualquer trade (buffer ×3 = $111).

**Alertas:**
- ✅ **Teto em N0 virou regra = 5% (2026-12-20, pedido do usuário;
  ajuste 3%→5% na mesma sessão):** `InpMaxRiskPerLegPct=5.0` +
  input `InpRiskPerLegHardBlock` (default **true**, `RobotConfig.mqh:207`)
  — trade é **bloqueado** quando o risco da perna a min-lote excede
  `InpMaxRiskPerLegPct` (N0: "sem trade se SL implica >5%"); `false`
  (se o usuário ligar em N1+) = fallback min-lote legado. Commits
  `69ff8ad` + `371a86d` [MQL5], compile log novo `0 errors, 0 warnings`.
  **Validado no Strategy Tester (2026-12-20, headless `/config`):**
  Run A (`InpRiskPerLegHardBlock=true`, cap provisório 0.01% p/ forçar o
  gatilho) = **59 `RISK_BLOCK`** `per-leg risk X > per-leg cap 0.01
  (InpMaxRiskPerLegPct hard block)` + **0 ordens**; Run B (flag `false`,
  mesmo cap) = **47 WARN** `min-lot fallback (1 leg, stop-equity guard)` +
  **47 ordens** + 0 blocos — a flag é o interruptor. Evidências em
  `%TEMP%\opencode\tester\` (CSVs + agent log).
  ⚠ **ACHADO crítico (contrato):** em **XAUUSDc** o risco da perna a
  min-lote = **SL × $0.01** (contract efetivo ≈ 1 oz medido via
  `OrderCalcProfit` no teste) — o teto de 5% ($5) só bloquearia com
  SL > **$500** (impossível) = teto **inerte** neste símbolo; a base da
  ANALISE-BANCA («D máx ≈ $5 em 0.01 lote») assume contract 100 oz.
  **Pendente de decisão do usuário:** teto por distância de SL, risco da
  posição realmente aberta, ou corrigir a base da conta (PEDIDO à B no dica).
- ⚠ Itens §5 e §8 acima ("DD diário removido") estão **desatualizados**
  vs worktree atual (`RobotConfig.mqh:201` = 10.0 "REGRA: 10%/dia,
  mesmo em banca de $100") — stream MQL5 confirmar na próxima
  compilação/commit.
- Backtests da linha VisionMap (PF≈1.45) foram em banca grande —
  **não** transferíveis para N0 sem re-simular com lote mínimo/floor
  (`ANALISE-BANCA §6`).