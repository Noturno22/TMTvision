# Design — Risk Adaptativo por Box em Dinheiro (Contas Pequenas)

**Data:** 2026-09-20
**Branch:** `feature/boom-strategy`
**Status:** Aprovado pelo usuário (brainstorming)

---

## 1. Contexto e Motivação

O backtest com o filtro de confluência (depósito $100) revelou colapso
(`final balance 17.69 USD` em run de $1000; −9.03 em $100). O usuário rejeitou o
diagnóstico "conta pequena demais": o bot precisa ser **inteligente em conta de
$100** e crescer junto com a banca ("nosso bot precisa ser inteligente até com
conta pequena mesmo até atingir uma maior, por isso temos os booms").

### Causa raiz confirmada (4 vazamentos de risco)

1. **Matemática de sizing inflada ~100×** — `RiskEngine.mqh:303`:
   `pipValue = contractSize * tickValue / tickSize`. Como o `tickValue` já é
   cotado *por lote* (XAUUSD: tickSize 0.01, tickValue 1.00 → $100/unit/lote),
   multiplicar por `contractSize` (100) dobra a conta. Resultado: `rawLots`
   calculado colapsa para o piso e **tudo cai no lote mínimo 0.01**; o número de
   risco impresso fica 100× maior que o real (log real: `actualRisk 731.10`
   quando o risco verdadeiro é ~$7.31 a 0.01).
2. **Guard de lote mínimo é só WARN** — `RiskEngine.mqh:219-224`: imprime
   `NOT blocking` e aprova do mesmo jeito. O risco fica **desancorado do saldo**.
3. **Split entry abre 3 pernas com o mesmo lote** — `Quan5.mq5:468-482`:
   `long` + `scalp` recebem o mesmo `rd.approvedLotSize` e `cycle` pega
   `MathMax(VOLUME_MIN, lot*mult)` → 3× o risco da perna única por setup.
4. **Cycle re-entry ignora o RiskEngine** — `BoomManager.mqh:446-451`:
   `m_trade.Buy/Sell` direto com `MainVolume()*mult`, **sem** `Approve()` →
   reconstrói exposição numa janela de 0.3R sem box nem guard de margem.

Sem box em dinheiro e sem guard de margem, um setup de SL de $7 a 0.01 lote vira
~21% do saldo de $100 e o broker estoura ("not enough money").

### Decisões do usuário (brainstorming, 2026-09-20)

**Opção escolhida — Box de risco por perna EM DINHEIRO:**
- Box por perna: `≤ InpMaxRiskPerLegPct` do saldo (2-3%).
- Se o risco do lote mínimo (0.01) exceder o box → **reduzir nº de pernas e/ou
  estreitar SL** até caber.
- Se nem assim couber → **PULAR o setup** (trade só quando segura).
- Em conta pequena → sem cycle ni add-ons até a banca crescer.
- Pedido extra: **texto do painel info em branco**.

---

## 2. Arquitetura do Risco (cálculo correto + box em dinheiro)

### 2.1 Corrigir o valor do pip (remove a inflação 100×)

Em `CalculateLotSize()` (e no novo cálculo de box):

```
valorPorUnidadePorLote = tickValue / tickSize;   // $ por unidade de preço por 1 lote
```

**Remover** `contractSize` do produto. `pipValue` passa a ser
`tickValue / tickSize` (sem `contractSize`). Isso corrige `rawLots`,
`slValue` e o número impresso de risco real.

### 2.2 Box por perna (HARD — substitui o WARN)

```
legRiskCashMinLot = slPips * (tickValue / tickSize) * minLot;   // risco real a 0.01
maxLegRiskBox     = saldo * (InpMaxRiskPerLegPct / 100.0);
```

- `legRiskCashMinLot > maxLegRiskBox` → **BLOQUEIA** (`blockReason:
  "min-lot leg risk X > box Y (per-leg)"`); `approved=false`.
- Mata o `NOT blocking`; vira bloqueio efetivo que previne o setup inteiro
  (chamado antes de qualquer perna).

### 2.3 Limite agregado por setup (3 pernas adaptativas)

Orçamento agregado do setup: `setupBudget = saldo * (InpRiskPerTradePct/100)`
(padrão 1.5%).

```
// skip NÃO depende do setupBudget: decide-se no box por perna (2.2).
// Uma perna quepassar o box por perna -> PULA o setup inteiro.
N = floor(setupBudget / legRiskCashMinLot)   // pernas extras que cabem no orçamento
N = max(1, min(N, 3))                         // pelo menos LONG; nunca acima de 3
```

Adaptação (nenhum special-case de conta):
- **Uma perna** (`legRiskCashMinLot > perLegBox`) → **PULA o setup** (nada é
  seguro) — regra 2.2.
- `N == 1` → só **LONG** (sem scalp, sem cycle): uma perna válida até o box
  por perna; custa no máximo `perLegBox` do setup, sancionada em conta pequena.
- `N == 2` → LONG + SCALP (`2×legRisk ≤ setupBudget`).
- `N == 3` → LONG + SCALP + CYCLE (`3×legRisk ≤ setupBudget`).

Quando `N ≥ 2` o agregado nunca excede `setupBudget` (pois
`N = floor(budget/legRisk)`); para `N == 1` o teto é o box por perna (`3%`).

Em conta de $100 com box de 3% ($3/perna) e SL típico de boom ($7+):
`legRiskCashMinLot > box` → blocagem limpa até entrar setup de SL apertado
(pós-sweep). Quando a banca cresce, mais pernas cabem — exatamente o que o
usuário pediu.

### 2.4 Guard de margem (novo, no `Approve`)

```
OrderCalcMargin(tipo, símbolo, vol, price, marginNeeded);
freeMargin = AccountInfoDouble(ACCOUNT_MARGIN_FREE);
if(marginNeeded == 0 || freeMargin < marginNeeded * InpRiskMarginBuffer)
   blockReason = "not enough free margin";
```

Padrão `InpRiskMarginBuffer = 3.0` (precisa de 3× a margem do lote pretendido
livres). Elimina o `not enough money` tardio do broker.

---

## 3. Adaptação das Pernas (Quan5.mq5 split entry)

A divisão em pernas deixa de ser fixa e passa a responder ao `N`:

- `N == 1` → só `longLeg` executada (com o lote `CalculateLotSize` correto).
- `N == 2` → `longLeg` + `scalpLeg`.
- `N == 3` → `longLeg` + `scalpLeg` + `cycleLeg`.
- TODAS as pernas usam o SL original; o lote calculado agora reflete o risco
  real (não mais 0.01 por clamping silencioso).

Sem explosão de corrimento: nenhuma perna excede `legRiskCashMinLot * N` do box.

## 4. Cycle re-entry e add-ons passam pelo RiskEngine

- `BoomManager.ManageCycle()` (387-454): criar `TradeSignal` com entrada/SL/TP do
  ciclo e **chamar `m_risk.Approve(sig)`** antes de `Buy/Sell`. Se `N == 0`
  (pernas esgotadas / box), não abre. Rejeita lotes que estourem o box.
- `AddOnOrReverse()` (506-528): já chama `Approve`; passa a herdar o novo box +
  margem automaticamente. Adicionar condição: add-on só se o risco agregado por
  série (já aberto + candidato) ≤ `setupBudget`.

## 5. Parâmetros Novos (RobotConfig.mqh)

Reuso onde existe; novos:

```mq4
// Reutilizados
input double InpRiskPerTradePct  = 1.5;   // orçamento agregado por setup (%)
input double InpMaxRiskPerLegPct = 3.0;   // agora vira HARD BOX por perna (%)
```

```mq4
// Novos
input double InpRiskMarginBuffer = 3.0;   // free margin = n x margem do lote
```

Observações:
- `ValidateConfig()` mantém `0 < InpMaxRiskPerLegPct <= 15`.
- `InpRiskPerTradePct` passa a orçar a soma de pernas; ajustar mensagem de help.

## 6. Mudanças por Arquivo

| Arquivo | Mudança |
|---------|---------|
| `Engines/RiskEngine.mqh` | Corrige `pipValue` (sem contractSize); `Approve()`: box HARD por perna + setup (N) + guard de margem; expõe `legRiskCashMinLot`/`N` para o caller. |
| `Quan5.mq5` | Split entry adaptativa por `N` (long / long+scalp / +cycle), sem as 3 pernas fixas. |
| `Engines/BoomManager.mqh` | `ManageCycle()` passa por `Approve()`; add-ons respeitam box agregado por série. |
| `UI/InfoPanel.mqh` | `PANEL_TEXT` `C'CDD6E4'` → `C'FFFFFF'` (branco). |
| `Config/RobotConfig.mqh` | `InpRiskMarginBuffer` novo + validação; help de `InpRiskPerTradePct`. |
| `PythonAI/*` (espelho) | Atualizar `run_boom_validation.py` para computar box em $. Sem trabalho de validação cruzada crítica; risco é executado a MT5. |

## 7. Definição de Pronto / Aceitação

1. Compila com 0 erros no MetaEditor.
2. Teste MT5 com depósito **$100** (janela 2026-01-01 → 2026-09-20): **sem
   colapso**; sem `not enough money`; equidade protegida pelo box.
3. Backtest $1000 (run do usuário): **sem queda absurda** (final ≈ saldo inicial
   ± pequeno drift), recuperando trades boas do pós-boom apenas quando couberem
   no box.
4. Log mostra `blockReason` (não mais WARN): "min-lot leg risk ... > box ...",
   "not enough free margin", "N=0/1/2/3" nas adaptações.
5. Painel info com **texto branco**.
6. Suite Python (venv): `123 passed`.

## 8. Fora de Escopo (nesta iteração)

- Size físico superior a `InpRiskMarginBuffer` (AAV/optimização de volume).
- Classificador ML de direção; horizonte de tomada 3-14 min já coberto.
- Grade de liquidez H1 / realismo de spread. (Para o teste de $100, o TS da
  estratégia permanece; box é gate de risco, não de filtro de sinal.)