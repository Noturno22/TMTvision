# Handoff — Toggles "Estrategias (independentes)" não funcionam (só BOOM)

Data: 2026-12-15
Workspace: `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5`

> **Como retomar em outro chat:** "Continuar o handoff
> `Docs/status/HANDOFF-TOGGLES-ESTRATEGIAS-2026-12-15.md` — implementar A→B→C→D."
>
> Regras de sessão (dos STATUS docs anteriores): editar **só** a cópia do Terminal,
> **NÃO commitar**; mostrar `git status` + `git diff` para revisão ao final.

---

## 0. Pedido do usuário (verbatim, 2026-12-15)

> "os toogle de control Estrategias (independentes) não funcionaa realmente unico que
> funciona e desmarca tudo é o boom CBoomStrategyEngine e isso já é cronico proque
> estamos lutando fez tempo para que isso mude !!!!! o boot não é a porra do Boom"

Interpretação: o bot **não é só Boom** — os 7 toggles da aba Estratégias precisam
funcionar de verdade, e nada pode ser desmarcado sozinho (restart do EA).

---

## 1. Diagnóstico (feito nesta sessão — protocolo OK, problema é no EA)

Pipeline auditado: `StrategyScreen.tsx` → `POST /api/control` → `bridge.write_control`
→ `MQL5/Files/quan5_control.json` → `CControlChannel::Poll()` → `OnTick`.
O transporte/ack funciona; as flags chegam ao EA. Causas raiz:

| # | Bug | Onde | Efeito |
|---|---|---|---|
| 1 | **Engines criados só para o modo fixo** `g_strategyMode` (default `STRATEGY_BOOM`) | `MQL5/Quan5.mq5:756-846` | Toggles de MA_CROSS/MEAN_REVERSION/HFT/AURUM/PULLBACK viram flag, mas `OnTick` cai nos guards `g_* != NULL` (`:1065-1091`) → **nada roda**. Só BOOM tem engine vivo. |
| 2 | **AURUM e PULLBACK mortos até no modo deles** | `:806-812` cria `aurum` só em `g_entry`; `:821-826` idem p/ legacy | `g_aurum`/`g_pullback` nunca são assignados → `OnTick` nunca avalia. |
| 3 | **Flags mestras ocultas (sem UI) bloqueiam** | `f.hftEnabled` exigido em `:962` e `:1085`; `m_enabled` do MA Cross decido por `maCrossEnabled`/`maCrossAsConfluence` em `:419-420` | No status ao vivo (14/12) `hftEnabled:false` → HFT travado mesmo com card ligado. "Rodar MA CROSS" sozinho não liga o engine. |
| 4 | **"Desmarca tudo" no restart** | `InitRuntimeConfig` `:306-320` resemeia `run*` do modo; control file guarda só o **último flag alterado** | Reboot do EA → só BOOM volta `true`. (Build antigo também publicava `flags` sem `run*`; o source atual já publica — `:527-534`.) |
| 5 | **EA offline agora** | `quan5_status.json` parado desde **14/12 19:07**; control file com `flag_runGann:true` de 15/12 08:36 sem ack | Sem ack → dashboard reverte. Recompilar + religar EA após o fix. |

### Fatos operacionais desta sessão
- Fonte `MQL5/Quan5/MQL5/Quan5.mq5` ≡ `MQL5/Experts/Quan5/Quan5.mq5` (hash igual,
  cópia byte-a-byte; espelhar após editar!). Árvore `Experts\Quan5` espelho completa
  (96/96 .mq5/.mqh iguais; falta só `Quan6.mq5`).
- `Quan6.mq5` = cópia de `Quan5.mq5` (conteúdo idêntico, só EOL diferente).
- ex5 compilados hoje: `Experts\Quan5\Quan5.ex5` 13:45, `Quan5\...\Quan5.ex5` 13:56,
  `Quan6.ex5` 14:03. EA não está escrevendo status (offline).
- Status ao vivo (14/12): `"strategy":"HFT"`, `hftEnabled:false`, `flags` **sem** chaves
  `run*`/`conf*` → build antigo; source atual já as publica.
- Dashboard roda em `http://127.0.0.1:8000` via `.\start_dashboard.ps1 [-NoBuild]`.
- Compilação: `& "C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe" /compile:"MQL5\Quan5.mq5" /log`
  (MetaEditor pode dar `EXIT:1` mesmo com `0 errors` — conferir tail do log).
- Testes: `PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests -q` (baseline 170);
  `cd Dashboard; npm run lint; npm run build`.

---

## 2. Plano aprovado (A→B→C→D)

### A. MQL5 — `MQL5/Quan5.mq5` (espelhar p/ `Experts\Quan5\` e `Quan6.mq5`)

1. **`OnInit` (`:756-846`): criar TODOS os 7 engines sempre** (são lógica pura —
   nenhum cria handle de indicador no construtor). `g_entry` = engine do modo
   (compat). Assignar `g_aurum`, `g_pullback`, `g_boomMan` sempre. Remover os blocos
   condicionais de `g_maCross` (`:828-837`) e `g_gann` (`:838-846`) — criar uma única
   vez cada. Consertar os assigns faltantes (bug #2).
2. **`ApplyRuntimeConfig` (`:367-443`): ligar `enabled` de cada engine às flags
   `run*`/`conf*`** (bug #1/#3):
   - maCross: `f.runMaCross || (f.comboMode!=0 && f.confMaCross) || f.maCrossAsConfluence`
     (hoje `:419-420` decide só por `maCrossEnabled`/`maCrossAsConfluence`)
   - meanRev: `f.runMeanRev || (combo && f.confMeanRev)`
   - hft:     `f.runHft || (combo && f.confHft)`
   - gann:    já `f.runGann || f.confGann` (`:428`) — ok
   - aurum/pullback: sem flag interna (gate só no `OnTick`) — ok
   - Adicionar `void SetEnabled(bool)` em `MACrossStrategyEngine`,
     `MeanReversionStrategyEngine`, `HftScalpStrategyEngine` (evita rechamar o
     `SetParameters` gigante do HFT). Engines com `m_enabled` hoje:
     MACross `:112/:129`, MeanRev `:134`, HFT `:435/:453`, Gann `:84`.
3. **Remover `f.hftEnabled` das condições de avaliação** — `:962`
   (`if(hf.runHft && hf.hftEnabled)`) e `:1085` (guard do HFT no bloco de
   avaliação). O card "Rodar" vira a única chave; `hftEnabled` fica no protocolo por
   compat (default true). Mesma lógica: não deixar flag sem UI decidir.
4. **`g_strategyMode == STRATEGY_BOOM` nos paths de runtime → `f.runBoom`**:
   `:412` (`SetClockRequired` — R1 do handoff 14/12: L1 clock só obrigatório com BOOM
   ativo) e `:985` (split-entry manage no OnTick). Deixar `OnInit`/risk por enquanto.
5. **Log de verificação**: em `ApplyRuntimeConfig` (ou no `ConsumeApply` do
   `OnTimer` `:706-710`) imprimir o conjunto ativo, ex.:
   `[EA] active strategies: BOOM,MA_CROSS ...` — para confirmar no journal.

### B. Backend — `PythonAI/api/routes/control.py` (+ `bridge.py` se preciso)

- Em todo `apply`, **merge das flags alteradas sobre `ctx.last_flags`** antes de
  `write_control` → o control file sempre leva o **snapshot completo** de
  `run*`/`conf*`/`combo*`/bases → o 1º `Poll()` após restart do EA reaplica tudo
  (`m_lastCommandId` começa `""`, então o control file antigo é processado no boot).
  Fecha o bug #4 ("desmarca tudo").
- Cuidado: só para `command == "apply"` com `flags != None`; `closeAll`/`resetBlock`
  continuam sem flags. Se `ctx.last_flags` for `None` (EA nunca viu), mantém o
  comportamento atual (só o subset enviado).

### C. Frontend — `Dashboard/src/screens/StrategyScreen.tsx` (opcional, barato)

- Fallback no switch/badge: `Boolean(draft[meta.run] ?? s.enabled)` (e o mesmo no
  `runningCount`) — reflete a realidade mesmo com EA desatualizado durante a transição
  (build antigo publica `enabled` em `strategies[]` mas não `run*` em `flags`).

### D. Build / verificação (ordem)

1. **Espelhar** os .mq5/.mqh editados para `MQL5\Experts\Quan5\` (cópia byte-a-byte
   hoje — não deixar divergir) e regenerar `Quan6.mq5` (é cópia de Quan5).
2. Compilar `Quan5.mq5` (+ `Quan6.mq5` se for o que o gráfico usa) → **`0 errors`**.
3. `pytest PythonAI/tests -q` (170+); `npm run lint` + `npm run build` no Dashboard.
4. Subir dashboard (`.\start_dashboard.ps1 -NoBuild`), **religar EA no gráfico**
   (status deve voltar a atualizar — hoje parado desde 14/12 19:07).
5. Roundtrip aceite:
   - [ ] Cada card → `POST /api/control` → `applied:true` (ack < 3s)
   - [ ] `quan5_status.json` → `strategies[].enabled:true` para o card ligado
   - [ ] Journal do EA → `[EA] active strategies: ...` após o apply
   - [ ] `flag_runX` isolado liga **só** a estratégia X (nenhuma outra desmarcada)
   - [ ] Reiniciar o EA → toggles permanecem (snapshot completo reaplicado no 1º Poll)
   - [ ] Cada engine de fato avalia (log/`lastEval`; teste **sem posição** antes)
6. **Não commitar**; mostrar `git status` + `git diff` para revisão.

---

## 3. Fora de escopo (decidido — aviso para o futuro)

- `maxOpen`/`minRR`/`SetSingleLegMode` derivam ainda do `g_strategyMode`
  (`Quan5.mq5:375-394`, `:866-881`): com tudo ligado, as 7 estratégias
  **compartilham** um cap único (default BOOM). Se quiser cap/limite **por
  estratégia**, é um segundo passo (mexer em `RuntimeParams` + `RiskEngine`).
- Trocar `g_strategyMode` em runtime (mudar o modo pelo painel) continua não
  suportado; o modo é o `input InpStrategyMode` (o que importa é que **todos** os
  engines existem e cada `run*` liga/desliga o seu).
- Regra antiga mantida: não ligar estratégia com posição aberta sem revisar risco.

## 4. Arquivos-chave

- `MQL5/Quan5.mq5` — wiring/runtime (`OnInit`, `ApplyRuntimeConfig`, `OnTick`, `BuildStatusJson`)
- `MQL5/Control/ControlChannel.mqh` — `RuntimeFlags`, `MergeFlag`, `Poll` (OK, não mexer)
- `MQL5/Engines/{MACross,MeanReversion,HftScalp,Gann,Aurum,Entry}StrategyEngine.mqh` — `m_enabled`/`SetEnabled`
- `PythonAI/api/routes/control.py`, `PythonAI/api/bridge.py`, `PythonAI/api/context.py` — snapshot
- `Dashboard/src/screens/StrategyScreen.tsx`, `Dashboard/src/lib/types.ts` — toggles
- Espelhos: `MQL5/Experts/Quan5/**` (idêntico), `MQL5/Quan5/MQL5/Quan6.mq5` (cópia)

## 5. Estado do git na hora de salvar (NÃO commitar)

WIP não commitado relevante (ver `git status` completo — é grande):
- `M MQL5/Quan5.mq5` (+798/-144 vs HEAD — o wiring multi-strategy atual)
- `M MQL5/Engines/{BoomManager,BoomStrategyEngine,EntryStrategyEngine,RiskEngine,TradeEngine}.mqh`
- `M MQL5/Config/RobotConfig.mqh`, `M MQL5/Core/Types/Types.mqh`, `M MQL5/UI/InfoPanel.mqh`
- `?? MQL5/Control/` (ControlChannel/MiniJson — novos, não versionados)
- `?? MQL5/Engines/{MACross,MeanReversion,HftScalp,Gann}StrategyEngine.mqh`
- `?? Dashboard/src/`, `?? PythonAI/api/{bridge,context,schemas}.py` + `routes/{control,status}.py`
- `?? Docs/status/` (docs de handoff/status), `?? MQL5/Quan6.mq5`
- `?? _tmp_patch.py` (patch antigo do StrategyScreen, sem GANN — ignorar, o fonte atual já tem)
