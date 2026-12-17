# ANÁLISE — 4 runs EURUSDm 2026-12-16 vs. STATUS-BACKTEST (13:37)

> **Data da análise:** 2026-12-16, após o último run (16:15:49–16:15:59).
> **Documento analisado:** `Docs/status/STATUS-BACKTEST-EURUSDM-2026-12-16.md` (relatório do run das 13:37).
> **Fontes:** `tester/logs/20261216.log` (tester principal),
> `Agent-127.0.0.1-3000/logs/20261216.log` (journal do agente, 161 KB, 4 runs),
> `Agent-127.0.0.1-3000/MQL5/Files/quan5_status.json`,
> `Agent-127.0.0.1-3000/MQL5/Files/MT5Robot_2026-11-02-csv`,
> timestamps de `MQL5/Experts/Quan5/Quan5.ex5` e fontes.

---

## 1. Sumário executivo

1. O **último teste (16:15:49, non-visual, 9,99 s) reproduz exatamente** o run
   documentado das 13:37: mesmo saldo **9.540,52**, mesmos 8 trades, 16 ordens,
   32 deals, entradas/lotes/TP idênticos. Resultado **determinístico** — 3/3 runs
   BOOM do dia fecharam em 9.540,52.
2. É a **primeira medida non-visual** do período: 9,99 s vs 22,1 s visual (mesmo
   código, mesmos 987.546 ticks) → ≈ **0,00025 s/min** (referência do plano de
   15/12: 0,36 s/min). Confirma a ordem de grandeza do §1 do documento, mas **não
   é o benchmark limpo M6** (`InpGannDraw=true` e `InpDBLoggingEnabled=true`
   continuam ativos).
3. **Bug F2 segue aberto:** `quan5_status.json` fecha com
   `"closed":{"count":0,"winRate":0,"pnl":0.00}` e heartbeat/saldo defasados
   (para em 25/11, saldo 9.614,44 — nem o balance final é flushado no deinit).
4. **Achado novo:** o run das 16:14 **não foi BOOM** — um comando `apply` do
   dashboard (ControlChannel, rev 2) trocou a estratégia para **MA_CROSS** no
   início do run. Resultado diferente (9.589,68) é de **outra estratégia**, não
   é inconsistência do BOOM.
5. EX5 recompilado às **16:02:13** (fontes editadas 15:58) — runs 3/4 usam build
   novo, runs 1/2 build antigo, e o comportamento BOOM **não mudou** → a edição
   de 15:58 não afetou o sinal BOOM (provavelmente só ControlChannel/Quan6).
6. O achado nº 6 do documento ("journal do agente = 0 bytes") **não se
   reproduziu**: o log do agente cobre os 4 runs, incluindo linhas de gestão
   BE/trail que o documento dava como perdidas.

---

## 2. Inventário dos 4 runs do dia

Todos: **EURUSDm M15 · 2026.11.02 → 2026.11.30 · every tick generating ·
histórico 100% · depósito 10.000 / alavancagem 1:100 · mesmos 168 inputs de EA**
(diff de inputs entre qualquer par de runs = **0**; `InpStrategyMode=2` em todos).

| # | Início (log) | Fim | Modo | Tempo | Saldo final | Tratamento |
|---|---|---|---|---|---|---|
| 1 | 13:37:14 | 13:37:38 | **visual** | 22,1 s | 9.540,52 | BOOM — **run do documento STATUS** |
| 2 | 15:41:49 | 15:42:18 | **visual** | 27,8 s | 9.540,52 | BOOM idêntico (dashboard rev 1 aplicada no meio, sem mudança de estratégia) |
| 3 | 16:14:41 | 16:15:35 | **visual** | 53,7 s | **9.589,68** | **MA_CROSS** — comando `apply` rev 2 do ControlChannel |
| 4 | **16:15:49** | 16:15:59 | **non-visual** | **9,99 s** | 9.540,52 | BOOM — **último teste, objeto desta análise** |

- Todos terminaram com `Test passed` + `final balance ...` + `connection closed`
  (inclusive o run visual das 13:37 — o documento só observou o
  `connection closed` do log principal; o `Test passed` estava no journal do
  agente).
- Ticks idênticos em todos: **987.546 ticks, 1.920 barras**.
- Último processo `metatester64` já encerrado (nenhum run em andamento).

### 2.1 Timeline de artefatos relevantes

| Hora | Evento |
|---|---|
| 15:41:38 | `Config/dashboard_config.json` editado (gera rev 1) |
| 15:58:33–15:59:07 | Fontes editadas: `ControlChannel.mqh`, `Quan5.mq5`, `Quan6.mq5` |
| **16:02:13** | **`Quan5.ex5` recompilado** (build usado nos runs 3 e 4) |
| 16:14:52 | Dashboard emite comando `apply` id=`20261216-161452-2` rev 2 |
| 16:14:41 | Run 3 inicia → recebe rev 2 → vira MA_CROSS |
| 16:15:49 | Run 4 inicia (non-visual) → sem comando → BOOM |
| 16:15:58–59 | `quan5_status.json` e CSV finais gravados |

---

## 3. Detalhamento do último teste (run 4, 16:15:49)

### 3.1 Identificação

| Campo | Valor |
|---|---|
| Execução | 16:15:49.704 → 16:15:59.699 = **9,99 s** (test passed; 0,078 s só de preprocessing de ticks) |
| Modo | **non-visual** (`testing of Experts...`, sem "visual") |
| Sincronização de ambiente | 0,026 s |
| Memória | 209 MB (53 MB histórico + 64 MB ticks) |
| Estratégia | `InpStrategyMode=2` (BOOM) — log `[EA] Strategy mode: STRATEGY_BOOM` |
| Comandos de controle | **nenhum** (sem `[Control]` neste run) |
| Sinais | mesmos 10 ORDER_PLACED + 3 RISK_BLOCK (Gann) do run documentado |

### 3.2 Comparação de trades vs. run documentado (13:37)

Todas as 16 ordens executadas batem campo a campo (magic 123456/123457, lots,
entry, SL, TP) — extraindo do journal do agente:

| # | Data/hora | Dir | Lots | Entry | Resultado (2 pernas) | Igual ao doc? |
|---|---|---|---|---|---|---|
| 1 | 04/11 10:56 | LONG | 0,80 | 1.12499 | -100,80 (2× SL) | ✅ |
| 2 | 04/11 22:52 | LONG | 0,98 | 1.12322 | -86,24 (2× SL, RR live -0.05) | ✅ |
| 3 | 10/11 04:14 | LONG | 1,91 | 1.12235 | -84,04 (2× SL) | ✅ |
| 4 | 16/11 07:52 | SHORT | 1,30 | 1.10179 | +52,00 (scalp TP / BE) | ✅ |
| 5 | 20/11 21:26 | SHORT | 2,16 | 1.09624 | -86,40 (2× SL) | ✅ |
| 6 | 24/11 21:27 | SHORT | 2,86 | 1.09649 | -80,08 (2× SL) | ✅ |
| 7 | 26/11 01:10 | SHORT | 1,54 | 1.09713 | +43,12 (scalp TP / BE) | ✅ |
| 8 | 27/11 06:23 | LONG | 1,54 | 1.09803 | -117,04 (2× SL) | ✅ |

- **Saldo final: 9.540,52** (idêntico, `final balance 9540.52 pips`).
- WARNs de RR: **4 por run BOOM** (trades #1, #2, #3, #8) — 12 WARNs no arquivo
  / 3 runs BOOM = 4, batendo com o §3.3 do documento (4 de 8 entradas abaixo do
  floor 1,5).
- 3 RISK_BLOCK Gann: 03/11, 05/11, 06/11 — idênticos (com
  `InpGannEnabled=false`, conforme §2.1/M5 do documento).
- Gestão visível no journal do run 4: `scalp leg closed; long protection ON`,
  `Breakeven applied`, `Trailing stop moved` — **gestão BE/trail recuperável
  agora** (contradiz o achado nº 6 do documento para este arquivo).

### 3.3 Performance (primeira medida non-visual limpa de código)

| Métrica | Visual (13:37) | Non-visual (16:15) | Razão |
|---|---|---|---|
| Tempo total | 22,1 s | **9,99 s** | 2,2× mais rápido |
| s por minuto simulado | ≈ 0,00055 | **≈ 0,00025** | — |
| Referência do plano 15/12 | 0,36 s/min | — | ~1.400× acima do plano |

> **Ressalva M6:** o run **não** é o benchmark oficial do plano — inputs seguem
> com `InpGannDraw=true` e `InpDBLoggingEnabled=true`. Repetir com ambos `false`
> para o número oficial.

---

## 4. O run "estranho" das 16:14 — não foi BOOM

O run 3 deu 9.589,68 com 26 ordens e **magic 123460** (um só por perna, sem
split 123456/123457). Causa raiz, no journal do agente:

```
2026.11.02 00:00:05   [Control] command 'apply' id=20261216-161452-2 rev=2 (config)
2026.11.02 00:00:05   [EA] active strategies: MA_CROSS combo=0 entries=true engines=1111111
2026.11.02 00:00:05   [EA] Dashboard config applied (rev 2)
```

- O dashboard (`Config/dashboard_config.json`, rev 2, emitido 16:14:52) enviou
  comando `apply` via **ControlChannel**; o EA aplicou **5 s de tempo simulado**
  no início do run e passou a rodar **MA_CROSS** (magic 123460 = `MA_CROSS_MAGIC`).
- Resultado MA_CROSS no mês: **-410,32** (26 ordens, entradas 0,31–1,30 lots,
  BE/trailing simples). **Não comparável diretamente** com o BOOM (-459,48 em
  8 trades / 16 ordens) — estratégias, contagens de trade e gestão diferentes.
- O run 2 (15:41) também recebeu um comando (rev 1), mas ele **mantinha BOOM**
  (`active strategies: BOOM`), por isso o resultado não mudou.
- O run 4 (último) **não recebeu comando** (`lastCommandId` consumido/limpo no
  status) → rodou BOOM puro.

**Implicações:**
- Comparar resultados de runs do dia **exige checar `[Control]` no journal** —
  o input dump sozinho não basta (os 168 inputs eram idênticos em todos).
- Efeito positivo: prova que o **canal de controle dashboard→EA funciona**
  (rev 1 e 2 recebidas, aplicadas e logadas).
- Risco: qualquer pessoa rodando "o mesmo teste" pode estar testando outra
  estratégia sem perceber. Considerar logar a rev do config também no
  `quan5_status.json` (campo `configRevision` existe, estava `0`).

---

## 5. Status dos bugs do documento, re-verificados

| # | Bug do STATUS 13:37 | Situação no último run |
|---|---|---|
| 1 | **F2**: `closed:{count:0,pnl:0}` em `quan5_status.json` | **CONFIRMADO ABERTO.** JSON final (16:15:58) com count 0 / pnl 0; `heartbeat` parado em `2026.11.25 10:00:13` e `account.balance=9614.44` (escrita throttled sem flush no deinit — nem o saldo final 9.540,52 foi gravado) |
| 2 | Entrada com RR live negativo (trade #2) | **CONFIRMADO** — mesmo WARN/entrada no run 4 |
| 3 | Floor de RR só WARN (4/8 abaixo) | **CONFIRMADO** — 4 WARNs/run, nenhum bloqueio |
| 4 | Gann bloqueia com estratégia desligada | **CONFIRMADO** — 3 RISK_BLOCK com `InpGannEnabled=false` |
| 5 | Config Fase 2 não limpa | **CONFIRMADO** — `InpGannDraw=true`, `InpDBLoggingEnabled=true` em todos os runs |
| 6 | Journal do agente = 0 bytes | **NÃO REPRODUZIDO** — arquivo com 161 KB cobrindo os 4 runs, com linhas BE/trail. O problema pode ter sido específico da saída do run visual anterior; monitorar |
| 7 | Viés direcional LONG 0/4 | **CONFIRMADO** — mesmos 4 LONGs perdidos |

### Novos achados (fora do documento)

| # | Achado | Severidade |
|---|---|---|
| N1 | **Run pode mudar de estratégia via ControlChannel sem refletir nos inputs** (run 3 = MA_CROSS com input dump idêntico) | Média — confusão de comparação; canal em si funciona |
| N2 | **Status não flusha saldo/heartbeat no deinit** (F2 estendido: não só `closed`, também `account` e `lastEval` defasados) | Média — reforça M3/F2 |
| N3 | Recompilação às 16:02 **não alterou** o comportamento BOOM (3 runs de 2 builds diferentes → mesmo resultado) | Info — mudança de 15:58 é neutra p/ BOOM |
| N4 | Modo non-visual é **2,2× mais rápido** que visual para o mesmo resultado | Info — usar non-visual nos benchmarks M6 |

---

## 6. Consequências para as melhorias M1–M8 do documento

| # | Melhoria | Impacto desta análise |
|---|---|---|
| M1 | Bloquear RR live inválido em `RiskEngine.Approve` | **Mantida** — WARNs idênticos provam que nada mudou |
| M2 | Re-validar TP vs preço vivo antes do envio | **Mantida** — trade #2 obsoleto reproduzido |
| M3 | Completar F2 (consumir `g_statsDirty`) | **Reforçada** — pior do que descrito: `account`/`heartbeat` também não flusham (N2) |
| M4 | Filtrar LONG (conf ≥ 3) | **Mantida** — viés 0/4 reproduzido; coletar mais meses |
| M5 | Decisão sobre Gann block | **Mantida** — 3 bloqueios reproduzidos |
| M6 | Benchmark limpo (GannDraw/DBLogging off, non-visual) | **Agendada com dado novo:** non-visual = 9,99 s é a base; falta só zerar os 2 inputs |
| M7 | Revisão das pernas (6 losses com 2 pernas juntas no SL) | **Mantida** — padrão idêntico no run 4 |
| M8 | Flush do journal visual 0 bytes | **Reavaliar** — não reproduziu; talvez seja só na saída de run visual interrompido/1ª tentativa |
| N1 (novo) | Travar/registar rev do config no status ao comparar runs | Adicionar à lista |

---

## 7. Reprodutibilidade — receita para conferir

```text
1. Conferir no journal do agente (Agent-*/logs/*.log) que NÃO há
   "[Control] command 'apply'" antes de aceitar o run como BOOM puro.
2. Conferir "final balance" do agente == saldo do STATUS.
3. Conferir "Order executed" (16 linhas, magics 123456/123457) entre runs.
4. Conferir inputs: dump "Tester  Inp..." deve ser idêntico (168 linhas).
5. Anotar modo (visual vs non-visual) e tempo — mesmo resultado, tempos diferentes.
```

Estado atual: **3 runs BOOM validados** (13:37, 15:41, 16:15) → todos 9.540,52.
Qualquer novo run que disser "EURUSDm BOOM 02–30/11 = 9.540,52" está **confirmado
como baseline**; desvios exigem checar `[Control]`, build do EX5 e inputs.

---

## 8. Referências

- STATUS do run 13:37: `Docs/status/STATUS-BACKTEST-EURUSDM-2026-12-16.md`
- Plano de performance: `.superpawers/plans/2026-12-15-tester-performance.md`
- Journal do agente (4 runs): `%APPDATA%\MetaQuotes\Tester\53785E...\Agent-127.0.0.1-3000\logs\20261216.log`
- Log do tester principal: `%APPDATA%\MetaQuotes\Terminal\53785E...\tester\logs\20261216.log`
- Status/CSV do último run: `Agent-127.0.0.1-3000\MQL5\Files\{quan5_status.json, MT5Robot_2026-11-02-csv}`
- Config do dashboard: `MQL5/Quan5/Config/dashboard_config.json` (rev 2, 15:41:38)
- Build do EA: `MQL5/Experts/Quan5/Quan5.ex5` (recompilado 2026-12-16 16:02:13)
