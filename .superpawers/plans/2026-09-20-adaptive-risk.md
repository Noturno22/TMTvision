# Risk Adaptativo por Box em Dinheiro - Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpawers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Corrigir o sizing-inflado (100x), bloquear setups cujo risco a lote minimo exceda o box por perna, adaptar o numero de pernas do BOOM ao orcamento da conta e adicionar guard de margem - mantendo o bot seguro em contas de $100 e permitindo crescer.

**Architecture:** 1) Corrigir `pipValue = tickValue / tickSize` (remover `contractSize` do produto) no `CRiskEngine`; 2) box HARD por perna em `Approve()` + orcamento agregado por setup (N pernas = long / long+scalp / +cycle); 3) guard de margem `OrderCalcMargin` com buffer; 4) `Approve()` devolve `approvedLotSize` = lote-por-perna e `adaptiveLegs`, consumidos sem mudanca de interface; 5) `BoomManager.ManageCycle` passa pelo `Approve()`; 6) painel em branco.

**Tech Stack:** MQL5 (RiskEngine/TradeEngine/BoomManager/Quan5/InfoPanel/RobotConfig), PythonAI (mirror TDD em `strategies/boom/risk.py`), pytest no `.venv`.

---

### Task 1: Mirror Python - funcoes puras de risco (TDD)

**Files:**
- Create: `PythonAI/strategies/boom/risk.py`
- Create: `PythonAI/tests/test_boom_risk.py`

`leg_risk_cash()` calcula o risco em dolares de UMA perna no lote minimo, com a correcao do pip (SEM `contractSize`). `adaptive_legs()` decide quantas pernas cabem no orcamento (skip se 1 perna exceder o box). `margin_ok()` avalia o guard de margem.

- [x] **Step 1: Escrever o teste (falha)**

Create `PythonAI/tests/test_boom_risk.py`:

```python
import pytest

from strategies.boom.risk import adaptive_legs, leg_risk_cash, margin_ok


def test_leg_risk_cash_usd():
    # XAUUSD: tick_size 0.01, tick_value 1.00 (USD por 1.0 lote por tick).
    # O valor por unidade de preco por lote e (tick_value/tick_size) = $100.
    # A 0.01 lote, um SL de 7.0 unidades de preco = 7*100*0.01 = $7.
    risk = leg_risk_cash(sl=7.0, tick_value=1.0, tick_size=0.01, min_lot=0.01)
    assert risk == pytest.approx(7.0)


def test_leg_risk_cash_zero_tick_guard():
    assert leg_risk_cash(7.0, 0.0, 0.01, 0.01) == 0.0


def test_adaptive_legs_skip_when_one_leg_over_box():
    # leg de $7 > box de $3 (3% de $100) -> PULA (N = 0)
    n, total = adaptive_legs(
        leg_risk=7.0, per_leg_box=3.0, setup_budget=1.5, max_legs=3
    )
    assert n == 0
    assert total == 0.0


def test_adaptive_legs_single_leg_under_budget():
    n, total = adaptive_legs(
        leg_risk=1.2, per_leg_box=3.0, setup_budget=1.5, max_legs=3
    )
    assert n == 1
    assert total == pytest.approx(1.2)


def test_adaptive_legs_two_legs():
    n, total = adaptive_legs(
        leg_risk=0.6, per_leg_box=3.0, setup_budget=1.5, max_legs=3
    )
    assert n == 2
    assert total == pytest.approx(1.2)


def test_adaptive_legs_three_legs():
    n, total = adaptive_legs(
        leg_risk=0.4, per_leg_box=3.0, setup_budget=1.5, max_legs=3
    )
    assert n == 3
    assert total == pytest.approx(1.2)


def test_adaptive_legs_never_exceeds_max_legs():
    n, _ = adaptive_legs(
        leg_risk=0.1, per_leg_box=100.0, setup_budget=100.0, max_legs=3
    )
    assert n == 3


def test_margin_ok_true_and_false():
    assert margin_ok(free_margin=300.0, margin_needed=100.0, buffer=3.0)
    assert not margin_ok(free_margin=250.0, margin_needed=100.0, buffer=3.0)
    assert not margin_ok(free_margin=1000.0, margin_needed=0.0, buffer=3.0)
```

- [x] **Step 2: Rodar e confirmar falha**

```
cd C:\Users\Luar Studio Angola\Desktop\DEV\Quan5\PythonAI
.venv\Scripts\python.exe -m pytest tests\test_boom_risk.py -v
```
Expected: `ModuleNotFoundError: No module named 'strategies.boom.risk'`

- [x] **Step 3: Implementar o modulo**

Create `PythonAI/strategies/boom/risk.py`:

```python
"""Pure risk-math mirror for the MQL5 RiskEngine (BOOM).

These functions mirror RiskEngine.mqh so the money-box logic can be unit
tested walk-forward. The authoritative enforcement runs in MQL5 at tick.
"""


def leg_risk_cash(sl, tick_value, tick_size, min_lot):
    """Dolares arriscados por UMA perna no lote minimo.

    IMPORTANTE: tick_value e cotado POR LOTE (1.0) pelo MT5. O valor por
    unidade de preco por lote e (tick_value / tick_size). NAO se multiplica por
    contract_size (causava inflacao de ~100x em XAUUSD).
    """
    if tick_value <= 0.0 or tick_size <= 0.0 or min_lot <= 0.0:
        return 0.0
    per_unit_per_lot = tick_value / tick_size
    return sl * per_unit_per_lot * min_lot


def adaptive_legs(leg_risk, per_leg_box, setup_budget, max_legs=3):
    """Quantas pernas abrir (e risco total) dado o orcamento da conta.

    Returns (n_legs, total_risk):
      - (0, 0.0)    -> PULA o setup (nem 1 perna cabe no box por perna).
      - (1, leg)    -> so LONG (ate o box por perna).
      - (n, n*leg)  -> n = min(max(1, floor(orcamento/legRisk)), max_legs).
    """
    if leg_risk <= 0.0:
        return 0, 0.0
    if leg_risk > per_leg_box:
        return 0, 0.0
    n = max(1, int(setup_budget // leg_risk))
    n = min(n, max_legs)
    return n, n * leg_risk


def margin_ok(free_margin, margin_needed, buffer):
    """True se houver free margin suficiente (free >= needed * buffer)."""
    if margin_needed <= 0.0 or free_margin <= 0.0:
        return False
    return free_margin >= margin_needed * buffer
```

- [x] **Step 4: Rodar e confirmar pass**

```
.venv\Scripts\python.exe -m pytest tests\test_boom_risk.py -v
```
Expected: 8 passed

- [x] **Step 5: Commit**

```
git add PythonAI/strategies/boom/risk.py PythonAI/tests/test_boom_risk.py
git commit -m "feat(risk): pure mirror for money-box sizing math (TDD)"
```

---

### Task 2: Types.mqh - `RiskDecision` carrega `adaptiveLegs`

**Files:**
- Modify: `MQL5/Core/Types/Types.mqh`

> **Ordem importa:** deve vir ANTES do RiskEngine (Task 3), que passa a setar `adaptiveLegs`.

- [x] **Step 1: Adicionar campo**

Replace:

```mql5
struct RiskDecision
{
   bool   approved;
   double approvedLotSize;
   string blockReason;
};
```
with:
```mql5
struct RiskDecision
{
   bool   approved;
   double approvedLotSize;
   string blockReason;
   int    adaptiveLegs;    // BOOM split: quantas pernas o setup pode abrir (1-3); 0 = skip
};
```

- [x] **Step 2: Compilar e commitar**

Compilar `Quan5.mq5` (F7). Expected: 0 errors.
```
git add MQL5/Core/Types/Types.mqh
git commit -m "feat(risk): RiskDecision.adaptiveLegs for adaptive BOOM split"
```

---

### Task 3: RiskEngine.mqh - corrigir pip, box HARD, lote-por-perna, margem

**Files:**
- Modify: `MQL5/Engines/RiskEngine.mqh`

- [x] **Step 1: Campo `m_marginBuffer` + setter isolado**

Adicionar campo privado (apos `m_maxRiskPerLegPct;`):

```mql5
   double m_maxRiskPerLegPct;
   double m_marginBuffer;
```

No construtor (apos `m_maxRiskPerLegPct   = 3.0;`):

```mql5
      m_marginBuffer     = 3.0;
```

Adicionar setter publico (apos `SetParameters`): mantem a assinatura de `SetParameters` intacta, para o Quan5 adicionar apenas UMA linha no Init:

```mql5
   void SetMarginBuffer(double buffer)
   {
      m_marginBuffer = buffer;
   }
```

- [x] **Step 2: Corrigir `pipValue` em `CalculateLotSize`**

Replace (linha 303):

```mql5
       double pipValue = contractSize * tickValue / tickSize;
```
with:
```mql5
       // tickValue is quoted PER LOT (1.0) by MT5; value per price-unit per
       // lot is (tickValue / tickSize). Do NOT multiply by contractSize again
       // (that caused a ~100x inflation on XAUUSD, collapsing sizing to min-lot).
       double pipValue = tickValue / tickSize;
```

Remover a declaracao agora nao usada de `contractSize` (linha 298), para evitar warning por variavel nao usada:

```mql5
       double tickValue = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE);
       double tickSize  = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE);
```

- [x] **Step 3: Helper privado `AdaptiveLegLotSize`**

Adicionar (apos `CalculateLotSize`) metodo privado de sizing: o lote de CADA perna e um slice do orcamento do setup dividido por N. Retorna >= `minLot`:

```mql5
   double AdaptiveLegLotSize(int nLegs, double legRiskCashMinLot)
   {
      if(nLegs <= 0 || legRiskCashMinLot <= 0)
         return 0.0;
      double balance  = AccountInfoDouble(ACCOUNT_BALANCE);
      double budget   = balance * (m_riskPerTradePct / 100.0);
      double share    = budget / nLegs;
      double units    = share / legRiskCashMinLot;   // 1.0 => um lote minimo
      double minLot   = SymbolInfoDouble(Symbol(), SYMBOL_VOLUME_MIN);
      double maxLot   = SymbolInfoDouble(Symbol(), SYMBOL_VOLUME_MAX);
      double lotStep  = SymbolInfoDouble(Symbol(), SYMBOL_VOLUME_STEP);
      double lots     = MathMax(1.0, MathFloor(units / lotStep) * lotStep);
      lots = MathMin(maxLot, lots * minLot);
      if(lotStep > 0)
         lots = MathFloor(lots / lotStep) * lotStep;
      return NormalizeDouble(MathMax(minLot, lots), 2);
   }
```

> Note on rounding: `units/lotStep` floor then x step gives whole multiples of lotStep before scaling by minLot; `MathFloor(lots/lotStep)*lotStep` normalizes afterward. When `units < 1` (orcamento < 1 perna), cai no `MathMax(1.0, ...)` -> 1 lote minimo.

- [x] **Step 4: Reforcar o mini-guard de min-lot a bloquear**

Replace (linhas 206-225, o bloco `if(lotSize <= minLot + 1e-9) {...}` inteiro) com:

```mql5
      // Min-lot money box: se UMA perna a 0.01 risco mais que o box por perna
      // (saldo x InpMaxRiskPerLegPct), PULA o setup (HARD). Antes era
      // WARN-only e deixava o risco desancorado do saldo.
      double tV = SymbolInfoDouble(Symbol(), SYMBOL_TRADE_TICK_VALUE);
      double tS = SymbolInfoDouble(Symbol(), SYMBOL_TRADE_TICK_SIZE);
      double mL = SymbolInfoDouble(Symbol(), SYMBOL_VOLUME_MIN);
      double legRisk = (tV > 0 && tS > 0 && mL > 0) ? slPips * (tV / tS) * mL : 0.0;
      double perLegBox = AccountInfoDouble(ACCOUNT_BALANCE) * (m_maxRiskPerLegPct / 100.0);
      if(legRisk > perLegBox)
      {
         decision.blockReason = "min-lot leg risk " + DoubleToString(legRisk, 2) +
                                " > box " + DoubleToString(perLegBox, 2) +
                                " (per-leg " + DoubleToString(m_maxRiskPerLegPct, 1) + "%)";
         return decision;
      }
```

- [x] **Step 5: Guard de margem + lote-por-perna + adaptiveLegs no `Approve`**

Inserir logo apos o bloco do step 4 (ainda dentro de `Approve`, antes de `decision.approved = true`):

```mql5
      // Adaptive legs: quantas pernas o orcamento do setup comporta (1-3).
      double setupBudget = AccountInfoDouble(ACCOUNT_BALANCE) * (m_riskPerTradePct / 100.0);
      int n = (int)MathFloor(setupBudget / legRisk);   // legRisk > 0 (passou o box)
      decision.adaptiveLegs = MathMax(1, MathMin(n, 3));

      // Per-leg volume: slice do orcamento (NAO o lote cheio por perna).
      decision.approvedLotSize = AdaptiveLegLotSize(decision.adaptiveLegs, legRisk);
      if(decision.approvedLotSize <= 0)
      {
         decision.blockReason = "adaptive lot size is zero";
         return decision;
      }
      lotSize = decision.approvedLotSize;

      // Margin guard: precisa de free margin >= buffer x margem do lote.
      double marginReq = 0.0;
      ENUM_ORDER_TYPE otype = (signal.type == SIGNAL_SELL) ? ORDER_TYPE_SELL : ORDER_TYPE_BUY;
      if(!OrderCalcMargin(otype, Symbol(), lotSize, signal.entryPrice, marginReq))
         marginReq = 0.0;
      double freeMargin = AccountInfoDouble(ACCOUNT_MARGIN_FREE);
      if(marginReq > 0 && (freeMargin <= 0 || freeMargin < marginReq * m_marginBuffer))
      {
         decision.blockReason = "not enough free margin (" +
                                DoubleToString(freeMargin, 2) + " < " +
                                DoubleToString(marginReq * m_marginBuffer, 2) + ")";
         return decision;
      }

      decision.approved       = true;
      return decision;
```

> `lotSize` foi reatribuido para o lote-por-perna; `CalculateLotSize` original (linhas 197-204) permanece acima e continua valido para o modo nao-BOOM; aqui o valor e sobrescrito pelo slicing.

- [x] **Step 6: Tambem remover o bloco final antigo**

O fim antigo de `Approve` (linhas 227-229):

```mql5
      decision.approved       = true;
      decision.approvedLotSize = lotSize;
      return decision;
```
deve ser substituido pelo novo bloco do step 5 (que ja contem `decision.approved = true`). Nao deixe os dois `decision.approved = true` duplicados.

- [x] **Step 7: Compilar e commitar**

Compilar `Quan5.mq5`. Expected: 0 errors.
```
git add MQL5/Engines/RiskEngine.mqh
git commit -m "fix(risk): corrected pip math + hard money box + per-leg lot + margin guard + adaptive legs"
```

---

### Task 4: RobotConfig.mqh - input `InpRiskMarginBuffer`

**Files:**
- Modify: `MQL5/Config/RobotConfig.mqh`

- [x] **Step 1: Adicionar input (apos `InpMaxRiskPerLegPct`, linha 77)**

```mql5
input double InpRiskMarginBuffer     = 3.0;   // Box de margem: free margin >= n x margem do lote
```

- [x] **Step 2: Validacao (junto do bloco de `InpMaxRiskPerLegPct`, linha 150)**

```mql5
   if(InpRiskMarginBuffer < 1.0 || InpRiskMarginBuffer > 100.0)
   {
      Print("[CFG] InpRiskMarginBuffer invalido (1-100). Usando default 3.0");
      InpRiskMarginBuffer = 3.0;
   }
```

- [x] **Step 3: Compilar e commitar**

Compilar `Quan5.mq5`. Expected: 0 errors.
```
git add MQL5/Config/RobotConfig.mqh
git commit -m "feat(risk): InpRiskMarginBuffer input + validation"
```

---

### Task 5: Quan5.mq5 - wiring `SetMarginBuffer` + split entry adaptativo

**Files:**
- Modify: `MQL5/Quan5.mq5`

- [x] **Step 1: Wiring do `SetMarginBuffer` no Init**

Apos a chamada `g_risk.SetParameters(...)` (linha 318), adicionar UMA linha:

```mql5
   g_risk.SetMarginBuffer(InpRiskMarginBuffer);
```

- [x] **Step 2: Split entry adaptativo**

Replace (linhas 450-497, o corpo do bloco `if(InpBoomSplitEntry)` interno) por:

```mql5
      // Same entry and SL, two targets: scalp at ~1R, long at ~2.75R.
      double risk   = MathAbs(signal.entryPrice - signal.stopLoss);
      int    digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
      TradeSignal longLeg  = signal;
      TradeSignal scalpLeg = signal;
      if(signal.type == SIGNAL_BUY)
      {
         longLeg.takeProfit  = NormalizeDouble(signal.entryPrice + InpBoomLongTargetR  * risk, digits);
         scalpLeg.takeProfit = NormalizeDouble(signal.entryPrice + InpBoomScalpTargetR * risk, digits);
      }
      else
      {
         longLeg.takeProfit  = NormalizeDouble(signal.entryPrice - InpBoomLongTargetR  * risk, digits);
         scalpLeg.takeProfit = NormalizeDouble(signal.entryPrice - InpBoomScalpTargetR * risk, digits);
      }

      // Adaptive legs: rd.adaptiveLegs veio do RiskEngine (1 -> so LONG,
      // 2 -> LONG+SCALP, 3 -> LONG+SCALP+CYCLE). Cada perna usa o MESMO
      // lote-por-perna (slice do orcamento), nunca o lote cheio repetido
      // (que triplicava o risco do setup em contas pequenas).
      double legLot  = rd.approvedLotSize;
      bool okLong  = false, okScalp = false, okCycle = false;
      if(rd.adaptiveLegs >= 1)
         okLong  = g_trade.ExecuteLeg(longLeg, legLot, BOOM_LONG_MAGIC);
      if(rd.adaptiveLegs >= 2 && okLong)
         okScalp = g_trade.ExecuteLeg(scalpLeg, legLot, BOOM_SCALP_MAGIC);

      // Millisecond cycle (3rd leg): apenas em high-prob e se o orcamento
      // comportar uma 3a perna. Mesmo entry/SL, mini-TP x risk.
      if(InpBoomCycleEnable && signal.highProb && rd.adaptiveLegs >= 3)
      {
         TradeSignal cycleLeg = signal;
         cycleLeg.takeProfit = (signal.type == SIGNAL_BUY)
            ? NormalizeDouble(signal.entryPrice + InpBoomCycleTargetR * risk, digits)
            : NormalizeDouble(signal.entryPrice - InpBoomCycleTargetR * risk, digits);
         double cycleLot = MathMax(SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN), legLot);
         okCycle = g_trade.ExecuteLeg(cycleLeg, cycleLot, BOOM_CYCLE_MAGIC);
      }

      executed = (okLong || okScalp || okCycle);

      Print("[EA] BOOM split entry: long=", okLong, " scalp=", okScalp,
            " cycle=", okCycle, " highProb=", signal.highProb,
            " legs=", rd.adaptiveLegs, " legLot=", DoubleToString(legLot, 2),
            " risk=", DoubleToString(risk, 2));

      if(executed)
      {
         g_trade.SetManageEnabled(false);   // wait for the scalp TP
         if(g_boomMan != NULL)
            g_boomMan.OnEntry();
      }
```

> Nota: o `okScalp` agora depende de `okLong` (nao abre scalp sem a perna long da serie).
> O `cycle` so abre se `InpBoomCycleEnable && signal.highProb && adaptiveLegs >= 3`.

- [x] **Step 3: Compilar e commitar**

Compilar `Quan5.mq5`. Expected: 0 errors.
```
git add MQL5/Quan5.mq5
git commit -m "feat(boom): adaptive split entry (leg budget) + margin buffer wiring"
```

---

### Task 6: BoomManager.mqh - cycle re-entry passa pelo RiskEngine

**Files:**
- Modify: `MQL5/Engines/BoomManager.mqh`

> `m_risk` e `IRiskManager*`: so se usa `Approve()` (ja na interface). O
> RiskEngine aplica internamente box por perna, guard de margem e limite de
> posicoes. O BoomManager NAO le inputs nem metodos do RiskEngine.

- [x] **Step 1: `ManageCycle` valida com o RiskEngine antes de abrir**

Replace (linhas 436-451, o trecho do `m_trade.SetExpertMagicNumber` em diante) por:

```mql5
      // Route the cycle re-entry through the RiskEngine money box.
      TradeSignal sig;
      sig.type        = (m_dir == "long") ? SIGNAL_BUY : SIGNAL_SELL;
      sig.entryPrice  = entry;
      sig.stopLoss    = sl;
      sig.takeProfit  = tp;
      sig.rrRatio     = (m_setupRisk > 0) ? m_cycleTargetR : 0.0;
      sig.highProb    = true;
      sig.reason      = "BOOM minute-cycle 0.3R";

      RiskDecision rd = m_risk.Approve(sig);
      if(!rd.approved || rd.approvedLotSize <= 0)
      {
         Print("[BoomManager] cycle blocked: ", rd.blockReason);
         return;
      }

      double legLot = MathMax(SymbolInfoDouble(m_symbol, SYMBOL_VOLUME_MIN),
                              rd.approvedLotSize);
      m_trade.SetExpertMagicNumber(BOOM_CYCLE_MAGIC);
      bool ok = false;
      if(m_dir == "long")
         ok = m_trade.Buy(legLot, m_symbol, entry, sl, tp, "BOOM minute-cycle 0.3R");
      else
         ok = m_trade.Sell(legLot, m_symbol, entry, sl, tp, "BOOM minute-cycle 0.3R");
      if(ok)
      {
         m_lastCycleBar = barClose;
```

> Manter o `Print` de sucesso existente e o resto do corpo inalterado.

- [x] **Step 2: Compilar e commitar**

Compilar `Quan5.mq5`. Expected: 0 errors.
```
git add MQL5/Engines/BoomManager.mqh
git commit -m "fix(boom): cycle re-entry routed through RiskEngine money box"
```

---

### Task 7: InfoPanel.mqh - texto branco

**Files:**
- Modify: `MQL5/UI/InfoPanel.mqh`

- [x] **Step 1: Cor do painel info para branco**

Replace (linha 33):

```mql5
#define PANEL_TEXT C'FFFFFF'
```

> Troca de `C'CDD6E4'` para `C'FFFFFF'`. #DENTRO do define MQL, a cor `C'FFFFFF'`
> e o formato `C'RGB'` (0..255 por canal).

- [x] **Step 2: Compilar e commitar**

Compilar `Quan5.mq5`. Expected: 0 errors.
```
git add MQL5/UI/InfoPanel.mqh
git commit -m "style(ui): info panel text in white"
```

---

### Task 8: Validacao final (backtest)

**Files:**
- None (execucao no MT5 Tester)

- [x] **Step 1: Suite Python completa**

```
cd C:\Users\Luar Studio Angola\Desktop\DEV\Quan5\PythonAI
.venv\Scripts\python.exe -m pytest -q
```
Expected: baseline 123 + novos 8 = **131 passed**.

- [ ] **Step 2: Backtest deposit $100 (janela 2026-01-01 -> 2026-09-20, XAUUSDm M5)**

Rodar no MT5 Tester e conferir:
- **Sem colapso**: final balance >= 50% do inicial; sem `not enough money`; sem margem 0.
- Log contem blockReason `min-lot leg risk ... > box ...` e/ou `not enough free margin` (file-log `EVENT_RISK_BLOCK`).

- [ ] **Step 3: Backtest deposit $1000 (mesmo run do usuario)**

- **Sem queda absurda**: final balance ~= inicial (+- pequeno drift); pico sem buracos > 80%.

- [ ] **Step 4: Painel info com texto branco (visual)**

Rodar 1 otimizacao ou teste visual e validar cor `FFFFFF` nas linhas.

- [ ] **Step 5: Reportar**

Reportar: `131 passed`, 2 backtests OK, sem colapso.

---

## Execution Log

- **2026-09-20** (branch `feature/boom-strategy`, HEAD `17adeff`): Tasks 1-7 implementadas via subagent-driven-development (superpawers-implementer) + Steps manuais revisados por diff do git. Commits:
  - `074d1f4` feat(risk): pure mirror for money-box sizing math (TDD) — Task 1
  - `b4487b9` docs(risk): fix test-count bookkeeping in plan (8 new tests, 131 total)
  - `6991a1e` feat(risk): RiskDecision.adaptiveLegs for adaptive BOOM split — Task 2
  - `0250501` style(ui): info panel text in white — Task 7
  - `7c08870` fix(risk): corrected pip math + hard money box + per-leg lot + margin guard + adaptive legs — Task 3
  - `5eee0ee` feat(risk): InpRiskMarginBuffer input + validation — Task 4
  - `97fd64e` feat(boom): adaptive split entry (leg budget) + margin buffer wiring — Task 5
  - `17adeff` fix(boom): cycle re-entry routed through RiskEngine money box — Task 6
- **Task 8, Step 1**: `131 passed` confirmado localmente (`.venv` pytest, 96.7s).
- **Task 8, Steps 2-4 (pendentes)**: bloqueadas ate recompilar `Quan5.mq5` (F7) — o backtest do usuario rodou o `.ex5` antigo (14:15, pre-mudancas). Sync dos fontes novos para a data-folder do terminal confirmado.
- **Nota**: plano foi corrompido apos task 8 step 1 (disk full durante `Set-Content`/`git checkout`) e restaurado de `b4487b9`; execucao log reaplicada aqui.

## Fora de Escopo

- AAV de tamanho fisico; classificacao ML; re-arch de `m_maxOpenTrades` por exposicao em $.
- O backtest de $100 pode, por desenho, operar **raramente** (box restritivo) - esperado e desejado pelo usuario.
