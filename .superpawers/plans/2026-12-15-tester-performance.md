# Backtest MT5 lento (headless / non-visual) — diagnóstico e plano

**Data:** 2026-12-15
**Status:** 🟡 **EM EXECUÇÃO — parado no meio da Fase 1 (4 de 10 itens feitos, código NÃO compila-verificado ainda)**
**Escopo:** `MQL5/Quan5.mq5` + `MQL5/Quan6.mq5` (byte-idênticos hoje) + `.mqh` compartilhados

> **Para continuar:** ler a seção "6. Progresso" e retomar em "7. Próximos passos (ordem)".
> ⚠️ O estado atual do `Quan5.mq5` é **WIP incompleto**: `g_statsDirty` é setado mas
> **nunca é consumido** (nada chama `RefreshClosedStatsThrottled()`). Não deixar assim.

---

## 1. Sintoma

Backtest do Strategy Tester continua lento **mesmo em modo sem visual**.

## 2. Evidência (`tester/logs/20261215.log`)

| Campo | Valor |
|---|---|
| Execução | `16:32:59.007` → `16:34:16.542` (parado pelo usuário, 77 s) |
| Tipo | `testing of Experts\Quan5\Quan5.ex5` = **non-visual** |
| Modelo | `every tick generating` |
| Símbolo/TF | EURUSDm **M15**, 2026.11.02 → 2026.11.30 |
| Avanço simulado | 00:00 → **03:24 do dia 1** = 204 min |
| **Ritmo** | **≈0,36 s por minuto simulado → ~4 h para os 28 dias** |

Inputs confirmados no log:
`InpStrategyMode=2` (BOOM), `InpBoomEntryTF=1` (**M1**), `InpBoomAnalysisTF=16385` (H1),
`InpBoomContextTF=5` (M5), `InpGannDraw=true`, `InpDBLoggingEnabled=true`,
`InpBoomUseConfluenceFilter=true`, `InpBoomRequireClock=true`.

## 3. Gargalos (ordem de impacto)

### A. `DrawInfoPanel()` — destrói e recria o painel inteiro
- `MQL5/UI/InfoPanel.mqh:242` → `ObjectsDeleteAll(0, prefix)` + recria todas as linhas
  + `ChartRedraw(0)` em `:418`.
- Chamado em `MQL5/Quan5.mq5` **a cada barra M1** (~40.320× em 28 dias),
  a cada 500 ms (`OnTick`) e em cada `DEAL_ADD` (`OnTradeTransaction`).

### B. `RefreshClosedStats()` — O(histórico) por chamada → O(n²)
- `HistorySelect(0, TimeCurrent())` + loop por **todos** dos deals.
- Chamado a cada barra M1 e em cada `OnTradeTransaction` DEAL_ADD.
- Cresce quadraticamente com o nº de trades do backtest.
- Alimenta painel **e** o blob `closed` do `BuildStatusJson()` (`Quan5.mq5:~640`).

### C. `CBoomManager::ManageOpenPositions()` roda a cada tick
- Comentário em `BoomManager.mqh:138` diz "once per closed M5 bar"; a chamada em
  `Quan5.mq5` não tem gate.
- `BoomManager.mqh:168` `GetRates(AnalysisTF, 260)` + `:179` `GetRates(EntryTF, 260)`
  = **2× CopyRates(260) por tick**.
- + `Rsi14Value` + 3× `SmaValue` sobre 260 barras por tick.
- + `LastScalpWin()` (`:297`) → `HistorySelect(0, now)` + varredura de deals.

### D. `RefreshStructure()` + `DrawObjects()` a cada barra M1
- `GetRates(H1,260)` + `GetRates(M5,150)` + `Update()` + `DrawObjects()`.
- `StructureContext.mqh:388+` usa `ObjectCreate` **sem `ObjectFind`** (recria sempre),
  ~10 objetos por chamada. Não precisa de cadência M1.

### E. Menores
- `CTradeEngine::GetATRValue()` = 1 `CopyBuffer` **por posição por tick**
  (`TradeEngine.mqh:294,336` → `:382`).
- `CHftScalpStrategyEngine::RefreshDailyState()` por tick → `DailyPnlNow()` com
  `HistorySelect` + deals do dia (`HftScalpStrategyEngine.mqh:351,294`) quando `m_dailyLock`.
- `OnTimer` 1 s: `Poll()` + `BuildStatusJson()` + `CommitStatus()` — I/O de arquivo +
  string gigante com `JsonEsc` por caractere, inútil em backtest.
- ~18k `Print("[BOOM-DIAG] ...")` por 28 dias (`BoomStrategyEngine.mqh:426,435,510,
  549,572,587,630,956,1091,1287,1346,1379,1469,1514`).
- `InpDBLoggingEnabled=true` → `SocketConnect` no tester (`Quan5.mq5:911`).
- `InpGannDraw=true` → dezenas de objetos por barra M15 (`GannMap.mqh:344`).

## 4. Decisões tomadas (confirmadas pelo usuário)

| Pergunta | Resposta |
|---|---|
| Painel no backtest | **Pular sempre que `MQLInfoInteger(MQL_TESTER)`** |
| Modelo de ticks | **Não mudar** (manter Every tick) |
| Escopo de arquivos | **Quan5 + Quan6** (sincronizar) |

## 5. Plano de execução (10 itens)

| # | Mudança | Onde | Status |
|---|---|---|---|
| F1 | Remover `RefreshClosedStats(); DrawInfoPanel();` do gate por barra M1 → `g_statsDirty = true` | `Quan5.mq5` gate BOOM | ✅ feito |
| F2 | Throttle de `RefreshClosedStats()` — chamar `RefreshClosedStatsThrottled()` no `OnTick` e trocar o par direto do `OnTradeTransaction` | `Quan5.mq5` OnTick / OnTradeTransaction | ⬜ **PENDENTE (crítico)** |
| F3 | `InfoPanel.Commit()`: sem `ObjectsDeleteAll` por frame — deletar só objetos stale (índices ≥ `m_n` + `hdr/acc/chip/led/ledtx` quando não há header); `ChartRedraw` mantido | `InfoPanel.mqh:237-419` | ⬜ |
| F4 | Pular painel inteiro em `MQL_TESTER` (return no topo de `DrawInfoPanel`) | `Quan5.mq5` | ✅ feito |
| F5 | Gate `g_boomMan.ManageOpenPositions()` → manter por tick só a parte barata (`SeriesOpen` + check de scalp close); **mover para trás do gate de nova barra do entry TF** o bloco caro (2× `GetRates`, RSI/SMA, `ManageCycle`, `atMark`+`Decide`); resetar `m_lastEntryBar` em `OnEntryInternal()` | `Engines/BoomManager.mqh` | ⬜ |
| F6 | Gate `RefreshStructure()` → nova barra do **context TF** (`InpBoomContextTF` = M5); `Evaluate()` continua por entry TF (M1) | `Quan5.mq5` gate BOOM | ✅ feito |
| F7 | Cache de ATR por chamada: `m_atrNow = GetATRValue()` 1× em `ManageOpenPositions`, usar nas posições | `Engines/TradeEngine.mqh:228-257,372` | ⬜ |
| F8 | Throttle de `DailyPnlNow()` → no máximo 1×/s (`m_dayPnlMs` + `GetTickCount()`) | `Engines/HftScalpStrategyEngine.mqh:334-367` | ⬜ |
| F9 | `Print("[BOOM-DIAG]...")` atrás de `input bool InpBoomDiag = false` (10-14 pontos) | `BoomStrategyEngine.mqh` + `RobotConfig.mqh` | ⬜ |
| F10 | Em `MQL_TESTER`: pular `ControlChannel` no `OnTimer` (Poll/BuildStatus/Commit) e pular `DBLogger` | `Quan5.mq5:730-756, 911, 1188` | ⬜ |

### Fase 2 — configuração do teste (sem código)
- Modelo de ticks: **manter Every tick**.
- `InpGannDraw=false` no input do backtest.

## 6. Progresso (o que já foi alterado)

**Arquivo tocado: apenas `MQL5/Quan5.mq5`.** Edições aplicadas:

1. **Globais novos** (após `g_lastBarGannEval`):
   ```mql5
   datetime g_lastBarStruct=0;
   bool     g_statsDirty  = false;
   uint     g_statsLastMs = 0;
   ```
2. **`RefreshClosedStats()`** — topo agora:
   ```mql5
   if(MQLInfoInteger(MQL_TESTER))
      return;   // dados só do painel; varre todo o histórico de deals
   ```
3. **Nova função `RefreshClosedStatsThrottled()`** logo após `RefreshClosedStats()`:
   só recomputa se `g_statsDirty` e `>= 1000 ms` desde a última vez.
4. **`DrawInfoPanel()`** — após o `if(g_panel == NULL)`:
   ```mql5
   if(MQLInfoInteger(MQL_TESTER))
      return;
   ```
5. **Gate BOOM reescrito** (era: `RefreshStructure(); Evaluate(); RefreshClosedStats(); DrawInfoPanel();` tudo a cada M1):
   ```mql5
   if(f.runBoom && g_boomEntry != NULL)
   {
      // Structure lê H1 + M5 e recria objetos de gráfico → barra de contexto
      datetime stBt = g_market.BarOpen(InpBoomContextTF);
      if(stBt != g_lastBarStruct)
      {
         g_lastBarStruct = stBt;
         g_boomEntry.RefreshStructure();
      }

      datetime bt = g_market.BarOpen(InpBoomEntryTF);
      if(bt != g_lastBarBoom)
      {
         g_lastBarBoom = bt;
         sBoom = g_boomEntry.Evaluate(); boomReady = true;
         g_statsDirty = true;   // painel/status, throttled no OnTick
      }
   }
   ```

### ⚠️ Estado quebrado (obrigatório completar antes de qualquer coisa)
- `g_statsDirty` é setado mas **nunca lido** → em live os stats do painel/status
  ficam congelados no valor do `OnInit`.
- `OnTradeTransaction` (`Quan5.mq5` ~L1201) ainda chama
  `RefreshClosedStats(); DrawInfoPanel();` diretamente (O(n²) por deal).

## 7. Próximos passos (ordem)

1. **F2** — `OnTick`: chamar `RefreshClosedStatsThrottled()` junto do throttle de 500 ms do painel.
   `OnTradeTransaction`: trocar por `g_statsDirty = true; DrawInfoPanel();` (ou só o dirty; o painel
   já é redesenhado pelo throttle do OnTick).
2. **F5** — `BoomManager.mqh`: gate de nova barra de entry TF só no bloco caro (ver tabela).
3. **F7** — `TradeEngine.mqh`: cache de ATR por chamada.
4. **F8** — `HftScalpStrategyEngine.mqh`: throttle de `DailyPnlNow()`.
5. **F9** — `input bool InpBoomDiag = false` em `RobotConfig.mqh` + embrulhar todos os `Print("[BOOM-DIAG]...")`.
6. **F10** — `OnTimer`/`DBLogger` com guard de `MQL_TESTER`.
7. **F3** — `InfoPanel.Commit()` sem `ObjectsDeleteAll`.
8. **Sincronizar** `MQL5/Quan5.mq5` → `MQL5/Quan6.mq5` (hoje byte-idênticos).
9. **Compilar** (ver §8) → **0 errors**.
10. **Repetir o teste headless** e comparar tempo × avanço simulado.
11. **pytest** baseline.

## 8. Verificação

```powershell
# build completo: compila Quan5+Quan6, valida "0 errors" e instala os .ex5
# em MQL5\Experts\Quan5\ (pasta que o Strategy Tester carrega) — usar SEMPRE
.\build.ps1

# baseline pytest — NÃO usar `python` do sistema (sem pytest)
PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests -q   # esperado: 189 passed
```

> **BUG de 2026-12-15:** compilar sem copiar para `Experts\Quan5\` faz o
> tester rodar o binário antigo indefinidamente (todos os runs daquele dia
> usaram o ex5 de 15:39 pré-fixes). Por isso o passo de cópia virou script.

**Teste de referência headless:** EURUSDm **M15**, 2026.11.02 → 2026.11.30,
`InpStrategyMode=2`, `InpBoomEntryTF=1` (M1), analysis=H1, context=M5,
`every tick generating`, `InpDBLoggingEnabled=true`, `InpGannDraw=true`,
`InpStructureGate=true`, `InpBoomRequireClock=true`.
Comparar em `tester/logs/*.log`: **tempo de parede × avanço simulado**.
Referência atual: **0,36 s por minuto simulado**.

## 9. Fora do escopo desta tarefa

- Suíte pytest do `PythonAI/` também está lenta (**117 s**, 78 s concentrados em
  4 testes de `tests/test_run_boom_validation.py`). Gargalo profileado:
  `strategies/boom/confluence.py::_atr5` (21 s), `_poc_from_df` (12 s),
  `find_sweeps` (8,5 s) e masks `.loc[...]` O(n) por barra em
  `_confluence_signals` / `run_boom`. Otimização separada (searchsorted + numpy).

## 10. Notas de ambiente

- Workspace: `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5`
- O repo tem **muitas mudanças pré-existentes não relacionadas** no working tree
  (`git status` grande: TMT/ deletado, Dashboard/ novo, etc.) — não commitar junto.
- `MQL5/Quan5.mq5.bak` existe (backup antigo, não usar como referência).
