# HANDOFF — Minmap M5: calibração + treino em M5 (stream A/CEO)

> Sessão 2026-12-20 — INTERROMPIDA 2x pelo usuário «salve tudo em md e pare».
> Escopo do usuário: **«precisamos treinar em timeframe menor em M5 —
> `magic/m5.png`»** (arquivo real: `magic/Minmap_m5/m5.png`, criado
> 20/12 21:13). Pipeline planejado: medir/calibrar imagem → REF_LEVELS +
> TIME_ANCHORS em `ref_levels.py` + testes → `zone_extractor` → zonemap →
> refresh dos datasets (MT5) → `touch_audit` → `zone_walker` M5 → treino
> do modelo C em M5.
> **FEITO até agora:** §2 (preços) e **§2.3 (rodapé de tempo) MEDIDOS e
> com fit fechado** — lstsq de preço resíduo ≤0,63px; escala de tempo
> confirmada por 3 vias independentes. **Nada de código escrito ainda**
> (§3–§4 pendentes).

## 0. Estado git / sujo

- Sync OK no início; nada commitado desta sessão (pedido pendente).
- **Nenhum arquivo do repo foi alterado nesta 2ª janela** — só medições
  em `%TEMP%\opencode\` (recortes `mm5_*`) + este handoff (untracked).
- **Stage futuro (só com pedido):** `VisionMap/python/ref_levels.py`,
  `tests/test_zone_extractor.py`, este handoff, `ANALISE-C-MODELO` (§6 já
  gravada), `dica.txt`, `Colaboradores/CEO/README.md`.
- **Sujo alheio — NÃO tocar:** `MQL5/**`, `Dashboard/**`, `Config/**`,
  `magic/**` (leitura OK), `VisionMap/mapnew/`, `VisionMap/a.txt`,
  `VisionMap/ai.txt`, `_tmp_patch7.py`.
- Neste momento também concluído na sessão: **sweep de guardrails do C**
  (opção a do ai.txt) → `ANALISE-C-MODELO-20261220.md` **§6** (cap/dia
  DROP, mcl DROP, stop-day −2/−3R = candidato não-wireável; split OOS
  mostra ganho só no segmento tardio). Relatórios
  `output/escala/cmodel_{cap03..,dll2..,bigmap_*}` (gitignored).

## 1. Contexto / por que M5

- Amostra do M15 esgotada (ANALISE-C-MODELO §0/§4.5): dataset fecha
  2026-12-15, modelo treina até 14/12 — validação definitiva = dado novo.
- M5 já provou valor na Fase 2 (`HANDOFF-FASE2-CALIBRACAO-M5H1` §2):
  backtest R1 M5 = n206 / PF 1,43 / **+60,52R** (vs +41,50R do M15).
- Mapa novo do usuário = mini-mapa M5 dedicado (janela 17–19 Dez 2026),
  família do zonemap_ref (mapa vivo).

## 2. Medições da imagem (FEITO — 2026-12-20)

Imagem: `magic/Minmap_m5/m5.png`, **1322×699**, TradingView «Gold vs US
Dollar · 5», janela **sex. 18 Dez 26** (eixo: 17 Dez 18:25 → sáb. 19 Dez).

Script: `%TEMP%\opencode\mm5_probe.py` (+ `mm5_rows.py`); crops:
`mm5_right.png`, `mm5_bottom.png`, `mm5_full_roi.png`, `mm5_row{190,243,
414,456}.png`, `mm5_axisR.png`. OCR: `ocr2.ps1` (`-Scale 4 -X0 1240`).

### 2.1 ROI e linhas detectadas (`ExtractConfig` default)

- `detect_chart_roi` → **(1, 1, 1264, 678)**.
- **12 h-lines** (support cheio 1264, exceto y=670.5 = 1248):
  y = 28.5 / 83 / 137 / 190 / 243.5 / 287.5 / 349.5 / 414 / 456 / 511 /
  564 / 670.5.
- **10 v-lines**: x = 5 / 214 / 320.5 / 426 / 509 / 634.5 / 761 / 844 /
  951.5 / 1056.5 (x=634.5 = vertical vermelha 15:00, support 668).

### 2.2 Badges do eixo de preço (OCR + crop visual)

| y | badge (OCR) | observação |
|---:|---|---|
| 28.5 | **3719.380** | linha preta |
| 83 | **3711.678** | |
| 137 | **3703.935** | |
| 190 | **3696.357** | linha **tracejada** (OCR da faixa falhou; crop confirma) |
| 243.5 | **3688.697** | crop confirma |
| 287.5 | **3682.392** | borda superior da caixa vermelha ALINHADA na linha |
| 349.5 | **3673.357** | linha grossa (meio da caixa) |
| 414 | **3664.166** | borda inferior da caixa ALINHADA na linha; crop confirma |
| 456 | ~~3656.931~~ | **badge VERMELHA = preço atual (linha tracejada vermelha) — EXCLUIR** (mesma regra do badge 3865.700 do `new estudo`) |
| 511 | **3650.371** | |
| 564 | **3642.653** | |
| 670.5 | **3627.413** | OCR deu "3*627.413"; linha encosta no eixo |

- **REF_LEVELS provisório (11)** = todos acima exceto 3656.931.
- Fit preliminar (par extremos 28.5↔670.5): slope ≈ **−0,14325 $/px**
  (≈6,98 px/$); resíduos das 8 refs OCR ≤ **~1,1 px** — fazêr lstsq
  formal na retomada e conferir y=670.5 (linha vs borda do eixo).
- Caixa vermelha (zona desenhada): y 287.5→414 = 3682.392→3664.166
  (bordas coincidem com linhas desenhadas; support full prova que são
  linhas, não só a borda da caixa).

### 2.3 Rodapé de tempo — **FEITO (2026-12-20, 2ª janela)**

Geometria da faixa (medida, não estimada):

- Linha preta horizontal em **y=670–672**; **caixas de rótulo em
  y=679…697** (18px) — **fora do ROI (y1=678)**, por isso
  `detect_chart_roi` não as pega.
- Caixas detectadas (dark<120 em y=685), `x`: **(0,59) · (159,563) ·
  (581,689 VERMELHA) · (707,1111) · (1211,1266)**. Dentro de uma caixa
  os rótulos encostam (barras contínuas) — segmentar por texto branco.
- **Rótulos cinza (sem caixa)** no fundo branco: `22:00` x 77–99
  (**centro 88**), dia **`18`** x 149–156 (**centro 152,5**), `A`
  x 1113–1129, `B` x 1155–1177 (**centro 1166**), `C` x 1203–1210
  (cortado pela caixa em 1211).

OCR/leitura (centro do **texto de hora**, não da caixa):

| x centro | rótulo | origem |
|---:|---|---|
| 41,4 | **18:25** | caixa 0 — **ANOMALIA, ver abaixo** |
| 88 | **22:00** | cinza |
| 152,5 | **18** (dia = 00:00) | cinza |
| 250,0 | **01:55** | caixa 1 |
| 357,5 | **05:15** | caixa 1 |
| ~464 | **08:30** | caixa 1 — hora ilegível (só «0» visível); posição = fit |
| 545,5 | **11:05** | caixa 1 |
| 671,5 | **15:00** | caixa vermelha |
| 797,5 | **18:55** | caixa 3 |
| 880,0 | **21:30** | caixa 3 |
| ~985 | **00:50** | caixa 3 — hora ilegível («00:» cortado); posição = fit |
| 1092,5 | **04:05** | caixa 3 |
| 1121 | **06:00** (≈) | cinza A |
| 1166,0 | **07:30** | cinza B |
| 1214,4 | **09:00** | cinza C (texto só 1203–1210, cortado) |

**Fit de tempo (lstsq, 7 pontos 01:55→04:05 + 15:00):**

```
x_texto_hora = -583.95 + 0.53643 * t_min     (t = min desde 2026-12-17T00:00Z)
x_centro_caixa = -620.20 + 0.53643 * t_min   (centro_caixa = centro_texto - 36,25)
```

Resíduo **< 1 px** em todos os 7 (0,05 / 0,1 / 0,2 / 0,2 / 0,1 / 0,6 / 0,0).
Escala ≈ **0,53643 px/min = 32,19 px/h = 2,682 px/barra M5**
(1 barras M5 = 5 min → 2,682 px).

**Confirmações independentes (todas batem):**

1. **Caixa vermelha** = 581–689 → centro **635,25** ↔ 15:00 e a
   **vertical vermelha medida x=634,5** (só 0,75px de diferença).
2. **Cinza `22:00`** centro 88 → fit 87,9 (0,1px).
3. **Cinza dia `18`** centro 152,5 → fit 152,3 (0,2px).
4. **Cinza `07:30`** centro 1166 → fit 1166,1 (0,1px).
5. **10 v-lines detectadas** (5, 214, 320,5, 426, 509, 634,5, 761, 844,
   951,5, 1056,5) caem **todas** nos ticks previstos pelo fit
   (19:26 · 01:55 · 05:14 · 08:30 · 11:06 · 15:00 · 18:56 · 21:31 ·
   00:51 · 04:07) — ≤1,5px.

**ANOMALIA box0 (registrar, NÃO usar como âncora):** o rótulo cortado da
borda esquerda lê **«18:25»** (confirmado em zoom 30x, OCR + visual) e
está centrado em x≈5,4 — mas o fit (que é perfeito em todos os outros
13 pontos) coloca **19:26** nessa posição (Δ = 60 min). Não é problema de
slope (incluí-lo quebra o fit em ±33px). Hipótese: rótulo de borda
deslocado pelo TV. **Decisão: EXCLUIR dos âncoras**; sobram 10–13 âncoras
cobrindo x=88…1214 (extrapolação cuida de x<88).

**Âncoras propostas (x = centro do texto de hora medido):**

```python
TIME_ANCHORS_MINMAP_M5 = [
    (88.0,    "2026-12-17T22:00:00+00:00"),
    (152.5,   "2026-12-18T00:00:00+00:00"),
    (250.0,   "2026-12-18T01:55:00+00:00"),
    (357.5,   "2026-12-18T05:15:00+00:00"),
    (545.5,   "2026-12-18T11:05:00+00:00"),
    (671.5,   "2026-12-18T15:00:00+00:00"),
    (797.5,   "2026-12-18T18:55:00+00:00"),
    (880.0,   "2026-12-18T21:30:00+00:00"),
    (1092.5,  "2026-12-19T04:05:00+00:00"),
    (1166.0,  "2026-12-19T07:30:00+00:00"),
]
# opcionais (texto ilegível/cortado, posição = fit + v-line, conferir antes):
# (464.0, "2026-12-18T08:30"), (985.0, "2026-12-19T00:50"),
# (1121.0, "2026-12-19T06:00")  -- A mediu 1121 vs fit 1117,8 (3px)
```

Notas de método (reprodutir na retomada):

- OCR: `%TEMP%\opencode\ocr2.ps1` (Windows OCR) + recortes invertidos
  (`255-cinza`) para texto branco-sobre-preto. Recortes:
  `mm5_c0..c3.png` (chunks 330px, 4x), `mm5_z0.png` (zoom 30x do box0),
  `mm5_lab*.png`, `mm5_tstrip.png`.
- **Arquivo de medição/plot:** script descartável em `%TEMP%` (não versionado).
- Cuidado com o `read` de imagens: em lote ele devolveu imagem trocada —
  ler **1 arquivo por mensagem**.

### 2.4 Preço — lstsq FORMAL (FEITO)

`REF_LEVELS_MINMAP_M5` = 11 refs (§2.2 menos o badge vermelho 3656,931).
`np.linalg.lstsq(y→preço)`:

```
price = -0.143370 * y + 3723.5557      (slope −0,143370 $/px ≈ 6,975 px/$)
```

Resíduo **máx |0,63 px|** nos 11 pontos (o pior é 0,09 $). Tirando
y=670,5 o fit não muda (slope −0,143353, máx 0,65px) → **y=670,5
(3627,413) é ref de verdade**, não borda do eixo. `detect_horizontal_lines`
com ROI default devolve **exatamente as 12 linhas** (11 refs + y=456 que
é o badge vermelho a excluir).


## 3. Dados — **REFRESH FEITO (2026-12-20)**

Estado anterior: `dataset/XAUUSD_M5.csv` 100.001 barras, 2025-07-18 05:55 →
2026-12-15 04:55 (M15 fecha 04:45; H1 idem família).

- MT5 OK, terminal **Exness**. **Símbolo único = `XAUUSDc`** (`XAUUSDm` e
  `XAUUSD` NÃO existem — `backtest_compare`/`zone_walker` default é
  `XAUUSDm` → passar `--symbol XAUUSDc`).
- **O servidor só guarda os últimos 100.000 barras M5** (fetch completo
  começa em 2025-07-23 22:15) → re-fetch completo **perderia ~5 dias do
  começo** do CSV. Por isso: **só APPEND** (bytes antigos intactos).
- **Overlap check** (14–15/12, 324 barras, rótulo UTC): exact rate
  **92,5 %** (open 20/324 diffs, máx 0,264 · high 34 · low 27 · close 16) →
  mesmo símbolo, só revisões pequenas → gate de 90 % do script passou.

### 3.1 ACHADO — o CSV antigo tem horário de verão embutido → **CORRIGIDO 2026-12-21 (pedido «corrija» do usuário)**

Varrendo o deslocamento ideal mês a mês (OLD × fetch atual, igualdade
exata de OHLC):

| período | melhor k (barras de 5 min) | leitura |
|---|---|---|
| 2025-07 … 2025-10 | **+12 (1 h)** | verão |
| 2025-11 … 2026-02 | 0 | inverno |
| 2026-03 | transição | — |
| 2026-04, 2026-05 | não explica por k | **divergem de verdade** |
| 2026-06 … 2026-10 | **+12 (1 h)** | verão |
| 2026-11, 2026-12 | 0 | inverno |

- Causa provável: a exportação original usou `datetime.fromtimestamp`
  (**hora local**) numa máquina com **fuso com DST** (UTC+0 no inverno /
  UTC+1 no verão). As barras de verão ficam **1 h adiantadas** em relação
  ao UTC. Re-confirmado em 2026-12-21 com `dst_month_scan.py`
  (`%TEMP%\opencode\`): OLD verão = NEW +1 h, match 0,88–0,99;
  assinatura do gap diário (falta a hora 22 nos rótulos OLD de verão ×
  hora 21 no NEW/UTC) fecha o diagnóstico.
- **FIX APLICADO (2026-12-21):** regra `shift −1h sse (t−1h) ∈ janela
  BST` (transições EU domingo = sem barras → sem ambiguidade de borda):
  `[2025-03-30 01:00Z, 2025-10-26 01:00Z)` e
  `[2026-03-29 01:00Z, 2026-10-25 01:00Z)` (rotulo_alvo ∈ [ini+1h,
  fim+1h)). Script one-shot `%TEMP%\opencode\dst_fix_labels.py` —
  edita **só DATE/TIME linha a linha** do raw (`Backtests/Data/
  XAUUSD_M5.csv`; backup `.bak_dst20261221`), OHLC/TICKVOL byte a byte
  intacto; depois `build_dataset.py` regenera os 3 `dataset/*.csv`.
  **60.429/101.034** rotulados (59,8 % = proporção de verão esperada).
  Verificação: contagens iguais (101034/33691/8430), todos os deltas
  = −1h exatos, rótulos de inverno intactos, valores OHLC+volume
  idênticos, scan pós-fix **k=0 em todos os meses** (2025-10: 0,765→
  0,968; 2026-10: 0,738→0,946), gap de verão agora = hora 21 (UTC),
  âncoras do minmap (18/12) intactas, suíte **359 passed**.
- **Ainda NÃO corrigido (fora do pedido): divergência de OHLC
  fev–mai/2026** (match 0,001–0,21 mesmo com k=0; provável
  reconstrução/revisão do histórico do corretor — ex. 10/04 tickvol
  523×1510). Rotulo corrigido; OHLC antigo mantido. Trocar por fetch
  fresh = decisão de produto (muda o dado de treino).

### 3.2 O que foi feito

1. Backup: `Backtests/Data/XAUUSD_M5.csv.bak_20261220` (`Backtests/` é
   gitignored — o backup NÃO está no git).
2. Append de **1.033 barras novas**: 2026-12-15 05:00 → **2026-12-20
   23:00**, rótulo **UTC** (`fromtimestamp(t, tz=utc)`) — é a convenção
   que bate com as linhas de dez/2026 do arquivo antigo.
3. `build_dataset.py` (workdir `PythonAI`, `--data-dir ..\Backtests\Data
   --out-dir ..\dataset`) →
   - `XAUUSD_M5.csv` **101.034** barras 2025-07-18 05:55 → 2026-12-20 23:00
   - `XAUUSD_M15.csv` **33.691** (… → 2026-12-20 23:00)
   - `XAUUSD_H1.csv`  **8.430**  (… → 2026-12-20 23:00)
4. `dataset/*.csv` são **tracked** pelo git (reversível via
   `git checkout -- dataset/`); `Backtests/` não é.

### 3.3 Conferência das âncoras no dataset novo

8 das 10 âncoras caem **exatamente** na barra (delta 0 min):
00:00 · 01:55 · 05:15 · 11:05 · 15:00 · 18:55 · 21:30 de 18/12.
As outras 3: 17/12 22:00 (parada diária → barra 21:55, −5 min),
19/12 04:05 e 07:30 (**sábado — sem barras**, mercado fecha
18/12 21:55 e abre 20/12 23:00).

## 4. Próximos passos (na retomada «minha vez»)

1. ~~sync + git status + anunciar no `dica.txt`.~~ **FEITO.**
2. ~~Rodapé (§2.3) + preço (§2.4).~~ **FEITO.**
3. ~~`ref_levels.py`: `REF_LEVELS_MINMAP_M5` + `TIME_ANCHORS_MINMAP_M5` +
   `ROI_OVERRIDES["m5"]=(1,1,1264,678)` + `_MAP_DISPATCH["m5"]` +
   docstring.~~ **FEITO** (unicidade da needle "m5" verificada: nenhum
   outro stem de `magic/**` contém "m5"; "m30" não casa).
4. ~~Testes novos.~~ **FEITO e VERDE: 359 passed** (baseline 355 + 4 novos:
   dispatch, roi, fit de tempo, fit de preço).
5. ~~`zone_extractor` → rate 1,0.~~ **FEITO:** `REF 11/11 rate=1.0
   passed=True H=11 V=10 D=15 Z=0 discarded=1` →
   `VisionMap/python/zones/zonemap_minmap_m5.json` (+ overlay
   `VisionMap/output/overlays/m5.overlay.png`, conferido: eixo de preços
   batendo nas 11 refs, v-lines em cima dos rótulos de tempo).
   **CLI: `python -m VisionMap.python.zone_extractor …`** (script direto
   dá `ModuleNotFoundError` — achado da Fortuna).
6. ~~Refresh dos 3 CSVs.~~ **FEITO — ver §3.**
7. **`touch_audit` — RESOLVIDO E VERIFICADO (2026-12-21, retomada).**
   - 1ª execução: `fit x = 3.258710552 * bar_index − 11559.86512
     (resid max 188.97 px, 10 anc.)` → 34 toques em 10 diagonais,
     REJECT 19 (55,9 %) · BREAK 11 · NONE 4, latência média 8,9 barras,
     overlay 34/34 dentro do ROI.
   - **Causa:** `touch_audit.fit_x_by_bar` ajusta **x ~ bar_index**, e
     bar_index **não é linear no tempo** onde há gap (parada diária
     22:00–23:00 e fim de semana). As 2 âncoras de sábado viram posição
     fracionária logo após a última barra de sexta e destroem o lstsq.
   - **Diagnóstico medido:**
     | âncoras | slope | resid máx |
     |---|---|---|
     | 10 (com sábado) | 3,2587 | 188,97 px ✗ |
     | 8 (com 17/12 22:00) | 2,7278 | 20,36 px ✗ |
     | **7 (só 18/12)** | **2,6813** | **0,42 px ✓** (esperado 2,6817) |
   - **Correção em `ref_levels.py`:** `TIME_ANCHORS_MINMAP_M5`
     reduzido de 10 → **7** (sessão contínua de 18/12); os 3 de gap
     documentados no comentário + `TIME_ANCHORS_MINMAP_M5_WALLCLOCK_ONLY`
     (válidos no relógio de parede, não no índice de barra).
   - **VERIFICADO NA RETOMADA (2026-12-21), nesta ordem:**
     1. ~~teste `test_map_calibration_dispatch_minmap_m5` 10 → 7~~
        **FEITO** (+ `test_minmap_m5_time_anchors_fit_residual`: span
        33,5h → 21,5h = 00:00→21:30 de 18/12; docstring do
        `ref_levels.py` 10 → 7);
     2. ~~`pytest VisionMap/python/tests -q`~~ **FEITO: 359 passed** —
        mas 1 falha nova em `test_trade_overlay.py` (ver §7);
     3. ~~re-rodar `zone_extractor`~~ **FEITO:** `REF 11/11 rate=1.0
        passed=True H=11 V=10 D=15 Z=0 discarded=1` → zonemap
        regenerado (time_range 17/12 19:17 → 19/12 10:32, inalterado
        pela redução — fit_time_scale extrapola x=1..1264 na mesma
        reta);
     4. ~~re-rodar `touch_audit`~~ **FEITO:** `fit x = 2.681328750 *
        bar_index − 9457.49575 (resid max 0.42 px, 7 anc.)` — 34
        toques/10 diagonais, REJECT 20 (58,8 %) · BREAK 10 (29,4 %) ·
        NONE 4 (11,8 %), latência média 8,5 barras (mediana 4),
        overlay 34/34 no ROI;
     5. ~~`diag_leg_study`~~ **FEITO:** 34 linhas →
        `VisionMap/output/minmap_m5/diag_leg_study.csv`.
8. **Decisões do usuário (2026-12-21) — registradas (§4.1):**
   - **Mapas (top-down, Fase C):** `--zonemap zonemap_bigmap
     zonemap_diagonais_m5 zonemap_minmap_m5` — ordem macro → micro;
     `step_at`/`map_context` seguem a precedência da lista
     (`MultiZoneSource`), zonas são união com ids prefixados por fonte.
     minmap_m5 sozinho tem `time_range` ≈ 17–19/12 (pouquíssimas
     zonas) → a costura cobre a amostra inteira (bigmap cobre
     2022→2029; diagonais_m5 14–16/12; minmap_m5 17–19/12).
   - **Parâmetros M5 = TENTATIVOS** (§2.1 do handoff Fase 2):
     `n_label 60 = 5h` (default do código = 40), `time-stop 96 = 8h`
     (backtest), `warmup` **850 → 2550 ajustado**: o warmup é em
     barras da série primária — 850 M5 = 3 dias **não** cobre o bias
     SMA210 do H1 (210 barras ≈ 8,75 dias = 2520 barras M5 + margem =
     2550; mesmo critério do `touch_audit --warmup 2550` da §5);
     850 M5 deixaria ~1,6k linhas com `h1_bias=0` (neutro) no meio do
     treino. Reavaliar depois do primeiro treino.
   - Saída do walker: `VisionMap/python/datasets/m5_topdown/`
     (dir próprio — não sobrescreve o `dataset_manifest.json` da raiz
     de `datasets/`).
   - Treino: `retrain`/`run_weekly_retrain` no dataset M5 novo → gate →
     backtest C M5 (`backtest_compare --m15 dataset/XAUUSD_M5.csv
     --symbol XAUUSDc …`) — **após** o walker.
   - **DST (§3.1): CORRIGIDO** em 2026-12-21 (one-shot
     `dst_fix_labels.py`: 60.429 rotulados −1h, OHLC+volume idênticos,
     scan pós-fix k=0, datasets regenerados 101034/33691/8430,
     suíte verde) — ver §3.1.
   - **Bias M5 (2026-12-21):** `feature_builder._map_h1_bias` deixou
     de usar `+15min` hardcoded → infere o passo do índice (mediana);
     teste novo `test_h1_bias_is_causal_on_m5_primary` (oráculo
     `open+5min`); M15 byte-idêntico (passo 15). Sem isso o walk M5
     teria lookahead do H1 nas barras `:45/:50/:55`.
9. Nada de commit sem pedido (§3 AGENTS). **Stage futuro:** `ref_levels.py`,
   `tests/test_zone_extractor.py`, `tests/test_trade_overlay.py`,
   `zones/zonemap_minmap_m5.json`,
   `dataset/XAUUSD_{M5,M15,H1}.csv`, este handoff, `dica.txt`,
   `Colaboradores/CEO/README.md`.

## 5. Ferramentas / comandos

```powershell
$py = '.\PythonAI\.venv\Scripts\python.exe'
# OCR: & "$env:TEMP\opencode\ocr2.ps1" -Path <img> -Scale 4 -X0 -X1 -Y0 -Y1
# extractor (CLI correta = -m):
& $py -m VisionMap.python.zone_extractor magic/Minmap_m5/m5.png --out VisionMap/python/zones/zonemap_minmap_m5.json
# audit:
& $py -m VisionMap.python.touch_audit --m15 dataset/XAUUSD_M5.csv --zonemap VisionMap/python/zones/zonemap_minmap_m5.json --since 2026-12-01 --warmup 2550 --out VisionMap/output/minmap_m5
# rebuild dos datasets a partir do raw:
cd PythonAI; & ..\PythonAI\.venv\Scripts\python.exe build_dataset.py --data-dir ..\Backtests\Data --out-dir ..\dataset
```

- Scripts descartáveis da medição/refresh (não versionados):
  `%TEMP%\opencode\mm5_probe.py`, `mm5_rows.py`, `mm5_timeaxis.py`,
  `mm5_overlap.py`, `mm5_full_cmp.py`, `mm5_append.py` + recortes `mm5_*.png`.
- Suíte: `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q`
  (baseline **359 passed** em 20/12 — até o ajuste de 10→7 dos testes).
- `read` de imagens em lote devolve imagem trocada → **1 arquivo por mensagem**.

## 6. Estado git no fim da sessão (2026-12-21, retomada «minha vez»)

**Mudado pela stream A (nada commitado — pedido pendente):**

- `VisionMap/python/ref_levels.py` — REF/TIME_ANCHORS/ROI/dispatch do minmap
  + `TIME_ANCHORS_MINMAP_M5_WALLCLOCK_ONLY` (correção 10→7 **verificada**;
  docstring atualizado de 10 p/ 7 âncoras).
- `VisionMap/python/tests/test_zone_extractor.py` — 4 testes novos
  (**dispatch 10→7 + span 33,5h→21,5h ajustados; suíte VERDE 359**).
- `VisionMap/python/tests/test_trade_overlay.py` — ver §7 (check do fim
  de dataset desatualizado pelo refresh §3).
- `VisionMap/python/zones/zonemap_minmap_m5.json` — **regenerado com as
  7 âncoras** (rate 1,0; time_range inalterado).
- `dataset/XAUUSD_{M5,M15,H1}.csv` — refresh §3.
- `Docs/status/HANDOFF-MINMAP-M5-20261220.md` (novo), `dica.txt`,
  `Colaboradores/CEO/README.md`.

**Intocados (sujo alheio):** `MQL5/**`, `Dashboard/**`, `Config/**`,
`magic/**`, `VisionMap/mapnew/`, `a.txt`, `ai.txt`, `_tmp_patch7.py`.

**Output regenerado:** `VisionMap/output/overlays/m5.overlay.png`,
`VisionMap/output/minmap_m5/` (touch_catalog.csv, touch_overlay.png,
diag_leg_study.csv).

## 7. ACHADO DA RETOMADA — teste do overlay quebrou com o refresh §3

`test_time_anchors_principal_resolvem_no_indice_m15`
(`tests/test_trade_overlay.py`) falhou com
`last_x = 1064,27 (fora de 800..870)` **não** por causa das âncoras do
minmap, mas porque o refresh do dataset (§3, +1.033 barras M15 até
12-20 23:00) estendeu o M15 para além da última vela da imagem do mapa
principal (x=840 = 12-15 04:45). O check `800 <= last_x <= 870` estava
acoplado ao "fim do dataset == fim das velas da imagem" — invariant que
o refresh removeu por design (decisão §3, reversível via git).

**Correção (estável):** substituído por pin da âncora px=839 ↔ última
vela da imagem:

```python
i_img_end = idx.get_loc(pd.Timestamp("2026-12-15 04:45"))
assert abs((fit.slope * i_img_end + fit.intercept) - 840.0) <= 2.0
```

- Protege contra typo no px da âncora (o check de slope so pegaria
  ~40px de desvio); âncoras dentro do índice + slope 0,60–0,70
  continuam como antes.
- Barras pós-12-15 caem na faixa futura do mapa; marcadores fora do
  ROI são pulados pelo `trade_overlay` (testado à parte).
- **Suíte: 359 passed** (baseline confirmada).
