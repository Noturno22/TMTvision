# Design — Estratégia BOOM

**Data:** 2026-09-17
**Branch:** `feature/boom-strategy`
**Status:** Aprovado pelo usuário

---

## 1. Visão Geral

A estratégia BOOM explora movimentos de grande impacto que ocorrem em horários fixos
("marks" / booms) definidos em `CLOCK.md`, espaçados a cada 45 minutos (32 marks/dia).

Padrão esperado em cada ciclo:

```
PRÉ-BOOM: entrada na zona (1-5 min antes do mark)
  → BOOM (mark) — movimento de impacto dispara
  → RETRAÇÃO — pequeno pullback contra a direção (esperado e saudável)
    → CONTINUAÇÃO? → Adiciona mais operações + break-even → corre até TP
    → RETRAÇÃO resolveu contra? (FVG mitigado + RSI confirma) → RETIRA / INVERTE
```

Regra de ouro: **a retração pós-boom é esperada**. Só motiva saída quando mitiga o FVG
completo e o RSI(14) cruza as médias (9/21/50/210) contra a posição. Caso contrário,
não reagir — o movimento grande vem em seguida.

---

## 2. Arquitetura

Novos arquivos em `MQL5/`:

| Arquivo | Responsabilidade |
|---------|------------------|
| `Engines/BoomStrategyEngine.mqh` | Entrada pré-boom. Implementa `IEntryStrategy`. |
| `Engines/BoomManager.mqh` | Gestão pós-boom: decisões de continuar/retirar/inverter + adições + break-even agregado. |
| `Filters/BoomClock.mqh` | Utilitário CLOCK (marks do CLOCK.md). Centraliza os 32 marks. |

Alterações:

| Arquivo | Mudança |
|---------|---------|
| `Config/RobotConfig.mqh` | Novo modo `STRATEGY_BOOM` + parâmetros BOOM + validação. |
| `MT5Robot.mq5` | Conecta BoomStrategyEngine + BoomManager no modo BOOM. |

O AURUM existente (`AurumStrategyEngine.mqh`) fica **intacto** (41 testes preservados).
A lógica de viés H1, FVG M15, ATR5 e confirmação de vela é **reutilizada via port** para o
engine BOOM (não herança — o AURUM é selado).

---

## 3. Entrada PRÉ-BOOM

**Cadência:** avaliar em cada fechamento de barra M5.

**Janela de entrada:** a barra M5 deve **fechar** dentro de
`[próximo_mark − 5 min, próximo_mark − 1 min]`.

Justificativa do holdback de 1 min: evitar entrar no candle de transição imediatamente
antes do mark, onde o spread/volatilidade de vela pré-boom distorcem o preço.

**Layers de entrada (todas obrigatórias):**

1. **L1 CLOCK** — barra M5 fechou na janela pré-boom do próximo mark
2. **L2 Viés H1** — EMA20 vs EMA50 com dead-zones de ATR (bull/bear; neutral bloqueia) —
   port direto do `BiasDirection` do AURUM
3. **L3 Zona FVG M15** — zona válida da direção (idade ≤ max zone age, distância mínima
   ao último close) — port do AURUM
4. **L4 Confirmação M5** — momentum absorvido + toque na zona + vela pin/engulfing na
   direção — port do AURUM

**Saída:** `TradeSignal` com entrada = fechamento da barra M5 pré-boom (preço live
bid/ask), SL = borda da zona + buffer ATR5 (modelo AURUM), TP = swing de liquidez,
RR ≥ `InpBoomMinRR` (1.5).

---

## 4. Gestão PÓS-BOOM (BoomManager)

O `BoomManager` roda toda vez que uma barra M5 fecha, e **especialmente** em cada mark.

### Estados por ciclo

| Estado | Quando | Ação |
|--------|--------|------|
| `AGUARDANDO_MOVIMENTO` | do mark até a retração se resolver | Apenas observar; trailing do TradeEngine protege. Nenhuma decisão de saída prematura. |
| `CONTINUAÇÃO` | retração mantém a zona (FVG **não** mitigado) E RSI cruza a favor | Adicionar operação (máx `InpBoomMaxAddOns`), mover série para break-even se gatilho atingido. |
| `RETIRADA` | FVG **mitigado** (preço varreu o gap e fechou fora) E RSI(14) cruza médias contra | Fechar todas as posições da série. |
| `REVERSÃO` | condição de RETIRADA + existe zona FVG contrária válida | Fechar série e abrir na direção oposta com o mesmo modelo de SL/TP. |

### Regras de decisão

| Verificação | Definição |
|-------------|-----------|
| FVG mitigado | Preço atravessou o gap completo da zona de entrada (touch/close além da borda oposta do FVG) |
| RSI confirma contra | RSI(14) do M5 cruza abaixo da média 9 (long) / acima (short) e nova referência vs 21/50/210 alinhada |
| RSI confirma a favor | RSI(14) cruza de volta para o lado da posição; retração termina no toque de uma das médias (9/21/50/210) |

Indicadores utilizados no M5: RSI(14), médias móveis 9/21/50/210 no preço.

### Adições (escalonamento)

- Máximo de adições por série: `InpBoomMaxAddOns` (padrão 2)
- 1 adição por mark de continuação confirmado — não em barras arbitrárias
- Mesma direção do boom, mesmo modelo SL/TP (nova zona FVG da mesma direção)
- Se o FVG da entrada mitigar → **parar** de adicionar imediatamente
- Risco agregado respeita o `RiskEngine`; limite total = `InpBoomMaxOpenTrades`

### Break-even agregado

- Critério: lucro agregado da série ≥ 1× ATR(5)
- Ação: mover **todas** as posições da série para SL = preço médio ponderado + buffer,
  via `TradeEngine`/`PositionModify`
- Aplicado também ao trade original (breaks even após a primeira adição confirmada)

---

## 5. Configuração — Novos Parâmetros

```mq4
input StrategyMode InpStrategyMode = STRATEGY_BOOM;   // novo valor enum
input int    InpBoomEntryWindowMin = 5;   // janela pré-boom (min)
input int    InpBoomHoldbackMin    = 1;   // não entrar a <1 min do mark
input double InpBoomMinRR          = 1.5; // RR mínima
input int    InpBoomMaxOpenTrades  = 1;   // máx posições da série (sem adições)
input int    InpBoomMaxAddOns      = 2;   // máx adições de continuação
```

Validações adicionadas em `ValidateConfig()`:
- `InpBoomEntryWindowMin >= 2` e `InpBoomHoldbackMin >= 0`
  e `InpBoomEntryWindowMin > InpBoomHoldbackMin`
- `InpBoomMinRR >= 1.0`, `InpBoomMaxOpenTrades >= 1`, `InpBoomMaxAddOns >= 0`

---

## 6. Integração no MT5Robot

`OnInit` — modo BOOM:

```
g_entry = new CBoomStrategyEngine(g_market);
//    com parâmetros setados
g_boom  = new CBoomManager(...);   // via RiskEngine/TradeEngine
```

`OnTick` — cadência: quando uma barra M5 fecha:
1. `g_boom.ManageOpenPositions()` — decisões pós-boom (continuar/retirar/inverter, adições, BE)
2. se permitido por risco: `g_entry.Evaluate()` → RiskEngine → execute

O `TradeEngine.ManageOpenPositions()` existente (trailing/breakeven por posição)
continua rodando a cada tick.

---

## 7. Testes

1. **Compilação MQL5** — zero erros/warnings no MetaEditor (modo BOOM compilável)
2. **Estratégia Tester MT5** — backtest do modo BOOM no par XAUUSD M5
3. **Consistência dos marks** — os 32 marks do BoomClock MQL5 conferem com o
   `CLOCK.md` (verificação via os testes existentes de `PythonAI/strategies/aurum/clock.py`)
4. **Espelho Python (fase 2, opcional)** — `PythonAI/strategies/boom/` para
   walk-forward, na linha do AURUM

---

## 8. Fora de Escopo (Fase 2)

- Classificador ML de direção do boom
- Filtro por força do boom (tamanho do candle do mark)

## 9. Governança — WD-GANN (implementado)

O espelho Python e o harness de validação deixaram de ser Fase 2 e estão implementados
(Tasks 9–13 de `William/boom-alinhamento-wdgann.md`). A estratégia BOOM passa a emitir
`BoomVerdict`s e a ser avaliada como qualquer outra técnica:

- `PythonAI/strategies/boom/verdict.py` — contrato `BoomVerdict` + `outcome_of()` (hit/miss/na).
- `PythonAI/validation/scoreboard.py` — agrega por técnica × ativo × timeframe.
- `PythonAI/strategies/boom/cycle_scan.py` — testa se existe periodismo real de 45 min.
- `PythonAI/strategies/boom/engine.py` + `PythonAI/run_boom_validation.py` — walk-forward OOS.
- `PythonAI/validation/import_mql5_log.py` — Journal MT5 → scoreboard.
- `PythonAI/db/migrations/0001_gann_scoreboard.sql` — schema canónico `gann_*`.

As **hooks MQL5** (secção 8 do doc de alinhamento) serão acrescentadas às Tasks 5–6,
quando `BoomStrategyEngine.mqh`/`BoomManager.mqh` existirem. Nenhum agente LLM decide
entrada/saída/tamanho: `confidence` é determinística (`min(rr/3, 1)`).