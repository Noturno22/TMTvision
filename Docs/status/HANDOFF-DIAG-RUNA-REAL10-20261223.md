# HANDOFF — Diagnóstico do "Run A horrível" + Fase 1 do plano na conta REAL — 2026-12-23

> Para continuar em outra sessão («minha vez»). Estado real, decisões,
> achados e próximos passos exatos. Sessão opencode (stream A/CEO),
> encerrada a pedido do usuário ("salvar tudo detalhadamente e parar").

## 0. Contexto (pedido do usuário nesta sessão)

1. "O último teste que re-rodamos foi horrível" → diagnosticar.
2. Escolhas do usuário (questionário): troca de conta foi proposital,
   **mas não deveria diminuir o lucro**; foco = **reproduzir/explicar o
   marco**, com a ressalva de que **a operação normal será em banca real
   XAUUSDm**; **não misturar HFT** no escopo.
3. "Já conectamos uma conta real de verdade, os dados do mercado também
   devem ser de verdade — que brincadeira é essa" → a conta real foi
   conectada durante a sessão; exigência de dados reais/estáveis.
4. "Verifique se já baixou o histórico real!" → verificado (§3.1).
5. "se fase 1" → Fase 1 do plano aprovada e iniciada (§3).
6. "salvar tudo detalhadamente em md e parar" → este handoff.

## 1. O último teste diagnosticado

**Run = 23/12 10:11–10:20** (tester log `tester\logs\20261223.log`),
lançado via start-config `runC_combo_and.ini` (02:31, `%TEMP%\opencode\`):

- `XAUUSDm, M15 (Exness-MT5Trial9)` — **conta DEMO** (log do terminal:
  `trading has been enabled, demo account`, login 492007770);
- janela 2026.12.01→2026.12.18, Model=1 (OHLC M1), deposit 1000,
  leverage 1:1000;
- `InpStrategyMode=7` (VISIONMAP), `InpAIEnabled=true`,
  `InpAIScoreMin=0.0`, `InpMinRiskPriceFloor=0.0`, `InpMaxRiskPerLegPct=5.0`,
  `InpRiskPerLegHardBlock=true`;
- **Resultado: final balance 1023.76 → net +23.76 USD**, 122 ordens
  executadas, 44 TP / 78 SL (WR ~36%), 200 APPROVEs da API,
  15 `Order FAILED retcode=10018 [Market closed]`, **0 `[Invalid stops]`**,
  9min32s.

**Comparação com o marco congelado (22/12):** XAUUSDc em
**Exness-MT5Real21** (cent real), mesmos inputs/janela → **+156.53**,
152 trades, WR 44.7%, PF 1.39, maxDD 62.42.

### 1.1 Inputs: iguais ao marco

Diff completo (163 inputs efetivos extraídos do log do run ×
`runA_floor0.ini`): **só 2 diffs triviais** — `InpAIModelVersion` vazio e
`InpHftUseVisionBias=false` (irrelevante no mode7). **Não é config.**

Nota sobre `runC_combo_and.ini`: o INI traz `InpComboMode=1` /
`InpComboMin=2` (feature combo, fontes editadas 23/12 02:29-02:30), mas o
bloco de inputs do log **não** os lista e o EA loga `combo=0` (off) →
parâmetros não aplicados no ex5 em uso; run efetivamente = mode7 puro.
`RobotConfig.mqh` fonte tem `InpComboMode=0` default (linhas 291-292).

### 1.2 MESMO setup, resultados que se destroem (prova de instabilidade)

Todos janela 01–18/12, inputs score0/floor0/mode7 idênticos:

| data/hora | conta / símbolo | net (USD) |
|---|---|---|
| 22/12 15:01 | **Real21 (cent real) XAUUSDc** | **+156.53 = MARCO** |
| 22/12 21:07 | Trial9 (demo) XAUUSDm | **+145.85** (`runA_floor0_m`) |
| 22/12 22:35 | Trial9 (demo) XAUUSDm | +29.59 |
| 22/12 23:10 | Trial9 (demo) XAUUSDm | +34.47 |
| 23/12 00:24 | Trial9 (demo) XAUUSDm | +31.97 |
| 23/12 02:06 | Trial9 (demo) XAUUSDm (mode2 BOOM) | +52.33 |
| 23/12 10:11 | Trial9 (demo) XAUUSDm | **+23.76 (o "horrível")** |

HFT (mode5) 23/12 01:09 e 01:29: **0 trades** (balance 1000.00) —
**fora do escopo** (ordem do usuário: não misturar).

### 1.3 Causa raiz provável: histórico sendo reescrito durante os testes

- `bases\Exness-MT5Trial9\history\XAUUSDm\2026.hcc` (24.3 MB) teve mtime
  **23/12 10:43:28 — DEPOIS do run das 10:20**; arquivos 2023/2024/2025
  baixados 22/12 19:10–19:11 (1 h antes do +145.85); `2022.hcc` de 15/12.
  A janela do teste inteira está dentro de `2026.hcc` → dados mudando
  entre runs → sinais diferentes → lucro diferente.
- `bases\Exness-MT5Real21\history\XAUUSDc\2026.hcc` (25.1 MB) foi
  reescrito 22/12 **18:59 — depois do marco das 15:01** → o próprio marco
  +156.53 pode não reproduzir mais nem no XAUUSDc.
- Conclusão registrada: trocar de conta/demo não deveria mudar o lucro
  **  se os dados fossem os mesmos — e não são** (tamanhos diferentes:
  Trial9 `2026.hcc` 24.3 MB vs Real10 19.9 MB).

### 1.4 Suspeitos secundários (abertos, não confirmados)

1. **Score bridge:** `api_run.20261223.log` tem **414 falhas**
   `[score-bridge] poll failed: [WinError 5] Acesso negado` no
   `os.replace(res.json.tmp → res.json)` (arquivo travado pelo agent do
   tester). Sucesso do poll é **silencioso** (só loga exceção, poll a
   50 ms) e há só 414 falhas em ~8 h → provavelmente transiente com
   retry, mas **F1.5 pendente**: provar que o requestId é respondido
   dentro do `InpAITimeoutMs=1000`.
2. **15 sinais em mercado fechado** (`retcode=10018 Market closed`, ex.
   18:45/23:30/00:15) — filtrar horário (Fase 3).
3. **200 APPROVEs vs 122 execuções** — `InpVisionMapMaxOpenTrades=1`
   bloqueia (esperado).
4. **Score mínimo aprovado = 0.048** (`ScoreMin=0` deixa ruído entrar) —
   gate ScoreMin na Fase 3.

## 2. Conta REAL conectada (estado novo)

- **11:02:41 — login 482078464 @ Exness-MT5Real10**, hedging, 341
  símbolos, `trading has been enabled` (SEM selo demo), balance
  **27.26 USD**, currency USD; `common.ini: Login=482078464 /
  Server=Exness-MT5Real10`.
- Linha do tempo do dia: manhã toda Trial9 (demo, 492007770) → 10:43–11:02
  Real21 (161338739) → 11:02 Real10 (482078464). Anterior:
  authorization prévia de 482078464 às 09:45 de IP 105.172.4.166.
- No Real10, **XAUUSDm é o símbolo real** (`Standard\Forex\XAUUSDm`);
  `XAUUSDc` é placeholder 0 KB.

## 3. Fase 1 — executado até o STOP

### F1.1 Histórico real — BAIXADO E ESTÁVEL ✅

`bases\Exness-MT5Real10\history\XAUUSDm\` (101 MB total):

| arquivo | tamanho | última escrita |
|---|---|---|
| 2022.hcc | 20.3 MB | 23/12 11:03:52 |
| 2023.hcc | 20.2 MB | 23/12 11:04:18 |
| 2024.hcc | 20.4 MB | 23/12 11:04:23 |
| 2025.hcc | 20.3 MB | 23/12 11:04:26 |
| **2026.hcc** (janela do teste) | **19.9 MB** | **23/12 11:04:45** |

Download em rajada de ~53 s (11:03:52→11:04:45); re-estados às 11:13:44
e 11:14:34 → **nenhuma reescrita**; log do terminal sem sync pendente.
Critério dos 30 min de estabilidade → cumprido a partir de **11:34**.
Também baixados na mesma rajada: `EURUSDm` 63.8 MB, `USDJPYm` 63.7 MB.

### F1.2 Export/diff das barras — ✅ FEITO 2026-12-23 (ver
`HANDOFF-F2-DIAG-FRAME-20261223.md` §1.3; achados abaixo mantidos)

- **FEITO:** `f1_export_range.py` refazer o export com
  `copy_rates_range` → M15 n=1288 (01–18/12) e M1 n=19290 em
  `%TEMP%\opencode\f1_export\`; diff vs `dataset/XAUUSD_M15.csv` =
  mesmo feed, offset de rótulo ~1h, p50 Δ0.018.

- Script criado: **`%TEMP%\opencode\f1_export_history.py`** (venv
  `PythonAI\.venv`, pacote `MetaTrader5 5.0.6231` já instalado; conecta
  ao terminal GUI rodando — `mt5.initialize(path=TERMINAL_PATH)` +
  `shutdown` funcionaram sem derrubar a GUI).
- **BUG/achado:** nesta build do pacote, `copy_rates_from(sym, tf,
  date_from, count)` devolveu as `count` barras **TERMINANDO em**
  `date_from` (M15: 3000 barras = **15/10 → 01/12**, fora da janela).
  **Correção na retomada: usar `copy_rates_range(sym, tf, date_from,
  date_to)`** (existe — verificado via `dir(mt5)`).
- `copy_rates_from` M1 com `count=400000` falhou: `(-2, 'Terminal:
  Invalid params')` — com `copy_rates_range` deve sumir.
- CSV gerado com janela ERRADA (regenerar):
  `%TEMP%\opencode\f1_export\xauusdm_m15_20261201_20261219.csv`
  (3001 linhas, 15/10 03:30 → 01/12 00:00 local).
- Referência de comparação cross-servidor: `dataset/XAUUSD_M5.csv`
  cobre 18/07/2025 → 21/12/2026 (M5, 101.204 linhas, proveniência
  XAUUSDc/Real21 — confirmar) → agregar M5→M15 p/ diff.

### F1.3 Specs do símbolo ✅ (salvo em
`%TEMP%\opencode\f1_export\xauusdm_specs.json`)

**XAUUSDm @ Real10 (real):** `point=0.001`, `digits=3`,
`trade_contract_size=100.0`, `tick_value=0.1 USD`, `tick_size=0.001`,
`stops_level=0`, `freeze_level=0`, `spread=200` pts (0.200, float),
`volume_min=0.01`, `volume_max=200`, `volume_step=0.01`,
`trade_calc_mode=0`, `trade_mode=4` (full), path `Standard\Forex\XAUUSDm`.

**vs XAUUSDc @ Real21** (registrado no dica via StopsDiag em 22/12):
`point=0.001 digits=3 spread=0.200 stops_level=0 freeze_level=0` —
**iguais**. Falta registrar `contract_size`/`tick_value` do XAUUSDc
(conta não está logada agora — confirmar quando voltar ao Real21).

### F1.4 Auditar ex5 — ✅ FEITO 2026-12-23 (ver
`HANDOFF-F2-DIAG-FRAME-20261223.md` §1.4; achados abaixo mantidos)

- **FEITO:** novo ex5 publicado via `.\build-ea.ps1` =
  **MD5 719C59A3399F669A535C43A80887A874** (build 23/12 12:24, 0
  errors/0 warnings). Auditoria: `RiskEngine.mqh` (CashRiskForMove)
  já em ambos builds; `HftScalpStrategyEngine.mqh` = só `SetVisionBias`
  (inerte: `g_hft` desabilitado em mode7); combo WIP incluído mas
  `InpComboMode` default 0 = off (INI não seta → inerte). Pendência
  de decisão (publicar vs reverter) **resolvida = publicado**.

- Publicado e usado pelo tester: `MQL5\Experts\Quan5\Quan5.ex5`,
  **MD5 ECA5456491722A0A1A8FBABFD7C96AB6, 22/12 20:25:07**.
- Marco: build `DC5A94E8` (MD5 `743F9090C2C7C201353817F4AD13FE79`,
  22/12 16:04) — **foi substituído** pelo de 20:25.
- Único `.mq5/.mqh` alterado entre 16:04 e 20:25: `Engines\
  HftScalpStrategyEngine.mqh` (20:23) → provável impacto só no mode5;
  **confirmar** (grep de uso no caminho do mode7) na retomada.
- Fontes editadas DEPOIS do ex5 publicado: `MQL5\Quan5.mq5` 23/12
  02:30 e `Config\RobotConfig.mqh` 02:29 (feature combo:
  `InpComboMode/InpComboMin`, linhas 291-292) → compiladas só para
  `MQL5\Quan5\MQL5\Quan5.ex5` (MD5 616CBC5C…, 02:30:47) — **não
  publicadas**. Não há snapshot do estado das fontes às 20:25 para diff
  exato (git diff = working tree atual, sujo das streams).
- Pendência de decisão: publicar o estado atual (compilar+`build-ea.ps1`)
  ou reverter/estabilizar antes da Fase 2 — **nunca rodar com ex5 ≠
  fonte publicada**.

### F1.5 API + score bridge — ✅ FEITO 2026-12-23 (ver
`HANDOFF-F2-DIAG-FRAME-20261223.md` §1.5; achados abaixo mantidos)

- **FEITO:** `GET /ai/guard` = 200 (zone_model_v2); `POST /ai/score`
  = 200; round-trip bridge com contenção estilo EA = 292/452/419 ms
  **< 1000 ms** (`f15_bridge_test.py`). WinError5 (rename `.tmp`→res)
  = 1295 linhas no log da API = retries transitórios; EA recebeu
  respostas (0 falhas AI nos runs).

- API estava no ar (uvicorn, `api_run.20261223.log`, `/ai/guard` 200 no
  início); `/ai/score` HTTP = 0 requests (o **tester usa o file bridge**,
  `PythonBridgeAI.mqh`: "o Strategy Tester NÃO executa WebRequest").
- Retomada: `GET /ai/guard` + `POST /ai/score` = 200, modelo
  `zone_model_v2`, e provar entrega do requestId pelo bridge dentro de
  1000 ms (ver §1.4.1).

## 4. Plano completo aprovado (ordem do usuário)

- **Fase 1** (concluir §3): histórico estável ✅ → diff de barras (F1.2)
  → specs ✅ → audit ex5 (F1.4) → API/bridge (F1.5).
- **Fase 2 — baseline REAL XAUUSDm:** registrar `TREINO:` em `dica.txt`
  (nenhum teste pesado em paralelo); rodar Run A espelhado
  (`runA_floor0.ini`, só `Symbol=XAUUSDm`) **2–3× seguidos** com
  histórico estável → critério **|Δnet| ≤ ~10%** e trades próximos →
  média = **novo marco real XAUUSDm**; PNG via `test_run_png.py`;
  handoff + dica com **login/servidor/símbolo/hash do ex5** em cada
  registro (nunca mais misturar demo com real).
- **Fase 3 — depois, separada:** afinar até +200
  (`HANDOFF-STOPS-GUARD-20261222.md`), gate ScoreMin, filtrar os 15
  `market closed`. **HFT fora** (ordem do usuário). Sem alterar
  default/vivo/EA; commit só com pedido (§3.7).

## 5. Estado do ambiente no STOP

- Terminal GUI **aberto** (PID 11336, `C:\Program Files\MetaTrader 5
  EXNESS\terminal64.exe`, logado **Real10 / 482078464**); nenhum teste
  rodando; nenhum terminal64/metatester extra; nenhum `/config` ativo.
- ex5 publicado = `ECA54564` (20:25); working tree `MQL5/**` sujo das
  outras streams — **não tocar** (§1).
- **`.\sync.ps1` NÃO rodou nesta sessão** — rodar no início da próxima
  (§3.1).
- **NADA commitado.** Arquivos novos desta sessão: este handoff +
  anexo no `dica.txt` + script/CSVs em `%TEMP%` (fora do repo).
- Artefatos: `%TEMP%\opencode\f1_export_history.py`,
  `%TEMP%\opencode\f1_export\{xauusdm_specs.json (ok),
  xauusdm_m15_*.csv (janela errada, regenerar)}`.
- Paralelo: sessão Wyckoff (stream A) pausada no
  `HANDOFF-WYCKOFF-VISIONMAP-20261223.md` — não conflitar.

## 6. Próximo passo concreto (retomada «minha vez») — STATUS 2026-12-23

1. ~~`.\sync.ps1` + anúncio em `dica.txt` (§5).~~ **FEITO.**
2. ~~**F1.2:** refazer export com `copy_rates_range`~~ **FEITO**
   (§3 F1.2; feito na sessão F2).
3. ~~**F1.4:** confirmar `HftScalpStrategyEngine` + decidir publicação
   do ex5~~ **FEITO** (§3 F1.4; publicado `719C59A3` 12:24).
4. ~~**F1.5:** API guard/score 200 + bridge < 1000 ms~~ **FEITO**
   (§3 F1.5; 292/452/419 ms).
5. ~~Fase 2: 2–3 runs, critério |Δnet| ≤10%~~ **RODADO E CONCLUÍDO
   COMO DIAGNÓSTICO:** r1 +28.30 / r2 +131.81 / r3 +52.34 → critério
   FALHOU (frame cauda viva) → **critério de marco DESCARTADO pelo
   usuário** (§7.1 do `HANDOFF-F2-DIAG-FRAME-20261223.md`).
6. **PRÓXIMO REAL:** implementar a correção §6.1–6.4 do
   `HANDOFF-F2-DIAG-FRAME-20261223.md` (ancorar frame em `bar_time`) →
   suíte verde → reiniciar API → r4/r5 com gate de `features_hash`
   idêntico → aí sim definir novo marco real XAUUSDm.
