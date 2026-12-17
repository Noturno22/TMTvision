# STATUS — Estratégias ativas no painel (handoff 2026-12-12)

> **Ler junto com `STATUS-DASHBOARD-2026-12-12.md`** (regras da sessão continuam valendo:
> editar SÓ a cópia do Terminal, **NÃO commitar** — mostrar `git status` + `git diff`
> para revisão).
>
> Estado na hora de salvar: **Fases 1–4 do painel web PRONTAS e verificadas**,
> servidor de pé em `http://127.0.0.1:8000` (SPA servindo, `/api/*` 200).
> Esta feature (estratégias) **ainda não foi implementada** — é o próximo passo.

## 0. Pedido do usuário (2026-12-12, verbatim)

> "adicionar opções de ver quais estratégias estão ativas e poder desativar outras"

## 1. O que existe HOJE (pesquisa feita nesta sessão)

| Fato | Onde |
|---|---|
| `enum StrategyMode { STRATEGY_PULLBACK=0, STRATEGY_AURUM=1, STRATEGY_BOOM=2 }` | `MQL5/Config/RobotConfig.mqh:14-18` |
| `input StrategyMode InpStrategyMode = STRATEGY_BOOM` | `RobotConfig.mqh:22` |
| **`const StrategyMode g_strategyMode = STRATEGY_BOOM;`** — o runtime é FIXO, ignora o input | `MQL5/Quan5.mq5:68-69` |
| OnInit avisa e força BOOM-only | `Quan5.mq5:152`, `Quan5.mq5:564-566` |
| 3 engines existem e são instanciados por modo | `Quan5.mq5:22-24` (includes), `Quan5.mq5:595-622` (new dos 3) |
| status.json já publica `"strategy":"BOOM"` (fixo) | `Quan5.mq5:437` |
| `RuntimeFlags` = só 8 toggles de gate/mestre — **nenhum é "estratégia"** | `MQL5/Control/ControlChannel.mqh:29-38` |
| `EF_SPLIT=false`, `EF_CYCLE=false`, `EF_ADDONS=0`, `EF_MAXOPEN=1` — constantes de **build**, travam split/cycle/addons | `Quan5.mq5:75-78` |
| `maxOpen`/`minRR`/single-leg são derivados do modo ativo | `Quan5.mq5:649-659` |
| Painel InfoPanel mostra "entries ON/OFF" por flag | `Quan5.mq5:199-200` |

**Conclusão:** hoje o painel já permite ligar/desligar **gates/filtros** (8 flags), mas
não existe noze de "estratégia" — o EA é BOOM-only em runtime e os modos AURUM/PULLBACK
só existem no enum e no `input`.

## 2. Interpretações possíveis (ESCOLHER ANTES DE CODAR)

| # | Opção | Esforço | O que muda |
|---|---|---|---|
| **A** | **Trocar de estratégia em runtime** (BOOM ↔ AURUM ↔ PULLBACK) | Alto | tirar `const g_strategyMode`, adicionar `SetStrategyMode()` + re-init seguro dos engines + painel + `maxOpen`/risco; nova aba "Estratégias" com 3 cards e switch |
| **B** | **Ligar/desligar sub-recursos hoje travados em `EF_*`** (split, cycle, addOns, maxOpen>1) | Médio | remover `const EF_*` e expor como flags/params; retestar gestão de risco |
| **C** | **Tela "Estratégias" só de leitura** (mostrar qual está ativa, engine, gates, posições) | Baixo | só frontend + 1 campo no status (`strategies[]`) |
| **D** | **Reagrupar os 8 flags existentes numa aba "Estratégias"** com nomes em PT-BR | Baixo | só frontend (já suportado pelo protocolo atual) |

**Recomendação de caminho:** `C + D` primeiro (valor imediato, sem tocar no EA),
depois `B`, por último `A`.

⚠️ Se for `A`: **nunca trocar a estratégia com posição aberta**. Exigir
`entriesEnabled=false` + fechar tudo antes da troca (reaproveitar o fluxo de
`/api/emergency/close`).

## 3. Plano técnico (rascunho para a retomada)

### 3.1 Protocolo (se A ou C)
- `ControlChannel.mqh::RuntimeFlags` → adicionar `bool aurumEnabled; bool pullbackEnabled;`
  (ou um `int strategyMode` em `RuntimeParams`), com default = input.
- `ApplyFlag()` (ControlChannel.mqh:113-114) → mapear as chaves novas.
- `BuildStatusJson()` → passar a emitir:
  ```json
  "strategy":"BOOM",
  "strategies":[{"name":"BOOM","enabled":true,"engine":"CBoomStrategyEngine","positions":0},
                {"name":"AURUM","enabled":false,...},
                {"name":"PULLBACK","enabled":false,...}]
  ```
- `Quan5.mq5:437` hoje escreve literal `"strategy":"BOOM"` — trocar por variável.

### 3.2 Backend (só se A/B — senão nenhum)
- `PythonAI/api/schemas.py::FlagsModel` → +2 campos `bool | None`.
- `PythonAI/api/routes/status.py` → repassar `strategies` (já faz spread do `ea`).
- `PythonAI/api/routes/control.py` → sem mudança (aceita flags parciais).

### 3.3 Frontend
- Novo `Dashboard/src/screens/StrategyScreen.tsx`:
  - card por estratégia: nome, badge ativa/inativa, engine, RR/minOpen, nº de posições;
  - switch "habilitar" (desabilita as outras — exclusivo) + `confirm()`;
  - antes de trocar: oferecer "Fechar tudo" (`POST /api/emergency/close?via=ea`);
  - indicador de ack (`applied`) igual à aba Controle.
- `Dashboard/src/App.tsx` → adicionar `{ id:'strategies', label:'Estratégias' }` em `TABS`
  (tabs internas, sem router — mantém o StaticFiles sem fallback 404).
- `Dashboard/src/lib/types.ts` → `FLAG_KEYS` + novas chaves; tipo `StrategyInfo`.
- `Dashboard/src/components/ui.tsx` → reusar `Card/Badge/Toggle/Notice`.

### 3.4 Ordem de execução sugerida
1. `C` (status `strategies[]` + tela de leitura) → dá pra ver "quais estão ativas" já.
2. `D` (reagrupar gates na mesma tela) → dá pra "desativar" já.
3. `B` (tirar `EF_*` de const) → desbloqueia split/cycle/addons.
4. `A` (troca de estratégia em runtime) → o que realmente faltou no pedido.

## 4. Riscos / cuidados

- **`g_strategyMode` é `const`** (`Quan5.mq5:69`): qualquer coisa em `A` passa por
  reescrever isso + os `if(g_strategyMode == ...)` espalhados (OnTick, OnInit,
  cadence, maxOpen, single-leg).
- Trocar modo muda `maxOpen` e `SetSingleLegMode` (`Quan5.mq5:649-659`) — refazer
  `ApplyRuntimeConfig()` com a mesma ordem do OnInit.
- `EF_*` são escolhas de build comentadas como "force" — remover muda comportamento
  validado em backtest.
- **Strategy Tester tem sandbox de Files próprio** — ponte só funciona em gráfico live/demo.
- Mock `quan5_status.json` ainda está no Files folder (EA sobrescreve no 1º timer).

## 5. Como rodar / verificar (continuar daqui)

```powershell
# sobe build + FastAPI (Ctrl+C para parar)
.\start_dashboard.ps1                 # opcoes: -ForceBuild  -NoBuild
# -> http://127.0.0.1:8000

# dev com hot reload
cd Dashboard; npm install; npm run dev    # :5173 (proxy /api e /ws -> :8000)

# compilar EA após mexer em MQL5/
& "C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe" /compile:"$PWD\MQL5\Quan5.mq5" /log
Select-String -Path MQL5\Quan5.log -Pattern 'Result:'     # esperado: 0 errors, 16 warnings

# testes
PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests -q    # 170 passed (baseline)
cd Dashboard; npm run lint; npm run build                        # 0 erros / dist/
```

**Checklist de aceite da nova feature**
- [ ] Aba "Estratégias" lista as estratégias com badge ativa/inativa.
- [ ] Desativar uma estratégia reflete no InfoPanel do EA e em `quan5_status.json`.
- [ ] `applied:true` no ack (EA confirmou o `commandId`).
- [ ] Troca bloqueada (ou com aviso forte) quando há posição aberta.
- [ ] `npm run build` + `npm run lint` sem erros; pytest mantém 170+.

## 6. Estado do git na hora de salvar (NÃO commitar)

Igual ao `STATUS-DASHBOARD-2026-12-12.md` §6 — nada disto foi commitado:

```
 D Dashboard/app/*  (stubs)   D Dashboard/components/*   D Dashboard/lib/api.ts
?? Dashboard/{src,public,package.json,package-lock.json,index.html,vite.config.ts,tsconfig*.json,.gitignore,.oxlintrc.json}
?? Config/dashboard_config.json
?? MQL5/Control/
?? PythonAI/api/{bridge,config,context,events,schemas}.py
?? PythonAI/api/routes/{status,control,history,logs}.py
?? PythonAI/tests/test_bridge.py
?? start_dashboard.ps1
 M MQL5/Engines/{RiskEngine,TradeEngine}.mqh
 M MQL5/Quan5.mq5
 M PythonAI/api/{app.py,routes/config.py}
```

Fora desta feature (WIP de sessões anteriores — não incluir no commit):
`MQL5/Config/RobotConfig.mqh`, `MQL5/Engines/Boom*.mqh`, `PythonAI/strategies/boom/*`,
`PythonAI/tests/test_boom_*.py`, `TMT/src/**`, `OPERATIONAL_CHECKLIST.md`, `STATUS-2026-12-*.md`.
