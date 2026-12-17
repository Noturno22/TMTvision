# Handoff — Quan5 (MA Cross / Dashboard BOOM bug)

Data: 2026-04-12 (sessão atual)
Workspace: `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Experts\Advisors\Quan5`

## Objetivo
- Confirmar se o bot tem entradas por cruzamento/toque de médias móveis e análise de liquidez (alta/baixa resistência) para confluência.
- Corrigir bug: BOOM continuava funcional após desativar no dashboard.
- Implementar estratégia de cruzamento de médias móveis (MA cross) isolada/desativável, com entradas próprias e opção de uso como confluência.

## Achados (confirmados no código)
- **BOOM cross SMA9/21 (gatilho fresco):** `MQL5/Engines/BoomStrategyEngine.mqh` (`EvaluateEmaCross`, `InpBoomUseEmaCross`).
- **BOOM confluência cruzamento SMA21x9 / SMA21x3:** `MaCrossTrigger` (`InpBoomMaCrossGate` / `strictMaCrossGate`).
- **BOOM toque SMA50/210:** `MaTouchTrigger` (`InpBoomMaTouchGate/P1/P2/Bars`).
- **Liquidez alta/baixa (sweep):** `MQL5/Indicators/SweepDetector.mqh` (sweep de highs/lows recentes) usado no OR-gate de confluência junto com POC (`VolumeProfile`), expansão de volatilidade e OB mitigado (`EvaluateConfluence` em `MQL5/Engines/BoomStrategyEngine.mqh`). TP também usa swings (`TargetSwings*`).
- **BOOM manager:** usa SMA9/21/210 para continue/retreat/reverse (`MQL5/Engines/BoomManager.mqh`).
- **AURUM:** EMA20/50 apenas para viés H1 (dead-zones ATR), não cross/toque como gatilho (`MQL5/Engines/AurumStrategyEngine.mqh`).
- **Dashboard:** não existe toggle “desativar BOOM” específico; o mestre é `Entradas` (`entriesEnabled`) em `Dashboard/src/screens/StrategyScreen.tsx`. `entriesEnabled` já bloqueava novas entradas no gate global do `OnTick`, mas o manager ainda podia abrir ordens.

## Mudanças concluídas (no working tree)
### 1) Fix bug “BOOM continua após desativar no dashboard”
- `MQL5/Engines/BoomManager.mqh`
  - Adicionado `m_entriesEnabled` (default `true`), `SetEntriesEnabled(const bool)`.
  - Guardas para não abrir novas ordens quando desabilitado: `ManageCycle()`, `AddOnOrReverse()`, `ManageOpenPositions()` (reversão/add-on/ciclo bloqueados; gestão/fechamento de posições existentes continua).
- `MQL5/Quan5.mq5` **REGRESSÃO DE WIRING (pendente reaplicar):** o wiring `g_boomMan.SetEntriesEnabled(f.entriesEnabled);` foi aplicado e compilou antes, mas foi perdido quando `Quan5.mq5` foi restaurado do HEAD após uma tentativa quebrada de wiring da MA cross. **Reaplicar em `ApplyRuntimeConfig()`.**

### 2) Base da estratégia MA Cross (isolada + confluência)
- `MQL5/Engines/MACrossStrategyEngine.mqh` (**novo**)
  - `CMACrossStrategyEngine : public IEntryStrategy`.
  - SMA fast/slow cross + toque opcional em `touchPeriod` com lookback.
  - SL/TP por ATR(14), RR mínimo.
  - API: `Init`, `Evaluate()`, `DirectionSignal()` (+1/-1/0), `IsEnabled()`, `SetParameters()`.
- `MQL5/Config/RobotConfig.mqh`
  - `StrategyMode` ganhou `STRATEGY_MA_CROSS = 3`.
  - Inputs: `InpMaCrossEnabled`, `InpMaCrossAsConfluence`, `InpMaCrossTF`, `InpMaCrossFast`, `InpMaCrossSlow`, `InpMaCrossTouchPeriod`, `InpMaCrossLookback`, `InpMaCrossMinRR`, `InpMaCrossSlAtrMult`.
- `MQL5/Control/ControlChannel.mqh`
  - `RuntimeFlags`: `maCrossEnabled`, `maCrossAsConfluence`.
  - `RuntimeParams`: `maCrossFast/Slow/TouchPeriod/Lookback/MinRR/SlAtrMult`.
  - Poll/merge/defaults atualizados.
- `MQL5/Engines/BoomStrategyEngine.mqh`
  - Hook de confluência MA cross: `SetMACrossConfluence(...)`; em `EvaluateConfluence()` soma `signals++` quando MA cross alinhada e `m_maCrossAsConfluence` ativo (aditivo, não bloqueia quando desalinhada).
- `Dashboard/src/lib/types.ts`
  - Flags/params MA cross adicionados em `FLAG_KEYS`/`PARAM_KEYS`.
- `Dashboard/src/screens/StrategyScreen.tsx`
  - **Não recebeu toggles/controles MA cross** (apenas `strictMaCrossGate` já existia). Precisa UI.

## Estado importante / pendências
- `MQL5/Quan5.mq5` está **restaurado para o HEAD** (rollback intencional após corromper o arquivo durante patch). Portanto faltam nele:
  - Reaplicar `g_boomMan.SetEntriesEnabled(f.entriesEnabled);` em `ApplyRuntimeConfig()`.
  - Incluir/wirear `MACrossStrategyEngine` (global `g_maCross`, init, apply runtime, deinit).
  - Tornar `g_strategyMode` selecionável (`STRATEGY_MA_CROSS`) em vez de `const` BOOM-only.
  - Ajustar seleção de engine/cadência/risk/max-trades para modo MA_CROSS isolado.
  - Fallback standalone: quando BOOM retorna `SIGNAL_NONE` e MA cross habilitada, avaliar/executar MA cross.
  - Status JSON: incluir `MA_CROSS` em `strategies[]` e params/flags MA cross.
- Build do dashboard não executado.
- Validação runtime/tester não executada após wiring final.

## Build (MQL5)
Comando usado (PowerShell):
```powershell
cd C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Experts\Advisors\Quan5
& "C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe" /compile:"MQL5\Quan5.mq5" /log:"build.log" | Out-Null
$ec=$LASTEXITCODE; "EXIT:$ec"; Get-Content build.log -Tail 6
```
Observação: MetaEditor pode retornar `EXIT:1` mesmo com `Result: 0 errors, 16 warnings` no `build.log`; conferir o tail do log.

Últimos builds bem-sucedidos (0 errors, 16 warnings): após fix BoomManager+wiring entriesEnabled; e após base MA cross (engine/config/control/boom hook/types).

## Próximos passos recomendados (ordem)
1. **Reaplicar no `MQL5/Quan5.mq5` (com cuidado, patch pequeno):**
   - `#include "Engines\MACrossStrategyEngine.mqh"`
   - `CMACrossStrategyEngine *g_maCross = NULL;`
   - `StrategyMode g_strategyMode = STRATEGY_BOOM;` (não-const)
   - seleção de modo aceitando `STRATEGY_MA_CROSS`; outros modos caem para BOOM com log
   - init/deinit/apply de `g_maCross` (params + enabled)
   - `g_boomEntry.SetMACrossConfluence(g_maCross, InpMaCrossAsConfluence)` quando BOOM ativo
   - `g_boomMan.SetEntriesEnabled(f.entriesEnabled);` em `ApplyRuntimeConfig()`
   - fallback standalone em `OnTick`: se BOOM `SIGNAL_NONE` e `g_maCross.IsEnabled()`, avaliar MA cross e executar
   - modo MA_CROSS isolado: `g_entry = g_maCross`, ajustar cadência/risk/max trades/posCount conforme desejado
   - status JSON: flags/params MA cross + estratégia `MA_CROSS` em `strategies[]`
2. **Compilar** e confirmar `0 errors` no `build.log`.
3. **Dashboard:** adicionar toggles MA cross (`maCrossEnabled`, `maCrossAsConfluence`) e campos de params em `Dashboard/src/screens/StrategyScreen.tsx`; rebuild dashboard.
4. **Validar runtime/tester:** `InpMaCrossEnabled=true` (fallback) e/ou `InpMaCrossAsConfluence=true`; confirmar que `Entradas=false` bloqueia novas aberturas; anexar/recompilar EA no gráfico para carregar novo `.ex5`.

## Arquivos relevantes
- `MQL5/Quan5.mq5` (precisa rewiring; atualmente HEAD)
- `MQL5/Engines/BoomManager.mqh` (fix entriesEnabled)
- `MQL5/Engines/BoomStrategyEngine.mqh` (confluência + hook MA cross)
- `MQL5/Engines/MACrossStrategyEngine.mqh` (novo)
- `MQL5/Config/RobotConfig.mqh`
- `MQL5/Control/ControlChannel.mqh`
- `MQL5/Indicators/SweepDetector.mqh`
- `Dashboard/src/lib/types.ts`
- `Dashboard/src/screens/StrategyScreen.tsx`
- `build.log`
