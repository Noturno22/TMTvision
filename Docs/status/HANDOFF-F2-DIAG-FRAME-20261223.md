# HANDOFF — Diagnóstico Fase 2 (runs idênticos XAUUSDm): causa raiz = frame do servidor depende de relógio de parede

> **Stream A (CEO/opencode) — 2026-12-23 — SESSÃO ENCERRADA (retomar depois).**
> Status: **diagnóstico concluído; correção NÃO iniciada.** Nada commitado.
> Retomada: §"Próximos passos" ao final. Contexto anterior:
> `Docs/status/HANDOFF-DIAG-RUNA-REAL10-20261223.md` (F1.2/F1.4/F1.5 executados).

---

## 0. Resumo executivo

A Fase 2 do TREINO pedia **2–3 runs idênticos** (janela 2026.12.01→18, XAUUSDm,
mode7 VisionMap, INI `runA_floor0_m`) com critério **|Δnet| ≤ 10%** para validar
novo marco real. Resultado: **r1 = +28.30 vs r2 = +131.81 → Δ = 366% → FALHOU.**

Investigação campo-a-campo (via `zone_decisions_tester.csv`, que grava
`timestamp` UTC + `bar_time` + `features_hash` + `features_json` por request)
provou que **as features do servidor para a MESMA barra simulada diferem entre
runs** (44% dos pares barra×zona com hash diferente; 100% de divergência em
01–08/12, 100% de igualdade em 10–17/12). Causa raiz:

> **O frame de dados do servidor (`LiveFeatureService` → `Mt5BarsProvider`) é a
> CAUDA VIVA do terminal, terminando no relógio de parede "agora"** — desliza com
> o tempo real (sonda `copy_rates_from_pos(0,1500)` durante r3 provou:
> `first` 06:45→07:00 ao fechar barra), com refetch a cada `FRAMES_TTL_SEC=300`,
> **fallback silencioso para o CSV do dataset quando o IPC MT5 falha** (terminal
> morto/recriado entre runs) e sem ancoragem em `bar_time`.

Consequência: mesma barra simulada ⇒ frame com início/conteúdo diferentes ⇒
features diferentes ⇒ scores/sinais diferentes ⇒ trades diferentes. **O critério
≤10% é impossível até o frame ser ancorado em `bar_time`.**

---

## 1. O que foi feito nesta sessão (ordem cronológica)

1. `.\sync.ps1` OK (pull+push up-to-date, `feature/boom-strategy`).
2. Anúncios em `dica.txt`: `STREAM A assumida…` + `TREINO Fase 2 …`.
3. **F1.2 (feito antes do ponto de corte anterior):** `f1_export_range.py` →
   export via `copy_rates_range`: M15 n=1288 (01–18/12) e M1 n=19290 em
   `%TEMP%\opencode\f1_export\`. Diff vs `dataset/XAUUSD_M15.csv`: mesmo feed,
   offset de rótulo ~1h, p50 Δ0.018.
4. **F1.4 (feito):** ex5 publicado `Terminal\MQL5\Experts\Quan5\Quan5.ex5`,
   **MD5 719C59A3399F669A535C43A80887A874** (build 23/12 12:24, 0 errors/0
   warnings, via `.\build-ea.ps1`). Auditoria: `RiskEngine.mqh` (CashRiskForMove)
   já em ambos builds; `HftScalpStrategyEngine.mqh` = só `SetVisionBias` (inerte:
   `g_hft` desabilitado em mode7); combo WIP incluído mas `InpComboMode` default 0
   = off (INI não seta → inerte).
5. **F1.5 (feito):** `GET /ai/guard` 200 (zone_model_v2); `POST /ai/score` 200;
   round-trip bridge com contenção estilo EA = 292/452/419 ms < 1000 ms
   (`f15_bridge_test.py`). WinError5 (rename `.tmp`→res, contención do bridge)
   = 1295 linhas no log da API ao longo do dia — retries transitórios; EA
   recebeu respostas (scores reais no log do tester, 0 falhas AI logadas nos runs).
6. **TREINO Fase 2 — r1 e r2** (INIs `%TEMP%\opencode\runF2_r{1,2,3}.ini` =
   cópia de `runA_floor0_m.ini` só trocando `Report=`; launcher
   `%TEMP%\opencode\run_tester.ps1` mata GUI, roda `/config:<ini>`, espera,
   `ShutdownTerminal=1`):
   - **r1** local 12:33:41–12:41:51: **net +28.30**, 122 trades, PF 1.11,
     maxDD 89.13 (8.51%), sell 51/37.25%, buy 71/22.54%. Relatório
     `Terminal\...\runF2_r1.htm`.
   - **r2** local 12:46:11–12:56:52: **net +131.81**, 122 trades, PF 1.40,
     maxDD 49.95 (4.52%), sell 49/42.86%, buy 73. Relatório `runF2_r2.htm`.
   - **Δ = 366% ≫ 10% → critério Fase 2 FALHO.**
7. **Diagnóstico** (§2–§5) — scripts em `%TEMP%\opencode\`:
   `f2_run_compare.py` (log UTF-16), análise de `zone_decisions_tester.csv`,
   `probe_rates.py` (sonda durante r3), `parse_report.py` (r3 — não achou
   labels, pendente).
8. **r3 (run de diagnóstico)** local 13:42:50–~13:53:59 — **net AINDA NÃO
   EXTRAÍDO** (`runF2_r3.htm` existe; `parse_report.py` não casou os labels do
   htm — inspecionar labels reais na retomada). Padrão de decisions r3:
   **0 fallback, 0 NaN, live de 01/12 00:00 → 17/12 23:45** (frame com warmup
   desde o início — CSV ou histórico profundo; terceiro padrão diferente de r1/r2).

---

## 2. Evidência 1 — os runs divergem desde o primeiro sinal

- Log do tester: `...\Tester\...\Agent-127.0.0.1-3000\logs\20261223.log`
  (**UTF-16LE com BOM `FF FE`** — ler com `encoding="utf-16"`; linha =
  `CS\t0\tHH:MM:SS.mmm\tQuan5 (XAUUSDm,M15)\t<simtime> <msg>`).
- Extração de `VISIONMAP APPROVE score=` por janela de run:
  - r1: 194 APPROVEs; **1º em sim `2026.12.01 12:30:05` score 0.293**;
    r2: 197 APPROVEs; **1º em sim `2026.12.01 00:45:06` score 0.200**.
  - Sequência de scores: 168 divergências nos 194 primeiros; tempos em comum
    só 25 (169 só r1, 172 só r2); 3 barras com mesmo tempo e score diferente
    (ex.: 09/12 08:00 → 0.195 vs 0.335).
  - 0 REJECT, 0 falhas AI logadas; `Order FAILED market closed` 17/13 e
    `failed modify` ~4809/4806 nos dois runs (esperado, fim de sessão/cooldowns).
- Contexto do 1º APPROVE: init idêntico nos dois (`Strategy mode:
  STRATEGY_VISIONMAP`, history cache H1 11321 barras 2025.01.01→2026.11.30),
  divergência pura de decisão.

## 3. Evidência 2 — features do servidor diferentes para a mesma barra

`VisionMap/python/artifacts/zone_decisions_tester.csv` (289 MB, append por
request via `_flush_decisions`; grava `timestamp` **UTC**, `bar_time` sim,
`zone_id`, `features_hash` = sha256[:16] do JSON cheio, `features_json`,
`pred_reject`). Janelas UTC: r1 `11:33–11:42`, r2 `11:46–11:57`
(máquina = **UTC+1**: local 12:56:51 = UTC 11:56:50).

| Métrica | r1 | r2 |
|---|---|---|
| rows / barras distintas | 15003 / 1194 | 15246 / 1196 |
| barras fallback (`zone_id='signal'`) | **23 (01/12 00:00–05:30)** | **0** |
| 1ª barra live | **01/12 05:45** | 01/12 00:00 |
| NaN em 01/12 | 415/827 (na fronteira: 05:45 tem `atr14=nan`, `bars_since_touch=9999`) | 0 |

- Pares (barra, zona) em comum: **5945 hash iguais / 4591 diferentes (44%)**.
- Por dia (hash div / hash igual): **01–08/12: 100% divergente**;
  **09/12: 262 div / 615 same (mistura)**; **10–17/12: 0 div (100% igual)**.
- Diff de campo em `2026-12-04T12:00` zona H11 (14/25 iguais): `atr14`
  8.083 vs 7.365, `vol_ratio`, `dist_*`, `swing_*`, `bars_since_touch` 24 vs 28
  → **as VALUES diferem** (fonte/janela diferente), não só geometria.
- Modelo `zone_model_v2` (latest.json 17/12) e `zonemap_ref.json` (18/12)
  **estáticos durante os runs** → descartados como causa.
- Fallback r1 = caminho legado do `score()` (`live_rows is None` → zona
  sintética `'signal'`, pred ~0.817 quase constante) — prova que o frame de r1
  **não cobria 01/12 00:00–05:30**.

## 4. Evidência 3 — a sonda (ground truth)

`probe_rates.py` rodando **durante r3** (a cada 3s, processo novo):

```
{"wall":"13:43:15","n":1500,"first":"2026-12-01T06:45:00","last":"2026-12-23T13:30:00"}
{"wall":"13:45:00","n":1500,"first":"2026-12-01T07:00:00","last":"2026-12-23T13:45:00"}
```

- `copy_rates_from_pos(sym, M15, 0, 1500)` = **1500 barras MAIS RECENTES**
  (pos 0 = mais recente — confirmado: `pos 0..4` = 13:00…14:00), terminando no
  último bar fechado do relógio de parede; **`first` desliza +15min a cada bar
  nova** → frame = cauda viva, função do relógio, NÃO de `bar_time`.
- 1500 barras M15 com gaps de fim-de-semana ≈ 22 dias → `first` 06:45 (end
  13:30) / 05:45 (end 12:30 — encaixe EXATO com o frame de r1).
- Profundidade via `copy_rates_range`: jul/2025 = 2100 barras ✓; **história
  desde 2022-09-29** → range ancorado tem warmup de sobra.

## 5. Modelo causal completo (fecha todas as observações)

Fontes possíveis do frame: **LIVE** = cauda `copy_rates_from_pos(0,1500)`
(fim = bar fechada de agora, início = fim−1500 barras); **CSV** =
`dataset/XAUUSD_M15.csv` (estático, `tail(1500)` ≈ 29/11→20/12 23:00, warmup
ok); fallback acontece **silenciosamente** dentro de `Mt5BarsProvider.m15()`
(exceção → `_csv`). TTL do cache de frames = 300s (`FRAMES_TTL_SEC`); hit exige
`bar_time <= última do cache`.

| Run | Frame usado | Encaixe nas observações |
|---|---|---|
| **F1.5 (~12:31)** | LIVE, end 12:30 → **first = 01/12 05:45** | semeia o cache |
| **r1 (12:33–12:41)** | LIVE mesmo span (bar 12:30 continua última até 12:45 > fim do run) → **estático no run todo** | fallback 00:00–05:30 ✓; NaN em 05:45 (i=0) ✓; warmup/zonas convergem ~09/10/12 ✓; values = série do terminal ✓ |
| **r2 (12:46–12:56)** | **1º fetch falha/serve CSV** (instância `/config` subiu 12:46:11, IPC ainda indisponível) → CSV cobre 00:00 ✓ warm ✓ **0 fallback** ✓; TTL expira ~12:51:11 → **sim ≈ 09/12 (mistura no 09 ✓)** → refetch LIVE (end 12:45) → **10–17/12 LIVE igual ao r1 ✓ bit a bit** | janela inteira sem fallback ✓; fronteira 09/12 ✓; 01–08 div (CSV vs live) ✓ |
| **r3 (13:42–13:53)** | **CSV/estático o run todo** (0 fallback, 0 NaN, warmup desde 00:00) — provavelmente IPC da API morto/instável durante o run; sonda (processo novo) conectou normal | terceiro padrão ✓ |
| **API agora (pós-r3)** | LIVE de novo (`bar_time=01/12 00:05` → fallback; terminal desde 13:53:59 vivo) | — |

**Pergunta que ficou em aberto (bloco menor):** por que exatamente o IPC da
API funciona em uns momentos e falha em outros (auto-reinit do pacote
`MetaTrader5` vs alvo morto; `self._mt5` cacheado em `Mt5BarsProvider._api()`).
NÃO muda o diagnóstico — qualquer mistura live/CSV com TTL já quebra a
reprodutibilidade — mas convém logar `provider` (live vs csv) por request na
correção para confirmar.

Detalhe de auditoria: r1/r2 tiveram ~1288 score requests (1/M15 bar, cache por
`barTime` no EA) — `ScoreSetup` em `Quan5.mq5:1181`; APPROVE logado só quando
há candidato (`Quan5.mq5:1336`); sinal R1 vem do servidor
(`VisionMapStrategyEngine.mqh` só traduz `AISignal`); corpo da request é
determinístico (`PythonBridgeAI.mqh:291 BuildBody`: symbol/timeframe/bar_time/
price/atr14/model/min_score/zones=[] — **sem spread, sem relógio**); spread do
tester fixo em 0.200; `InpAIScoreMin=0` (tudo aprova); `InpAITimeoutMs=1000`.

---

## 6. Plano de correção (IMPLEMENTADO 2026-12-24/25 — ver §6.7)

**Objetivo:** `features = f(bar_time)` puro — mesmo `bar_time` ⇒ mesmas features
em qualquer run, qualquer relógio.

Direção escolhida (análise §4.1 feita; **implementação CONCLUÍDA** — design
detalhado e executado conforme `HANDOFF-F2-CORRECAO-FRAME-20261223.md`
§2/§3, com desvio registrado lá em D1: fim da janela = eod (`data+1d`,
corte exclusivo) e não `to=bar_time` literal, p/ manter ~18 fetches/run):

1. **Ancorar o frame em `bar_time`** em `VisionMap/python/live_features.py`
   (`_fetch_frames` / `Mt5BarsProvider`):
   - Fetch via `copy_rates_range(symbol, tf, from=âncora, to=bar_time)` com
     âncora quantizada por dia (`âncora = data(bar_time) − SPAN`, SPAN ≈ 22–24d
     em tempo; estender o fim conforme `bar_time` avança) → conteúdo = função
     pura de `bar_time` (barras fechadas são imutáveis).
   - Cache: válido só se `first` == primeira barra ≥ âncora **e** `last ≥ bar_time`;
     senão refetch (≈18 extensões/run — barato). Acabar com o hit atual
     ("qualquer coisa ≤ last serve") que é a fonte do envenenamento por cauda.
   - **Fallback CSV com o MESMO corte** `[âncora, bar_time]` (hoje usa
     `tail(1500)` — também precisa ser função de `bar_time`).
   - `prewarm()` (bar_time=None) continua cauda p/ live — e o hit acima rejeita
     cauda quando o run pede barra anterior ao `first` dela (corrige o caso r1).
2. **`_r1_gate_contexts` (M5 do gate ltf)**: mesmo ancoramento (hoje
   `provider.m5(m15_count*3)` = cauda viva) — `r1_signal` já tem `bar_time`.
3. **Log de proveniência**: 1 linha/request com `provider=live|csv` + `first/last`
   do frame (confirma o modelo e facilita audits futuros).
4. **Testes** (`VisionMap/python/tests/test_live_features.py`):
   - mesmo `bar_time` chamado 2× com "relógios"/frames diferentes → `features`
     bit-idênticas;
   - `bar_time` anterior ao `first` da cauda → reancora (não serve cauda);
   - extensão de `bar_time` dentro do mesmo dia mantém `first` estável;
   - CSV fallback cortado igual ao live (paridade do slice).
5. **Validação Fase 2 (o protocolo original):**
   - rodar suíte: `PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q`
     (+ `pytest PythonAI/tests` se tocar em `PythonAI/`);
   - **reiniciar a API** (aplica o código novo);
   - r4 + r5 idênticos → **gate rápido**: comparar `features_hash` por
     (bar_time, zone_id) entre runs (tem que ser 100% igual — mais barato que
     rodar relatório); só então comparar net e aplicar **|Δnet| ≤ 10%**;
   - registrar resultado em `dica.txt` (`TREINO:`) + este handoff.

Decisão de produto (se a correção mudar resultados vs marco antigo): tratar como
**novo marco base** pós-correção — se houver dúvida, abrir entrada nova em
`VisionMap/DECISIONS.md` (próximo número livre D30+).

### 6.7 Resultado da validação Fase 2 (2026-12-24/25 — CONCLUÍDO)

- **Suíte VisionMap: 380 passed** (376 base + T1–T4 novos).
- **API reiniciada** (24/12 23:31, código ancorado): `/ai/guard` 200,
  `/ai/score` 200, log `[frame] anchor=data−24d provider=live hit=1`.
- **r4/r5 idênticos** (`runF2_r{4,5}.ini`, espelho r3, só `Report=`):
  r4 = **+54.83** net / 101 trades / PF 1.21 / WR 38% (11,7 min);
  r5 = **+42.90** / 99 / PF 1.16 / WR 35% (11,4 min).
- **GATE `features_hash` r4×r5 = PASS 100%** (critério primário §7.1):
  **11205/11205** pares `(bar_time, zone_id)` idênticos, 0 inconsistências
  intra-run; 19 chaves só-em-r4 = 2 barras de 11/12 08:15–08:30 que r5
  não registrou (camada bridge/transporte, não features).
- **Proveniência:** 6083 linhas `live` + 482 `csv` — **todas csv = dia
  12-01 (1º dia da janela) nos DOIS runs** (transição do terminal no
  start: a API perde o IPC do terminal morto pelo launcher → 1º dia cai
  no CSV do dataset; do dia 12-02 em diante `live`; padrão idêntico nos
  2 runs — por isso o gate fechou). Pendência: tentar retry de live no
  start (ou aceitar — paridade csv×live provada pelo T4).
- **Δnet r4×r5 = 11,93 (24% da média)** — informativa, sem threshold
  (§7.1): causa residual = bridge `WinError 5` ×916 tentativas negadas
  escrevendo `quan5_score_res.json` (issue pré-existente F1.5, `PEDIDO:`
  já aberto) + 11 requests r4 >1000ms (max 1208ms vs `InpAITimeoutMs=1000`).
- **NOVO MARCO REAL XAUUSDm = +48.87** (média (54.83+42.90)/2 com
  features idênticas), conta 482078464 @ Exness-MT5Real10, XAUUSDm,
  ex5 `719C59A3` — substitui o marco +156.53 (XAUUSDc/Real21, outra
  conta/símbolo). Registrado no `dica.txt` (`TREINO FIM`); sem entrada
  em `DECISIONS.md` (critério primário aprovado, net só informativo).

## 7. Pendências imediatas da retomada — RETOMADA 2026-12-23 (itens 1–3 FEITOS)

1. ~~Extrair net/r5 do `runF2_r3.htm`~~ **FEITO 2026-12-23:** regex
   manual no HTML (`Lucro L</td>…<b>52.34</b>`) → **r3 = net +52.34,
   119 trades, PF (Fator de Lucro) 1.12, maxDD saldo 117.14 (10.44%),
   WR 46.22% (55/119), sell 47/44.68%, buy 72/47.22%**. Triplo
   completo: **r1 +28.30 / r2 +131.81 / r3 +52.34 → spread 4.7×,
   critério |Δnet| ≤ 10% FALHOU em todos os pares.**
2. ~~Escrever em `dica.txt` resultado Fase 2~~ **FEITO 2026-12-23** +
   **descarte do critério de marco registrado** (ver §6.6 abaixo).
3. ~~Atualizar `Colaboradores/CEO/README.md` (§7.2 — última atividade + próximo
   passo concreto = implementar §6.1–6.4)~~ **FEITO 2026-12-25** (ver README).
4. ~~Implementar §6 (código + testes + suíte verde) → r4/r5 → concluir Fase 2~~
   **FEITO 2026-12-24/25:** código (D1–D6) + T1–T4, suíte **380 passed**,
   API reiniciada (guard/score 200 + `[frame]`), r4/r5 rodados, **gate
   features_hash = PASS 100%** (11205/11205 — detalhe e proveniência
   `live`/`csv` no `HANDOFF-F2-CORRECAO-FRAME-20261223.md` §8.6/§8.7),
   **novo marco real XAUUSDm = +48.87** registrado no `dica.txt`
   (`TREINO FIM`).
5. Commit **só com pedido explícito** do usuário (§3); suíte verde antes.

### 7.1 Descarte do critério |Δnet| ≤ 10% como gate de marco (2026-12-23)

**Decisão do usuário (retomada): descartar o critério de marco
|Δnet| ≤ 10% dos 2–3 runs idênticos.** Motivo: o §0/§5 provou que ele é
**impossível de ser atingido** enquanto o frame do servidor for cauda viva
(mesma barra simulada → features diferentes → trades diferentes; r1/r2/r3
divergem 4.7× com o MESMO INI). Não é o run que falha — é o critério que
mede reprodutibilidade de um sistema não determinístico.

**Substituto:** o gate da §6.5 (comparar `features_hash` por
(bar_time, zone_id) entre r4/r5 = 100% igual) passa a ser o **critério
primário de reprodutibilidade**; a comparação de net vira **informativa**
(≥2 runs para verificação, sem threshold de aprovação). O **novo marco
real XAUUSDm** será definido após a correção §6 (frame ancorado em
`bar_time`) + r4/r5 com features idênticas — aí sim o net médio dos runs
vira marco, porque o sistema será determinístico. Se a correção mudar
resultados vs marco antigo (+156.53 XAUUSDc), tratar como novo marco base
(próximo `DECISIONS.md` D30+ só se houver dúvida de produto).

## 8. Estado do ambiente ao parar

- **API uvicorn viva** desde 02:33:58 (`127.0.0.1:8000`) — código antigo;
  reiniciar após a correção.
- **terminal64 viva desde 13:53:59** (pós-r3; origem não verificada — suspeita
  de auto-restart do `/config`); `run_tester.ps1` mata na próxima execução.
- r3 encerrou ~13:53:59 (PID 268 saiu); relatórios `runF2_r1/2/3.htm` +
  PNGs no diretório do Terminal.
- Sessão paralela (Wyckoff, G2–G4) terminou ~12:25 — sweeps concluídos, sem
  processos pesados ativos.
- Working tree: MQL5 sujo só com WIP da stream B (`RiskEngine.mqh`,
  `HftScalpStrategyEngine.mqh`, `Quan5.mq5`, `Config/RobotConfig.mqh`) —
  **intocado**; `VisionMap/python/artifacts/zone_decisions_tester.csv` cresce
  a cada request da API (289 MB).
- Scripts desta sessão (temp, fora do repo): `%TEMP%\opencode\`
  `runF2_r{1,2,3}.ini`, `run_tester.ps1`, `f2_run_compare.py`,
  `probe_rates.py`, `parse_report.py`, `f1_export_range.py`, `f1_diff_m15.py`,
  `f15_bridge_test.py`; dados `f1_export\`.
- Nada commitado nesta sessão (regra: commit só com pedido).

## 9. Achados técnicos úteis (referência rápida)

- Log do tester = UTF-16LE; API log (`%TEMP%\opencode\api_run.20261223.log`)
  sem timestamps nas linhas do bridge; pedidos do EA vão pelo **file bridge**
  (`[score-bridge]`, `quan5_score_req/res.json` no `Files\` do agent) — não
  aparece como POST no access log do uvicorn.
- `MT5 pos 0` do pacote Python = barra mais recente (não a mais antiga).
- Máquina = UTC+1; timestamps do `zone_decisions_*.csv` = UTC.
- Constantes do serviço vivo: `DEFAULT_M15_COUNT=1500`, `H1=600`,
  `M5=4500`, `FRAMES_TTL_SEC=300`, `M15_MIN_BARS=30`
  (`VisionMap/python/live_features.py:41-49`).
- Dataset: M15 2025-07-18→2026-12-20 23:00 (n=33691), M5 →2026-12-21 13:05,
  H1 →2026-12-20 23:00; vs terminal GUI: offset rótulo ~1h, ~70–96% closes
  exatos por dia (Δ p50 ≈0.018) — **o terminal do tester serve a mesma série
  do dataset? (r10–17/12 bit-idênticos entre runs sugere fonte única
  valor-a-valor; GUI-export diverge — verificar na retomada se dataset ==
  série do tester vs GUI).**
