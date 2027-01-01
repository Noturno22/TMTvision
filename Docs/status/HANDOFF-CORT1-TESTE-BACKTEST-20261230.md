# HANDOFF — Cort 1: teste backtest IA (TREINO dica.txt linha 933)

> **RETOMADA CONCLUÍDA 2026-12-31 (CEO) — §3 EXECUTADA; veredito em
> `Docs/status/BACKTEST-CORT1-20261231.md` (seção "Analise comparativa"
> prevalece).** Proposta §2.1 executada (UTC): fetch corrigido, 2 CSVs
> regenerados (prova shift +0 exact), zonemap re-extraído REF 4/4,
> fit max_resid 0,92px. Backtest rodado nas **2 variantes** de
> `--min-risk-usd` (D51=6.0 default: B_heur 3t −3,09R / oracle −52,92R;
> D50=0: B_heur 78t **+0,03R PF 1,00** / oracle −40,41R; A=0).
> **Veredito Fase 1: B-teto < A nas 2 variantes = sem teto → nada
> promove, sem Fase 2 neste mapa** (mapa 1D poucas linhas, gaps
> H1→H2=312 USD, time-stop 96 domina). Piso D51 mostrou regime-dependente
> (137→3 sinais; R1 246 → ma_cross 137 → piso → 3). Suíte 510 passed +
> 8 failed = WIP TV MAPAS (intocado). **Conferência visual do overlay
> FEITA 2026-12-31** (`cort1_overlay_check.png` lido: banner `H=4 V=4 D=4
> REF 4/4 passed=True`, 4 linhas verdes nas 4 caixas de preço
> 2.610,291/2.587,495/2.275,070/2.010,558, 4 V nas caixas de data
> 04/12/23–31/12/24, 4 diagonais coerentes; `PASSADO|FUTURO` amarelo =
> `chart_center` px 1120,8 do extractor, por design). **Pendências
> restantes:** ~~(a) significado de "pós-script USD"~~ **RESOLVIDO
> 2026-12-31** — usuário definiu = anexar pós-script ao relatório;
> seção «Pos-script USD» escrita em `BACKTEST-CORT1-20261231.md`
> (+ ponteiro no `-minrisk0.md`): D50 B-heur **+17,19 USD**, D51
> B-heur **−20,78 USD**, oracles **−474,48 / −595,61 USD** (risco =
> `|entry−sl|` em USD, convenção D51).
> (c) commit só com PEDIDO (stage: `ref_levels.py`, `zonemap_cort1.json`,
> este handoff, relatórios `BACKTEST-CORT1-20261231*`, README,
> `dica.txt`; CSVs gitignored).
>
> **STOP do usuário em 2026-12-30 ~23:30 — "pare tudo vamos continuar depois!!!"**
> Sessão: STREAM A / CEO (opencode). Nada commitado (HEAD `8d4e807`).
> Este handoff prevalece sobre as entradas de `dica.txt` da Cort 1 para a retomada.

## 1. Estado pronto (janelas anteriores, uncommitted)

- **Calibração em `VisionMap/python/ref_levels.py` (sujo, meu):**
  - `REF_LEVELS_CORT1 = [2610.291, 2587.495, 2275.070, 2010.558]` (4 caixas pretas do
    eixo de preço; y = centro das linhas 122/134/299/440; lstsq y→preço
    a=-1.886711 b=2840.1730, **resíduo máx 0.52px**; 2587.495 é a tracejada).
  - `TIME_ANCHORS_CORT1` = 4 caixas pretas do rodapé (x=64.5/431.0/587.0/1112.5 →
    04/12/2023, 22/04/2024, 18/06/2024, 31/12/2024). **Eixo = tempo de BARRAS
    (dias úteis)**: fit x↔dias úteis resid máx **1.26px** vs **4.28px** no relógio
    de parede → usar `fit_x_by_bar` com o dataset M15 da janela.
  - `ROI_OVERRIDES["cort 1"] = (0, 0, 1227, 514)` (detect_chart_roi cortava o eixo
    de preço e as diagonais; y1=514 antes das caixas de data y≥517).
  - docstring + `_MAP_DISPATCH["cort 1"]` (needle único, varredura 2026-12-30).
- **Extração:** `VisionMap/python/zones/zonemap_cort1.json` (untracked) —
  `validation: REF 4/4, match_rate 1.0, passed=true`, **H=4 V=4 D=4**
  (tracejada 2587 passou). Overlay validado **só por código**;
  **conferência visual PENDENTE** — imagens: `%TEMP%\opencode\cort1_overlay_check.png`
  (275 KB, 22:51) e `cort1_overlay_v2.jpg` (200 KB, 22:53); leitura de mídia
  devolvia arquivo errado nas janelas anteriores.
- **Dados MT5 (gitignored, `git status` não os lista):**
  - `VisionMap/python/datasets/XAUUSD_M15_202311_202503.csv` — 30.923 barras
    2023-11-15 00:00 → 2025-03-10 00:00.
  - `VisionMap/python/datasets/XAUUSD_H1_202311_202503.csv` — 7.970 barras
    2023-11-01 → 2025-03-10.
  - Gerador: `%TEMP%\opencode\fetch_cort1_mt5.py` (copia mensal de
    `copy_rates_range`, dedup, **converte epoch→hora local do PC**).

## 2. Diagnóstico de relógio (DESAFIADO NESTA JANELA — read-only, prova por preço)

Comparação `copy_rates_range(XAUUSDm)` × CSV, por shift de 0/±60/±120 min:

| Dataset | Janela testada | Shift com match EXATO | Conclusão |
|---|---|---|---|
| `dataset/XAUUSD_M15.csv` (OLD, 33.691 barras 2025-07-18→2026-12-20) | jan/2026 e ago/2025 | **+0 min** (jan: 359/369 exact, máx 0.033; ago: 170/185, máx 0.044; H1 jan: 91/93) | **OLD = dígitos UTC puros** (epoch MT5 sem conversão) |
| `VisionMap/python/datasets/XAUUSD_M15_202311_202503.csv` (Cort 1) | jun/2024 | **+60 min** (354/354 exact; 0 exact em +0) | **Cort 1 = epoch + 60 min = hora local do PC** |

- PC local: `tzutil /g` = **W. Central Africa Standard Time (UTC+1)** (sem DST);
  `datetime.now().astimezone()` confirma. O `fetch_cort1_mt5.py` usou
  `tz_convert(local_tz)` com o comentário *"convenção do repo = hora local para
  bater com dataset/XAUUSD_M15.csv"* — **premissa ERRADA**: o dataset principal é UTC.
- Evidências cruzadas (menos conclusivas que o match de preço, só coerência):
  OLD tem split de break domingo/inverno-vs-verão (21h vs 22h = DST EUA em UTC);
  NEW tem break fixo 22h local o ano todo (= UTC+1 fixo).
- **Impacto:** `FEATURE_COLUMNS` inclui `session`/`hour` (D13: asia {0-6,22,23},
  london {7-12}, ny {13-21} — hortas desenhadas em UTC) e `h1_bias`/`day_ids`
  derivam do índice. CSV em UTC+1 **desloca session/hour em 1h** e move a borda
  de dia (00:00–01:00) → qualquer modo **com modelo (C)** fica em base errada vs
  zone_dataset/modelos treinados em OLD. Para **só B_heur + gate `ma_cross`** o
  efeito é menor (gate usa MA de preço; `ltf` usaria m5; `day_ids` só afeta
  limites diários, default off), mas `h1_bias` e a fronteira de dia mudam.

### Proposta de decisão (§4.1 — NÃO executada, STOP antes)

1. **Re-fetch/shift para UTC** (recomendado): trocar no `fetch_cort1_mt5.py` a
   conversão para UTC (`tz_localize(None)` direto do epoch, sem `tz_convert`) e
   regenerar os 2 CSVs; **re-extrair `zonemap_cort1.json`** (âncoras 00:00 mudam
   ~4 barras M15 de posição fracionária no índice → refazer `fit_x_by_bar` e
   revalidar REF 4/4); depois rodar o backtest.
2. Manter local e isolar session/hour — rejeitada: quebra paridade com o resto do
   pipeline sem ganho.
3. Rodar só B_heur agora e adiar — viável mas re-trabalha o relatório se o
   relógio mudar depois; como o re-fetch é minutos, alinhar antes.

## 3. Pendências da ordem (retomada)

1. **Convenção de relógio** — executar proposta 2.1 (ou confirmar com usuário).
2. **`backtest_compare`** (TREINO: heur-gate `ma_cross`, spread 0.20). Comando
   candidato:
   ```
   .\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.backtest_compare `
     --m15 VisionMap/python/datasets/XAUUSD_M15_202311_202503.csv `
     --h1 VisionMap/python/datasets/XAUUSD_H1_202311_202503.csv `
     --zonemap VisionMap/python/zones/zonemap_cort1.json `
     --heur-gate ma_cross --spread 0.20 --no-model `
     --report Docs/status/BACKTEST-CORT1-<data>.md
   ```
   - `--no-model` até o relógio estar decidido (modo C depende de session/hour);
     ligar modo C depois se o TREINO quiser o "IA" completo.
   - `--m5` só se gate `ltf` (TREINO manda só `ma_cross` → não precisa).
   - **Decisão em aberto:** `--min-risk-usd` — default D51 = 6.0 para XAUUSD
     (piso causal ligado) vs `0` (baseline D50). TREINO não especificou →
     perguntar ou rodar os dois e documentar.
   - Aviso `TREINO: iniciando …` antes se passar de 10 min (§7.1).
3. **"Pós-script USD"** — significado **NÃO esclarecido** (relatório em USD?
   conversão R→USD? nota de rodapé?) → **perguntar ao usuário**.
4. **Suíte pytest** `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q`
   (baseline da última janela: 518 passed).
5. **Relatório** `Docs/status/BACKTEST-CORT1-*.md` (o `--report` já gera) +
   resumo em `dica.txt` + README.
6. **Conferência visual** do overlay (`cort1_overlay_*` em `%TEMP%\opencode\`).
7. **Bug pré-existente (não bloqueante):** `python -m VisionMap.python.backtest_compare --help`
   crasha: `ValueError: unsupported format character 'T' (0x54) at index 324`
   (argparse `_expand_help` — alguma help string com `%` sem escapar;
   `backtest_compare.py` **não está sujo** = bug commitado; o `%%` não foi
   localizado nesta janela — o único `%` na região do parser é a help de
   `--exit` na linha 1285 `"...50% + TP2..."`, mas o char apontado é `T`, então
   falta achar a action exata; fix = escapar `%%` ou `%(default)s` correto).
   O run normal (sem `--help`) não é afetado.

## 4. Segurança / escopo

- **Nada commitado.** Stage futuro só com **PEDIDO** explícito, seletivo:
  `ref_levels.py`, `VisionMap/python/zones/zonemap_cort1.json`, este handoff,
  `Colaboradores/CEO/README.md`, `dica.txt` (+ relatório se gerado).
  CSVs de `datasets/` são gitignored; nunca `git add -A`.
- **Intactos:** sujo alheio (TV MAPAS `tv_*`, `d55_*`, `magic/tv_mapas/mapa2/`,
  `VisionMap/study/Tradingview/*`), `VisionMap/DECISIONS.md` (D57 pendente da
  sessão TV — não registrar nada), `MQL5/**` (pausada), API `:8000`,
  `*_state.json`, `DEFAULT_*`/`DEFAULT_HEUR_GATES`.
- `sync.ps1` rodou no início da janela (pull+push up-to-date); nada a pushar.
