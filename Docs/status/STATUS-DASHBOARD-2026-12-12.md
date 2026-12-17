# STATUS — Painel de Controle Web do Quan5 (handoff 2026-12-12)

> **Ler junto com `STATUS-2026-12-12.md`** (regras da sessão continuam valendo:
> editar SÓ a cópia do Terminal, **NÃO commitar** — mostrar `git status` + `git diff`
> para revisão). Este documento cobre a feature **"interface web de controle total
> do bot"** — **Fases 1, 2, 3 e 4 PRONTAS** (falta só o teste ao vivo com o EA
> anexado a um gráfico demo).

## 0. Decisões do usuário (2026-12-12)

| Questão | Resposta |
|---|---|
| Tipo de interface | **Web local** (servidor Python, navegador em localhost) |
| Stack frontend | **FastAPI + SPA leve** (Vite + React + TS + Tailwind), NÃO Next.js |
| Escopo v1 (tudo aprovado) | Dashboard ao vivo · Liga/desliga de funções · Histórico e logs · Ajuste de parâmetros · Botões de emergência · Gráficos de performance |
| Idioma da UI | PT-BR, tema escuro trading |

## 1. Arquitetura (Fases 1–4 implementadas)

```
┌─ EA Quan5 (MQL5) ─────────────────────────────┐
│ OnTimer(1s):                                  │
│  lê quan5_control.json → aplica toggles/      │
│   params/comandos (setters existentes)        │
│  escreve quan5_status.json (heartbeat, conta, │
│   risco, posições, stats, ack de comando)     │
│  DBLogger ──TCP 127.0.0.1:9876──► eventos     │
└──────────────┬────────────────────────────────┘
               │ arquivos em <terminal>\MQL5\Files\
               ▼
┌─ FastAPI (PythonAI/api) ──────────────────────┐
│ bridge.py (JSON control/status, ack)          │
│ mt5_client.py (histórico/fechamento direto)   │
│ events.py (ring buffer do TCP 9876)           │
│ REST /api/* + WebSocket /ws (push 1s)         │
│ serve Dashboard/dist em http://127.0.0.1:8000 │
└──────────────┬────────────────────────────────┘
               ▼
┌─ SPA React+Vite (Dashboard/) ── PRONTO ───────┐
│ Dashboard · Controle · Parâmetros ·           │
│ Histórico · Logs · Performance (PT-BR)        │
│ tabs internas (sem router) · WS /ws           │
└───────────────────────────────────────────────┘
```

## 2. O que foi FEITO (Fases 1 a 4)

### Fase 1 — Ponte EA (compila: `Result: 0 errors, 16 warnings` = baseline)

| Arquivo | Mudança |
|---|---|
| `MQL5/Control/MiniJson.mqh` | **NOVO** — parser JSON flat (chave:valor, escapes, skip de `{}`/`[]`) |
| `MQL5/Control/ControlChannel.mqh` | **NOVO** — `Poll()` lê control (só processa `commandId` novo), `CommitStatus()` grava status (tmp+rename), structs `RuntimeFlags`/`RuntimeParams`, enum `ControlCommand` (CMD_APPLY/CLOSE_ALL/RESET_BLOCK) |
| `MQL5/Engines/RiskEngine.mqh` | **+** `ClearBlock()` (limpa cooldown/bloqueio, NÃO limpa emergency shutdown), `CooldownUntil()`, `ConsecLosses()` |
| `MQL5/Engines/TradeEngine.mqh` | **+** `CloseAllPositions()` (fecha magics BOOM 123456/7/8 do símbolo via CTrade) |
| `MQL5/Quan5.mq5` | **+** `#include "Control\ControlChannel.mqh"`, global `g_ctrl`, `InitRuntimeConfig()` (semeia flags/params dos inputs), `ApplyRuntimeConfig()` (re-aplica via setters), `BuildStatusJson()`/`JBool`/`JsonEsc`/`JTime`, `OnTimer()` (poll+consume+status), gate `entriesEnabled` antes de `g_entry.Evaluate()`, row "dashboard" no InfoPanel, `EventSetTimer(1)` no OnInit, `EventKillTimer`+delete no OnDeinit |

**Detalhes importantes do EA:**
- Params reaplicados com ORDEM igual ao OnInit: `SetParameters → SetRiskModel → SetConfluence → SetStrictConfirmation → SetStructureConfig` (SetConfluence(true) força useEmaCross=false — comportamento idêntico ao init).
- `maxOpen` efetivo = `EF_MAXOPEN + EF_ADDONS + (EF_CYCLE?1:0)` = **1** (constantes do build), nunca o input.
- `managementEnabled` → `g_trade.SetManageEnabled()`.
- `entriesEnabled=false` → OnTick retorna antes de Evaluate (panel continua atualizando).
- Compilação verificada 2×: 0 errors, 16 warnings (15 InfoPanel RGB + 1 conversão — todos pré-existentes).

### Fase 2 — Backend FastAPI (SMOKE TEST PASSOU)

**Deps instaladas no venv `PythonAI/.venv`:** fastapi 0.168.0, uvicorn 0.56.0, pydantic 2.14.4, starlette 1.10.0, pandas 3.1.2.

**Arquivos novos/alterados:**

| Arquivo | Conteúdo |
|---|---|
| `Config/dashboard_config.json` | **NOVO** — host/port 8000, filesDir (terminal MQL5/Files), statusTimeoutSec=5, dbSocketPort=9876, magics [123456,123457,123458], frontendDist=Dashboard/dist, terminalLogDir |
| `PythonAI/api/config.py` | **NOVO** — carrega o JSON (REPO_ROOT = parents[2]), `resolve_path()` |
| `PythonAI/api/bridge.py` | **NOVO** — `Bridge`: `read_status()` (utf-8-sig, adiciona `_ageSec`/`_online`), `write_control(command, flags, params)` (atômico tmp+os.replace, `commandId = YYYYMMDD-HHMMSS-N`), `is_applied(command_id)` |
| `PythonAI/api/schemas.py` | **NOVO** — `FlagsModel` (8 bools None=default), `ParamsModel` (28 campos com ranges), `ControlRequest` (command: apply/closeAll/resetBlock), `ControlAck` |
| `PythonAI/api/events.py` | **NOVO** — `EventRing` (deque 500 + subscribers WS), `parse_frame()` tolerante, `tcp_event_server()` asyncio + `_LineProtocol` (newline-delimited) |
| `PythonAI/api/context.py` | **NOVO** — singleton `ctx` (cfg, bridge, events, last_flags/last_params p/ prefill de forms) |
| `PythonAI/api/mt5_client.py` | **+** `close_all_positions(magics, symbol)` (force fallback), `history_out_deals(magics, days)` (DEAL_ENTRY_OUT → dicts) |
| `PythonAI/api/routes/status.py` | **NOVO** — `GET /api/status` + `build_status()` (reusado no WS) |
| `PythonAI/api/routes/control.py` | **NOVO** — `GET /api/control` (estado atual), `POST /api/control` (espera ack ~3s = 15×0.2s), `POST /api/emergency/close?via=ea|force`, `POST /api/emergency/reset-block` |
| `PythonAI/api/routes/config.py` | **REESCRITO** — `GET/POST /api/config` (só params) |
| `PythonAI/api/routes/history.py` | **NOVO** — `GET /api/history?days=30`, `GET /api/performance?days=90` (winRate, PF, maxDD, barras diárias, curva equity) |
| `PythonAI/api/routes/logs.py` | **NOVO** — `GET /api/logs` (ring + lista CSVs MT5Robot_*.csv), `GET /api/logs/file?name=` (anti-traversal, tail) |
| `PythonAI/api/app.py` | **REESCRITO** — lifespan (bridge+ring+TCP 9876), CORS p/ vite :5173, rotas, `WS /ws` (push status 1s + eventos), mount estático `Dashboard/dist` (se existir) em `/` por último |

**Smoke test (2026-12-12):** uvicorn subiu, `GET /api/status` retornou o mock
(`online:false` correto — ageSec 27 > 5), `GET /api/control` retornou flags+params.
Servidor encerrado após o teste.

### Fase 3 — Frontend SPA (`Dashboard/`) — PRONTA

Scaffold `create-vite` (react-ts) reescrito por cima dos stubs antigos (que eram
1 linha cada — apagados: `Dashboard/app/*`, `Dashboard/components/*`, `Dashboard/lib/api.ts`).

**Stack:** Vite 8 + React 19 + TS 7 (`strict`) + Tailwind 4 (`@tailwindcss/vite`) + recharts 3.
**Lint:** `npm run lint` (oxlint) — 0 erros, só warnings de estilo (set-state-in-effect/fast-refresh).

| Arquivo | Conteúdo |
|---|---|
| `Dashboard/vite.config.ts` | plugins react+tailwind, proxy dev `/api` e `/ws` → `127.0.0.1:8000`, `build.outDir=dist` |
| `Dashboard/package.json` | `build = tsc -b && vite build` |
| `Dashboard/index.html` | PT-BR, tema escuro, fontes Space Grotesk/Inter/JetBrains Mono |
| `Dashboard/src/index.css` | `@theme` com o design system (`--color-bg/panel/line/up/down/warn/accent/live/muted`) + utilitários `.card/.pill/.input/.btn` |
| `Dashboard/src/lib/types.ts` | tipos da API + `FLAG_KEYS` (8) + `PARAM_KEYS` (28) |
| `Dashboard/src/lib/api.ts` | `apiGet/apiPost` com `ApiError` (lê `detail` do FastAPI) |
| `Dashboard/src/lib/live.tsx` | `LiveProvider`: status via WS (`/ws`, backoff 1s→15s) + fallback REST, ring de 500 eventos |
| `Dashboard/src/lib/format.ts` | `money/signed/pct/num/int/dt/dayLabel/ageLabel/profitTone` (pt-BR) |
| `Dashboard/src/components/ui.tsx` | `Card, StatCard, Badge, Switch, Toggle, Notice, Empty, Spinner` |
| `Dashboard/src/App.tsx` | header (badge WS/EA online, símbolo, estratégia, rev) + **6 tabs internas** (sem router → sem fallback 404 no StaticFiles) |
| `Dashboard/src/screens/DashboardScreen.tsx` | 6 stat cards, switch rápido de entradas (com ack), última avaliação, tabela de posições |
| `Dashboard/src/screens/ControlScreen.tsx` | 8 switches em 3 grupos (mestre em destaque vermelho quando OFF), Aplicar/Descartar + indicador de ack, 3 botões de emergência com `confirm()`, estado do risco |
| `Dashboard/src/screens/ParamsScreen.tsx` | 5 grupos (risk/boom/strict/structure/mgmt) com ranges do pydantic, dirty-tracking, POST `/api/config` → "EA confirmou (rev N)" |
| `Dashboard/src/screens/HistoryScreen.tsx` | filtro 7–180 dias, tabela (data/símbolo/tipo via profit/volume/preço/P/L), cards de resumo |
| `Dashboard/src/screens/LogsScreen.tsx` | eventos do WS ao vivo com badge por tipo + filtro, lista de `MT5Robot_*.csv` + viewer de tabela |
| `Dashboard/src/screens/PerformanceScreen.tsx` | cards (count/wins/winRate/PnL/PF/maxDD), curva equity (LineChart) + barras PnL/dia (BarChart com Cell vermelho/verde) |

**Build:** `npm run build` → `tsc -b && vite build` **passa** → `Dashboard/dist/`
(`index.html` + 1 CSS 23 kB + 1 JS 700 kB / 204 kB gzip).
`Dashboard/dist` e `node_modules` são ignorados pelo `Dashboard/.gitignore`.

**Cuidado de implementação:** o status chega 1×/s pelo WS — os forms **não** podem
hidratar em `useEffect([ea])`, senão perdem o que o usuário digitou. `ParamsScreen`
usa `revRef` (re-hidrata só quando `configRevision` muda) e `ControlScreen` só
re-sincroniza quando `dirty == false`.

### Fase 4 — Infra e verificação — PRONTA

| Item | Estado |
|---|---|
| `start_dashboard.ps1` (raiz) | **NOVO** — preflight (venv/package.json), lê host/port do `dashboard_config.json`, builda só se `dist/index.html` faltar ou ficar mais velho que as fontes (`-ForceBuild` / `-NoBuild`), depois roda uvicorn com `cwd=PythonAI` |
| `PythonAI/tests/test_bridge.py` | **NOVO** — 13 testes: `read_status` (missing/stale/BOM/JSON inválido/non-dict), `write_control` (flat+prefixos, ignora `None`, commandId único `YYYYMMDD-HHMMSS-N`, sem `.tmp`), `is_applied` (true/false/sem status) |
| Suite completa | `python -m pytest PythonAI/tests -q` → **170 passed** (66s) |
| Verificação ao vivo do script | `start_dashboard.ps1 -NoBuild` subiu, `GET /` → **200** (SPA, title "Quan5 · Painel de Controle"), `GET /api/control` → **200** com flags. Servidor encerrado após o teste. |

⚠️ `start_dashboard.ps1` foi gravado **ASCII puro**: PowerShell 5.1 lê `.ps1` sem BOM
como ANSI, e um travessão (`—`) vira smart-quebra e quebra o parser com
`Array index expression is missing or not valid`. Não reintroduzir acentos sem BOM.

## 3. PROTOCOLO (fonte de verdade — vale para o frontend e para quem for mexer na ponte)

### Arquivos (em `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Files\`)

**`quan5_control.json`** (Python → EA, JSON FLAT, chaves com prefixo):
```json
{"revision":1,"commandId":"20261212-101500-1","command":"apply",
 "flag_entriesEnabled":false,"flag_managementEnabled":true,
 "param_riskPerTradePct":1.5,"param_boomMinRR":1.5}
```
- `command`: `apply` | `closeAll` | `resetBlock`
- Só keys presentes são aplicadas (merge parcial).
- EA só reage quando `commandId` muda (idempotente).

**`quan5_status.json`** (EA → Python, aninhado, gravado 1×/s pelo timer):
```json
{"heartbeat":"2026.12.12 10:00:00","heartbeatUnix":...,"symbol":"XAUUSDc",
 "strategy":"BOOM","configRevision":0,"lastCommandId":"","lastCommand":"","lastCommandAt":"",
 "flags":{8 bools},"params":{28 campos},
 "account":{balance,equity,marginFree,marginLevel,leverage,currency},
 "risk":{state,blocked,shutdown,cooldownUntilUnix,consecLosses},
 "lastEval":{text,time},"closed":{count,wins,winRate,pnl,days,lastPnl,lastPnlTime},
 "positions":[{ticket,type,lots,open,sl,tp,profit}]}
```
- **Online** = mtime do arquivo ≤ 5s (`statusTimeoutSec`).
- **Ack** = `status.lastCommandId == commandId` enviado.

### Flags (RuntimeFlags — defaults = inputs)
`entriesEnabled`(default true) · `confluenceEnabled`(=InpBoomUseConfluenceFilter) ·
`structureGateEnabled`(=InpStructureGate) · `strictObGate` · `strictMaTouchGate` ·
`strictMaCrossGate` · `strictM1HhGate` · `managementEnabled`(true)

### Params (RuntimeParams, 28 — defaults = inputs de RobotConfig.mqh)
risk: `riskPerTradePct, maxDailyDrawdownPct, maxWeeklyDrawdownPct, maxConsecLosses,
cooldownMinutes, stopEquityPct, maxRiskPerLegPct, marginBuffer` ·
boom: `boomMinRR, boomWindowMin, boomWindowMax, boomHoldbackMin, boomMinSlAtrMult,
boomSweepMinutes, boomVolExpansionMult, boomMinConfluence` ·
strict: `maTouchP1, maTouchP2, maTouchBars, m1HhBars` ·
structure: `structMinTouches, structRangeAtrMult, structBreakoutAtrMult, structBreakoutBars` ·
mgmt: `beTriggerATR, trailingATR, trailMinStepATR, partialCloseRatio`

### REST (todas respondem JSON)
| Rota | Método | Observação |
|---|---|---|
| `/api/status` | GET | `{online, ageSec, ea:{...}, serverTime}` |
| `/api/control` | GET | `{online, flags, params, lastCommandId, configRevision, risk}` |
| `/api/control` | POST | body `{command, flags?, params?}` → `{commandId, revision, applied}` (espera ack ≤3s) |
| `/api/config` | GET/POST | só params (POST espera ack) |
| `/api/emergency/close` | POST | `?via=ea` (graceful, default) ou `?via=force` (MT5 API direto) |
| `/api/emergency/reset-block` | POST | limpa cooldown/bloqueio (não limpa shutdown) |
| `/api/history?days=30` | GET | deals fechados (MT5 API) — 502 se MT5 offline |
| `/api/performance?days=90` | GET | count, wins, winRate, pnl, profitFactor, maxDrawdown, daily[], equity[] |
| `/api/logs?limit=200&type=` | GET | `{events:[ring], files:[MT5Robot_*.csv]}` |
| `/api/logs/file?name=&limit=` | GET | `{header, rows, total}` de 1 CSV |
| `/ws` | WS | frames `{type:"status"\|"event", data}` — status 1s, eventos ao vivo |

### Eventos TCP 9876 (DBLogger do EA → EventRing)
Frame: `{"type": <int>, "data": "<texto>"}` · mapa em `events.py::EVENT_NAMES`:
0 SIGNAL_DETECTED, 1 ORDER_PLACED, 2 ORDER_FILLED, 3 SL_HIT, 4 TP_HIT, 5 TRAIL_MOVED,
6 BREAKEVEN, 7 PARTIAL_CLOSE, 8 RISK_BLOCK, 9 FILTER_BLOCK, 10 STRUCTURE_BLOCK,
11 EMERGENCY_SHUTDOWN, 12 ERROR, 13 HEARTBEAT.

## 4. O que FALTA (retomar aqui)

As Fases 3 e 4 estão implementadas e verificadas offline (build, lint, pytest,
servidor subindo e servindo a SPA). **Único passo restante desta feature:**

### Teste ao vivo (precisa do terminal aberto)
- Attachar `Quan5.ex5` em gráfico **demo** → verificar `quan5_status.json` atualizando (mtime 1s).
- Abrir `http://127.0.0.1:8000` (ou `npm run dev` em `Dashboard/` para hot-reload em :5173).
- Toggle de entradas na aba **Dashboard**/ **Controle** → refletir no InfoPanel do EA ("entries OFF"), ack `applied:true`.
- Editar um parâmetro na aba **Parâmetros** → "EA confirmou (rev N)" + `configRevision` subir.
- Botão **Fechar tudo** → posição fechar; **Limpar bloqueio** → `risk.blocked` ir a false.
- Aba **Logs**: evento novo aparece ao vivo; aba **Histórico/Performance**: 502 se o MT5 API estiver offline (esperado).

- ⚠️ **Strategy Tester tem sandbox de Files próprio** — ponte só funciona em gráfico live/demo.
- ⚠️ Mock `quan5_status.json` está no Files folder (escrito durante smoke test) — o EA sobrescreve no primeiro timer; apagar se quiser testar offline.

### Nice-to-have (não bloqueia)
- Code-split do bundle do recharts (`build.chunkSizeWarningLimit` / `React.lazy`) — hoje 700 kB / 204 kB gzip num chunk só.
- Skeleton de loading nas telas que dependem do MT5 API.

## 5. Comandos de referência

```powershell
# Tudo em 1 comando (build se preciso + FastAPI em http://127.0.0.1:8000)
.\start_dashboard.ps1              # opcoes: -ForceBuild  -NoBuild

# Compilar EA (0 errors esperado)
& "C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe" /compile:"$PWD\MQL5\Quan5.mq5" /log
Select-String -Path MQL5\Quan5.log -Pattern 'Result:'

# Backend (a partir de PythonAI/)
PythonAI\.venv\Scripts\python.exe -m uvicorn api.app:app --host 127.0.0.1 --port 8000   # cwd=PythonAI

# Frontend (a partir de Dashboard/)
npm install; npm run dev     # dev com proxy /api e /ws -> :8000
npm run build                # gera dist/ servido pelo FastAPI
npm run lint                 # oxlint (0 erros)

# Testes
PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests -q   # 170 passed

# Simular status do EA sem MT5 (mock)
Set-Content 'C:\...\MQL5\Files\quan5_status.json' -Value $json -Encoding UTF8   # bridge aceita BOM
```

## 6. Estado do git (NÃO commitar)

Só o que pertence a esta feature:

```
 D Dashboard/app/{page,config,trades,analytics}/page.tsx   (stubs de 1 linha)
 D Dashboard/components/{LivePnL,TradeTable,DrawdownChart}.tsx
 D Dashboard/lib/api.ts
?? Dashboard/{package.json,package-lock.json,index.html,vite.config.ts,tsconfig*.json,.gitignore,.oxlintrc.json}
?? Dashboard/public/
?? Dashboard/src/                                          (SPA inteira)
?? Config/dashboard_config.json
?? MQL5/Control/                                           (MiniJson + ControlChannel)
?? PythonAI/api/{bridge,config,context,events,schemas}.py
?? PythonAI/api/routes/{status,control,history,logs}.py
?? PythonAI/api/mt5_client.py                              (era untracked; + helpers)
?? PythonAI/tests/test_bridge.py
?? start_dashboard.ps1
 M MQL5/Engines/RiskEngine.mqh        (ClearBlock + getters)
 M MQL5/Engines/TradeEngine.mqh       (CloseAllPositions)
 M MQL5/Quan5.mq5                     (ponte + timer + gates + status)
 M PythonAI/api/app.py                (FastAPI completo)
 M PythonAI/api/routes/config.py      (GET/POST /api/config)
```

Ignorados pelo git: `Dashboard/dist/`, `Dashboard/node_modules/` (via `Dashboard/.gitignore`).

Há outros arquivos modificados no worktree que **não** são desta feature
(`MQL5/Config/RobotConfig.mqh`, `MQL5/Engines/Boom*.mqh`, `PythonAI/strategies/boom/*`,
`TMT/src/**`, etc.) — são WIP de sessões anteriores, não incluir neste commit.

Obs.: `RobotConfig.mqh` aparece como M por causa do WIP da sessão anterior (8 inputs) — não foi tocado nesta feature.

## 7. Pendências herdadas (fora do escopo desta feature)

Do `STATUS-2026-12-12.md`: sincronizar cópia Desktop · push GitHub + trocar default
branch · ajustes XAUUSDc/USC · exportar dados reais · valores finais de risco.

## 8. Próxima feature (2026-12-12) — PRÓXIMO ARQUIVO A LER

**`STATUS-ESTRATEGIAS-2026-12-12.md`** — pedido do usuário:
*"adicionar opções de ver quais estratégias estão ativas e poder desativar outras"*.
Contém a pesquisa no código (`g_strategyMode` é `const` → EA é BOOM-only em runtime),
4 opções de escopo (A troca em runtime / B tirar `EF_*` de const / C tela de leitura /
D reagrupar os 8 gates), o plano técnico e o checklist de aceite. **Nada foi implementado.**

Servidor de painel subiu nesta sessão e estava de pé em `http://127.0.0.1:8000`
(`.\start_dashboard.ps1 -NoBuild`).
