# Handoff — Quan5: "sem ack do EA em 3s" / alterações pendentes eternas

Data: 2026-12-15
Workspace: `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5`
Estado: **somente diagnóstico** — nenhum código alterado nesta sessão (modo leitura). Implementação do Plano B fica para outro chat.

## Sintoma

- Dashboard (Estratégias / Params / Agenda off): clicar em **Aplicar** (ou Aplicar agenda) retorna
  `Enviado (20261215-085704-4), sem ack do EA em 3s.`
- O badge **"alteracoes pendentes"** nunca some, mesmo após vários cliques.
- "Descartar" funciona (limpa o draft local), mas re-aplicar repete o mesmo ciclo.

## Causa raiz

1. **Fonte ativa do dashboard = `tester`** — `Config/dashboard_config.json:4` (`"activeSource": "tester"`, salvo às 08:41:13 de 15/12).
   O `POST /api/control` gravou `quan5_control.json` no diretório do agente do Strategy Tester:
   `...\Tester\53785E099C927DB68A545C249CDBCE06\Agent-127.0.0.1-3000\MQL5\Files\quan5_control.json`
   conteúdo: `{"revision":4,"commandId":"20261215-085704-4","command":"apply","flag_runMaCross":true}` (mtime 08:57:04).

2. **Não havia teste rodando**: log do agente (`Agent-127.0.0.1-3000\Logs\20261215.log`) mostra
   `test Experts\Quan5\Quan5.ex5 on XAUUSDm,M5 thread finished` às **08:55:25** — 2 minutos antes do comando.
   Sem EA vivo → `OnTimer`/`Poll()` nunca roda → `lastCommandId` nunca é ecoado → backend espera 3s
   (`ACK_TRIES=15 × ACK_INTERVAL=0.2` em `PythonAI/api/routes/control.py`) → `applied:false`.

3. **A fonte "Conta real" também está morna**: `Terminal\MQL5\Files\quan5_status.json` parado em
   **14/12 19:07:39**; `terminal64` reiniciou 15/12 08:39; log `MQL5\Logs\20261215.log` não tem nenhuma
   linha do Quan5 (só "automated trading disabled" às 00:16) → **EA não anexado a gráfico nenhum**.

4. **Por que o badge nunca limpa**: o frontend só faz `setDirty(false)` quando `res.applied === true`
   (`StrategyScreen.tsx:50`, `OffScheduleCard.tsx:85`). Como o ack nunca chega, `dirty` fica pra sempre.

5. **O mecanismo em si funciona** — provas nos logs:
   - Agente do tester: `[Control] command 'apply' id=20261215-002101-1 rev=1 (config)` às 00:21:01 (15/12).
   - Terminal: `[Control] command 'apply' id=20261214-153112-3 rev=3` (múltiplas, 14/12).
   - `status.json` do tester (mtime 08:55:24): `lastCommandId:""`, `configRevision:0` → EA iniciou e morreu sem nunca receber comando novo durante a janela.

## Comando órfão

O `20261215-085704-4` está gravado no control file do agente. O **próximo teste** que rodar o aplica
sozinho (EA novo processa o control file no primeiro `Poll()`, pois `m_lastCommandId=""`).

## Plano B — fixes no dashboard (implementar no próximo chat)

Arquivos:
- `Dashboard/src/screens/StrategyScreen.tsx`
- `Dashboard/src/components/OffScheduleCard.tsx`
- `Dashboard/src/screens/ParamsScreen.tsx`

Mudanças:
1. **Gate de offline**: desabilitar Aplicar/Descartar/Apply-agenda quando `status.online === false`,
   com `Notice`: "EA offline — anexe o Quan5 ao gráfico ou inicie o teste (fonte atual: {status.source})".
   (O header já expõe `online`/`ageSec`/`source` via `useLive()` — ver `App.tsx:28-87`.)
2. **Mensagem de ack contextual**: se offline →
   `EA offline (fonte: {source}, status há {ageSec}s)` em vez de "sem ack do EA em 3s".
3. **(opcional) Late-ack**: guardar o `commandId` enviado; quando o status voltar e
   `ea.lastCommandId === commandId`, fazer `setDirty(false)` + msg "Aplicado (rev X)" automaticamente.

Verificação:
- `npm run build` em `Dashboard/` (ou `start_dashboard.ps1`).
- Teste manual: fonte=`tester` com teste parado → botão deve aparecer **desabilitado** com o Notice,
  sem gerar comando órfão.
- Teste positivo: com EA no ar (teste rodando ou gráfico anexado), Aplicar continua funcionando e
  mostra "Aplicado (rev X)".

## Contexto do protocolo (referência)

- `PythonAI/api/bridge.py` — `write_control()` grava `quan5_control.json` (tmp+replace, `commandId`
  único = `YYYYMMDD-HHMMSS-{rev}`); `is_applied()` compara `status.lastCommandId == commandId`.
- `MQL5/Control/ControlChannel.mqh` — `Poll()` (chamado de `OnTimer` 1s) ecoa `lastCommandId` em
  `quan5_status.json` **antes** de aplicar; `CommitStatus()` faz tmp+rename.
- `MQL5/Quan5.mq5` — `OnTimer()` → `Poll()` → `ConsumeApply()` → `ApplyRuntimeConfig()` → `CommitStatus()`.
- Fontes: `Config/dashboard_config.json` → `activeSource` (`terminal` | `tester`) trocável pelo
  seletor do header (`POST /api/source`, `PythonAI/api/routes/source.py`).

## Regras do projeto
- Editar **somente** a cópia do Terminal; **NÃO commitar** sem pedido explícito.
- `MQL5/Quan5.mq5` é UTF-16 LE com BOM (se for mexer, usar PowerShell com `UnicodeEncoding`).

## Estado do git
- Nada alterado nesta sessão. Working tree com alterações pendentes de sessões anteriores (não tocadas).
