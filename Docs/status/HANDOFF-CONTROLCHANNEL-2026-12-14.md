# Handoff — Quan5: Relay do ControlChannel (dashboard → EA)

Data: 2026-12-14
Workspace: `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Experts\Advisors\Quan5`

## Objetivo da sessão
- Responder qual timeframe/estratégia o bot usa hoje.
- Explicar como desativar tudo.
- **Religar o `ControlChannel`** no `Quan5.mq5` (estava sem include/instância, então o dashboard não controlava o EA).

## Regras do projeto (importante)
- Editar **somente** a cópia do Terminal; **NÃO commitar** sem pedido explícito.
- `MQL5/Quan5.mq5` é **UTF-16 LE com BOM + CRLF**. A tool `read` falha (binary). Usar PowerShell:
  `[System.IO.File]::ReadAllText($p,[System.Text.Encoding]::Unicode)`.
- Ao gravar de volta: `UnicodeEncoding($false, $true)` (UTF-16 LE, com BOM).

## Achados (timeframe / estratégia)
- **Timeframes (BOOM):** análise **H1**, entrada **M1** (`InpBoomEntryTF`), contexto **M5**.
- **Estratégia:** `const StrategyMode g_strategyMode = STRATEGY_BOOM;` em `Quan5.mq5` → input `InpStrategyMode` é ignorado (build BOOM-only).
- **BOOM:** entrada pós-boom na direção da tendência — CLOCK marks → espera 5 min → viés H1 (EMA20/50 + ATR) → zona FVG/SMC (M15) → absorção/pin/engulf (M5) → filtro de confluência (sweep/POC/vol/OB, mín. 2) → SL zona + buffer ATR, TP liquidez, RR≥1.5 → split entry (scalp 1R + perna longa ~2.75R).
- **Como desativar tudo (antes do relay):** não havia master switch no EA; o `ControlChannel` era código morto. Alternativa imediata era desligar Algo Trading (Ctrl+E) ou remover o EA do gráfico.

## O que foi feito (CONCLUÍDO e COMPILADO)
O `ControlChannel` foi **religado** no `Quan5.mq5` via script:
`C:\Users\Noturno\AppData\Local\Temp\opencode\wire_control.ps1`
(backup criado em `MQL5/Quan5.mq5.bak`; 9 substituições com âncoras verificadas como únicas).

### Edições aplicadas no `MQL5/Quan5.mq5`
1. `#include "Control\ControlChannel.mqh"` (após `UI\InfoPanel.mqh`).
2. Globais: `CControlChannel *g_ctrl`, `RuntimeFlags g_rtFlags`, `RuntimeParams g_rtParams`.
3. Bloco de helpers: `InitRuntimeConfig`, `ApplyRuntimeConfig`, `OffScheduleActive`,
   `JsonEsc`, `JTime`, `JF`, `JN`, `JI`, `JS`, `BuildStatusJson`, `OnTimer`.
4. `OnInit`: `InitRuntimeConfig(); ApplyRuntimeConfig(); EventSetTimer(1);` antes do Print de sucesso.
5. `OnTick`: gate de **gestão** (managementEnabled) antes de `g_trade.ManageOpenPositions()`.
6. `OnTick`: sync `g_boomMan.SetEntriesEnabled(...)` (entradas/add-ons/reversão) antes do pós-boom management.
7. `OnTick`: gate de **entradas** (`entriesEnabled`) + off-schedule antes de `Evaluate()`.
8. Bloco de proteção do split-entry: `SetManageEnabled` agora condicionado a `managementEnabled`.
9. `OnDeinit`: `EventKillTimer(); delete g_ctrl;`.

### Semântica
- `entriesEnabled=false` / off-schedule ativo → bloqueia **apenas novas entradas** (inclui add-ons/reversão via `BoomManager.SetEntriesEnabled`); gestão de posições abertas continua.
- `managementEnabled=false` → pausa gestão/trailing/BE.
- `OffScheduleActive`: `start==end` = nunca; `start<end` = `now>=start && now<end`; `start>end` = cruza meia-noite.
- Protocolo de arquivos (em `<terminal>\MQL5\Files`): `quan5_control.json` (backend→EA: flags `flag_*`, params `param_*`, `revision`, `commandId`, `command`) e `quan5_status.json` (EA→backend, ack por `lastCommandId`).
- `strategy` no status é emitido como `"BOOM"` (compatível com o frontend).

## Compilação (OK)
- MetaEditor: `C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe`
- Comando:
  ```powershell
  & "C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe" /compile:"MQL5\Quan5.mq5" /log:"quan5_compile.log"
  ```
- Resultado: **0 errors, 16 warnings** (warnings pré-existentes em `UI\InfoPanel.mqh`: RGB inválido + 1 conversão implícita). `EXIT:1` do MetaEditor é normal com warnings.
- Artefato gerado: `MQL5/Quan5.ex5` (223900 bytes).
- Verificações: `g_ctrl`×43, `void OnTimer(`×1, `EventSetTimer(1)`×1, `EventKillTimer`×1, include×1. Arquivo 576 → 960 linhas.

## Estado do git
- `MQL5/Quan5.mq5` modificado (binário UTF-16: `23056 -> 80652 bytes`).
- Novo: `MQL5/Quan5.mq5.bak` (backup).
- Muitas outras alterações de sessões anteriores no working tree (não mexidas nesta sessão). **Nada foi commitado.**

## Próximos passos (continuar em outro chat)
1. Anexar/recompilar o EA no gráfico para carregar o novo `.ex5`.
2. Subir o dashboard (FastAPI) e validar roundtrip:
   - `POST /api/control` com `{command:"apply", flags:{entriesEnabled:false}}` → EA deve parar novas entradas e ecoar `lastCommandId` no `quan5_status.json`.
   - Testar `managementEnabled`, `offScheduleEnabled` (start/end), `closeAll`, `resetBlock`.
   - Conferir `GET /api/status` no frontend (flags/params/risk/positions).
3. Validar no StrategyTest/Demo (não em conta real). Conferir que o `SetStrictConfirmation` agora honra os inputs de gates.
4. Revisar `git diff` manualmente antes de qualquer commit (regra do projeto).

## Arquivos relevantes
- `MQL5/Quan5.mq5` (editado; UTF-16 LE)
- `MQL5/Quan5.mq5.bak` (backup)
- `MQL5/Control/ControlChannel.mqh`, `MQL5/Control/MiniJson.mqh`
- `MQL5/Config/RobotConfig.mqh`
- `MQL5/Engines/BoomStrategyEngine.mqh`, `BoomManager.mqh`, `RiskEngine.mqh`, `TradeEngine.mqh`
- `PythonAI/api/routes/control.py`, `config.py`, `status.py`; `PythonAI/api/app.py`, `schemas.py`, `bridge.py`
- `Config/dashboard_config.json` (filesDir `...\MQL5\Files`, porta 8000, dbSocket 9876, magics [123456,123457,123458])
- `Dashboard/src/lib/types.ts`, `screens/StrategyScreen.tsx`, `screens/DashboardScreen.tsx`, `screens/ParamsScreen.tsx`, `components/OffScheduleCard.tsx`
- `C:\Users\Noturno\AppData\Local\Temp\opencode\wire_control.ps1` (script aplicado)
