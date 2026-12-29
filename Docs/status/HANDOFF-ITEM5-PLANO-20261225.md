# HANDOFF — Item 5 (plano pendências menores) — 2026-12-25

> Stream A (CEO/opencode). STOP do usuário 2026-12-25:
> «salve todo processo detalhado e pare, vamos continuar depois».
> **NADA COMMITADO nesta janela.** Sujo alheio intacto.
> Sync do início: `.\sync.ps1` OK (pull+push up-to-date, branch
> `feature/boom-strategy`). Último commit conhecido no início: `46b664b`.

## 0. Status resumo dos 4 itens do plano

| # | Item | Status |
|---|---|---|
| 1 | OOS StopsGuard Fase 1 (oos1a + oos1b) → D53+ | **1a RODADA #2 = INVÁLIDA (0 trades)** — bridge ENTREGOU (RES 200, seq 276/276); causa raiz = janela 21–24/12 sem zonas/sinal no modelo (decisions:[] signal:null em todas as barras); 67 WinError5 (~10%, race leitura EA, recuperado); **guard ai_drift BLOCK** novo; 1b **não rodou** (protocolo §4.6); D53 **não escrito**. Ver **§4.7** (re-run) / **§4.9** (diag. #2) |
| 2 | HFT sem dono — ler handoff + designar | **FEITO (designação)** — handoff lido; 5 passos Fase 2 mapeados; **assumidor = stream B (Fortuna)**, fallback A após OOS |
| 3 | Dashboard prioridade = build React hoje | **FEITO** — `npm run build` VERDE |
| 4 | Solução CSV 300 MB | **FEITO (local)** — archive 331 MB + restore HEAD 1,2 MB + linha no `.gitignore` (aviso STREAM no dica; commit pendente) |

---

## 1. Item 4 — CSV `zone_decisions_tester.csv` (RESOLVIDO localmente)

**Problema:** blob local da união remoto+local = 331.740.297 bytes /
364.805 linhas (limite GitHub 100 MB; base remota HEAD = 1.221.638 bytes /
1.509 linhas). Bloqueava qualquer commit que incluísse o arquivo.

**Solução aplicada (rotação, opção «arquivo novo + restore»):**
1. Cópia integral movida para
   `VisionMap/python/artifacts/archive/zone_decisions_tester_20261225.csv`
   (331.740.297 bytes) — **nada perdido**.
2. Tracked restaurado byte-a-byte do HEAD
   (`git show HEAD:...` → 1.223.147 bytes / 1.509 linhas UTF-8).
3. `.gitignore` ganhou (aviso `STREAM:` no `dica.txt`, §2):
   ```
   # Rotação local de auditoria tester (cresce sem limite; nunca commitar)
   /VisionMap/python/artifacts/archive/
   ```
4. `git status`: arquivo tracked volta a casar com HEAD (diff vazio);
   só `?? VisionMap/python/artifacts/archive/` (ignorado).

**Pendência:** commit do `.gitignore` (+ dica/README/handoffs) só com
pedido do usuário — stage seletivo: `.gitignore`, `dica.txt`,
`Colaboradores/CEO/README.md`, este handoff.

**Nota:** durante a sessão a API continuou apendando no tracked
(restaurado); tamanho final observado 1.299.079 bytes (1.591 linhas,
`bar_time` última = `2026-12-20T23:45:00`). Se voltar a inflar >~50 MB,
repetir a rotação.

---

## 2. Item 3 — Dashboard (RESOLVIDO)

- Prioridade definida: **build React hoje, sem dev C (stream órfã)**.
- Executado: `cd Dashboard; npm run build` → **VERDE**
  (`tsc -b && vite build`, 631 modules, 3.10 s;
  `dist/assets/index-CYNn8sEd.js` 720.68 kB + css 23.96 kB;
  warning pré-existente de chunk >500 kB).
- Nada de código novo no Dashboard; `Dashboard/src/screens/StrategyScreen.tsx`
  e `Config/dashboard_config.json` seguem **sujo alheio/paralelo** — não
  tocados.

---

## 3. Item 2 — HFT (designação FEITA; código NÃO retomado)

**Handoff lido:** `Docs/status/HANDOFF-HFT-FORTUNA-2026-12-15.md`.

**Estado do engine:** Fase 1 implementada (compilada 0 errors / 16 warnings
pré-existentes de `InfoPanel.mqh`). **Fase 2 parcial** — `Quan5.mq5` deve
estar com erro de chamada em `SetFortunaParameters` (faltam 3 args).

**5 passos exatos para terminar (do handoff §«Passos exatos»):**

1. `Quan5.mq5:795-802` — acrescentar ao fim da chamada:
   `, InpHftSwingEvery, InpHftSwingRewardMult, InpHftSwingSlAtrMult`
2. `Quan5.mq5:~1173` — trocar `executed = g_trade.ExecuteLeg(signal,
   rd.approvedLotSize, cands[ci].magic);` por bloco com
   `long execMagic = cands[ci].magic; if(cands[ci].name == "HFT" &&
   signal.highProb) execMagic = HFT_SWING_MAGIC;` e usar `execMagic`.
3. `Quan5.mq5:662` — `else if(mg==HFT_MAGIC)` → `else if(IsHftMagic(mg))`.
4. `Quan5.mq5:~996` — chamar também
   `n += g_trade.ClosePositionsByMagic(HFT_SWING_MAGIC);`
   (declarar `int n = 0;`, somar e logar uma vez).
5. Opcional: incluir `swingEvery` no log de init HFT (`Quan5.mq5:~946`).
6. Recompilar (receita do handoff §«Como compilar») e corrigir erros.

**DESIGNAÇÃO (decisão desta sessão, registrado no dica):**
- **Assumidor primário: stream B (Fortuna)** — handoff é dela, MQL5
  histórico dela; escopo completo = passos 1–6 + compile 0 errors +
  registro em `dica.txt`.
- **Fallback: stream A (CEO)** — se B não assumir, A retoma **após**
  concluir a Fase 1 OOS (para não trocar o `.ex5` no meio dos runs;
  ex5 em uso = `719C59A3` build 23/12 12:24).
- Aviso prévio em `dica.txt` antes de mexer em `Quan5.mq5`/`RobotConfig`
  (working tree já sujo com WIP alheio — stage só por marcador, §3).

**Fora de escopo (confirmado):** `tmt.mq5`/`tmt2.mq5`/`boot2.mq5`
(Fortuna antigos, `tmt2` tem marcador `<<<<<<<` linha 275);
Dashboard/PythonAI não relacionados.

---

## 4. Item 1 — OOS StopsGuard Fase 1 (INCOMPLETO — retomar aqui)

### 4.1 Preparação concluída

- INIs encontrados em `%TEMP%\opencode\`:
  - `oos1a_xau_floor0.ini` (Report=`oos1a_xau_floor0`, mode=7, floor=0.0)
  - `oos1b_eur_floor0.ini` (Report=`oos1b_eur_floor0`, EURUSDm
    02→30/11/2026, mode=7, floor=0.0)
- API no ar: `/ai/guard` = 200; `/ai/score` GET = 404 (POST OK 200).
- ex5 em uso: `MQL5/Quan5.ex5` MD5 `719C59A3399F669A535C43A80887A874`
  (23/12 12:24).
- GUI `terminal64` (PID 16760, 0 posições) fechada para `/config`
  headless (receita provada).

### 4.2 Adaptações documentadas (desvios do plano original)

1. **Símbolo 1a:** INI tinha `Symbol=XAUUSDc` (preparado 22/12 p/ Real21)
   mas conta conectada = **Real10 (482078464)** sem XAUUSDc
   (ticks disponíveis: XAUUSDm/EURUSDm/USDJPYm/BTCUSDm/ETHUSDm).
   1º launch falhou: `symbol XAUUSDc not exist`. Trocado **só**
   `Symbol=XAUUSDm`.
2. **Janela 1a:** original 19→21/12 = **fim de semana**
   (19/12 sáb, 20/12 dom) → run inicial **4 barras / 236 ticks /
   6,6 s / balance 1000.00 / 0 trades** (inconclusivo).
   Histórico local M5 XAUUSDm terminava em **18/12 21:55**.
   - Pull de histórico via API Python MT5 (`copy_rates_range` +
     `copy_ticks_range`): XAUUSDm 18–25/12 → M15 n=447, M5 n=1341,
     M1 n=6696, ticks 21–24/12 n=941.127; EURUSDm 01/11–01/12 →
     M15 n=2021, M5 n=6051, M1 n=30218 (1b viável).
   - INI 1a ajustado para **`FromDate=2026.12.21` / `ToDate=2026.12.24`**
     (dias úteis 21–24/12 disponíveis; 25/12 = Natal, sem dados).

### 4.3 Resultado do run 1a (21–24/12) — **0 TRADES, causa raiz encontrada**

- Launch limpo: `terminal64 /config oos1a_xau_floor0.ini` (00:55:08),
  `automatic testing started` 00:55:17, **finished 00:56:34**
  (1m16s, 276 barras M15, 16.536 ticks).
- Relatório `oos1a_xau_floor0.htm` (79.882 bytes, 00:56:36):
  **Ativos 0, Lucro Líquido Total 0.00, Saldo 1.000,00**
  → `invalid_stops` tecnicamente 0, mas **sem trades = sem poder
  estatístico** (criterio H1 do plano §5.2 não avaliável).
- **Nenhuma linha `[AI] VISIONMAP APPROVE/REJECT`** no agente no run
  00:55 (vs. runs F2 com dezenas de APPROVE).
- **Causa raiz:** `api_run.20261224.log` (API viva, log na raiz do repo):
  - **`poll_failed = 1063`** — todas
    `[score-bridge] poll failed: [WinError 5] Acesso negado:
    ...quan5_score_res.json.tmp -> ...quan5_score_res.json`
  - **`bridge_ok = 0`**; **`POST /ai/score` só 2** em todo o log.
  - `InpAIFailMode = AI_FAIL_BLOCK` (default) → bridge falha = sinal
    bloqueado = **0 trades**.
  - O `[frame]` da API responde (`hit=1`, bar_time até 23/12 23:45
    com `hit=0` após fim do histórico), mas a **entrega EA↔bridge via
    arquivo** morre no `os.replace` (WinError 5) — issue **pre-existente
    F1.5** já registrada (dica 23/12: «bridge WinError5 414×»; r4/r5
    também viram 916 falhas).
- **Artefatos:** relatório + PNGs
  `oos1a_xau_floor0{,-holding,-hst,-mfemae}.png` na raiz do Terminal
  data dir; agent log
  `...\Tester\...\Agent-127.0.0.1-3000\logs\20261225.log`
  (runs 00:46 / 00:53 / 00:55).

### 4.4 Estado da infra no STOP (importante p/ retomada)

- **DOIS uvicorns na porta 8000 (conflito latente):**
  - **PID 14972** — `Python312\python.exe` (system) — **é quem
    LISTENA em 127.0.0.1:8000** e responde (`/ai/score` POST 200).
  - **PID 17412** — `PythonAI\.venv\Scripts\python.exe` — criado
    23:31:02 junto, **não** está no LISTEN.
  - Provável origem do WinError 5: duas instâncias brigando pelo
    replace do `quan5_score_res.json` (ou lock residual do agent).
  - **Retomada sugerida:** matar os 2, subir **só o venv**
    (`PythonAI\.venv\Scripts\python.exe -m uvicorn api.app:app
    --host 127.0.0.1 --port 8000` na raiz do repo), conferir
    `/ai/guard`=200, e **re-rodar 1a**. Se WinError 5 persistir com
    instância única → investigar permissão/lock do arquivo do agent
    (F1.5).
- **`terminal64` PID 11404** ainda vivo (GUI pós-run do r5/paralelo,
  00:56:52) — fechar antes do próximo `/config`.
- Nenhum teste pesado em andamento no STOP.

### 4.5 INIs na retomada (estado atual)

```
oos1a: Symbol=XAUUSDm FromDate=2026.12.21 ToDate=2026.12.24
       Report=oos1a_xau_floor0 mode=7 floor=0.0 ShutdownTerminal=1
oos1b: Symbol=EURUSDm FromDate=2026.11.02 ToDate=2026.11.30
       Report=oos1b_eur_floor0 mode=7 floor=0.0 ShutdownTerminal=1
```
Ambos espelham os 160 inputs do marco (diff só janela/símbolo/report).

### 4.6 Ordem de retomada exata (Item 1)

1. Fechar `terminal64` (PID 11404 ou equivalente).
2. Matar PIDs 14972 e 17412; subir **um só** uvicorn (venv) na raiz;
   `/ai/guard` = 200.
3. `TREINO:` no dica; lançar `oos1a_xau_floor0.ini` (já com XAUUSDm
   21–24/12); monitorar agente: exigir **`[AI] … APPROVE` circulando**
   e **`poll failed` ≈ 0** — se voltar WinError 5, parar e diagnosticar
   F1.5 antes de aceitar o run.
4. Critério do run: `invalid_stops == 0` + trades > 0 + PF/net
   informativos (baseline da mesma janela = floor=0 é o próprio
   candidato; comparar contra marco antigo só como referência).
5. Depois **sequencial** `oos1b_eur_floor0.ini` (EURUSDm nov/2026,
   ~10 min; histórico já puxado).
6. Resultados (trades/WR/PF/net/DD/invalid_stops/REJECT + PNGs via
   `test_run_png.py`) → `dica.txt` → **`DECISIONS.md` D53+**
   (reler FIM antes; provável tema: Alavanca A fix NormalizeStops
   floor=0 — promover default só com H1 confirmada; Alavanca B piso
   segue OFF).
7. Nada de recompilar `Quan5.ex5` (HFT) até fechar 1a+1b.

### 4.7 Execução 2026-12-28 (decisão do usuário: trocar janela + novo ex5)

- Desvio autorizado via `question`: 1a trocada para **`2026.12.15 → 2026.12.19`**
  (OOS após corte do treino `zone_dataset_20261217.csv` em `14/12 17:45`,
  dentro do `time_range` de `zonemap_ref.json` até `20/12`; probe local
  `364/364` barras com zonas acionáveis vs `0` em `21–24/12`, onde
  `default_service` não cobre o range) e `Quan5.ex5` recompilado para
  `19D656C0` (`.\build-ea.ps1`: `0 errors, 0 warnings`, inclui HFT Fase 2).
- INIs reconstruídos dos **160 inputs do marco**
  (`Quan5.XAUUSDc.M15.20261125_20261219.100.ini`, UTF-16LE) em
  `%TEMP%\opencode\`, mudando só `[Tester]` (`Symbol`, `FromDate`, `ToDate`,
  `Report`, `ShutdownTerminal=1`); `InpMinRiskPriceFloor` ausente = default
  `0.0` (floor=0). API = 1 uvicorn venv `:8000` (PID 9680, cwd `PythonAI`).
- **OOS 1a (XAUUSDm 15–19/12) = VÁLIDA:**
  364 barras / 21.808 ticks / 1m46s; `45 [AI] VISIONMAP APPROVE`,
  `0 WinError 5`, `0 invalid_stops`, **35 trades** (16W/19L, WR 45,71%),
  Lucro Líquido **-408,78** (deposit 10.000), PF **0,69**,
  MaxDD **575,20 (5,75%)**, final balance 9.591,22.
  Ponte EA↔bridge íntegra (sem `poll failed`/`WinError 5` no agente);
  `InpAIFailMode=AI_FAIL_BLOCK` não bloqueou. **Conclusão:** floor=0
  não produziu stops inválidos, mas nesta janela OOS teve resultado
  negativo — **não promover default** sem H1 confirmada (critério §4.6.4).
- **OOS 1b (EURUSDm 02–30/11) = INVÁLIDA (0 trades, bug cross-symbol):**
  1.920 barras / 114.130 ticks / 3m25s; `58 [AI] VISIONMAP APPROVE`,
  `0 WinError 5`, `0 invalid_stops`, mas **Ativos 0 / Lucro 0,00**.
  Agente mostra `[TradeEngine] stops normalized (SIGNAL_SELL)
  SL 3646.89006->3646.89006 TP 3599.47600->1.09471 minDist=0 points`
  — preços de **XAUUSD (~3650) aplicados ao EURUSD (~1,09)**.
  **Causa raiz:** `Mt5BarsProvider.m15('EURUSDm')` falha no `_fetch`
  (MT5 não inicializado pela API) e cai no `_csv_m15`
  (`dataset/XAUUSD_M15.csv`) **independente do `symbol`**; o mesmo
  `zonemap_ref.json` (XAUUSD) alimenta features/sinal de EURUSD, e o
  `NormalizeStops` colapsa TP/SL para `minDist=0` → nenhum order
  executado. **1b não avalia StopsGuard**; requer correção de
  fallback por símbolo em `VisionMap/python/live_features.py`
  (análise §4.1 + teste positivo/negativo) antes de re-rodar.
- Suítes após a janela: `VisionMap/python/tests` **404 passed**,
  `PythonAI/tests` **375 passed, 1 skipped**, `Dashboard\npm run build` OK.
  `test_gann_map.py` estabilizado com janela determinística
  (`REFERENCE_END="2026-12-09 21:00:00"`).

### 4.8 Fix cross-symbol (2026-12-28, §4.1 análise em `dica.txt`)

- `VisionMap/python/live_features.py`:
  - `_base_symbol()` normaliza `XAUUSD`/`XAUUSDm`/`XAUUSDc` → `XAUUSD`
    via `scoreboard.canonical_symbol` + remoção do sufixo `m/c`.
  - `Mt5BarsProvider` infere `csv_symbol` do nome do CSV
    (`XAUUSD_M15.csv` → `XAUUSD`) e **recusa fallback CSV** de outro
    símbolo (defesa em profundidade, protege também
    `resolve_outcomes.default_fetch`).
  - `LiveFeatureService(..., symbol=...)` guarda fail-closed:
    `score_rows()` devolve `[]` e `r1_signal()` devolve `None` sem
    tocar no provider quando o símbolo não bate com o do zonemap.
  - `default_service()` passa `symbol="XAUUSD"` (`zonemap_ref.json`).
- Testes novos em `VisionMap/python/tests/test_live_features.py` (+3):
  variantes canônicas permitidas, mismatch fail-closed sem fetch,
  fallback CSV recusado para outro símbolo.
- Sondagem HTTP real na API reiniciada (1 uvicorn venv `:8000`,
  PID 12992): `POST /ai/score` `EURUSDm` → `decisions=0, approve=False,
  signal=None`; `XAUUSDm` e `XAUUSDc` → `decisions=1, approve=True`
  (zero regressão).
- **1b permanece INVÁLIDA / adiada**: sem zonemap EURUSD não há o que
  avaliar; re-rodar agora só repetiria 0 trades pela via correta.
  Pré-requisito para reabrir 1b = zonemap + dataset EURUSD (produto/dados).
- Suítes: `VisionMap/python/tests` **407 passed**,
  `PythonAI/tests` **375 passed, 1 skipped**.
### 4.9 Execução da §4.6 (2026-12-25 ~01:15–02:10) — 1a inválida; diagnóstico

> Nota do merge 2026-12-28: secao escrita na janela de 2026-12-25; anexada aqui como 4.9 porque 4.7/4.8 ja estavam ocupadas pelas execucoes de 2026-12-28 (cronologicamente esta sec vem ANTES da 4.7).
**Feito (etapas 1–4 da §4.6):**
1. Commit do estado congelado: `a248196` `[VISIONMAP]` (stage §5:
   `.gitignore`, `dica.txt`, README CEO, este handoff) — pushado via sync.
2. `terminal64` morto; pythons 14972/17412 mortos; API normalizada para
   **1 instância uvicorn** (venv = redirector pai + filho system LISTEN —
   os «2 processos» são UMA instância; `/ai/guard`=200).
3. **Receita de launch corrigida:** `/config <ini>` (espaço) foi
   **ignorado** (CommandLine correto, sem linha «launched with» no log,
   GUI abria sem tester — pitfall do dica 605). O que funciona é a forma
   **colon** `terminal64.exe /config:<ini>` — usar
   `%TEMP%\opencode\run_tester.ps1 -Ini <path>` (mata GUI → launch →
   espera; saída detached via WPI/`Invoke-CimMethod Win32_Process` para o
   timeout da ferramenta não matar o run).
4. Run 1a #2: **01:47:06 → 01:47:47** (38,6 s, 276 barras M15,
   `automatic testing started/finished`). Relatório fresco
   `oos1a_xau_floor0.htm` 79.882 bytes (= run zero-trade), balance
   1000,00 → **0 trades = critério §4.6.4 (trades>0) FALHOU**.

**Diagnóstico F1.5 + causa raiz (§4.6.3 «se voltar WinError 5»):**
- **Bridge ENTREGOU:** REQ final `requestId …-276`,
  `bar_time=2026-12-23T23:45` (score pedido em **cada barra**, 276/276);
  RES `httpStatus:200`, requestId correspondente, `latency_ms:22,5`.
- **67 `poll failed` WinError5 (~10% dos evals):** race inerente — o EA
  faz `FileOpen/FileClose` a cada 10 ms em `ReadScoreFileText`
  (`PythonBridgeAI.mqh:40`) enquanto o bridge faz `os.replace`; retry de
  50 ms do `_score_bridge_loop` recupera **dentro do timeout de 1000 ms
  do EA**. Teoria «duas instâncias brigando» (§4.4) **desprovada** para
  este run (1 uvicorn). Não é o bloqueio — mas é o F1.5 residual
  (r4: 11 requests >1000 ms; aqui: recuperados).
- **Causa raiz dos 0 trades:** o modelo devolveu
  **`decisions:[]` e `signal:null` em todas as 276 barras** da janela
  21–24/12 — nenhum candidato VisionMap R1 nasceu (FileLogger
  `MT5Robot_2026-12-21-csv` = só header, 0 eventos; 0 linhas `[AI]
  APPROVE/REJECT` no agent). Janela de Natal **sem zonas/sinal no frame**.
- **Anomalia aberta:** `atr14=449` no score request (normal ≈6) mas o
  **histórico do servidor está limpo** (MT5 python `copy_rates_range`
  21–24/12: n=355, ATR14 5,7–6,7, 0 barras com range>50) → suspeita de
  barra gerada/cache do tester com artefato (investigar se re-tentar a
  janela).
- **NOVO bloqueio:** `/ai/guard` = `blocked:true reason:ai_drift`
  (hit_rate 0,58 < floor 0,736; age 7,5 d; overdue 39). Nenhum comando
  `pauseAI` pendente nos dirs Files (verificado), mas o resolve-loop
  (60 s) pode gravá-lo → próximo run iniciaria pausado (sem ScoreSetup →
  sem sinal). **Decisão D53+** (retrain / resume / aceitar).

**Não executado:** run 1b (§4.6.5 — parada obrigatória da §4.6.3);
D53+ (§4.6.6 — run inválida, sem veredito); recompilação (§4.6.7 —
respeitada, ex5 `719C59A3` intacto).

**Estado p/ retomada:** API uvicorn única viva em 127.0.0.1:8000;
`terminal64` fechado (ShutdownTerminal=1); nenhum teste pesado rodando.
**Decisão pendente do usuário:** (a) janela OOS nova (21–24/12 = Natal
sem zonas — ex.: dias úteis normais ainda não usados em OOS, ou 1b
EURUSD nov/2026 que é janela normal), (b) investigar `decisions:[]`/
ATR449 na janela, (c) tratar guard ai_drift antes de qualquer run
novo. Nada commitado nesta etapa (só `a248196` do estado congelado).

---

## 5. Working tree no STOP (não commitar; stage seletivo só com pedido)

**Modificados (misto A/B/paralelo — conferir autor antes de stage):**
```
.gitignore                          ← NOSSO (archive/ + aviso dica)
Colaboradores/CEO/README.md         ← NOSSO (atualizar entrada 25/12)
dica.txt                            ← NOSSO + paralelo (append-only)
Docs/status/HANDOFF-F2-CORRECAO-FRAME-20261223.md   ← paralelo
Docs/status/HANDOFF-F2-DIAG-FRAME-20261223.md       ← paralelo
VisionMap/python/live_features.py                   ← paralelo (F2)
VisionMap/python/tests/test_live_features.py       ← paralelo (F2)
VisionMap/python/artifacts/zone_decisions_tester.csv ← restore HEAD + apends API
Config/dashboard_config.json        ← alheio
Dashboard/src/screens/StrategyScreen.tsx ← alheio
MQL5/Config/RobotConfig.mqh         ← alheio (WIP HFT/B)
MQL5/Engines/HftScalpStrategyEngine.mqh ← alheio
MQL5/Engines/RiskEngine.mqh         ← alheio
MQL5/Quan5.mq5                      ← alheio (WIP HFT)
```
**Untracked (18, nada nosso para stage):** `archive/` (ignorado),
`mapnew/`, `magic/**`, `a.txt`, `ai.txt`, `_tmp_patch7.py`,
`test_run_png.py`, `.bak_runab`, `.bak_20261222`, etc.

**Stage sugerido do commit futuro desta janela (só com pedido):**
`.gitignore`, `dica.txt`, `Colaboradores/CEO/README.md`,
`Docs/status/HANDOFF-ITEM5-PLANO-20261225.md` (este arquivo).
Prefixo: `[VISIONMAP]` (ou `[VISIONMAP]+[API]` se incluir gitignore
transversal — já avisado no dica).

**Suíte:** não rodada nesta janela (nada de código VisionMap tocado
por nós; F2 paralelo reportou 380 passed no dica deles).

---

## 6. Checklist «minha vez» — próximo passo concreto

1. Ler este handoff + `Colaboradores/CEO/README.md` (entrada 2026-12-25).
2. Seguir **§4.6** (retomada OOS 1a → 1b → D53+).
3. Em paralelo (leve): aguardar/verificar se **B (Fortuna)** assume o
   HFT (§3); se não, A retoma HFT **só após** fechar Item 1.
4. Commit só com pedido (stage §5).
