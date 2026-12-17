# STATUS — Backtest Quan5/EURUSDm 2026-12-16 13:37 (relatório completo)

> **Fonte dos dados:** `tester/cache/Quan5.EURUSDm.M15.20261102_20261130.0.*.tst` (parseado),
> `tester/logs/20261216.log`, `Agent-127.0.0.1-3000/MQL5/Files/quan5_status.json`,
> `Agent-127.0.0.1-3000/MQL5/Files/MT5Robot_2026-11-02-csv`.
> Todos os números batem: soma dos 16 deals de fechamento = **-459.48** = 10.000 → 9.540,52.

---

## 1. Identificação do teste

| Campo | Valor |
|---|---|
| EA / build | `Experts\Quan5\Quan5.ex5` X64 (agent build 6410) |
| Símbolo/TF | **EURUSDm M15** (Exness-MT5Trial9, demo hedging, USD) |
| Período | **2026.11.02 → 2026.11.30** |
| Modo | **visual testing** · qualidade do histórico 100% |
| Execução | 13:37:15.140 → 13:37:38.879 = **~24 s para 28 dias** |
| 1ª tentativa | 13:36:57 abortada ("no history data"); M1 baixado em 9,5 s na 2ª |
| Estratégia ativa | `InpStrategyMode=2` (BOOM) + confluence filter + structure gate + split entry |
| Desligadas | MA_CROSS, MEAN_REVERSION, HFT, AURUM, GANN (estratégia), Cycle |

**Performance vs plano de 15/12:** ~**0,0006 s por minuto simulado** vs referência
**0,36 s/min** (≈4 h para o mês) → o mês inteiro rodou em 24 s. Consistente com o run
USDJPY de ontem (concluído, 9,9 s/28 dias, non-visual). O `connection closed` sem linha
"Test passed" é o padrão normal de fim de run visual neste setup (mesmo padrão dos runs
de 15/12 19:43–19:46).

---

## 2. Resultado consolidado

| Métrica | Valor |
|---|---|
| Saldo | 10.000 → **9.540,52 USD (-459,48 = -4,59%)** |
| Trades | **8** (16 pernas split, 32 deals) |
| Wins / Losses | **2 / 8 = 25%** (ambos SHORT) |
| Gross win / loss | +95,12 / -554,60 → **PF ≈ 0,17** |
| Sinais emitidos | 10 ORDER_PLACED + 3 RISK_BLOCK (Gann) |
| Posições abertas ao fim | 0 (tudo fechado — teste completou o período) |
| Lotes | ATR-escalados por perna: 0,80 → 2,86 (SL apertado ⇒ lote maior) |
| Risco por perna observado | ~40–58 USD/peça (queda de saldo bate com o cálculo) |

### 2.1 Diário de trades (com responsável pela entrada)

Cadeia de aprovação idêntica em todos: **sinal → gates do BOOM → Gann block → RiskEngine → split**.

| # | Abertura | Dir | conf | RR (live) | **Responsável pela entrada** | Gates que deixou passar | Resultado (2 pernas) |
|---|---|---|---|---|---|---|---|
| 1 | 04/11 10:56 | LONG | 3 | 1.27 | `CBoomStrategyEngine` confluence OB+MA+HH (`BoomStrategyEngine.mqh:1511`) → aprovado em `Quan5.mq5:1212` (`g_risk.Approve`) → split em `Quan5.mq5:1216-1229` | RR live 1.27 < floor 1.5 → só WARN (`RiskEngine.mqh:217-222`) | **-100,80** (2× SL) |
| 2 | 04/11 22:52 | LONG | 2 | **-0.05** | mesma cadeia | **RR live NEGATIVO** (TP já ultrapassado no preço vivo — sinal obsoleto) — ninguém bloqueia | **-86,24** (2× SL) |
| 3 | 10/11 04:14 | LONG | 2 | 1.33 | mesma cadeia | RR live < 1.5 (só WARN) | **-84,04** (2× SL) |
| 4 | 16/11 07:52 | SHORT | 3 | 1.68 | mesma cadeia | — (RR live OK) | ✅ **+52,00** (scalp TP +49,40 / BE +2,60) |
| 5 | 20/11 21:26 | SHORT | 2 | 2.34 | mesma cadeia | — | **-86,40** (2× SL) |
| 6 | 24/11 21:27 | SHORT | 2 | 2.15 | mesma cadeia | — | **-80,08** (2× SL) |
| 7 | 26/11 01:10 | SHORT | 2 | 6.65 | mesma cadeia | — | ✅ **+43,12** (scalp TP +40,04 / BE +3,08) |
| 8 | 27/11 06:23 | LONG | 4 | 1.20 | mesma cadeia | RR live < 1.5 (só WARN) | **-117,04** (2× SL, pior trade) |

**Bloqueios (RISK_BLOCK) — responsáveis:**

| Data | Bloqueio | Responsável |
|---|---|---|
| 03/11 16:57, 05/11 17:36, 06/11 10:08 | `Gann line blocks dir 1` | `Quan5.mq5:1196-1207` — filtro do mapa Gann com `InpGannBlockIntoResistance=true` (`RobotConfig.mqh:190`). **Independente de `InpGannEnabled=false`** (`RobotConfig.mqh:180`) — bloqueio ativo mesmo com a estratégia GANN desligada. |

### 2.2 Responsáveis por camada (quem decide o quê)

| Camada | Arquivo:linha | Papel |
|---|---|---|
| Sinal + gates do BOOM | `MQL5/Engines/BoomStrategyEngine.mqh` | confluence (min 2), OB mitigado, MA touch 50/210, MA cross, M1 HH, clock, structure Wyckoff; RR ≥ 1.5 **fechado na barra** (`:1470-1476`); `rrLive` calculado mas **não usado para bloquear** (`:1492-1508`) |
| Filtro Gann (bloqueio) | `MQL5/Quan5.mq5:1195-1210` | bloqueia entrada contra linha do mapa; ignorado pelo flag `InpGannEnabled` |
| Aprovação de risco | `MQL5/Engines/RiskEngine.mqh:215-222` | **Min RR é WARN-only, deliberadamente não-bloqueante** (comentário: "strategy already validated at bar close") |
| Split entry (2 pernas) | `MQL5/Quan5.mq5:1216-1229` | perna long (TP 2.75R, magic `BOOM_LONG_MAGIC`) + perna scalp (TP 1.0R, magic `BOOM_SCALP_MAGIC`) |
| Gestão BE/trailing | `MQL5/Engines/TradeEngine.mqh` + `BoomManager.mqh` | BE após scalp (visível nos wins: +2,60 / +3,08) |
| Stats do status | `MQL5/Quan5.mq5` (`g_statsDirty`) | **BUG F2**: marcado, nunca consumido → `closed:{count:0,pnl:0}` no JSON |

### 2.3 Veredito direto — quem foi responsável pelas entradas

**Responsável direto: o `CBoomStrategyEngine` (modo BOOM, `InpStrategyMode=2`).**
Todos os 8 trades saíram exclusivamente dele, pelo caminho de confluence:

1. **Sinal:** `MQL5/Engines/BoomStrategyEngine.mqh:1511` — confluence `OB+MA+HH`
   (conf 2–4), gates de structure/clock/strict aprovados na barra fechada.
2. **Aprovação:** `MQL5/Quan5.mq5:1212` → `RiskEngine.Approve()` — **deixou passar
   RR abaixo do floor** (deliberadamente WARN-only, `RiskEngine.mqh:217-222`).
3. **Envio:** `MQL5/Quan5.mq5:1216-1229` — split em 2 pernas (long 2.75R + scalp 1.0R).

**Quem NÃO foi responsável:**
- **AURUM, MA_CROSS, MEAN_REVERSION, HFT, GANN (estratégia)** — todos **desligados**
  nesta run (`enabled:false` no status JSON); nenhum sinal veio deles.
- **Gann** — não criou nenhuma entrada; só **bloqueou** 3 (RISK_BLOCK, §2.1).

**Responsabilidade pelas perdas (compartilhada):**
- **`BoomStrategyEngine`** — gerou sinal **stale/obsoleto**: RR validado na barra
  fechada, mas o preço vivo já ultrapassou o TP antes do envio (RR live **-0.05** no
  trade #2; 1.20–1.33 nos demais LONGs).
- **`RiskEngine`** — falhou ao não bloquear: `rrLive` é computado
  (`BoomStrategyEngine.mqh:1492-1508`) e o floor em `RiskEngine.mqh:215-222` é só
  WARN, nunca rejeita.

---

## 3. Achados / bugs

1. **🚨 F2 não implementado (crítico, já conhecido no plano 15/12):** `quan5_status.json`
   fecha com `"closed":{"count":0,"winRate":0,"pnl":0.00}` apesar de 8 trades fechados e
   -459,48 de PnL. `g_statsDirty` é setado mas `RefreshClosedStatsThrottled()` nunca é
   chamado. Painel/status mentem em backtest (e em live, stats congelam no `OnInit`).
2. **🚨 Entrada com RR live negativo (novo):** trade #2 (04/11 22:52) entrou com
   `RR -0.05` logado. Causa: RR validado na barra fechada (`BoomStrategyEngine.mqh:1471`),
   mas o preço vivo já passou do TP antes do envio — `rrLive` é computado
   (`:1492-1508`) e só escrito no reason; `RiskEngine.mqh:217` é WARN-only.
   Sinal obsoleto executado sem re-validação.
3. **Floor de RR não barra nada:** todos os LONGs entraram com RR live 1.20–1.33 <
   `InpBoomMinRR=1.5` (só WARN). 4 de 8 entradas ficaram abaixo do próprio piso.
4. **Gann bloqueia com estratégia desligada:** 3 RISK_BLOCK com `InpGannEnabled=false`.
   Provavelmente intencional (`InpGannBlockIntoResistance` é independente), mas não
   estava documentado — decidir se é comportamento desejado.
5. **Config da Fase 2 não aplicada nesta run:** `InpGannDraw=true`,
   `InpDBLoggingEnabled=true` — benchmark não está "limpo" conforme o plano.
6. **Journal do agente = 0 bytes:** `Agent-.../logs/20261216.log` vazio (saída do EA
   perdida no exit do agente visual). O CSV do FileLogger cobriu os eventos, mas linhas
   de gestão (BE/trail/modificações) não foram recuperáveis.
7. **Sesgo direcional:** os **4 LONGs perderam todos**; os 2 vencedores foram SHORT.
   Apenas 2/8 trades atingiram o alvo de scalp (1R) antes da reversão — nos losses as
   duas pernas morreram no SL cheio juntas.

---

## 4. Possíveis melhorias (priorizadas)

| # | Melhoria | Onde | Impacto esperado |
|---|---|---|---|
| M1 | **Bloquear RR live inválido:** em `RiskEngine.Approve` (ou antes do `ExecuteLeg`), rejeitar se `signal.rrRatio < 0` (mínimo absoluto) — e opcionalmente se `< m_minRR` com re-quote do TP. Hoje é só WARN. | `RiskEngine.mqh:215-222` | Teria barrado o trade #2 (RR -0.05) e provavelmente #1/#3/#8; elimina execução de sinal obsoleto |
| M2 | **Re-validar TP vs preço vivo antes do envio:** se Ask ≥ TP (long) / Bid ≤ TP (short), descartar ou recalculcar — mesmo que RR live seja ≥ 0 | `BoomStrategyEngine.mqh:1490-1508` | Fecha a janela de stale entre barra fechada e envio |
| M3 | **Completar F2** (consumir `g_statsDirty` no `OnTick` throttle + trocar o call direto do `OnTradeTransaction`) | `Quan5.mq5` | Status/painel corretos em backtest e live — item crítico do plano 15/12 |
| M4 | **Filtrar LONG:** exigir conf ≥ 3 ou confirmação extra para LONG (viés 0/4 no mês); validar com walk-forward antes de virar regra dura | `BoomStrategyEngine.mqh` (gate de direção) | Ataca o viés que gerou 6 das 8 perdas — **coletar mais meses antes de decidir** |
| M5 | **Decisão sobre Gann block:** se desejado manter bloqueio independente da estratégia, documentar em `Docs/RiskRules.md`; se não, amarrar a `InpGannEnabled` | `Quan5.mq5:1196`, `RobotConfig.mqh:190` | Evita surpresa (3 entradas bloqueadas neste mês) |
| M6 | **Rodar benchmark limpo:** `InpGannDraw=false`, `InpDBLoggingEnabled=false`, non-visual, every-tick — repetir e comparar tempo × avanço com a referência 0,36 s/min | config do teste (Fase 2 do plano) | Número oficial de performance do plano F1–F10 |
| M7 | **Revisar gestão das pernas:** nos 6 losses as 2 pernas morreram juntas no SL cheio (nenhum scalp parcial) — considerar invalidação mais apertada após N barras sem atingir 1R, ou reduzir para 1 perna quando conf=2 | `BoomManager.mqh` / `TradeEngine.mqh` | corta pernas "mortas" (ex.: -86 vira ~-43 se só 1 perna) |
| M8 | **Flush do journal do agente visual:** investigar por que `Agent-*/logs/*.log` fica 0 bytes em run visual (perda de Print/BE logs) | ambiente MT5 | Recuperabilidade de diagnóstico |

---

## 5. Referências

- Plano de performance: `.superpawers/plans/2026-12-15-tester-performance.md` (F2 = pendente, confirmado aqui)
- Log do tester: `%APPDATA%\MetaQuotes\Terminal\53785E...\tester\logs\20261216.log`
- Artefatos do run: `%APPDATA%\MetaQuotes\Tester\53785E...\Agent-127.0.0.1-3000\MQL5\Files\`
- Run de comparação (concluído): `tester/logs/20261215.log` — USDJPYm 28 dias em 9,9 s (1.350.460 ticks)
