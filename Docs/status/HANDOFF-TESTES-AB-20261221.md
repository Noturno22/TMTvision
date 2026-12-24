# HANDOFF — Runs A/B do gate de score + registro PNG de testes — 2026-12-21

> Para continuar em outra sessão («minha vez»). Estado real, decisões,
> achados e próximos passos exatos. Sessão CEO (opencode), stream A.

## 0. Contexto (o que o usuário pediu)

3 tarefas do usuário nesta sessão (marcos «com o usuário» do
`PLANO-VISIONMAP-TUDO` §marcos + `HEUR-GATES` §próxima ação item 3):

1. Constarar estado do retrain (**no-op** — já feito);
2. Compilar o WIP do MQL5 e rodar os **Runs A/B** do gate de score;
3. Descobertas/decisões no caminho (abaixo).

Pedido extra do usuário no meio da sessão:

- Depósito **1000** (não 10000) e alavancagem **1:1000** nos INIs;
- Símbolo **XAUUSDc agora**, mas **automático/adaptável** a
  `XAUUSDm / XAUUSD / XAUUSDr / XAUUSDz` quando disponíveis;
- **Todo teste, independentemente do tipo, deve ser registrado
  também como PNG visual.**

## 1. O que foi FEITO (timeline)

1. **Anúncio** `STREAM A (CEO/opencode)` em `dica.txt` (§5).
2. **Retrain = no-op confirmado:** último `retrain_audit.jsonl`
   `2026-12-21T11:17Z` — dry-run M5 top-down, gate **FAIL**,
   `zone_model_v3` NÃO promovido (acc +0.16pp OK, F1(REJECT) −15.73pp
   FAIL), `zone_model_v2` segue ativa no dataset principal M15.
   Nada a executar.
3. **Compile do WIP MQL5:** `.\build-ea.ps1` → **0 errors,
   0 warnings** (hash `A9E3852390F93789`, 21/12 15:52). ex5 publicado
   em `Experts\Quan5\Quan5.ex5` + `Experts\Quan5\MQL5\Quan5.ex5`.
   Fontes MQL5 intactas (sujo da stream B não tocado — só compilação).
4. **API:** morta, subida de novo —
   `python -m uvicorn api.app:app --host 127.0.0.1 --port 8000`
   (cwd `PythonAI`), logs em `%TEMP%\opencode\api_run.*.log`.
   `/ai/guard` → 200, `blocked=false`, `zone_model_v2`, hit_rate 0.81 >
   floor 0.7363. **No fim da sessão a API caiu (ver §5).**
5. **INIs ajustados** (pedido do usuário): `Deposit 10000→1000` e
   `Leverage 100→1000` (depois formatado `1:1000`) em
   `runA_score0.ini` e `runB_boom.ini` (encoding UTF-16 LE BOM
   preservado).
6. **2 tentativas headless com `runA_min.ini` em XAUUSDm FALHARAM**
   (`symbol XAUUSDm not exist` + `cannot select symbol in market watch`)
   → descoberta §2.1.
7. **Run A executado PELO USUÁRIO pela GUI** (19:37–19:51) com os
   settings corretos — verificado no log do agent (§3).
8. **Run B executado por mim headless** com `runB_min.ini` via
   `terminal64 /config` — **funcionou** (§2.2), 4.6 s.
9. **`VisionMap/python/test_run_png.py` criado** (§4) — gera o PNG
   visual de qualquer run a partir do log do agent.
10. **2 PNGs gerados e validados** (K de calibração ≈1 nos dois):

| PNG | Validacao |
|---|---|
| `VisionMap/output/test_runs/runA_score0_gui_20261221.png` | K=0.9951, net bate +102.78 exato |
| `VisionMap/output/test_runs/runB_boom_20261221.png` | K=1.0005, net bate +40.40 exato |

11. **`dica.txt`**: anúncio, TREINOs, registro do Run A, alerta dos
    Invalid stops, ajuste dos INIs — tudo anexado (append-only).

## 2. ACHADOS IMPORTANTES (conhecimento para reuso)

### 2.1 Símbolo: esta conta é CENT — XAUUSDm NÃO existe aqui

- Conta `161338739` **Exness-MT5Real21** (hedging). Ouro operável:
  **XAUUSDc** (62 MB de história). `XAUUSDm/XAUUSD/XAUUSDr/XAUUSDz`
  têm só 14,8 KB = placeholder (pasta existe porque o servidor lista
  56 símbolos, mas não são selecionáveis → tester aborta).
- Por isso **todos os runs que já funcionaram** (N0 em 20/12, GUI do
  Run A, Run B) rodaram em XAUUSDc.
- **Adaptabilidade pedida pelo usuário ainda NÃO implementada** — ver
  §5 pendência 1.

### 2.2 Receita PROVADA do headless `terminal64 /config` (Run B = prova)

1. **Nenhuma instância de terminal aberta** (GUI aberta engole o
   `/config` sem aplicar `[Tester]` — aviso já em `dica.txt` de 19/12);
2. INI em **ASCII/UTF-8 sem BOM** (o formato da GUI em UTF-16 com
   `InpX=valor||default||min||max||N` **não é o comprovado** — nunca
   testado em símbolo válido; suspeito, mas não confirmado);
3. Formato de inputs **simples** `InpX=valor` (1 linha por input);
4. Campos mínimos do `[Tester]` (espelho de `tester_runA.ini` /
   `runA_gate.ini` que funcionaram em 20/12): `Expert, Symbol, Period,
   Model, FromDate, ToDate, Deposit, Leverage, Optimization, Visual,
   ShutdownTerminal=1, ReplaceReport=1, Report=<nome>`;
5. Símbolo existente na conta (§2.1);
6. Launch: `terminal64.exe /config:<caminho absoluto>`; com
   `ShutdownTerminal=1` o terminal fecha sozinho ao fim.
- A abertura do tester acontece ~7 s após o start — sem corrida de
  cache aqui (o sync da rede vem depois; o lookup do símbolo vale-se
  do cache local). XAUUSDc resolve do cache; símbolo inexistente não.

### 2.3 INIs gerados nesta sessão (em `%TEMP%\opencode\`)

| Arquivo | Estado |
|---|---|
| `runA_min.ini` | minimal, **XAUUSDm** (falhou §2.1) — atualizar p/ XAUUSDc se reusar |
| `runB_headless.ini` | intermediário (formato simples, completo) — NÃO usado |
| `runB_min.ini` | **USADO COM SUCESSO**: 15 campos + 160 inputs espelhados do Run A (extraídos do log do agent), só `InpStrategyMode=2` e `InpAIEnabled=false` trocados, `Report=runB_boom` |
| `runA_score0.ini` / `runB_boom.ini` | INIs da GUI (UTF-16 `||`), com Deposit 1000 / Leverage 1000 |

## 3. RESULTADOS A/B (o marco com o usuário)

Ambos: XAUUSDc, M15, 01–18/12/2026, Model=1 (1-min OHLC), deposit
1000, leverage 1:1000, `InpMaxRiskPerLegPct=5.0`,
`InpRiskPerLegHardBlock=true`, confluence/structure/split/clock **true**,
160 inputs idênticos (espelhados).

| | **Run A — VISIONMAP** | **Run B — BOOM** |
|---|---|---|
| Inputs-chave | `mode=7, AI=true, ScoreMin=0.0, timeout 1000ms` | `mode=2, AI=false` |
| Executado por | **usuário, GUI** (19:37–19:51) | **CEO, headless /config** (20:35) |
| Trades | 75 | 20 |
| WR | 58.7% | 65.0% |
| PF | 1.49 | **2.39** |
| netR (USD) | **+102.78** (1000→1102.78) | +40.40 (1000→1040.40) |
| maxDD | 37.67 | **11.93** |
| Duração | 14min25s (ponte AI ~1 s/sinal) | **4.6s** (AI off) |
| `[Invalid stops]` | **71 ordens falharam** | 0 |

Leitura honesta (análise de produto continua pendente — ver §5):
Run A dobra o lucro bruto com ~3.7× mais trades e DD 3× maior;
PF/WR/DD melhores no B. Comparação com a baseline `BACKTEST-COMPARE`
e com o gate de score (o Run A teve ScoreMin=0.0 = gate **desligado de
propósito**, é a referência «R1 crua») ainda não foi feita.

## 4. `test_run_png.py` — registro visual PNG (novo, meu)

`VisionMap/python/test_run_png.py` (stream A):

- Lê o log do agent (**UTF-16 LE** — detectado por BOM), isola a seção
  do teste (`testing of Experts... started`); meta deposit/leverage/
  symbol vem da seção de startup (anterior);
- Reconstrói a curva de equity pareando deals:
  - abertura: `deal #N <dir> <lots> at <px> done`;
  - fechamento via gatilho: `stop loss|take profit triggered #T ...
    [#M ... at <px>]`;
  - fechamento via EA: `CTrade::OrderSend: market <dir> <lots>
    position #T ... [done at <px>]` (split/BoomManager — **não** tem
    linha `deal #M done` própria; marcar pending aqui engolia o próximo
    OPEN e corrompia o pareamento — bug achado e corrigido hoje);
- **K = calibrado** para bater com o `final balance` do log (conta
  cent → K≈1.0; validação: net exato nos 2 runs);
- PNG: curva de equity + barras de P&L por trade + resumo
  (symbol/period/janela/deposit/final/trades/WR/PF/maxDD/mode/AI/
  scoreMin/perLegCap/invalid stops/elapsed).

Uso:

```
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.test_run_png `
  --log <agent.log> --name <run> [--section N]   # -1 = última seção
```

**CUIDADO:** com 2 runs no mesmo log, `--section -1` = último; o Run A
precisa de `--section 1` ( Startup=0, RunA=1, RunB=2 ).

## 5. PENDÊNCIAS EXATAS (ordem da próxima sessão)

1. **Launcher adaptativo de símbolo** (`run_tester.ps1`, ainda não
   criado): prioridade `XAUUSDm → XAUUSD → XAUUSDr → XAUUSDz →
   XAUUSDc`, pre-filter = pasta de history ≥1 MB em
   `bases\<servidor>\history\<sym>` (os placeholders têm 14,8 KB);
   se o tester ainda abortar `not exist`, matar e tentar o próximo;
   depois: escrever INI final (receita §2.2) e lançar /config.
2. **`[Invalid stops]` do Run A = 71 falhas** (0 no Run B): sl do tipo
   `buy ... sl: 3611.520` colado na entrada. WIP compilou 0 errors
   (`NormalizeStops`) mas não evitou. **PEDIDO registrado em
   `dica.txt` para a stream MQL5/B** (ou pedido direto do usuário):
   investigar `TradeEngine::NormalizeStops` (stop/freeze level p/ a
   conta cent). ~metade das entradas do Run A foi perdida.
3. **API caiu no fim da sessão** (estava PID 1288; no stop estava
   DOWN): reiniciar com o comando do §1.4 antes de qualquer Run A novo.
4. **Análise comparativa A/B** (§3) + decidir se vira entrada em
   `DECISIONS.md` (reler o FIM antes — sessão paralela pode ter
   avançado a numeração) ou handoff do gate de score.
5. **Demais marcos do PLANO** seguem com o usuário: auditoria humana
   4.3 (~20 toques vs `touch_overlay.png`), REF big view 18/26.
6. **Commit pendente** (só com pedido do usuário, §3.7):
   - novo: `VisionMap/python/test_run_png.py`,
     `VisionMap/output/test_runs/runA_score0_gui_20261221.png`,
     `VisionMap/output/test_runs/runB_boom_20261221.png`,
     este handoff;
   - levar junto (já modificados por mim): `dica.txt`,
     `Colaboradores/CEO/README.md`;
   - **NÃO tocar** (sujo alheio, presente no `git status`):
     `MQL5/**`, `Dashboard/**`, `Config/**` (inclusive o novo
     `Config/dashboard_config.json.bak_runab` e o
     `dashboard_config.json` modificado — não sei quem mexeu, não é
     meu), `magic/**`, `VisionMap/mapnew/`, `_tmp_patch7.py`,
     `VisionMap/a.txt|ai.txt`, `zone_decisions_tester.csv`,
     `HANDOFF-BOOM-AULA-EXEMPLO-*` (sessão paralela).
   - A sessão paralela aula_exemplo commitou durante esta sessão
     (`e819586`, `179df81`, `8b2be41`) — meu trabalho ficou no
     working tree por cima (append-only, sem conflito).

## 6. Estado do ambiente no STOP

- **Nenhum** terminal64 / metatester64 rodando;
- **API DOWN** (reiniciar — §5.3);
- ex5 novo no lugar (hash `A9E3852390F93789`);
- INIs de teste em `%TEMP%\opencode\` (§2.3);
- Working tree: meus arquivos da §5.6 + sujo alheio intacto;
- NADA commitado nesta sessão.
