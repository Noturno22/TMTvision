# HANDOFF — Mapas TV por pasta (`magic/tv_mapas`) → zonemap exato + overlays super ampliados

- **Data:** 2026-12-29. **4º STOP da data** (retomada «minha vez» 18:18 → diagnóstico por pixels/ASCII da conferência de `overview.png`/`pages/` contra `_chart.png` → usuário: «salve tudo detalhado e para! tudo(stop) vamos continuar depois em outro chat!!!», confirmado «sim» = **salvar-e-parar**; continuação em **outro chat**). Histórico de STOPs anteriores no §7.5/§2.1.
- **Stream:** A (CEO / sessão opencode). **Nada commitado por esta sessão** (regra: commit só com pedido explícito). `sync.ps1` NÃO rodado no STOP (ordem de parar + outra sessão CEO ativa no `dica.txt` — análise D55/score/HFT).
- **Estado do trabalho:** **CONVERSOR EXISTENTE TEM BUGS DE RENDERIZAÇÃO E JANELA DIAGNOSTICADOS NA §8 — NÃO CORRIGIDOS AINDA NESTA JANELA** (nenhum código de produção/teste foi editado após a §7; `tv_drawings_to_zonemap.py` e `test_tv_drawings_to_zonemap.py` seguem untracked como na §7, última suíte completa conhecida = **500 passed** antes desta janela). Bugs provados: (1) D e retângulo são desenhados em posição X errada em `_render_slice` (`x_map` aplicado sobre pixel já convertido) → **0 px de D e 0 px de Z** em páginas/overview; (2) `roi`/páginas cobrem os 50.004 M15 do CSV (2 anos) gerando **1.541 toques (80% antes de `2026-11-01`, look-ahead de H)** e 36 páginas (V vermelha só na página 35); `overview` cobre ~4 meses (25/08→29/12); (3) extrapolação futura usa tempo de parede × `alpha=7.65` e `_pos_to_iso` clampa em `bars.index[-1]` (5 V futuros com `time` idêntico `2026-12-29T17:00Z` e posições X ~23 dias fora da data desenhada); (4) `price_scale` `3288..4947` achatado por endpoints de D em `3427/4700` e `point_prices` (velas espremidas). **Leia a §8 inteira antes de editar — tem números de linha exatos, calibração Y do TV com erro 0,09 px, explicação de por que V vermelha/H vermelha/rect/texto não aparecem no `_chart.png`, relógios (`tz_offset=+60`), causas do `dp=4` e plano exato de fix + testes.** **LEIA TAMBÉM A §8.9 (verificação final em JSON/PNGs reais, sem MT5 — prevalece sobre estimativas anteriores):** crava `barSpacing=496/108=4,592593 px/H2` e `x_299=863,46` (V vermelha `k=26` fica em `x=-389 px` fora da tela do TV; recorte visível do `_chart.png` começa em `k≈123` ≈ `07/12`, embora `raw["bars"]`/`timeScale._points` vá de `23/11` a `29/12`); decodifica a regra exata de `point.index` (12/12 in-range=`k`, 18/18 pre=`u` de parede, 15/15 post=`299+parede/2h`; `point.interval` inconsistente); corrige a geometria das 14 D (leque simétrico nos 2 polos da V vermelha `~3427,51` e `~4700,61` em `pos=47911`: 4 D esquerdas, 4 D direitas, 6 D longas → **10 D ativas** em qualquer instante interno da janela, não 14 em toda a janela); prova por pixels/matemática onde V vermelha está (`page_035` `x=3090..3094`) e por que D/rect têm 0 px (armadilhas de contagem `(0,0,0)` de H/V pretas e `(69,54,242)` da H vermelha `4064,91`); alerta de segurança: 3 `*_state.json` com cookies já rastreados no git (nunca commitar novos `*_state.json`).**

---

## 2.1 VALIDAÇÃO AO VIVO (2026-12-29, retomada «minha vez») — evidências novas

1. **Captura real OK:** `.\VisionMap\study\Tradingview\tv.ps1 -Tag teste_bigmap -OutDir magic\tv_mapas\teste_bigmap` → exit 0. Chrome CDP abriu sozinho (porta 9222 estava fechada; perfil `%LOCALAPPDATA%\Quan5TV\cdp_profile` já logado, **sem NEED_LOGIN**). Saídas em `magic/tv_mapas/teste_bigmap/tv_20261229_161603_teste_bigmap_*` (`drawings.json` `ok=true`, 48 desenhos 18H/14D/14V/1rect/1text, `symbol=XAUUSDm`, `interval=120`, `captured_page_url=https://my.exness.com/webtrading/`, `chart.png`/`full.png`/`page.txt`/`state.json`). **Kit comprovado ao vivo — sintaxe não bastava.**
2. **`extractBars` FUNCIONOU:** `bars=300`, `bar_src=timeScale._points`, `index` 0..299 **ordinal no timeScale visível**, `time_utc` monotônico `2026-11-23T10:00:00Z` → `2026-12-29T14:00:00Z`, steps 293×7200 s + **gaps reais** (break diário 14400 s; fds 180000/187200/273600 s) = barras H2 de trading de verdade.
3. **`point.index` NÃO serve para mapear (pior que o shift único do §2):** no MESMO JSON os pontos têm deslocamentos **múltiplos** `delta_bars ∈ {0, 74, 135}` contra `b0 + index*7200` (pontos antigos `delta=0`; grupo 15/12 `delta=74`; grupo 120 futuros `delta=135`) — o histórico carregado na hora do desenho difere **por grupo de desenho**. **Solução fechada: TODO ponto é mapeado por `point.time_utc` (+ tz) via `_bar_position`; `point.index` só como diagnóstico em `meta.json`.** Pontos `interval:"1D"/"240"` trazem `time_utc` na abertura coarse (00:00Z) — tratar como início da barra H2 correspondente; nunca confiar no index deles.
4. **`tz_offset = +60 min` (TV UTC × CSV MT5 UTC+1):** busca `delta_min ∈ [-840, +840]` passo 15 casando `int(t_tv + delta*60)` exatamente no índice do CSV → **233/300 barras** com `+60` (2º lugar só 232 = ruído). CSV `dataset/XAUUSD_M15.csv` = 33.691 barras `2025-07-18 04:45` → **`2026-12-20 23:00`** (acaba antes das capturas 21–29/dez → lote real precisa `--since` adequado ou `--mt5`). **Armadilha confirmada:** índice do pandas está em **`datetime64[us]`** — `asi8 // 10**6` para epoch, não `10**9`.
5. **Fit `u_tv → pos_csv` medido ao vivo:** `alpha=7.6523` (≠ 8.0 = 120/15), `beta=31915.55`, **`max_resid=3.54` barras** em 233 overlaps — agenda TV × CSV diverge (sessão/break). **Decisão de design que AMENDA o §4.2.4:** dentro do range do CSV mapear por **timestamp exato** (`_bar_position(t_tv + delta)` — exato inclusive atravessando fim de semana); fit linear (`alpha`/`beta`) fica **só para extrapolar fora do CSV** (pontos futuros fev/2027 e passado ago/2026), reportando `max_resid_bars` em `meta.json`.
6. **Contrato relido linha a linha nesta janela (não redescobrir):** `ZoneMapSource` (`validation.passed`, `price_scale.a/b/step`, `time_anchors` + `time_anchors_bar_shift:0` → `_xfit`, `roi` sobrescreve `t0/t1`, `_diagonal_zone` domínio = segmento desenhado, `angle_deg<0` = preço sobe, `ratio:None` + `ratio_estimated:True`); `touch_audit` (`_bar_position` fracionário no índice, `fit_x_by_bar`, `iter_touches(kinds=D/H)`, `write_catalog` → `touch_catalog.csv`, `touch_point`/`DIRECAO_COLORS` p/ marcadores); `zone_extractor` (`_chart_center(diagonals, verticals, roi)`, `add_nodes` + regravar `node.time` por índice e `node.price` em precisão cheia); schema alvo = `zones/zonemap_ref.json` (âncoras `[px, iso]`, `verticals.time` iso `Z`, `nodes` com `lines`/`kinds`); `zone_walker._load_ohlcv` / `_fetch_mt5(symbol, timeframe, count)` opt-in; `build_source(path, bars_df)`.

---

## 1. O que o usuário quer (decisões da conversa)

1. Pergunta inicial: «nosso visionmap funciona melhor com mapas super ampliados» / «acho que teremos que montar em um editor de imagem» / «e com tv screenshot?».
2. Conclusão aceita pelo usuário: **não montar/costurar pixels em editor de imagem** (zoom não-uniforme, juntas e compressão quebram escala de tempo linear, `pixel_slope`/Gann e tolerâncias fixas em px do `zone_extractor`). Desenhar no próprio TradingView e capturar pelo **nosso script CDP** (`VisionMap/study/Tradingview/tv.ps1`), que já lê as coordenadas **exatas** dos desenhos do model interno do TV (`price` + `time_utc` + `index`), sem depender de pixel/OCR.
3. Fluxo escolhido pelo usuário (literal): **«sim essa pasta vai receber capturas feitas pelo script magic/tv_mapas/ para cada mapa!»**
   - Interpretação implementada no desenho: `magic/tv_mapas/` recebe capturas feitas por `tv.ps1`, **1 mapa por captura** (suportar tanto subpasta por mapa `magic/tv_mapas/<mapa>/` quanto arquivos soltos com `-Tag <mapa>` — o lote Python agrupa por subpasta e/ou por `<tag>` do prefixo `tv_<stamp>_<tag>_drawings.json`).

## 2. Achados de código (evidências — não redescobrir)

- **Extrator por pixel (`zone_extractor.py` / `axis_calibration.py`):**
  - Sem resize; tolerâncias fixas em pixels (`ExtractConfig` em `axis_calibration.py:36-61`: `hough_threshold=40`, `hough_min_len=60`, `hough_max_gap=20`, `merge_perp_tol=6.0`, `merge_gap=40.0`, `zone_min_area=400`; `line_quality` em `zone_extractor.py:133-169` com fundo `-8..-3`/`4..8` e linha `±1px`).
  - Calibração **não tem OCR no runtime**: `ref_levels.py` é transcrita à mão por mapa (`REF_LEVELS`, `TIME_ANCHORS`, `ROI_OVERRIDES`, dispatch por substring no nome do arquivo — sem match cai silenciosamente no mapa principal, `ref_levels.py:472-478`). `validation.passed` exige `match_rate >= 0.7` (`zone_extractor.py:562`).
  - Imagem serve só para **calibrar** a linha; toque/reação são medidos no OHLC (`touch_audit.py`, `ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md`).
  - Costura que já existe no repo (`MultiZoneSource`, `zone_sources.py:366`) costura **zonemaps JSON por janela de tempo**, NÃO pixels.
- **Kit CDP (`VisionMap/study/Tradingview/`):** já extrai `_drawings.json` do `chartWidget._modelWV._value` via `orderedDataSources()`/`_points` (todos `LineTool*`) + `_chart.png` (limitado ao viewport, ~1366×637). Exemplo real (`tv_20261228_233426_coldstart_drawings.json`): `symbol=XAUUSDm`, `interval="120"` (H2), **48 desenhos**: 18 `LineToolHorzLine`, 14 `LineToolTrendLine`, 14 `LineToolVertLine`, 1 `LineToolRectangle`, 1 `LineToolText`.
  - Pegadinha confirmada nos JSONs reais: `point.index` desloca com histórico carregado (barras 199/997/1795 no run do `dica.txt:821` vs 1259/2057/2855 no coldstart — diferença constante **1060**, espaçamento **798** barras mantido).
  - Segunda pegadinha: `points[].interval` pode ser `"1D"` ou `"240"` em gráfico `"120"`; `point.time_utc` vem do `p.time` daquele intervalo (ex.: ponto com `interval:"1D"` deu `2026-08-25T00:00:00Z` onde a barra H2 era `01:00`). Por isso **não confiar cegamente em `point.time_utc` nem em `point.index` cru**: usar o dump `bars` (índice do model → `time_utc` da série principal) com auto-verificação.
  - Antes das minhas edições, **0 arquivos `.py` liam `_drawings.json`**.
- **Contrato `visionmap.zonemap.v1` consumido por `ZoneMapSource` / `touch_audit` (lido linha a linha):**
  - `ZoneMapSource(zm_dict_ou_path, bar_times_index, name=...)` (`zone_sources.py:76`): usa `validation.passed` (`:83`), `price_scale.a/b` (`:94-95`, `price = a*y + b`) e `price_scale.step` (`:93`, vira `Zone.step`), `horizontals[].price` (`:141-145`, linha vale no mapa inteiro ativo), `diagonals[].from.x/y, to.x/y, id, angle_deg, ratio` (`:249-260`), `nodes[].price/time` (`:162-167`), `verticals`/`zones` **não** entram em `zones_at` (são só desenho/metadados para `ZoneMapSource`).
  - `roi.x0`/`roi.x1` sobrescrevem `self.t0`/`self.t1` quando `_xfit` (de `time_anchors`) existe (`zone_sources.py:134-138`): `t0 = x_to_ts(roi.x0)`, `t1 = x_to_ts(roi.x1)`. Logo, se `roi.x0` corresponder à barra 0 do CSV e `roi.x1` à barra `n-1`, o mapa fica ativo no CSV inteiro e **cada diagonal é recortada pelo próprio segmento desenhado** (`_diagonal_zone` `lo/hi` em ns, `zones_at` filtra `t_lo <= t <= t_hi`, `:325-330`).
  - `_build_diagonals` exige `_has_time` (`time_scale` com `start/end/x_left/x_right`, `x_right != x_left`) além de `price_scale.a` (`zone_sources.py:247`). Então preencher `time_scale` e `time_range` **mesmo usando `time_anchors`**.
  - Com `time_anchors` (≥2 âncoras cobertas pelo índice), `_xfit = fit_x_by_bar(anchors, bar_times, bar_shift)` (`:129-133,175-191`). `time_anchors_bar_shift` **0** explícito evita fallback em `map_bar_shift(source)` (`zone_sources.py:130-132`, `touch_audit.py:568-574` — `touch_audit` também usa `zm["time_anchors"]` quando presente, não `ref_levels`).
  - No modo `_xfit`, `_diagonal_zone` calcula preço linear no **índice de barra** (`zone_sources.py:284-291`):
    `m = (p1-p0)*s/(x2-x1)`, `b = p0 + (p1-p0)*(c-x1)/(x2-x1)`, `preco(idx) = m*idx + b`, com domínio `[lo, hi]` vindo de `_x_to_ns(x1/x2)` → `_pos_to_ns(pos)` que **apara `pos` em `[0, n-1]`** (`:201-207`).
    Consequência prática: para linha que começa dentro do CSV e projeta para o futuro (ex.: fev/2027, depois do fim do CSV), `hi` vira o timestamp da última barra do CSV → todas as barras do CSV até a última entram no domínio e o preço `m*idx+b` continua **exato**. Caso degenerado sem impacto real: segmento 100% fora do CSV (só bateria na 1ª ou na última barra).
  - `angle_deg`: convenção `<0` = preço sobe (`Zone` docstring `zone_sources.py:47-50`; `touch_audit.py:330-331` `price_rising = ang < 0`). Com `from.x < to.x` e `y` crescendo para baixo: `angle_deg = degrees(atan2(y2-y1, x2-x1))`.
  - `ratio` (Gann): no canvas sintético depende da proporção artificial px/preço×px/barra → **usar `ratio: None`, `ratio_estimated: True`** (não inventar razão Gann); `iter_touches` trata `None` (`touch_audit.py:332-333`). Guardar slope real (`price_per_bar`) em campo extra/metadados se útil.
  - `add_nodes` (`zone_extractor.py:691-776`): usa interseções de segmentos H/V/D com dedup 4px, mas `_time(x)` usa `time_scale` **wall-clock linear** (`:732-737`), que deriva nos fins de semana e afetaria causalidade de `node_prices_at` (`zone_sources.py:360-361`). Solução: chamar `add_nodes(out)` e **regravar `node["time"]` pelo índice de barra** (`pos = (pixel_x - x_intercept)/px_per_bar` → timestamp interpolado em `bar_times`), filtrando nós fora de `roi`, e ajustar `node["price"] = a*pixel_y + b` com precisão cheia.
  - `touch_audit.iter_touches(m15, source, kinds=("diagonal","horizontal"))` (`touch_audit.py:204`) devolve linhas com `wick_bar`, `label` (REJECT/BREAK/NONE), `direcao` (`buy`/`sell`/`none`), `reaction_atr`, `angle_deg`, `price_rising`, etc. `bar_index` nas linhas é **posição no DataFrame `m15` passado** → usar o **mesmo DataFrame `bars`** em `ZoneMapSource`, `fit_x_by_bar`, `iter_touches` e renderização das páginas (ou fatiar uma única vez antes de tudo).
- **CSVs locais (`dataset/`):** existem só `XAUUSD_M5.csv` (até 2026-12-21 13:05), `XAUUSD_M15.csv` (33.691 barras, 2025-07-18 04:45 → **2026-12-20 23:00** — **não cobre 21–29/dez!**) e `XAUUSD_H1.csv` (até 20/12 23:00). Colunas `['Unnamed: 0', 'open', 'high', 'low', 'close', 'volume']`, timestamps naive (relógio MT5).
  - Helper já existente para barras frescas direto do MT5: `VisionMap/python/zone_walker.py:222` `_fetch_mt5(symbol, timeframe, count)` (`MetaTrader5` `copy_rates_from_pos`, retorna df naive OHLCV). Usar só como opção opt-in (`--mt5`, ex. `--mt5-count 30000`) — nunca por padrão em testes.
- **Ambiente/estado na hora do STOP:**
  - Chrome CDP **porta 9222 FECHADA** na hora da checagem (`CDP_CLOSED`) — não abri Chrome nem rodei captura ao vivo.
  - API `:8000` pode estar viva (invariante de sessões anteriores: **não matar** uvicorn da API).
  - Outra sessão CEO rodou commits durante esta sessão: `6ca0d48` («Acumulado Fases 1-5 + B+C + kit CDP» — suites VisionMap 490 passed, PythonAI 379 passed/1 skip) e `a8aa1a3` (README CEO). Meus edits em `tv.js`/`tv.ps1` estão **não commitados por cima de `6ca0d48`**. As pendências antigas do README CEO sobre `r1_entry_study --candidates` «não testado» foram superadas por esse acumulado Fases 1–5 (`direction_model.py`, `exit_table_model.py` etc. já commitados em `6ca0d48`).

---

## 3. O que JÁ foi alterado nesta sessão (não commitado)

1. **`VisionMap/study/Tradingview/tv.ps1`** (editado):
   - Novos parâmetros `-OutDir` (resolve caminho relativo/absoluto via `GetUnresolvedProviderPathFromPSPath`, cria pasta com `New-Item -Force`; default continua `$here` = compatível) e `-PageMatch` (repassado como 5º arg ao `node tv.js`).
   - Chama `node tv.js $outDirFull $prefix $Url $PageMatch` (inclusive no retry de exit 1). Mensagem final mostra `$outDirFull`. Tratado exit `6` (`-PageMatch` não achou aba).
   - **Verificação feita:** `[System.Management.Automation.Language.Parser]::ParseFile(...)` → 0 erros (`TV_PS1_SYNTAX_OK`). **Não executado.**
2. **`VisionMap/study/Tradingview/tv.js`** (editado):
   - Lê `PAGE_MATCH = process.argv[5] || ''`; `fs.mkdirSync(OUT_DIR, { recursive: true })`.
   - Seleção de aba: candidatas = páginas cujo URL casa `/my\.exness\.com|tradingview\.com/`. Se `PAGE_MATCH`: exige URL contendo o trecho; se não achar, loga `ERR_PAGE_MATCH` e sai com `process.exitCode = 6` **antes** de abrir/navegar aba (sem surpresa). Sem `PAGE_MATCH`: prefere a aba com `document.visibilityState === 'visible'` (a que o usuário está olhando), senão `cands[0]`; só cria aba nova com `goto(URL)` se não houver nenhuma candidata.
   - `DUMP_DRAWINGS` ampliado:
     - `bars: [{index, time_utc}]` + `bar_time_source` via `extractBars(m)` com várias estratégias defensivas: `m.timeScale()._points`, `m.timeScale().points()`, `m._timeScale._points`, `m.mainSeries().bars()`, `m.mainSeries()._bars`, `m.mainSeries().data()`; normaliza arrays, `obj._items`, `obj._bars` e objetos com `size()`/`valueAt(i)` (base via `firstIndex()`/`start()` quando existir); `toIso` trata segundos vs ms (`>1e11`); `readBar` tenta `.time`, `.value[0]` e `.timestamp`, e usa `it.index` quando numérico (senão posição).
     - Em `LineToolText`, grava também `item.text = g('text')`.
     - Mantém formato anterior de `drawings[]` (`id`, `tool`, `visible`, `color`, `linewidth`, `linestyle`, `points` com `index`/`price`/`time_utc`/`interval`).
   - Após `evaluate`, grava `drawings.captured_page_url = page.url()`; log final mostra `bars=<n> bar_src=<fonte>` e `PAGE: <url>`.
   - **Verificação feita:** `node --check tv.js` → OK (`TV_JS_SYNTAX_OK`). **Não executado contra TV real — `extractBars` e seus `index` precisam de validação ao vivo (§5 passo 2).**
3. **`VisionMap/study/Tradingview/README.md`** (editado): documentados `-OutDir`, `-PageMatch` (exit 6), escolha por aba visível, novos campos (`bars`, `bar_time_source`, `captured_page_url`, `text`), pegadinha `point.index`/`point.interval` e aviso de «sintaxe validada, ainda não rodado ao vivo» + ponteiro para este handoff.
4. **`dica.txt`**: anexadas linhas `STREAM A` (início, análise) e aviso `TREINO/DEV` antes de mexer nos arquivos. Vai entrar também o registro de STOP.
5. **NÃO criados ainda:** `VisionMap/python/tv_drawings_to_zonemap.py`, `VisionMap/python/tests/test_tv_drawings_to_zonemap.py`, pasta `magic/tv_mapas/`, nenhum artefato de overlay novo. Suíte pytest **não rodada** nesta sessão (mudanças até aqui foram só JS/PS1/MD).

---

## 4. Especificação do conversor a implementar (design fechado nesta sessão)

Arquivo novo: **`VisionMap/python/tv_drawings_to_zonemap.py`** (imports no padrão do repo — ver `touch_audit.py:60-75` para `sys.path` `_ROOT` e `_load_ohlcv` de `zone_walker`).

### 4.1 CLI e varredura da pasta
- CLI (`python -m VisionMap.python.tv_drawings_to_zonemap`):
  - `--root` default `magic/tv_mapas`.
  - `--csv` default `dataset/XAUUSD_M15.csv` (ou auto por `symbol` quando `--csv` não informado: `XAUUSD*`→`dataset/XAUUSD_M15.csv`; outro símbolo sem CSV correspondente → erro claro pedindo `--csv`).
  - `--since` (YYYY-MM-DD, opcional — filtra `bars` antes de tudo; útil porque o CSV M15 local acaba em 20/12/2026 e tem 33k barras), `--until` opcional.
  - `--mt5` (flag opt-in: busca barras frescas via `_fetch_mt5` de `zone_walker.py`, `--mt5-count` default 50000; merge/dedup por índice com CSV se desejado — documentar se substitui ou faz merge).
  - `--px-per-bar` default `4.0` (px por barra do CSV no espaço global do zonemap), `--include-hidden` (default: ignora desenhos com `visible is False`), `--no-touches`, `--all` (default: última captura por mapa; com `--all`, processa todas as capturas).
- Agrupamento (cobre as 2 convenções):
  - Cada subpasta imediata de `--root` contendo `*_drawings.json` = 1 mapa (nome do mapa = nome da subpasta; ignora subpasta `zonemaps`/saídas próprias).
  - Arquivos `*_drawings.json` soltos direto em `--root`: extrair `<tag>` do stem via regex `^tv_\d{8}_\d{6}(?:_(.+))?$` (sem tag → usar stem ou `mapa`); agrupar por `<tag>`. Se já existe subpasta de mesmo nome, manter separado por origem ou consolidar documentando a regra (simples: agrupar por chave `subpasta:<nome>` ou `tag:<tag>`; nome de saída legível). Default processa **a captura mais recente** de cada grupo (ordenar por timestamp do nome `tv_yyyymmdd_hhmmss` ou `mtime`), `--all` processa todas.
  - Saídas por captura na **mesma pasta do mapa** (em subpasta `zonemap/` para não poluir junto dos PNGs crus — ou prefixo do capture; escolher `<pasta_do_mapa>/zonemap/<capture_stem>/` contendo):
    - `zonemap.json` (`visionmap.zonemap.v1`, pronto para `build_source`/`touch_audit`/API),
    - `touch_catalog.csv` (via `iter_touches` + `write_catalog` — ou gravar com nome fixo na pasta, usar `write_catalog` e renomear/copiar para `touch_catalog.csv` da pasta de saída),
    - `overview.png` (visão inteira do mapa numa imagem legível, ≤ ~8000px largura),
    - `pages/page_001.png`, `page_002.png`… (super ampliado nativo em fatias contíguas de barras, largura ≤ ~6000px por página com ~5% overlap e faixa de preço/tempo escrita na margem),
    - `meta.json` (resumo: contagens por tool, ignorados invisíveis/sem pontos, alinhamento de fuso `tz_offset_min`/`matched_bars`, `alpha`/`beta`/`max_resid_bars`, range CSV usado, nº de toques D/H, lista de páginas com intervalo de barras/timestamps).

### 4.2 Mapeamento ponto TV → posição no índice de barras (`pos`) — parte crítica
1. **Tabela de barras TV:** do campo `bars` (`[{index, time_utc}]`) do `_drawings.json`. Ordenar por `time_utc` (epoch segundos UTC `t_tv`); guardar arrays ordenados `idx_arr` e `t_arr` (verificar monotonicidade crescente de `t_arr`).
2. **Resolver deslocamento de índice (`bar_times` pode vir com posição 0..N-1 em vez do `index` do model):**
   - Auto-checar contra pontos `LineToolTrendLine`/`LineToolVertLine` que tenham **ambos** `index` e `time_utc`: para candidatos de shift `s` (ex.: `0` e diferenças `round(point.index - pos_tv)` de até ~30 pontos), contar quantos pontos têm `bar_times` com chave `point.index - s` e `|t(key) - epoch(point.time_utc)| <= interval_sec` (`interval` min * 60; `interval="120"` → 7200s).
   - Escolher `s` com mais matches (exigir `matches >= max(2, 0.5*n_pontos_testaveis)` quando houver pontos testáveis); aplicar `u_idx = point.index - s` para consultar `bars`. Reportar `index_shift` e `matched` em `meta.json`. Se `bars` vier vazio (`bar_time_source` null), cair no fallback 4.2.5 (só `time_utc` dos pontos).
3. **Alinhamento de fuso TV↔CSV (`tz_offset`):** os timestamps `t_tv` do model TV podem estar em UTC enquanto o CSV MT5 está em horário de servidor (ex.: UTC+2/+3), ou vice-versa. Buscar `delta_min` inteiro em `range(-14*60, 14*60+1, step_min)` (`step_min` = passo do CSV, ex. 15) que maximiza o nº de barras `t_tv + delta_min*60` presentes exatamente no índice de `bars` CSV (`DatetimeIndex`, converter CSV para segundos epoch naive-equivalente via `index.asi8` tratando unidade ns/us!). Critério de aceite: `matched >= 20` e `matched >= 0.2 * min(len(t_arr), len(bars))` (ou fração do overlap esperado) — senão **levantar `ValueError` claro** (fail-closed, nunca mapear torto em silêncio). Reportar `tz_offset_min` e `matched_bars`.
4. **Posição contínua em espaço de barras (`u_tv` → `pos_csv`) — exata em fins de semana e no futuro:**
   - Construir `u_tv` = posição fracionária (índice ordinal 0..M-1 na série `bars` do TV, NÃO timestamp linear) do ponto: usar `u_idx` para achar posição ordinal exata na tabela de barras quando `index` existe na tabela (mais preciso que interpolar por tempo dentro da barra quando intervalos diferem!); se `u_idx` não estiver na tabela, interpolar por `searchsorted` nos tempos ajustados `t_arr + delta_sec` (interpolando linearmente entre barras vizinhas e extrapolando nas pontas por `step_tv_sec = interval_min*60`).
     - Simplificação ainda mais robusta: **mapear pelo tempo do ponto corrigido para o instante da barra TV**: dado `point`, se `u_idx` existe em `bars`, usar diretamente `u_tv = posição ordinal de u_idx na tabela ordenada` (exato!). Para pontos sem `u_idx` válido (raro), usar posição ordinal interpolada pelo tempo corrigido `t_alvo = (t_ponto_utc + tz_offset) - t_inicio_barra_tv...` — melhor: interpolar na curva monótona `(t_arr_utc + delta_sec, ordinal_tv)` com extrapolação por `step_tv_sec` nas pontas.
   - Relação linear `pos_csv = alpha * u_tv + beta` ajustada por `numpy.polyfit` (mínimos quadrados) sobre as barras TV cuja `t_alvo = t_arr[i] + delta_sec` caem dentro do índice de `bars` CSV (`_bar_position(t_alvo, bars.index)` de `touch_audit.py:121` dá a posição fracionária exata em barra CSV!). Ambos os eixos (`u_tv` e `pos_csv`) contam **barras de negociação** (pulam fins de semana igualmente), então a relação é **linear inclusive através de fins de semana** e vale para **projeções futuras fora do fim do CSV** (ex.: fev/2027)! `alpha` esperado ≈ `interval_min_tv / step_min_csv` (ex.: `120/15 = 8.0`).
   - Registrar `max_resid_bars = max|pos_csv - (alpha*u_tv + beta)|` (esperado pequeno, <1 barra para H2→M15 com pequenas diferenças de sessão; reportar em `meta.json` e `validation`).
   - Fallback **sem `bars`** (`bars` vazio): para cada ponto com `time_utc`, `t_corr = epoch(p.time_utc) + delta_sec` com o mesmo `delta_min` detectado a partir dos próprios `t` dos pontos (casando contra timestamps do CSV com janela de tolerância de meio passo); `pos_csv` via posição fracionária no CSV e, fora do range do CSV, extrapolação por passo em barra — reportar `mapping_mode="point_time_fallback"` em `meta.json` (menos exato p/ pontos `interval:"1D"` — avisar em `meta.warnings`).
5. **Conversão `pos_csv` → pixel do zonemap (global canvas):**
   - `x(pos) = PAD_X + pos * px_per_bar` (linear em `pos_csv` por construção — `PAD_X` ex.: `80`).
   - `roi = {"x0": x(0), "y0": PAD_TOP, "x1": x(n-1), "y1": H - PAD_BOTTOM}` → `roi.x0` mapeia para barra 0 e `roi.x1` para barra `n-1` → `ZoneMapSource.t0/t1` cobrem todo `bars` (ver §2). `image_size = {"w": ceil(x(n-1)) + PAD_RIGHT, "h": H}` (`w` pode ser grande no JSON — é só número; as páginas PNG são renderizadas em fatias separadas!).
   - `price_scale`: `a = -span_price / inner_height` (negativo, `y` para baixo), `b = p_max - a*y_top` calculado com **precisão cheia** (não arredondar `a` a 6 casas como faz `zone_extractor` — usar float direto e `pixel_y = (price - b)/a`); `min = price em y1` (`y_bottom`), `max = price em y0` (`y_top`), `y_top = roi.y0`, `y_bottom = roi.y1`. `step`: se ≥2 horizontais visíveis, menor diferença positiva entre preços H ordenados (`round(..., 4)`), senão `round(2*ATR14_medio, 2)` com piso `0.01` (`Zone.step` alimenta filtros `dist_step`).
     - Range de preço do canvas: usar min/max de preços H, preços de pontos D/V, e OHLC das barras dentro das posições cobertas pelos desenhos (ou todo `bars` — escolher união de preços dos desenhos ±10% margem, incluindo faixa de `bars` dentro do domínio desenhado para não achatar velas), garantindo que todas as H/D caibam com folga.
   - `time_anchors`: 12 posições igualmente espaçadas `pos_k` inteiras em `[0, n-1]` (`np.linspace(0, n-1, 12).round().astype(int)` únicos): `[[float(x(k)), str(bars.index[k])], ...]` (timestamp naive `str(Timestamp)` → `_bar_position` devolve posição inteira `k` exata!). `"time_anchors_bar_shift": 0`. Assim `fit_x_by_bar` recupera `slope = px_per_bar`, `intercept = PAD_X` com `max_resid ≈ 0` (verificar em teste `fit.max_resid < 1e-6` e `n_anchors >= 2`).
   - `time_scale`/`time_range` (necessários para `_has_time` e fallback): `start = str(bars.index[0])`, `end = str(bars.index[-1])`, `x_left = x(0)`, `x_right = x(n-1)`, `step_px = px_per_bar * step_min_csv/...` (ou `None`), `time_range = {"start": ..., "end": ...}` (mesmo formato ISO/string consistente do repo — usar ISO com `Z` só se naive convertido direto `+00:00`→`Z` como `zone_extractor`, pois `_naive_ts` remove tz **sem converter**!).
     - ATENÇÃO fuso: `zone_extractor` emite ISO `...Z` a partir de timestamps naive tratados como UTC (`_naive_ts` tira `tzinfo` sem converter → preserva dígitos do relógio MT5). Fazer igual: formatar `bars.index[...]` naive e anexar `"Z"` (ou `isoformat` naive sem tz — ambos funcionam com `_naive_ts` e `_bar_position`).

### 4.3 Conversão dos desenhos
Filtrar `visible is False` salvo `--include-hidden` (registrar contagem `skipped_hidden`). `id` único por prefixo/índice (`H0..`, `D0..`, `V0..`, `Z0..`); opcional preservar id TV curto no campo extra `tv_id`/`tv_tool` (não usar caracteres estranhos no `id` principal).
- `LineToolHorzLine` (`points[0].price` numérico): `horizontals` com `{"id", "price": float(p), "pixel_y": (p-b)/a, "support_px": int(roi_width), "confidence": 1.0}`.
- `LineToolTrendLine` (e `LineToolRay`/`LineToolExtendedLine` com ≥2 pontos — registrar `tv_tool`; domínio = segmento entre os 2 pontos): ordenar pontos por `pos_csv` crescente (`x1 <= x2`; se `x1 == x2` mesma barra → tratar como horizontal? Não: `_diagonal_zone` trata `abs(t1-t0)<1e-9` devolvendo `p0` constante — ok, manter), `from={"x": x(p0_pos), "y": y(p0_price)}`, `to={"x": ..., "y": ...}`, `angle_deg = round(degrees(atan2(y2-y1, x2-x1)), 2)`, `ratio=None`, `ratio_estimated=True`, `anchor="tv_drawings"`, `support_px=None`/`pixel`, `confidence=1.0`.
  - Para **renderizar no overlay sem extrapolar infinito**: desenhar o segmento apenas entre `from` e `to` (coerente com domínio do `ZoneMapSource`).
- `LineToolVertLine` (`pixel_x = x(pos_csv)` do ponto): `verticals` com `{"id", "time": iso_naive_Z_do_pos, "pixel_x": x, "support_px": roi_height, "confidence": 1.0}` + desenhar linha vertical (cor do TV `color` se parseável de `rgba(...)`, senão vermelho/cinza — as verticais vermelhas do estudo clockmagic são importantes visualmente! Converter `rgba(r, g, b, a)` do TV para BGR OpenCV `(b, g, r)` — preservar a cor real desenhada pelo usuário!).
- `LineToolRectangle` (2 pontos `(price, pos)`): `zones` com `{"id", "kind": "time_band", "x1": min(xa,xb), "x2": max(xa,xb), "time_start": ..., "time_end": ..., "price_top": max(p1,p2), "price_bottom": min(p1,p2), "color": color_tv}` + desenhar retângulo (borda + fill translúcido leve via blend para não cobrir velas).
- `LineToolText`: guardar em `meta`/`annotations` e desenhar texto no overlay em `(x(pos), y(price))` (`item.text`).
- `validation` do JSON: `{"ref_levels_matched": 0, "ref_levels_total": 0, "match_rate": 1.0, "passed": True, "discarded_candidates": 0, "source_kind": "tv_drawings_exact"}` — **`passed: True` é obrigatório** senão `ZoneMapSource.active()` devolve False (`zone_sources.py:83,313-314`). `source` no JSON: string com caminho/nome único (ex.: nome do arquivo JSON ou `tv:<mapa>:<capture>` — sem colidir com needles de `ref_levels` porque `time_anchors` e `time_anchors_bar_shift` estão no próprio JSON).
- `nodes`: `add_nodes(out)` de `zone_extractor` + pós-processar `time` (posição de barra exata) e `price` (precisão cheia), filtrando fora de `roi` (ver §2).
- `chart_center`: opcional (ex.: média dos pontos médios das diagonais `{x, y}` como em `_chart_center` do `zone_extractor` — checar formato em `zone_extractor.py` antes de preencher, ou `None`/omitir se consumidores tolerarem — verificar com grep `chart_center`).

### 4.4 Toques e overlays
- Toques: `source = ZoneMapSource(out, bars.index, name=map_name)` (ou `build_source(caminho_json, bars)` para já validar leitura do arquivo salvo — **melhor: salvar JSON e carregar via `build_source(path, bars)` no teste/end-to-end**, provando que o arquivo em disco funciona). `rows = iter_touches(bars, source, kinds=("diagonal", "horizontal"))`. Gravar CSV com `write_catalog(rows, out_dir)` (escreve `touch_catalog.csv` com colunas `AUDIT_COLUMNS`).
- Overlays (renderização própria em `cv2`, sem depender de `render_overlay` de imagem TV):
  - Fundo branco/claro (ou escuro tipo TV — branco/claro facilita leitura de velas verdes/vermelhas e linhas pretas do usuário). Desenhar **velas reais de `bars`** na fatia de barras `[b0, b1)` mapeadas por `x(pos) - offset_pagina` e `y(price)`; grade leve opcional; retângulos (translúcidos), horizontais, diagonais, verticais (cores originais do TV convertidas de `rgba()` → BGR) e textos.
  - Marcadores de toque reutilizando as MESMAS convenções visuais de `render_touch_overlay` (`touch_audit.py:429-483`): cor por `direcao` (`buy` verde BGR `(0,200,0)`, `sell` vermelho `(0,0,255)`, `none` cinza), forma por `label` (REJECT cheio, BREAK X, NONE vazado) na **ponta do wick** (`wick_bar`, `wick_price`), filtrados por posição na fatia da página (não pelo `roi` global se a página tiver offset — calcular `x` direto com `x(wick_bar) - offset_pagina`).
  - `overview.png`: renderiza toda a janela `bars` (ou janela coberta pelos desenhos + margem) em largura máx ~8000px (escala de px/barra reduzida só na visão geral; velas podem virar linhas high-low quando `px/bar < 1.5`), com H/D/V/rect e marcadores de toque (raio maior/sem rótulo se muito denso) + legenda.
  - `pages/page_XXX.png`: fatias contíguas de `pos` com `px_per_bar` nativo (ex.: `4.0` px/bar → 1200 barras por página de ~5000px; parametrizar `max_page_width=6000`), overlap de ~5% entre páginas consecutivas, cabeçalho no topo com `mapa`, `interval` TV, datas/horas da 1ª e última barra da página, e `meta.json` listando `[{file, bar_start, bar_end, ts_start, ts_end}]`.

### 4.5 Testes obrigatórios (`VisionMap/python/tests/test_tv_drawings_to_zonemap.py`)
Novos testes (§4.4 AGENTS — positivo **e** negativo):
1. **Positivo (fixture sintética):** gerar `bars` M15 com fim de semana (ex.: `pd.date_range` com gaps de 2 dias ou filtrando sáb/dom) e preços conhecidos; construir `_drawings.json` fake com `bars` do TV em H2 (`interval="120"`, `index` deslocado tipo base 1060 + `tz_offset` conhecido ex. `+120` min e pontos com `interval:"1D"`), 2 H, 2 D (uma subindo projetada além do fim do CSV, uma descendo), 1 V, 1 retângulo, 1 texto, 1 invisível (`visible=False`). Rodar conversão em `tmp_path`:
   - JSON carrega por `build_source(path, bars)`; `source.passed` True; `fit_x_by_bar` com `time_anchors` tem `max_resid < 1e-6` e `n_anchors >= 2`.
   - Preço de uma horizontal bate `price` exato via `Zone.price_at` / `_y_to_price(pixel_y)` (`abs < 1e-6`).
   - Preço da diagonal avaliado via `source.zones_at(i)` / `price_at(i)` em barras intermediárias bate a reta esperada `p0 + m*(pos_i - pos0)` dentro de `1e-6` — **inclusive nos dois lados de um fim de semana** e **para projeção que vai além da última barra do CSV** (provar que o ponto futuro não distorce o slope por dentro do CSV!). Isso testa exatamente a matemática do §4.2.4.
   - Desenho `visible=False` não entra em `horizontals`/`diagonals`; com `include_hidden=True` entra.
   - Arquivos gerados existem: `zonemap.json`, `touch_catalog.csv`, `meta.json`, `overview.png` e ≥1 página em `pages/`.
   - Lote em `--root`: testar tanto subpasta `root/mapaA/` quanto arquivo solto `root/tv_20261229_120000_mapaB_drawings.json` → ambos processados (1 por mapa no default).
2. **Positivo `fit_x_by_bar`/`touch_point`:** marcador de toque calculado por `touch_point(row, zm, fit, w, h)` cai dentro de `roi` para barra no meio do range (prova compatibilidade com `touch_audit`).
3. **Negativo (fail-closed):**
   - `drawings.json` com `ok: false` ou sem `drawings` → erro claro (`ValueError`/`SystemExit`), sem gravar `zonemap.json` com `passed=True`.
   - Alinhamento de fuso impossível (timestamps `bars` do TV totalmente fora do calendário do CSV, ex.: anos diferentes → `matched` baixo) → `ValueError` (não gera mapa alinhado errado).
   - Pasta vazia sem `*_drawings.json` → lote reporta 0 processados / erro de CLI limpo (exit != 0 com mensagem clara, sem traceback feio).
4. Rodar também regressão rápida: `pytest VisionMap/python/tests/test_zone_sources.py VisionMap/python/tests/test_touch_audit.py -q` e depois **suíte completa** `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q` (na última referência commitada `6ca0d48` estava `490 passed`). Não toquei em `PythonAI/` → `pytest PythonAI/tests` não obrigatório por minha mudança (salvo se outro session pedir).

---

## 5. Ordem EXATA de retomada no próximo chat («minha vez»)

> **Status 2026-12-29 pós-2º STOP:** passos 1–4 CONCLUÍDOS (kit validado ao vivo com
> captura `teste_bigmap`; achados na §2.1 — em especial: mapear ponto por
> `point.time_utc`, nunca por `point.index`; `tz_offset=+60`; fit só p/ extrapolar).
> **Próximo passo real = passo 5** (implementar o conversor + testes) com as
> correções da §2.1 aplicadas ao §4 (o §4.2.4 puro está AMENDADO pela §2.1-5).

1. Ler `AGENTS.md`, este handoff e `Colaboradores/CEO/README.md` (bloco final).
2. `.\sync.ps1` (pull+push obrigatório §3.1) + `git status --short` — **atenção**: outra sessão CEO commitou `6ca0d48`/`a8aa1a3` e rodou o teste D55 causal durante estas janelas (entradas D55 no `dica.txt`); não reverter nada delas nem sujo alheio (`MQL5/**`, `Config/**`, `Dashboard/**`, `magic/**` deletions, `VisionMap/python/live_features.py` etc.). Meus arquivos modificados esperados: `VisionMap/study/Tradingview/tv.ps1`, `tv.js`, `README.md`, `dica.txt`, `Colaboradores/CEO/README.md`, e este handoff (untracked) + `magic/tv_mapas/` (untracked, captura valida).
3. Anunciar em `dica.txt` (anexar, UTF-8): `STREAM A assumida por ... em ... - retomando HANDOFF-TV-MAPAS-20261229 («minha vez»)`.
4. ~~Validar kit ao vivo~~ **FEITO (2026-12-29):** captura `teste_bigmap` exit 0, 48 desenhos, `bars=300` — ver §2.1. Se precisar de mais mapas, repetir `tv.ps1 -Tag <mapa> -OutDir magic/tv_mapas/<mapa>` (perfil CDP já logado; exit 5 `NEED_LOGIN` = pedir login). CSV local termina em **20/12/2026** → lote real usar `--since` adequado ou `--mt5` (§4.3).
5. Implementar `VisionMap/python/tv_drawings_to_zonemap.py` conforme §4 **+ correções da §2.1** (mapeamento por `time_utc` exato dentro do CSV; fit linear `alpha=7.6523`-style só p/ extrapolar fora; `datetime64[us]` → `//10**6`; `tz_offset` buscado e reportado; `point.index` só diagnóstico) + `test_tv_drawings_to_zonemap.py` (§4.5). Rodar testes novos + regressão (`test_zone_sources`, `test_touch_audit`) + suíte completa VisionMap verde (baseline 497 passed).
6. Rodar o lote real em `magic/tv_mapas/` (`--since` adequado ou `--mt5`) e **mostrar ao usuário os caminhos de `overview.png` e `pages/page_*.png`** para ele conferir visualmente (este modelo não lê imagem — conferência é do usuário). Cruzar contra o `_chart.png` do TV.
7. Atualizar este handoff + `Colaboradores/CEO/README.md` + `dica.txt`. **Commit/push SÓ com pedido explícito do usuário** (stage seletivo dos próprios arquivos, nunca `git add -A`). Não alterar `DECISIONS.md` sem processo de gate.

---

## 6. Invariantes / cuidados

- Commit só com pedido; nunca `git add -A`; não tocar em sujo alheio; `.\sync.ps1` antes de commitar.
- Não matar uvicorn `:8000`; não enviar ordens; leitura CDP sem reload (`tv.js` não faz reload da página).
- `DECISIONS.md` (append-only, D56+) não foi tocado nesta sessão.
- Nenhum código de estratégia/gate/risco foi alterado (mudança é só ingestão de mapas + visualização — sem veredito de gate).

---

## 7. RETOMADA «minha vez» 2026-12-29 — CONVERSOR + TESTES + LOTE REAL (STOP)

> Passo 5 do §5 executado integralmente com as correções da §2.1 aplicadas.
> `.\sync.ps1` OK (up-to-date, HEAD `a8aa1a3`), `git status --short` conferido,
> anúncio `STREAM A` anexado em `dica.txt`. **Nada commitado.**

### 7.1 Arquivo novo `VisionMap/python/tv_drawings_to_zonemap.py`
- CLI `python -m VisionMap.python.tv_drawings_to_zonemap`:
  `--root` (default `magic/tv_mapas`), `--csv` (default: auto pelo `symbol` do
  drawings.json → `dataset/<BASE>_M15.csv`), `--since`, `--until`, `--mt5`
  (opt-in), `--mt5-count` (default 50000), `--px-per-bar` (4.0),
  `--max-page-width` (6000), `--include-hidden`, `--no-touches`, `--all`
  (default = última captura por mapa). Erros de entrada saem como
  `SystemExit("tv_drawings_to_zonemap: ...")` (sem traceback feio).
- **Agrupamento (2 convenções):** subpasta imediata de `--root` com
  `*_drawings.json` → `subpasta:<nome>` (saída em `<sub>/zonemap/<capture_stem>/`);
  arquivos soltos `tv_yyyymmdd_hhmmss[_tag]_drawings.json` → `tag:<tag>` (saída
  em `<root>/zonemap/<tag>/<capture_stem>/`). Subpastas `zonemap`/`zonemaps`
  ignoradas na varredura.
- **Mapeamento (correções §2.1 aplicadas):** `point.index` **nunca** usado p/
  mapear (só diagnóstico implícito); todo ponto com `time_utc` →
  `_bar_position(_ts_from_sec(t_tv + tz_offset_min*60), bars.index)` (exato
  inclusive atravessando fins de semana). Busca de `tz_offset_min` em
  `[-840,+840]` passo `step_min_csv` casando `t_tv + delta` exatamente no índice
  do CSV (`_index_epoch_sec` trata `datetime64[us]` do pandas 3.1.2 dividindo
  `asi8` pela unidade do índice — `10**6`, NÃO `10**9`); fail-closed com
  `ValueError` se `matched < max(20, 0.2*min(bars_tv, bars_csv))`. Fit linear
  `pos_csv = alpha*u_tv + beta` (`np.polyfit` no overlap, `u_tv` = ordinal
  fracionário na tabela `bars` do TV, extrapolado por `step_tv_sec` nas pontas)
  **só para pontos fora do range do CSV** (futuro/passado); `alpha`, `beta`,
  `max_resid_bars`, `n_overlap_bars` em `meta.json`.
- **Clock MT5 (achado novo desta janela):** `_fetch_mt5` usa
  `datetime.fromtimestamp` (TZ local do OS = UTC+2), enquanto o CSV canônico é
  relógio MT5 UTC+1 no inverno → merge cru deslocava todo o histórico em +1h
  (tz detectado errado `+120`, 299/300 por coincidência de grade). Corrigido
  com `_align_mt5_clock(fresh, local)`: varre shifts `-16..+16` barras M15
  minimizando mediana `|close_csv - close_fresh|` no overlap → `-60 min`,
  reindexa `fresh` antes do `concat`/dedup (`keep="last"`). Reportado em
  `meta["mt5_clock_shift_min"]`. Com o fix, `tz_offset_min = +60`,
  `matched = 299/300`, `alpha = 7.65018` (≡ 7.6523 da §2.1-5).
- **Canvas / contrato:** `PAD_X=80`, `CANVAS_H=800`,
  `x(pos)=PAD_X+pos*px_per_bar`, `roi` cobre `bar 0 .. bar n-1`,
  `price_scale.a/b` em float cheio, `step` = menor diff positiva entre H
  (fallback `2*ATR14` mediano), `time_anchors` = 12 posições inteiras com
  `time_anchors_bar_shift: 0` (`fit_x_by_bar` verificado `max_resid < 1e-6`,
  `n_anchors >= 2`), `time_scale`/`time_range` em ISO `...Z` (dígitos naive
  preservados), `validation.passed = True`, `source_kind = "tv_drawings_exact"`,
  `chart_center` via `_chart_center` do repo, `nodes` via `add_nodes` +
  regravação de `time` por posição de barra e `price` em precisão cheia,
  filtrados ao `roi`.
- **Desenhos:** H→`horizontals`, D (`TrendLine`/`Ray`/`ExtendedLine`)→
  `diagonals` (domínio = segmento ordenado por `pos`, `angle_deg` com `dy` em
  pixel, `ratio=None`, `ratio_estimated=True`, `price_per_bar` extra),
  V→`verticals` (`time` interpolado por pos), retângulo→`zones` (`time_band`),
  texto→`annotations` em `meta.json`. Cores `rgba()` do TV convertidas para
  BGR OpenCV e preservadas nos overlays (verticais vermelhas do estudo).
  `visible is False` ignorado salvo `--include-hidden` (`skipped_hidden`).
- **Saídas por captura:** `zonemap.json`, `touch_catalog.csv`
  (`iter_touches(kinds=("diagonal","horizontal"))` + `write_catalog`),
  `meta.json`, `overview.png` (largura ≤ 8000, escala x reduzida),
  `pages/page_001.png..` (fatias nativas contíguas com 5% overlap, largura
  ≤ `--max-page-width`, cabeçalho com mapa/symbol/interval/datas/barras).
  Overlays em `cv2`: velas reais de `bars`, grade, H/D/V/rect/texto e
  marcadores de toque reutilizando `DIRECAO_COLORS` + formas de
  `render_touch_overlay` (cheio=REJECT, X=BREAK, vazado=NONE) na ponta do
  `wick_bar`/`wick_price`.

### 7.2 Arquivo novo `VisionMap/python/tests/test_tv_drawings_to_zonemap.py`
3 testes (positivo sintético + 2 negativos/lote), todos verdes:
1. `test_convert_synthetic_end_to_end`: `bars` M15 sintéticas com **fins de
   semana e gaps de horário ímpar**, `_drawings.json` com `bars` H2 TV em UTC
   (`tz_offset=+60` único), `point.index` deslocado em +1000..+2500, pontos
   `interval:"1D"`, 2 H, 2 D (uma **projetada além do fim do CSV**, uma
   descendente), 1 V, 1 retângulo, 1 texto, 1 `visible=False`. Verifica:
   `build_source(path, bars).passed`, `fit_x_by_bar` `max_resid < 1e-6` e
   `n_anchors >= 2`, preço H exato `< 1e-6`, **preço da diagonal projetada
   bate `p0 + (p1-p0)*(j-pos0)/(pos1-pos0)` dentro de `1e-6` em barras
   intermediárias dos dois lados de fim de semana e até a última barra do CSV**
   (prova que a projeção futura não distorce o slope), invisível excluído /
   incluído com `include_hidden=True`, todos os arquivos gerados, `touch_point`
   dentro do `roi`, contagens e anotação `TMT`.
2. `test_negative_invalid_capture_and_bad_tz`: `ok:false` → `ValueError` sem
   gravar `zonemap.json`; TV deslocado +3 anos → `ValueError` de fuso sem
   gravar mapa.
3. `test_batch_discovery_subfolder_and_loose_and_empty`: pasta vazia, pasta
   inexistente, só subpastas sem captura → `SystemExit` limpo; `--root` com
   subpasta `mapaA/` + arquivo solto `tv_..._mapaB_drawings.json` → ambos
   processados (1 por mapa no default), arquivos nas respectivas saídas.

### 7.3 Verificação (suítes)
- `pytest VisionMap/python/tests/test_tv_drawings_to_zonemap.py -q` → **3 passed**.
- Regressão `test_zone_sources.py test_touch_audit.py -q` → **33 passed**.
- **Suíte completa `pytest VisionMap/python/tests -q` → 500 passed (177,59 s)**
  (baseline 497 + 3 novos). `PythonAI/` não tocado → `pytest PythonAI/tests`
  não obrigatório por esta mudança.

### 7.4 Lote real `magic/tv_mapas/` — artefatos p/ conferência visual do usuário
Comando final: `.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.tv_drawings_to_zonemap --root magic/tv_mapas --mt5 --mt5-count 50000`
(merge MT5 alinhado ao CSV; alternativa sem MT5: `--csv dataset/XAUUSD_M15.csv --since 2026-11-01`, que gerou `tz_offset=+60`, `matched=233`, `alpha=7.65226`, `max_resid=3.54`, 240 toques, 3 páginas — cobre até 20/12).

Pasta base: `magic/tv_mapas/teste_bigmap/zonemap/tv_20261229_161603_teste_bigmap/`
- `meta.json`: `bars_tv=300`, `bars_csv=50004`, `csv_range`
  `2024-11-14T08:15:00Z .. 2026-12-29T17:00:00Z`,
  `mt5_clock_shift_min=-60`, **`tz_offset_min=+60`, `matched_bars=299/300`**,
  `fit alpha=7.65018 / beta=47709.79 / max_resid_bars=5.19` (usado só p/
  extrapolar; warning em `meta.warnings`), `anchors_fit slope=4.0 /
  intercept=80.0 / max_resid=8.7e-11 / n_anchors=12`,
  `drawn H=18 D=14 V=14 Z=1 T=1 nodes=193`, `touches total=1541
  (D=241 H=1300)`.
- **`overview.png`** (conferência visual da janela inteira):
  `magic/tv_mapas/teste_bigmap/zonemap/tv_20261229_161603_teste_bigmap/overview.png`
- **36 páginas em `pages/page_001.png .. page_036.png`** (`_render_pages`
  agora remove `page_*.png` obsoletos antes de renderizar):
  `magic/tv_mapas/teste_bigmap/zonemap/tv_20261229_161603_teste_bigmap/pages/page_001.png`
  (primeira) até `page_036.png` (última); lista completa com
  `bar_start/bar_end/ts_start/ts_end` em `meta.json["pages"]`.
- **Conferência pendente do usuário:** este modelo não lê imagem — comparar
  `overview.png`/`pages/page_*.png` contra `_chart.png` do TV
  (`magic/tv_mapas/teste_bigmap/tv_20261229_161603_teste_bigmap_chart.png`),
  especialmente cores das verticais, projeção das diagonais e posição dos
  marcadores de toque na ponta do wick.

### 7.5 Estado no STOP / próximo passo
- **Nada commitado** (commit/push SÓ com pedido explícito; stage seletivo dos
  próprios arquivos, nunca `git add -A`). Novos desta janela:
  `VisionMap/python/tv_drawings_to_zonemap.py`,
  `VisionMap/python/tests/test_tv_drawings_to_zonemap.py`,
  `magic/tv_mapas/teste_bigmap/zonemap/**` (untracked; saídas do lote),
  `Docs/status/HANDOFF-TV-MAPAS-20261229.md` (untracked, este arquivo).
  Modificados de janelas anteriores intactos: `tv.ps1`, `tv.js`,
  `VisionMap/study/Tradingview/README.md`, `dica.txt`,
  `Colaboradores/CEO/README.md`. Sujo alheio (MQL5/**, Config/**,
  Dashboard/**, magic/** deletions, `D55*`, artifacts, etc.) **intocado**.
- `DECISIONS.md` D56 intacto (próximo livre D57); nenhum gate/estratégia/risco
  alterado. API `:8000` e Chrome CDP: não verificados/mexidos nesta janela
  (invariante: não matar uvicorn da API).
- **Próximo («minha vez»):** (a) `sync.ps1` + `git status` + anúncio STREAM A;
  (b) usuário confere visualmente `overview.png` + `pages/page_*.png` e
  valida/afina (`px_per_bar`, cores, `--since`/`--mt5`, novas capturas via
  `tv.ps1 -Tag <mapa> -OutDir magic/tv_mapas/<mapa>`); (c) se pedido, commit
  `[VISIONMAP]` stage seletivo.

---

## 8. RETOMADA «minha vez» 2026-12-29 18:18 — DIAGNÓSTICO DA CONFERÊNCIA VISUAL POR PIXELS/ASCII + 4º STOP (PRÓXIMO CHAT CONTINUA DAQUI)

> Pedido de retomada: seguir `HANDOFF-TV-MAPAS` conferindo `overview.png` e
> `pages/page_001..036.png` contra `tv_20261229_161603_teste_bigmap_chart.png`.
> Descoberta de método logo no início: **este modelo NÃO recebe imagem**
> (`read` em PNG retorna erro `this model does not support image input`).
> Toda a inspeção abaixo foi feita programaticamente com **cv2/numpy** (perfil
> de cores, RANSAC/fit linear, envelopes) e **mapas ASCII 1:1 em texto**.
> **Conferência visual final com os olhos continua sendo do usuário.**
> Nesta janela **NENHUM arquivo `.py`/`.js`/`.ps1` de produção ou teste foi
> editado** e **nada foi commitado**. Usuário pediu STOP («salve tudo detalhado
> e para! tudo(stop) vamos continuar depois em outro chat!!!») e confirmou
> («sim») o salvar-e-parar. Para não colidir com outra sessão CEO ativa
> (última linha do `dica.txt` fala de análise pré-código D55→score/HFT e
> `sync.ps1` push falho por rede), **não rodei `sync.ps1` no fim** — rodar na
> retomada do novo chat.

### 8.1 Regras práticas desta máquina/sessão (economizam muito tempo)
- **PowerShell × Python:** não usar `python -c @'...'@` com aspas complexas (PowerShell corrompe). Escrever script `.py` via `write` em `C:\Users\Noturno\AppData\Local\Temp\opencode\<nome>.py` e rodar `.\PythonAI\.venv\Scripts\python.exe "<script>"` com `workdir` = raiz do workspace.
- **Truncamento de tool output:** `read` trunca perto de ~50 KB (o converter tem **904 linhas** — ler em fatias de `limit=80..120` com `offset`); `bash` trunca saída longa — manter `print` pequeno (<~100 linhas) ou gravar `.txt` e ler fatias.
- **Pandas 3 (`datetime64[us]`):** `bars.index` tem unidade `'us'`. NUNCA usar `.asi8 // 10**9` (dá datas de 1970) nem `pd.Timestamp(numpy_int)` sem `unit='s'`. Usar **`conv._index_epoch_sec(index)`** e **`conv._ts_from_sec(sec)`** do próprio conversor (`tv_drawings_to_zonemap.py:85–93`). Os scripts antigos `diag_clock.py`, `diag_clock2.py`, `diag_clock3.py` tinham esse bug próprio — **não confiar nos timestamps/`pos` impressos por eles** (o `diag_clock2` vale só para a parte de shift `-60 min` por `close`). `diag_clock4.py` já usa os helpers certos e é confiável.
- **MT5 não aguenta 2ª chamada no mesmo processo:** `_fetch_mt5` (`VisionMap/python/zone_walker.py:222`) chama `mt5.initialize()` e `mt5.shutdown()` a cada uso; chamar `conv._load_bars(..., mt5=True)` **2× no mesmo processo Python** fez a 2ª falhar com `RuntimeError: copy_rates falhou: (1, 'Success')`. **Regra: exatamente UMA chamada a `_load_bars`/`_fetch_mt5` por processo** (rodar processos separados ou salvar DataFrame em pickle no Temp se precisar reutilizar sem MT5 — e lembrar que o MT5 ao vivo avança `bars.index[-1]` entre execuções!).
- **`bars.index` ao vivo muda:** `_load_bars(None, symbol="XAUUSDm", mt5=True, mt5_count=50000)` devolve **50.004** linhas (`bars_csv`), `bars.index[0]` em **`2024-11-14`** e `bars.index[-1]` avançando em tempo real (era `17:30` rótulo durante os diagnósticos das ~18:30 local; no lote das 16:16 era `17:00` rótulo). O `bars.index[0]` permaneceu `2024-11-14` (fixo pelo `count`/`--mt5-count` + merge local), mas `n-1` e os `pos` altos (`x(i1)`) podem variar algumas unidades conforme chegam M15 novas — usar sempre posições relativas à janela mapeada, nunca números mágicos absolutos gravados.
- **Scripts de diagnóstico salvos em local durável:** copiei de `%TEMP%\opencode\` para **`magic/tv_mapas/_diag/`** (untracked, dentro da pasta do mapa, não depende da limpeza do Temp):
  - Confiáveis/úteis: `diag_tv_geom4.py` (calibração Y por H sólidas), `diag_tv_x.py` (barras TV e V `point.index` vs ordinal), `diag_clock4.py` (gaps `t_arr`, `_align_mt5_clock`, `tz_offset` e `dp` corretos), `diag_points.py` (pos/preço/`land` de todos os D/V/Z/T + dump do rect cru), `diag_ascii2.py` (mapas ASCII 1:1 do `_chart.png`), `diag_ascii.py`.
  - Com bug próprio de unidade (ver acima): `diag_clock.py`, `diag_clock2.py`, `diag_clock3.py`. `diag_tv_x2.py` e `diag_tv_candles.py` são tentativas intermediárias (saída parcial/truncada e detector RGB inadequado a velas monocromáticas).

### 8.2 Calibração e layout REAL de `_chart.png` (`982×413`) — medido e provado por pixels
Arquivo: `magic/tv_mapas/teste_bigmap/tv_20261229_161603_teste_bigmap_chart.png`.

1. **Escala vertical de preço (EXATA, erro máx 0,09 px em 4 H pretas):**
   - Fórmula: **`y_tv = -0.977449 * price + 3843.43`** (e inversa `price = (y_tv - 3843.43) / -0.977449`).
   - Verificação exata contra bandas de pixels escuros da imagem:
     - `3812.40` → `y = 117.00` (linha em `y=117`, `linewidth=1`) — erro `0.00` px
     - `3747.53` → `y = 180.41` (banda `179–182`, centro `180.5`, `linewidth=4`) — erro `0.09` px
     - `3642.14` → `y = 283.42` (banda `282–285`, `linewidth=4`) — erro `0.01` px
     - `3585.79` → `y = 338.50` (banda `337–340`, `linewidth=4`) — erro `0.00` px
   - Implicação: `price` e `linewidth` extraídos no `drawings.json` estão **corretos**; o problema do lote NÃO é calibração de preço do TV, é escolha da faixa `price_scale` do nosso canvas (§8.5-4).
2. **Faixas geométricas do `_chart.png` (medido por perfis de pixel e ASCII 1:1):**
   - Toolbar escura à esquerda: `x = 0..55`. Topo/headers/bordas: `y ≤ 88` (separadores em `y=76, 82, 88`).
   - **Pane do gráfico (onde velas e desenhos vivem): `x = 56..910`, `y ≈ 89..386`**.
     - Em preço pela fórmula acima: `y=89` → **`3841.05`** e `y=386` → **`3537.20`** (faixa interna `y=95..375` = `3834.91..3548.45`).
   - **Eixo de tempo:** `y ≈ 388..412` (texto de datas `y≈394..400`).
   - **Eixo de preço à direita:** começa em **`x ≈ 912`** (borda vertical preta em `x≈912`; **pill vermelha** de preço em `x=915..975`, linhas `348..364`; números de preço em `x=913..977`).
     - **Armadilha de detecção:** não usar janelas largas tipo `y=42..383` ou `x>800` sem excluir `x>=912`, `y<89`, `y>386` — inclui textos da header, eixo de preço e pill. (O antigo detector `g-r>40`/`r-g>60` achou bandas `(842,981)` por causa disso.)
     - Nota sobre a pill vermelha: centro `y=356.0` implicaria preço `3567.89` (esperava-se `Sell 3573.514` em `y=350.65` ou `Buy 3573.714` em `y=350.45` — diferença ~5,4 px; pode ser posição/pill de ordem diferente ou offset da pill). **Usar as 4 H pretas (erro 0,09 px) como calibração de Y**, não a pill.
3. **Por que vários elementos do nosso mapa NÃO aparecem em `chart.png` (e é o comportamento CORRETO do TV!):**
   - **H vermelha `4064.91`** (`ali0cW`): `y_tv = -129.81` → **acima da tela** (`y<89`). Não há vermelho de linha H nela em `chart.png` porque ela não está no viewport.
   - **H preta `3538.23`**: `y_tv = 384.99` → colada na borda inferior do pane (`y≈385`).
   - **Retângulo `UITiZY`**: preços `price_top = 4196.888` e `price_bottom = 3940.501` → **`y_tv` de `-258.81` a `-8.21`** → **o retângulo INTEIRO está ACIMA do topo do pane visível do TV**! Por isso ninguém vê retângulo no `chart.png` (além do bug separado que o apaga também no nosso overlay!). No tempo: `2026-11-06T04:00Z` a `2026-12-15T08:00Z` (pontos `pos=46672` e `pos=49153` em `bars` M15). `linewidth=2`, `linestyle=0`, `color=None` no JSON.
   - **Texto `"TMT"` (`zjc5iz`)**: `time_utc = 2026-11-16T06:00Z`, `price = 4127.40` → **`y_tv = -190.89`** → **também ACIMA da tela visível do TV** (e em X a 5 dias úteis antes do início das barras visíveis `t_tv[0]`). Por isso não aparece em `chart.png` (e `pos=47232` no M15).
   - **V vermelha `4V24xJ` (`2026-11-25T14:00Z`, `linecolor rgba(242, 54, 69, 1)`, `lw=4`):** **0 colunas com muitos pixels vermelhos no pane** — ela está **fora da tela à esquerda** (prova em §8.3: mapeia para `x ≈ -390 px` na escala do TV). **Conclusão importante para a comparação com o usuário:** a V vermelha, a H vermelha `4064.91`, o retângulo `3940–4197` e o texto `"TMT"` estão **todos fora da viewport do `_chart.png`** — o nosso overlay correto vai mostrá-los nas páginas/posições correspondentes (ou fora do recorte de preço, se `price_scale` for a faixa visível), e isso **NÃO é erro**; só devemos garantir enquadramento explicado ao usuário.
4. **O que REALMENTE aparece desenhado dentro do pane `x=56..910, y=89..386` no ASCII 1:1:**
   - **17 linhas H pretas no intervalo `3538.23..3812.40`** (a 18ª, vermelha `4064.91`, fora da tela). Detectadas 4 sólidas fortes (`y=117, 180.5, 283.4, 338.5`) pelo filtro de >800 px contíguos; as demais H pretas finas (`lw` menor / antialiased cinza) ou parcialmente encobertas não passam em corte de 800 px contíguos — não interpretar isso como linhas sumindo do TV.
   - **V pretas de altura total (barras verticais pretas em colunas quase inteiras do pane): somente em `x = 344.5` (colunas 344–345) e `x = 840.5` (colunas 840–841)** dentro de `x=56..910`. Nenhuma V futura aparece dentro de `x≤910` (as futuras estão muito à direita da tela).
   - **Velas MONOCROMÁTICAS** (pretas `(34,29,20)` e corpos/cinza `+` — só ~355 px com `g-r>40` na imagem toda, e pouquíssimos corpos vermelhos de candle, a maioria do vermelho é pill/ícones). **Não tentar detectar velas do TV por verde/vermelho** — detectar segmentos verticais escuros/wicks ou casar envelopes verticais escuros com `y_low..y_high` dos H2 agregados.
   - **Diagonais pretas sólidas grossas (`lw=2`) presentes e visíveis cruzando o pane**: ex. faixa escura sólida (`#`/`+`) subindo da esquerda para a direita em `x≈315..365, y≈375→364` (preço subindo com `x`, slope local `Δy/Δx ≈ -0.18` px/px) — no ASCII são claramente várias linhas diagonais pretas se cruzando dentro da janela visível.
   - **Outras linhas horizontais tracejadas/pontilhadas finas** (ex.: `y≈322` padrão `#  #  #` espaçamento ~4 px; `y≈351` pontilhado cinza `,  ,`): não estão como `linestyle` diferente no `drawings.json` (todas as H têm `linestyle=0`) → prováveis linhas de crosshair / grid / preço de referência desenhadas pelo próprio TV (não são H extras do nosso JSON).
   - **Ícone/badge de trading do TV em `x≈805..848, y≈362..382`** (círculo com letras/`#` internas e retângulo com borda vermelha `R` — elemento de UI de posição/ordem renderizado sobre o canvas pelo webterminal, não é `LineTool*` nem nosso `TMT`).

### 8.3 Eixo X do TV (`timeScale`), `point.index` dos V e hipótese `barSpacing = 4.5926` (a confirmar com candles)
- **`raw["bars"]` (`timeScale._points`) tem `index` = `0..299` CONTÍGUO** (`[b["index"] for b in raw["bars"]] == list(range(300))` = **True**), inclusive passando por fins de semana! O gap de 52h entre `t_arr[51]` e `t_arr[52]` (sexta `2026-11-27T18:00Z` → domingo `2026-11-29T22:00Z`) tem `index` `51 → 52` (**passo 1**).
  - Consequência: no eixo horizontal do gráfico TV visível, a barra ordinal `k` está em **`x_TV(k) = C + k * barSpacing`** — **espaçamento uniforme por barra ordinal de negociação**, com fins de semana/hora de quebra **comprimidos** (1 passo de barra entre sexta `18:00Z` e domingo `22:00Z`, não 52h de espaço vazio).
- **Índices `point.index` dos V nos desenhos (lidos em `diag_tv_x.py`):**
  - V recentes: `point.index` bate com a **posição ordinal** na lista `bars` (`pos_in_bars_time`):
    - V vermelha `4V24xJ` (`2026-11-25T14:00Z`): `point.index = 26` (`pos_in_bars = 26`)
    - V `IhVGez` (`2026-12-15T02:00Z`): `point.index = 186` (`pos_in_bars = 186`)
    - V `1Uc7U2` (`2026-12-29T04:00Z`): `point.index = 294` (`pos_in_bars = 294`)
  - V antigos têm `point.index` negativo (`R4gh0N` `2026-08-25` → `-1085`; `Vovqr7` `2026-11-06` → `-206`, etc.).
  - V futuros têm `point.index` avançando por **tempo de parede / 7200s a partir de `t_arr[-1]` (`2026-12-29T14:00Z`, índice 299)**:
    - `VWY7xN` `2027-01-09T00:00Z` → `point.index = 424` (`299 + 125` slots de 2h)
    - `NJfM50` `2027-01-20T04:00Z` → `point.index = 558` (`299 + 259`)
    - `InSFtU` `2027-01-28T18:00Z` → `point.index = 661` (`299 + 362`)
    - `JvaHDp` `2027-01-31T00:00Z` → `point.index = 688` (`299 + 389`)
  - **Continua proibido mapear por `point.index`** (§2.1-3: offsets diferentes por grupo, e futuros por tempo de parede). Serve aqui só como pista de qual barra ordinal corresponde às duas V pretas visíveis na tela.
- **Hipótese forte para as 2 V pretas em `x=344.5` e `x=840.5` (ainda NÃO provada contra velas — fazer passo 2 de §8.8):**
  - Se `x=344.5` é a V `index=186` (`2026-12-15T02:00Z`) e `x=840.5` é a V `index=294` (`2026-12-29T04:00Z`):
    - **`barSpacing = (840.5 - 344.5) / (294 - 186) = 496 / 108 = 4.59259 px` por barra H2.**
    - `x(k) = 840.5 + (k - 294) * 4.59259`:
      - `k = 299` (última barra `2026-12-29T14:00Z`, viva) → **`x = 863.46`** → margem direita livre de `910 - 863.5 = 46.5 px` (~10 barras H2 de right margin até a borda `x=910` — típico do TV; no ASCII há marcas de pavio perto de `x≈862` em `y≈341`).
      - `k = 186` → `344.5` (bate exato) e `k = 294` → `840.5` (bate exato).
      - **V vermelha `k = 26` → `x = -390.31 px`** → fora da tela à esquerda (explica ausência total da V vermelha em `chart.png`!).
      - V pretas antigas (`Nov 6` ordinal `~52`, `Oct 9` ordinal `<0` se calculado por ordinal `t_arr` — cuidado: `k` em `t_arr` de `2026-11-06` fica abaixo de 51) → todas com `x < 56` → fora da tela.
      - **V futuras**: `2027-01-09T00:00Z` é ~11 dias úteis após `12-29` (~50 barras H2 de negociação adiante → ordinal de negociação `k_ord ≈ 299 + 50 = 349`); mesmo por ordinal de parede `424`, `x_TV` futuro fica em **`x ≈ 1087 .. 1437 px`** → todas **fora da tela à direita** (`x > 910`). Explica por que nenhuma V futura aparece em `chart.png`!
  - Checagem cruzada parcial já feita no ASCII `x=800..840`: espaçamento de wicks de velas ≈ `4–4.6 px` (`x≈804, 808, 812, 817, 821`), compatível com `4.59 px/H2`. Falta só o casamento formal com `O/H/L/C` dos H2 agregados.
- **Escala horizontal do nosso overlay (`px_per_bar = 4.0`)**: `x(pos) = PAD_X + pos*px_per_bar` é **4 px por barra M15** = **32 px por barra H2** (`time_scale.step_px = 4.0`), enquanto o TV desenha **4,59 px por barra H2** (~7× mais compacto horizontalmente). Isso **não é um bug de geometria** — `ZoneMapSource`/`fit_x_by_bar` trabalham linearmente em posição de barra M15 — mas significa que **nossa página não deve ser comparada pixel-a-pixel em X com o `_chart.png`**, e sim por **posição das velas M15 e preço**. O que precisa estar certo é: cada V/D/H/rect cair na **coluna da barra M15 correspondente ao seu `time_utc + tz_offset`** (o que já acontece para pontos dentro do CSV via `_bar_position`) e as diagonais aparecerem (bug §8.5-1).

### 8.4 Relógios (`t_tv` UTC × `bars.index` MT5) e causa EXATA de `alpha=7.65018` / `max_resid=5.188`
Tudo abaixo verificado com `diag_clock4.py` e `diag_points.py` (sem bug de `.asi8`):
- **Fuso da máquina local = UTC+1** (`datetime.now()` = 18:39 enquanto `utcnow()` = 17:39). Prefixo do arquivo `tv_20261229_161603` = **`16:16:03` local UTC+1 = `15:16:03 UTC`** → barra H2 `14:00Z` (14:00–16:00 UTC) estava **viva/aberta** no momento da captura.
- **`t_tv` (`time_utc` de `raw["bars"]`) é UTC VERDADEIRO**: horas de abertura H2 em `{0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22}`, segunda a sexta + **5 domingos às `22:00Z`** (abertura semanal). Último bar `t_tv[-1] = 2026-12-29T14:00Z`, primeiro `t_tv[0] = 2026-11-23T10:00Z`. `step_tv_sec = 7200`.
- **Os 6 gaps em `t_arr` diferentes de 7200 s** (índices `k` de `t_arr`):
  - `k=40→41`: `2026-11-26T18:00Z → 2026-11-26T22:00Z` (**4h** — Thanksgiving, pula a barra `20:00Z`)
  - `k=51→52`: `2026-11-27T18:00Z → 2026-11-29T22:00Z` (**52h** — sexta de Thanksgiving com fechamento antecipado + fds)
  - `k=111→112`: `2026-12-04T20:00Z → 2026-12-06T22:00Z` (**50h** — fds normal)
  - `k=171→172`: `2026-12-11T20:00Z → 2026-12-13T22:00Z` (**50h** — fds normal)
  - `k=231→232`: `2026-12-18T20:00Z → 2026-12-20T22:00Z` (**50h** — fds normal)
  - `k=278→279`: `2026-12-24T18:00Z → 2026-12-27T22:00Z` (**76h** — Natal, quarta `18:00Z` → domingo `22:00Z`)
- **Por que `bars.index` (MT5 mergeado) tem `tz_offset_min = +60`:**
  - CSV local canônico `dataset/XAUUSD_M15.csv` vai de `2025-07-18 04:45` a `2026-12-20 23:00` (33.691 linhas), com **hora `22` ausente** (pausa diária entre rótulos `21:45` e `23:00`).
  - `_fetch_mt5` devolve timestamps em `datetime.fromtimestamp` (**relógio local da máquina UTC+1**), 1h adiantado em relação ao CSV local (relógio MT5 UTC+1 do inverno vs horário do OS — mesmo efeito observado na §7.1). `_align_mt5_clock` alinha por `close` e acha **`shift_min = -60`** (erro mediano `0.0`, `exact_frac ≈ 1.0` no overlap) e reindexa `fresh` antes do merge.
  - Resultado: `bars.index` do DataFrame final está rotulado em **`t_tv + 60 min`** (ex.: barra H2 TV `2026-11-25T14:00Z` → label M15 `2026-11-25 15:00`; último TV `2026-12-29T14:00Z` → label M15 `2026-12-29 15:00`).
  - Busca de `tz_offset` do converter confirma: **`+60 min` casa 299/300 timestamps exatos** em `bars.index` (`0` casa 275, `-60` casa 294). Os 299 que casam têm `pos = _bar_position` **inteiro exato**.
- **Por que `dp = pos[k+1] - pos[k]` não é sempre 8 e `alpha` saiu `7.65018` com `max_resid = 5.188`** (distribuição medida de `dp` em `+60min`):
  - **`{8.0: 273, 4.0: 22, 2.0: 1, 3.0: 1, 0.9935: 1, 6.0065: 1}`**:
    - `8.0` em 273 transições (semana regular fora da barra da pausa);
    - **`4.0` em 22 transições** — são as transições de H2 que cruzam a **pausa diária `22:00` dos rótulos** (`t_tv = 20:00Z` → rótulo `21:00`, próximo `t_tv = 22:00Z` → rótulo `23:00`): entre rótulo `21:00` e rótulo `23:00` existem **apenas 4 barras M15 (`21:00, 21:15, 21:30, 21:45`)**! Como `pos` é **posição de linha no DataFrame M15** (conta só barras negociadas), o avanço correto nessa H2 é **4 barras M15**, não 8. O fit linear `alpha*u + beta` tenta ajustar reta única a passos 8 e 4 → `alpha=7.65` e `resid=5.19`!
    - `2.0` e `3.0`: gaps de feriado (ex. Thanksgiving `k=40→41` de 4h pulando `20:00Z` → avanço real de poucas barras M15; sexta fechando `18:00Z`).
    - `0.9935` e `6.0065` (e `matched = 299` em vez de 300): **uma única barra TV `k=278` (`t_tv = 2026-12-24T18:00Z` → `t_corr` rótulo `2026-12-24 19:00`) não existe como barra M15 em `bars.index`** — a última barra M15 antes da pausa de Natal no índice é **`2026-12-24 18:30`** e a próxima é `2026-12-27 23:00`. Como `t_corr = 19:00` está dentro de `[18:30, 23:00]`, `_bar_position` interpola linearmente em **tempo de parede** (`i + (t-t0)/(t1-t0)`) e devolve `pos` fracionário deslocado (`p_vals[278]` cai ~2 barras depois de `idx(18:30)`, gerando `dp=0.9935` para chegar lá e `dp=6.0065` para a próxima).
- **Conclusão de design sobre mapeamento em `pos` DENTRO do CSV:**
  - Para pontos dentro de `csv_sec[0]..csv_sec[-1]`, usar `_bar_position(t_tv + tz_offset, bars.index)` está **correto para o canvas de velas M15 e para `ZoneMapSource`** (`_diagonal_zone` modo `_xfit` calcula preço linear em `idx` = posição de linha de `bars`). A diferença para o eixo X do TV (`x` linear no ordinal H2 com fds comprimido a 1 slot de H2) é apenas que o nosso eixo X é **linear na barra M15 negociada** (a H2 `20:00Z` ocupa 4 slots M15 e a H2 normal 8 slots M15). Isso é **consistente com as velas M15 desenhadas embaixo das linhas** — que é o que importa para `touch_audit`/`ZoneMapSource` (toques são detectados em velas M15 na coluna `idx`).
  - O único ajuste fino opcional in-range: para `t_corr` que **não é timestamp exato** de `bars.index` e cai em gap longo de pausa (como o Natal `19:00` entre `18:30` e `23:00`), `_bar_position` interpola por tempo de parede dentro do gap. Afeta 1 barra H2 de feriado na prática (`pos` muda por ~1–2 M15) — baixo impacto; registrar em `meta` (`matched_bars=299/300`) e melhorar warning (§8.5-6). Não vale complicar o in-range agora.

### 8.5 BUGS CONFIRMADOS NO CÓDIGO ATUAL — arquivo, linha exata, causa e fix

Converter = `VisionMap/python/tv_drawings_to_zonemap.py` (**904 linhas**, relido nas linhas citadas abaixo). Dependências lidas: `VisionMap/python/zone_sources.py` (`ZoneMapSource`) e `VisionMap/python/touch_audit.py` (`_bar_position`, `fit_x_by_bar`, `iter_touches`).

#### BUG 1 — Diagonais (D) e retângulos (Z/rect) NUNCA aparecem nas páginas nem no overview (0 pixels!)
- **Evidência:** `items` guarda X em **pixel global do canvas** para D e rect, mas `_render_slice` aplica `x_map(...)` (que espera **posição de barra `pos`**) em cima desse pixel → dupla conversão de X (`pos*px_per_bar` aplicado duas vezes + `PAD_X`).
- **Onde exatamente:**
  - Construção dos `items` em `convert_capture`:
    - D (linhas **522–525**): `items.append({"kind": "D", ..., "x1": x(pos1), "x2": x(pos2), ..., "pos1": pos1, "pos2": pos2})` — **`pos1` e `pos2` já existem no item!**
    - rect (linhas **540–544**): `items.append({"kind": "rect", ..., "x1": min(x(pa), x(pb)), "x2": max(x(pa), x(pb)), ...})` — **só tem `x1/x2` em pixels globais** (não tem `pos1/pos2`).
  - Consumo em `_render_slice` (linhas **356–452**):
    - `rect` (linhas **392–393**): `x1 = int(round(x_map(it["x1"])))`, `x2 = int(round(x_map(it["x2"])))` → `it["x1"]` (~`187.000`) entra em `x_map` como se fosse `pos` → `x1` sai ~`748.000`, após `max(0, x1)` e `min(width-1, x2)` fica `x1 > x2` e `if x1 <= x2` (linha 395) é falso → **0 desenhado**.
    - `D` (linhas **416–417**): `_clip_segment(x_map(it["x1"]), (it["p1"]-b)/a, x_map(it["x2"]), (it["p2"]-b)/a, 0.0, float(width-1))` → segmento lançado para centenas de milhares de px fora de `0..width` → `_clip_segment` devolve `None` ou nada aparece na fatia → **0 diagonais em TODAS as páginas e no overview**.
    - **Estão CERTOS em `_render_slice`** (não mexer): velas (linha 378 `x_map(float(j))`), `"H"` (405–409 usa `y`), `"V"` (linha 411 `x_map(it["pos"])` — `it["pos"]` é pos de barra!), `"T"` (linha 424 `x_map(it["pos"])` — correto!), marcadores de toque (linha 433 `x_map(wick_bar)` — correto!).
  - `_render_overview` (linhas **783–785**) **já faz a conversão inversa certa** para calcular `b0/b1` (`(it["x1"] - PAD_X) / zm["time_scale"]["step_px"]`), provando que `it["x1"]`/`it["x2"]` são mesmo pixels globais (e não `pos`).
- **Fix mínimo e limpo (recomendado):**
  1. Em `convert_capture`, item rect (linha 540): incluir `"pos1": min(pa, pb), "pos2": max(pa, pb)` no dict do item (mantendo `x1`/`x2` como estão para `zones`/`zm`).
  2. Em `_render_slice`, ramo `"rect"` (linhas 392–393): trocar por `x1 = int(round(x_map(it["pos1"])))` e `x2 = int(round(x_map(it["pos2"])))` (ou, sem adicionar chave, `(it["x1"] - PAD_X) / px_per_bar` — mas `pos1/pos2` é mais limpo e direto).
  3. Em `_render_slice`, ramo `"D"` (linhas 416–417): trocar por `x_map(it["pos1"])` e `x_map(it["pos2"])` (mantendo `y` de `(it["p1"]-b)/a` e `(it["p2"]-b)/a`).
- **Culling de rect fora do canvas Y (linhas 396–404):** hoje `top, bot = max(0, min(y1,y2)), min(height-1, max(y1,y2))` pode criar `top=0, bot=0` (linha fantasma de 1 px no topo) quando o retângulo inteiro está acima de `y=0` (o nosso `rect` real tem `y` globais negativas se `price_scale` for a janela visível, já que `price_bottom=3940.5 > p_hi`!). Adicionar guarda antes do clamp: calcular `top_raw = min(y1, y2)`, `bot_raw = max(y1, y2)` e **pular (`continue`/não desenhar) se `bot_raw < 0` ou `top_raw > height - 1`** — mesma lógica para X se desejado (o `_clip_segment` das D já clipa de verdade).

#### BUG 2 — Janela/ROI cobre 2 anos → 80% dos toques são look-ahead histórico de H e 36 páginas espalham o mapa
- **Código atual:**
  - `roi` (linha **596**) = `{"x0": x(0), "y0": y_top, "x1": x(n - 1), "y1": y_bottom}` → `x(0)` até `x(50003)` = todo o `bars` (`2024-11-14` a `2026-12-29`).
  - `time_anchors` (linhas **598–600**) = 12 posições em `linspace(0, n-1, 12)`; `time_range` e `time_scale` (linhas **601, 660–662**) cobrem `bars.index[0]..bars.index[-1]` e `x(0)..x(n-1)`.
  - `ZoneMapSource` (`zone_sources.py:134–138`): quando `_xfit` existe (de `time_anchors`), faz **`self.t0 = self._x_to_ts(roi.x0)` e `self.t1 = self._x_to_ts(roi.x1)`**. `active(i)` (`:313–314`) = `self.passed and self.in_range(i)` e `in_range(i)` (`:307–311`) = `self.t0 <= self.bar_times[i] <= self.t1`.
  - `zones_at(i)` (`:319–331`) retorna `self._h_lines + self._d_lines` somente se `self.active(i)` e `z.t_lo <= t <= z.t_hi` (`:328`). **`_h_lines` são `_const_zone` sem `t_lo`** (`:149–152`) → **uma horizontal vale em TODAS as barras entre `t0` e `t1` do mapa**. Como `t0..t1` é 2 anos, cada uma das 17–18 H gera toques desde **2024-11**!
  - **`iter_touches` usa `source.zones_at(i)`** (`touch_audit.py` loop de toques) tanto para `diagonal` quanto para `horizontal` → **basta corrigir `roi` (`t0/t1` via `_xfit`) para limitar os toques H e D à janela do mapa**. Não precisa alterar `touch_audit.py`!
  - `verticals` e `zones` (`kind="time_band"`, retângulo) **NÃO** entram em `zones_at` (`zone_sources.py:149–158` só constrói `_h_lines` e `_d_lines`) → retângulo é só visual/metadado no `ZoneMapSource` (correto manter como está).
- **Números atuais do lote real (artefatos defeituosos a regenerar depois):**
  - `touch_catalog.csv`: **1.541 toques** (`241` D + `1.300` H), **1.234 (80%) antes de `2026-11-01`** — mapa H2 desenhado em 29/12 com barras visíveis só de **23/11 a 29/12**, produzindo toques de H em 2024/2025/início de 2026!
  - `_render_pages` (linhas **808–840**) faz **`for b0 in range(0, n, step)`** (linha **819**) com `n = len(bars) = 50.004` → **36 páginas**. Com `max_page_width=6000` e `px_per_bar=4.0`: `usable_w = 5840`, `page_bars = 1460`, `overlap_bars = 73`, **`step = 1387`**.
    - Páginas atuais onde estão os itens (calculado exato com `k*1387` e `k*1387+1459`, 1-based):
      - V `2026-08-25` (`pos=41794`) → **só na página 31**
      - Início do retângulo (`pos=46672`) e V Nov 6 (`pos=46680`) → **página 34**
      - Texto `TMT` (`pos=47232`, `2026-11-16`) → **só na página 35**
      - **V vermelha** (`pos=47908`, `2026-11-25T14:00Z`) → **só na página 35** (`b0=47158, b1=48618`)
      - V Dec 15 (`pos=49129`) e fim do retângulo (`pos=49153`) → **só na página 36**
      - V Dec 29 (`pos=49952`) → **só na página 36** (`b0=48545, b1=50004`)
    - Ou seja: os desenhos da época do mapa (`Nov–Dec`) estão concentrados nas **páginas 33–36**, com 31 páginas (`page_001..031`) de história antiga (`2024-11` a `2026-08`) sem nenhuma V de referência e sem diagonais desenhadas (por causa do Bug 1) — só velas + 18 H retrógradas!
  - `_render_overview` (linhas **777–793**) calcula `b0/b1` de `min(pos_all) - 20` e `max(pos_all) + 20` onde `pos_all` junta `it["pos"]` (V), `it["pos1/pos2"]` (D) e `(it["x1/x2"]-PAD_X)/step_px` (rect). Resultado: `min(pos_all) = 41794` (V/D de Aug 25) → `b0 = 41774`, e `max(pos_all) = 54018.2` (pontos futuros extrapolados de Feb 11!) → `b1 = min(n, ...) = 50004`. Então `overview.png` cobre **`41774..50004` (~8.230 barras M15 = de `~25/08/2026` a `29/12/2026` = 4 meses)**, não a janela visível do TV (`23/11` a `29/12` = `2.284` barras M15), com `full_w ≈ 32.920 px` reduzido por `sx = OVERVIEW_MAX_W/full_w` (~`8000/32920 ≈ 0.24`) → velas viram `thin` (`px_bar < 1.5`) e o mapa inteiro fica espremido num canto de preço por causa do `price_scale` do Bug 4.

- **Fix recomendado (SEM fatiar `bars` — manter índices posicionais no `bars` completo!):**
  - **Por que NÃO fatiar `bars` antes de `ZoneMapSource`/`iter_touches`:** os `pos` dos pontos e `x()` (`x(pos) = PAD_X + pos*px_per_bar`), bem como `bar_index` e `wick_bar` em `touch_catalog.csv` e `fit_x_by_bar`, são posições no `bars` completo passado às funções (`bar_index` em `iter_touches` é o `j` do DataFrame passado — handoff §2 linha 49). Manter o MESMO DataFrame `bars` completo em tudo e apenas **restringir `[i0_win, i1_win]` via `roi`/`time_anchors`/`time_scale` e loops de renderização** preserva todas as identidades sem remapeamento!
  - Como escolher `i0_win, i1_win` (inteiros em `[0, n-1]`):
    - Janela de barras visíveis do TV (`raw["bars"]` = os 300 `t_tv`): mapear `t_tv[0]` e `t_tv[-1]` por `_point_pos`/`_bar_position(t_tv + delta_sec)`:
      - Medido agora: `p_vis0 = 47708.0` → rótulo `bars.index` = **`2026-11-23 11:00`** (`10:00Z + 1h`); `p_vis1 = 49992.0` → rótulo **`2026-12-29 15:00`** (`14:00Z + 1h`). Largura pura = **2.284 barras M15**.
      - A última barra TV `14:00Z` (`14:00–16:00Z`) cobre rótulos `15:00..16:45` M15 → para incluir a barra viva até seu fim, `i1` base deve ser `p_vis1 + (interval_sec / step_sec_csv - 1)` = `49992 + 7 = 49999` (limitado a `n-1`). Na captura real `bars.index` chegava até `17:30` rótulo (`16:30Z`) então `49999` existe.
    - Margem de contexto (`--window-pad-bars` ou escolha explícita documentada em `meta`): decidir e deixar claro no handoff de entrega. Opções:
      - **(Recomendada como default, explicando diferença de recorte do TV) Janela = barras de `raw["bars"]` (`k=0..299`, `[p_vis0, fim da última H2]` ≈ `[47708, 49999]` rótulo `23/11 11:00`→`29/12 17:00`) com pequena margem simétrica (ex. `--window-pad-bars 16` = 4h):** geometria real das 14 D **verificada no JSON** (corrigida na **§8.9** — antes aqui dizia erroneamente que todas cobriam o intervalo inteiro): **6 longas** (`D0,D1,D4,D7,D8,D11`) vão de `25/08` a `11/02`; **4 esquerdas** (`D2,D9,D10,D12`) vão de `25/08` até a V vermelha `V1` (`pos=47911`, `25/11 14:00Z`); **4 direitas** (`D3,D5,D6,D13`) saem da V vermelha `V1` (`pos=47911`) até `11/02`. Logo, em qualquer instante interno da janela há **10 D ativas** (6 longas + 4 de um dos lados da V vermelha; as 14 só coincidem no próprio eixo da V vermelha `pos=47911`), além de **3 V dentro da janela** (`V1` vermelha `25/11` em `pos=47911`, `V9` `15/12` em `pos=49132`, `V5` `29/12` em `pos=49955`). **ATENÇÃO:** `raw["bars"]` (`timeScale._points`) tem **300 barras carregadas** (`23/11`→`29/12`), mas o **recorte visível na tela do `_chart.png`** tem só ~176 barras H2 (`k≈123` ≈ `07/12` até `k=299`, ver §8.9: `barSpacing=4.592593` px/H2 cravado). Se quiser `roi` idêntico ao recorte do PNG do TV, usar início em `k≈123` (`2026-12-07T20:00Z`) — nesse caso a V vermelha (`25/11`) fica fora das páginas (continua em `verticals[]`). Recomendação: default = janela completa `raw["bars"]` + `meta` explicando as duas janelas.
      - Se o usuário quiser ver também `TMT` (`Nov 16`) e a V `Nov 6` (`Vovqr7`), basta aumentar a margem esquerda (~5–10 dias úteis = `--window-pad-bars` ~700–900 M15) ou opção `--include-nearby-anchors` — não deixar isso inchar a janela até Aug/Oct por causa dos pontos distantes dos D (`pos1`/`pos2` **não** devem expandir `i0_win`/`i1_win`!). **Regra chave: derivar `i0_win/i1_win` de `raw["bars"]` (barras visíveis do TV), NUNCA de `min/max(mapped_positions)` de pontos longínquos de diagonais.**
  - Aplicando `i0_win, i1_win` inteiros:
    - `roi = {"x0": x(i0_win), "y0": y_top, "x1": x(i1_win), "y1": y_bottom}` → com `x(k) = PAD_X + k*px_per_bar`, `fit_x_by_bar` recupera `slope = px_per_bar, intercept = PAD_X` e `_x_to_ts(x(i0_win))` devolve **`bars.index[i0_win]` exato** (`f = 0` em `_x_to_ts`, `zone_sources.py:218–225`).
    - `time_anchors` = 12 posições **inteiras** em `[i0_win, i1_win]`: `np.unique(np.linspace(i0_win, i1_win, ANCHOR_COUNT).round().astype(int))`, `[[float(x(int(k))), _pos_to_iso(bars.index, int(k))] for k in anchors_pos]`, `time_anchors_bar_shift: 0` (exige `i1_win - i0_win >= 1` para ≥2 âncoras distintas — garantir `max` mínimo de barras na janela). Mantém `fit.max_resid < 1e-6` e `fit.n_anchors >= 2` (assert nas linhas 696–700 continua verde).
    - `time_scale` (linhas **661–662**): `x_left = x(i0_win)`, `x_right = x(i1_win)`, `start = _iso_wall(bars.index[i0_win])`, `end = _iso_wall(bars.index[i1_win])` (obrigatório `x_right != x_left` para `_has_time` em `zone_sources.py:103`!). `time_range` (linha 660) = mesmos `start`/`end` da janela (mantém `_common_header` informativo e fallback coerente). `image_size["w"]` (linha 597) pode usar `x(i1_win) + PAD_RIGHT` (só metadado no modo `_xfit`).
    - `_render_pages` (linha 819): iterar **`for b0 in range(i0_win, i1_win, step)`** com `b1 = min(i1_win, b0 + page_bars)` e `if b1 >= i1_win: break` (passando `i0_win, i1_win` por argumento ou derivando de `zm["roi"]` — melhor passar `b0_start, b0_end` explícito por parâmetro para `_render_pages` e `_render_overview` a partir de `convert_capture`, mais limpo que parsear pixels de volta!). Com ~2.300 barras e `page_bars=1460` → **2 páginas** (ou 3 se houver margem maior) — limpo e denso!
    - `_render_overview`: usar exatamente `b0 = i0_win`, `b1 = i1_win` (janela do mapa) em vez de `min/max(pos_all)` — assim `overview.png` mostra a janela inteira do mapa com todas as D cruzando, sem compressão indevida por pontos de Aug 2026 / Fev 2027.
    - `meta.json`: incluir `window: {"i0": i0_win, "i1": i1_win, "ts_start": ..., "ts_end": ..., "pad_bars": ...}` para rastreabilidade.

#### BUG 3 — Pontos fora do CSV: extrapolação por tempo de parede × `alpha` desloca futuros em ~5–23 dias; `_pos_to_iso` clampa todos no último timestamp
- **Onde:**
  - `_tv_ordinal` (linhas **277–288**): para `t_tv >= t_arr[-1]` retorna `(m - 1) + (t_tv - t_arr[-1]) / step` — **`t` de parede dividido por 7200s conta fins de semana e horas de pausa como barras H2 de negociação**. Dentro do intervalo (`searchsorted`, linhas 284–288) interpola `(j-1) + (t_tv-t0)/(t1-t0)` entre barras consecutivas — também interpola por tempo de parede dentro de gaps de fds se algum ponto cair no gap (menor).
  - `_point_pos` (linhas **291–303**): se `t_corr` fora de `[csv_sec[0], csv_sec[-1]]`, retorna `align["alpha"] * u + align["beta"]`. Com `alpha = 7.65018` (≠ 8 por causa dos passos 4 nos breaks diários) e `u` contando fds como H2, a posição `pos` não corresponde à data `t_corr` nem no calendário de barras negociadas nem em dias úteis.
  - `_pos_to_iso` (linhas **102–114**): `p = min(max(float(pos), 0.0), n - 1)` → **qualquer `pos > n-1` vira `bars.index[-1]`**!
  - Usos de `_pos_to_iso` que sofrem o clamp no `zm`:
    - `annotations[].time` (linha **552**) e `nodes[].time` (linha **684**);
    - `verticals[].time` (linha **627**) — **os 5 V futuros (`2027-01-09`, `01-20`, `01-28`, `01-31`, `02-11`) saíram TODOS com `"time": "2026-12-29T17:00:00Z"`** no `zonemap.json` atual, enquanto seu `pixel_x` (linha 628) foi calculado de `z["pos"]` (`~50950..54010` → `x ≈ 204.000..216.000`)! Inconsistência interna grave no JSON;
    - `zones[].time_start` / `time_end` (linhas **636–637**).
  - Nota sobre `ZoneMapSource` (`zone_sources.py:193–235`): `_pos_to_ns` e `_x_to_ts` também clampam `pos` em `[0, n-1]` — para `hi` de diagonal projetada para o futuro isso **não quebra** `zones_at` dentro do CSV (fica `hi = bars.index[-1]`, então todas as barras do CSV até o fim dentro da janela `roi` recebem `m*idx+b` correto — handoff §2 linha 45 já explicava isso, e o teste `test_convert_synthetic_end_to_end` confirma `1e-6`). **Não precisamos mexer em `zone_sources.py`** (evita risco de regressão nos outros mapas!); basta corrigir o `pos` de entrada e as strings ISO emitidas no nosso conversor.

- **Valores reais medidos em `diag_points.py` para os pontos fora do CSV** (`bars.index` de 50.004 linhas, `n-1 = 50003`, `slope_local` médio dos últimos 2.000 rows = `1429.2 s/row` usado só para estimar em que data aquele `pos` cairia no relógio de `bars.index`):
  - Pontos passados de D/V mais antigos são **`2026-08-25T00:00Z`** → `t_corr` label `2026-08-25 01:00` **está dentro do CSV** (`csv_sec[0]` ≈ `2024-11-14`), logo `_point_pos` usa o branch exato e devolve `pos = 41794.0` (label `2026-08-25 01:00`) — **exato, nenhum erro de extrapolação em Aug 2026**! O `u`/fit linear nem é chamado para eles.
  - V e D **futuros** (`t_utc` alvo × `pos` atual × data estimada `land` de onde esse `pos` realmente cai em `bars.index` extrapolado):
    - `VWY7xN` `2027-01-09T00:00` → `pos = 50950.5` → `land ≈ 2027-01-14` (**~5 dias atrasado**)
    - `NJfM50` `2027-01-20T04:00` → `pos = 51975.6` → `land ≈ 2027-01-31` (**~11 dias atrasado**)
    - `InSFtU` `2027-01-28T18:00` → `pos = 52763.6` → `land ≈ 2027-02-13` (**~16 dias atrasado**)
    - `JvaHDp` `2027-01-31T00:00` → `pos = 52970.1` → `land ≈ 2027-02-16` (**~16,5 dias atrasado**)
    - Todos os 7 pontos de D com `t_utc` `2027-02-11T06:00/08:00/10:00` → `pos = 54002.9 / 54010.5 / 54018.2` → **`land ≈ 2027-03-05T21:42` a `2027-03-06T03:46`** (**~23 dias de calendário atrasados!**).
  - Além disso os endpoints futuros das D têm espaçamento `pos` entre `06:00Z` e `10:00Z` de apenas `15.3` barras M15 em vez de ~16 por 4h de negociação — pequena distorção de slope para além do CSV (irrelevante para `bars` existente, relevante se alguém projetar toques futuros fora do `bars`).

- **Fix recomendado (calendário de barras M15 de negociação estendido — simples, determinístico e exato por barra):**
  1. **Estender a grade de timestamps M15** além de `bars.index[-1]` (e antes de `bars.index[0]` para o caso geral) seguindo o **horário de sessão empírico recente** de `bars.index`:
     - Estimar a máscara de rótulos `(weekday, hour, minute)` presentes nos últimos ~35–45 dias de calendário de `bars.index` **excluindo feriados/semáforos anômalos** (ou simplesmente usar `set` dos horários `hour:minute` mais frequentes por `weekday` na última janela de 4 semanas cheias: ex. domingo só `{23:00..23:45}`, segunda–quinta `{23:00..23:45} ∪ {00:00..21:45}` (hora `22` ausente), sexta `{00:00..21:45}` — derivado por **frequência por weekday** com corte de presença em ≥50% das semanas da janela para filtrar feriados como Christmas/Thanksgiving automaticamente!).
     - Gerar timestamps futuros a cada `step_csv` (15 min) a partir de `bars.index[-1]` até cobrir `max(t_corr)` de todos os pontos da captura (mais folga, ex. +14 dias), aceitando apenas os que batem na máscara de `(weekday, hour, minute)` acima → array `fut_idx` (`DatetimeIndex` na mesma unidade).
     - Fazer `cal_index = bars.index.append(fut_idx)` (para extrapolação futura; análogo para passado antes de `bars.index[0]` se algum `t_corr` vier antes — opcional implementar os dois lados simetricamente, barato).
  2. **Em `_point_pos`:** quando `t_corr > csv_sec[-1]` (ou `< csv_sec[0]`), calcular `pos_ext` via a mesma fórmula de `_bar_position` sobre `cal_index` e converter para posição no sistema de coordenadas de `bars`:
     - Para futuro (`t_corr > bars.index[-1]`): `k` inteiro/fracionário na posição de `t_corr` dentro de `cal_index` (usando o equivalente a `_bar_position` em segundos sobre `_index_epoch_sec(cal_index)` para evitar repetições de unidade) já é **exatamente a posição no sistema de `bars`** porque `cal_index[:len(bars)] == bars.index`! Ou seja `pos = _bar_position_na_cal(t_corr)` direto (ex. `n-1 + p_rel_no_fut`). Nenhum `alpha`/`beta` necessário!
     - Manter `alpha/beta/max_resid_bars` calculados em `meta.json` apenas como diagnóstico (ou para fallback se `cal_index` não cobrir por algum motivo extremo).
  3. **Para as strings ISO (`_pos_to_iso` com extrapolação):** criar variante `_pos_to_iso_cal(index, pos, cal_index=None)` que, quando `pos > len(index)-1` e `cal_index` cobre `int(floor(pos))`, interpola em `cal_index[i]`/`cal_index[i+1]` (mesma fórmula de linhas 105–113, sem o `min(..., n-1)` de clamp quando `cal_index` cobre) e chama `_iso_wall(ts)` — devolvendo os **dígitos do relógio de `bars.index`** com sufixo `"Z"` (convenção do repo: `_naive_ts` preserva dígitos). Passar esse `cal_index` para `verticals[].time` (linha 627), `zones[].time_start/end` (636–637), `nodes[].time` (684) e `annotations[].time` (552).
     - Para V futuros que caem numa barra M15 exata do calendário estendido, `pos` sai inteiro e `time` mostra a **data futura real desenhada + `tz_offset`** (ex.: `2027-02-11T11:00:00Z` rótulo para ponto `2027-02-11T10:00Z` UTC do TV — **explicar no `meta.json`/resposta ao usuário que strings `time` usam o relógio de rótulo `bars.index` com sufixo `Z` por convenção do `touch_audit`/`_naive_ts`, ou seja `t_utc + tz_offset_min`**!). Alternativa mais legível para humanos seria gravar campo extra `time_utc` puro em `verticals` além de `time` — **excelente ideia aditiva e segura**: manter `time` no padrão do repo e adicionar `"time_utc": p_time_utc_original_iso` em `verticals[]` (e `time_utc` em `meta`/`annotations` quando útil) para o usuário conferir direto com o gráfico TV sem subtrair 1h mentalmente! Documentar isso no `meta`.
  4. **Impacto no `_render_overview`/`_render_pages`:** como já mudamos para usar `[i0_win, i1_win]` (janela visível), os `pos` futuros extrapolados (agora `pos` corretos de negociação ~`50.4xx`–`52.xxx` em vez de `54.018`) continuam fora das páginas da janela visível — e suas **D cruzam a janela** com slope `price_per_bar` calculado em `pos` (`(p2-p1)/(pos2-pos1)`), linear em `pos` consistentemente dentro de `bars` via `ZoneMapSource`!

#### BUG 4 — `price_scale` achatado (`3288.26..4946.92` em vez da faixa visível ~`3537..3841`): velas ocupam ~25% da altura
- **Código atual (linhas 569–584):**
  - `lo_pos = max(0, min(mapped_positions))`, `hi_pos = min(n-1, max(mapped_positions))` — como há V futuras com `pos > 50003`, `hi_pos = n-1` (`50003`) e `lo_pos` vem dos V antigos (`min` dos V = `41794` de Aug 25, pois `pos` mínimo de TODOS os V/D é `41794`, não 0!). `pad_bars = 0.05*(hi_pos - lo_pos)` ≈ 411 barras → `i0 ≈ 41383`, `i1 = n` → `ohlc_prices` cobre **~4 meses de candles** (`~24/08` a `29/12`)!
  - `p_lo`/`p_hi` = min/max da **união de `point_prices` + `ohlc_prices`**. `point_prices` contém os preços dos **endpoints longínquos das diagonais**: `3427.51` (e `4065` e `4700.63` em pontos de Ago/2026 e Fev/2027) e V com preços até **`4808.70`** (`fWjNoJ`, `pr=4808.701` — preço `y` onde o usuário clicou para desenhar a linha vertical! Para `LineToolVertLine` o `price` do ponto **não importa para a linha vertical**, mas estava sendo jogado em `point_prices`!). Mais margem de 10% → `p_lo ≈ 3288`, `p_hi ≈ 4947`.
  - Resultado: velas visíveis (`~3537..3841`, amplitude ~`304` $) são espremidas numa fração de uma faixa de **`1.659` $** em 660 px de altura útil (`~2,5 $/px` vs `~1,0 $/px` do TV — ~2,5× mais espremido verticalmente que o TV e com ~70% do espaço vertical desperdiçado acima/abaixo sem candles!). E o retângulo (`3940..4197`) fica acima do topo desenhado em pixels globais mas dentro do range.
- **Fix recomendado (escala alinhada à janela visível do mapa, não aos cliques distantes):**
  - Para `LineToolVertLine` **excluir `price` de `point_prices`** (só `pos` importa para V!). Para `LineToolText` e `LineToolRectangle` incluir preços só se desejado opcionalmente — **não** no range primário de preço, pois no nosso caso `rect` e `TMT` estão acima da tela do TV também.
  - Calcular `p_lo`/`p_hi` a partir de:
    1. `high`/`low` de `bars` em `[i0_win : i1_win + 1]` (candles da janela visível do mapa);
    2. preços das **horizontais** cujo preço esteja na vizinhança da janela de candles (ex. dentro de `[c_lo - 0.15*span_c, c_hi + 0.15*span_c]` — inclui as 17 H pretas `3538..3812` e evita puxar outliers gigantescos se houver; H fora desse corte continuam no `horizontals[]` com seu `price` exato, só não deformam a janela, como no TV);
    3. **valores das diagonais interpolados dentro de `[i0_win, i1_win]`** (não `p1/p2` em `3427/4700`!): para cada D com `(pos1,p1)` e `(pos2,p2)`, calcular `p` em `j_a = max(pos1, i0_win)` e `j_b = min(pos2, i1_win)` (se `j_a <= j_b`: `pa = p1 + (p2-p1)*(j_a-pos1)/(pos2-pos1)` e `pb` idem, incluindo min/max de `pa, pb` — como é reta, min/max no intervalo estão nos extremos!). Isso garante que **todo trecho de diagonal desenhado dentro da janela apareça na tela**, sem usar os topos de 4700 que estão fora da época/preço visível!
  - Margem vertical ~`5–8%` do `span` resultante (`max(0.5, 0.06*(p_hi-p_lo))` — opcional manter `0.08` ou flag `--price-margin`).
  - Resultado esperado no lote real: faixa perto de **`~3500..3850`** (bem próxima do TV `3537.2..3841.05`), velas e as 14 D cruzando preenchendo bem a altura de 660 px. Retângulo (`y` acima de 0) e H vermelha `4064.91` ficam fora do `price_scale` visível — **exatamente como também estão fora da tela do `_chart.png`** — e o culling do Bug 1 evita artefato de 1 px no topo! Documentar essa escolha claramente no resumo ao usuário (`meta["price_scale"]`/`meta` já guarda `min`/`max` em `price_scale`; acrescentar explicação em `meta` se útil).

#### BUG 5 — `color`/`linewidth` de `rect` e `text` nulos (`tv.js` só lê `linecolor`)
- **Evidência:** `drawings.json` real: `LineToolRectangle` tem `"color": null` (mas `linewidth=2`, `linestyle=0`), `LineToolText` tem `"color": null, "linewidth": null, "linestyle": null` (`text: "TMT"`). No conversor `_rgba_to_bgr(None, default=_NAV)` → ambos saem BGR `_NAV` `(180,0,0)` (azul escuro) e `lw = int(dr.get("linewidth") or 2)` → `lw=2` para texto.
- **Causa em `VisionMap/study/Tradingview/tv.js` (`DUMP_DRAWINGS`, linhas 129–149):** `g('linecolor')` lê `pr['linecolor']` via `unwrap`. Em `LineToolText` a cor costuma ser `pr['color']`/`pr['textcolor']`; em `LineToolRectangle` o contorno pode estar em `pr['linecolor']` ou sub-propriedade/`pr['color']` e o preenchimento em `pr['backgroundcolor']`/`pr['fillbackground']`/`pr['backcolor']` — precisa de sondagem ao vivo para cravar a chave exata da versão do TV da Exness.
- **Fix seguro agora (sem precisar abrir CDP para escrever o código):**
  - Em `tv.js`, quando monta `item`:
    - Para cor da linha/texto: `const pickColor = (...keys) => { for (const k of keys) { const v = g(k); if (typeof v === 'string' && v) return v; } return null; };` e usar `linecolor` + (`color`, `textcolor` para Text; `linecolor`, `color`, `bordercolor` para Rectangle).
    - Se `item.color` ainda for `null` (ou para Rectangle/Text sempre, em campo separado), adicionar **`item.props_keys`**: lista das chaves de `pr` (e sub-objetos filhos de 1º nível) cujo nome case `/color|width|style|background|border|fill/i` com valor primitivo extraído por `unwrap` (string/number/boolean) — diagnóstico pequeno que na próxima captura via `tv.ps1` revela as chaves reais **sem adivinhar**. Guardar também `item.fill_color` (de `backgroundcolor`/`backcolor`/`fillcolor` se string) e `item.fill_transparency` (opcional, aditivo).
  - Validar sintaxe com `node --check VisionMap/study/Tradingview/tv.js` (não precisa CDP). **Não abrir Chrome nem dar reload só para isso sem avisar/pedir** (porta 9222 está fechada neste momento). No conversor, manter fallback `_NAV` quando `color` é None (já existe) e opcionalmente usar `fill_color` no `zones[].color` se presente.

#### BUG 6 — `alinhamento_parcial` / warnings incompletos (linhas 707–713, 758–759)
- `alinhamento_parcial` retorna `align["n_overlap_bars"] < len(tv["t_arr"])`; como `overlap` em `_align_tz_and_fit` (linha 253) usa `corr >= csv_sec[0] & corr <= csv_sec[-1]` (independente de `matched`), deu `n_overlap_bars = 300` com `matched_bars = 299` e `max_resid_bars = 5.19` → warning de alinhamento parcial não entrou, e o warning do fit (linha 708, `max_resid_bars > 1.0`) diz `"usado só para extrapolar fora do CSV"` mesmo quando a extrapolação deixar de usar o fit linear (após Bug 3). Ajustar mensagens/condições à verdade pós-fix:
  - Avisar quando `align["matched_bars"] < len(tv["t_arr"])` (ex.: `"1 de 300 barras TV sem barra M15 exata no CSV (gap de feriado); posição interpolada"`), quando `fit.max_resid_bars > 1.0` (explicar que `dp` inclui passos de 4 M15 na H2 que cruza a pausa diária `22:00` — por isso `alpha` médio não é 8 e não é usado para posicionar pontos), e reportar contagem real de pontos extrapolados fora do CSV (`n_extrapolated_points` calculado de `t_corr` fora de `[csv_sec[0], csv_sec[-1]]`) em `meta` e `warnings` quando > 0.

### 8.6 Contratos e fatos já verificados por leitura de fonte (não redescobrir)
- `touch_audit.py`:
  - `_bar_position(ts, index)` (**121–147**): remove tz preservando dígitos; `None` se `t < index[0]` ou `t > index[-1]`; `i = searchsorted(t, side="right") - 1`; `i >= len-1` → `float(i)` se `t == index[-1]` senão `None`; senão `i + (t-index[i])/(index[i+1]-index[i])` (interpolação em **ns/tempo de parede** até a próxima barra; exata inteira quando `t == index[i]`).
  - `fit_x_by_bar(anchors, m15_index, bar_shift=0)` (**150–185**): para cada `(px, ts)` calcula `_bar_position` + `bar_shift` e **descarta** se `None` ou fora de `[0, n-1]`; exige ≥2 válidas; `np.polyfit(pos, px, 1)`; devolve `XFit(slope, intercept, max_resid, n_anchors)`. Por isso as 12 `time_anchors` devem estar em **`k` inteiro dentro de `[0, n-1]`** com `px = x(k)` (garante `max_resid ≈ 1e-10 < 1e-6`).
  - `iter_touches` usa **`source.zones_at(i)`** e produz `bar_index` (posição `j` no DataFrame `m15` passado) e `wick_bar`/`wick_price`; catálogo `ts` formatado a partir do índice naive com `"Z"` (relógio de rótulo de `bars.index`).
- `zone_sources.py` (`ZoneMapSource`):
  - `self.t0/t1` inicialmente de `time_range.start/end` via `_naive_ts` (`:85–87`); se `_xfit` válido e `roi.x0/x1` presentes, **sobrescreve** com `_x_to_ts(roi.x0/x1)` (`:134–138`).
  - `_naive_ts` (`:26`) faz `tz_localize(None)`/`tz_convert` sem mudar dígitos (preserva rótulo naive); por isso `bars.index` labels `t_tv + 60min` devem ser formatados com `_iso_wall`/`_pos_to_iso` (não converter para UTC diferente) para bater com `bars.index` nos filtros de domínio.
  - `_has_time` exige `time_scale.start` e `x_left != x_right` (`:97–105`) — preencher sempre.
  - `_diagonal_zone` (`:264–305`) com `_xfit`: `m = (p1-p0)*s/(x2-x1)`, `b = p0 + (p1-p0)*(c-x1)/(x2-x1)` e `price(idx) = m*idx + b` onde `idx` é a posição de barra; domínio `lo <= ts_ns[idx] <= hi` (`lo/hi` de `_x_to_ns(x1/x2)` que usam `_pos_to_ns` linear em `pos` e clampado em `[0, n-1]`). `zones_at(i)` filtra `z.t_lo <= t <= z.t_hi` (`:328`) além de `active(i)`.
  - `active(i)` = `passed and (t0 <= bar_times[i] <= t1)` (`:307–314`); `_h_lines` ativas em todo `[t0, t1]`; `verticals`/`zones` não entram em `zones_at`.

### 8.7 Testes existentes e pegadinhas da fixture (`VisionMap/python/tests/test_tv_drawings_to_zonemap.py`)
- Hoje tem **3 testes** (todos passavam na §7: suíte **500 passed** em ~177,6 s):
  1. `test_convert_synthetic_end_to_end`
  2. `test_negative_invalid_capture_and_bad_tz`
  3. `test_batch_discovery_subfolder_and_loose_and_empty`
- **Ler esse arquivo em fatias de `limit=80` com `offset` antes de editar** (trunca se ler inteiro — não tivemos como ver linhas 56+ inteiras nesta janela). Pontos que sabemos da fixture:
  - `_synthetic_bars` cria grade `00:00..21:45` de 15 min por dia e filtra `idx.hour % 2 == 1` → **só barras em horas ímpares (`1,3,5,...,21`, 44 barras/dia)** — MUITO diferente de sessão real contínua! Então um extrator de máscara de sessão por frequência precisa funcionar de forma genérica (qualquer grade irregular) ou ter fallback robusto quando a fixture não tem horas pares — não assumir que `hour` só tem pares ou que dias têm 92 barras! Melhor desenhar o gerador de calendário estendido de forma **puramente empírica por `(weekday, hour, minute)` com presença majoritária**, que funciona até nessa fixture de horas ímpares.
  - `_tv_bars` usa `dt = bars.index - 60min` (ou similar, `utc.minute == 0 and utc.hour % 2 == 0`) e `point.index` começando em `1000` (não 0) — o conversor já ignora `point.index` para posicionar, e continua ignorando.
  - O teste end-to-end existente checa `d0.price_at(j)` contra interpolação linear em `j` para `j` em `(20, i_mid//2, i_mid, len(bars)-2)` **condicionado a `t0 <= ts <= t1`** (verificar com `read` exato ao editar). Se mudarmos `roi` para `[i0_win, i1_win]`, `source.t0/t1` passam a ser a janela do mapa (não mais `bars` inteiro) → **alguns `j` fixos como `20` podem cair fora de `t0` e não ser testados, ou a fixture precisa ter barras TV visíveis cobrindo uma fatia razoável de `bars` para o teste continuar cobrindo vários pontos inclusive próximos a `n-1`**. Ajustar a fixture/asserção do teste existente com cuidado para que ela **continue provando `|price_at(j) - esperado| < 1e-6` em barras intermediárias dos dois lados de fim de semana e até o fim da janela ativa** (não enfraquecer a asserção — ampliar a janela TV da fixture para cobrir os pontos `j` que o teste avalia!).

### 8.8 ORDEM EXATA DE RETOMADA NO NOVO CHAT («minha vez»)

1. **Início obrigatório (AGENTS §5/§3):**
   - `.\sync.ps1` (antes de tocar em arquivo; se pull conflitar em arquivo de outro stream, não resolver — `PEDIDO:` no `dica.txt`). Nota: no fim desta janela havia outra sessão CEO ativa (`dica.txt` última linha sobre análise D55→score/HFT) e `VisionMap/DECISIONS.md` sujo (`M`, D56) — re-conferir `git status` e log antes de assumir `HEAD`.
   - `git status --short` — não reverter nem stagear sujo alheio (`MQL5/**`, `Dashboard/**`, `Config/**`, `magic/diagonais/**` deletions, `VisionMap/DECISIONS.md`, `d55_causal_*`, `artifacts/*`, etc.). Meus arquivos esperados desta linha de trabalho: `VisionMap/python/tv_drawings_to_zonemap.py` (`??`), `VisionMap/python/tests/test_tv_drawings_to_zonemap.py` (`??`), `VisionMap/study/Tradingview/{tv.js,tv.ps1,README.md}` (`M` de sessões anteriores deste trabalho), `Docs/status/HANDOFF-TV-MAPAS-20261229.md` (`??`), `magic/tv_mapas/` (`??`, inclui `_diag/`), `Colaboradores/CEO/README.md` (`M`), `dica.txt` (`M`).
   - Anunciar em `dica.txt` (anexar, UTF-8, append-only): `STREAM A assumida por CEO (opencode) em <data hora> - retomando HANDOFF-TV-MAPAS-20261229 secao 8 ("minha vez")`.
   - Ler `AGENTS.md` (já injetado no contexto), este handoff **§8 inteiro** e `Colaboradores/CEO/README.md` (entrada do topo).

2. **(Opcional mas recomendado, rápido) Confirmar `barSpacing` do TV por candles — script novo focado em `Temp/opencode`:**
   - Uma ÚNICA chamada `bars, shift = conv._load_bars(None, symbol="XAUUSDm", mt5=True, mt5_count=50000)` no processo (ou usar CSV salvo via pickle). Para cada `k=0..299`, agregar M15 cujos rótulos `bars.index` caem em `[t_tv[k] + 3600s, t_tv[k] + 3600s + 7200s)` para obter `H2_high`/`H2_low`, converter com `y_tv = -0.977449*p + 3843.43` → `(y_hi, y_lo)` esperado na tela.
   - Varrer `barSpacing` em `4.2..5.0` (passo `0.01`) e `x_299` (posição da última barra `k=299`) em `840..885` (passo `0.5`) → posição prevista do wick `x_k = x_299 + (k - 299)*barSpacing`. Pontuar **em que fração das barras `k=230..299` existe coluna escura vertical contínua (ou picos de escuros) conectando `y_hi..y_lo`** dentro do pane `x=56..910, y=89..386`, ignorando pixels de H (`y` perto de linhas H conhecidas ±3 px), de V (`x` em `344–345, 840–841` ±1 px) e do ícone em `x=805..848, y=362..382`. Imprimir top 5 `(barSpacing, x_299, score)` e o `x` previsto para `k=186` (esperado ~344.5) e `k=26` (V vermelha, esperado < 0). Isso leva ~10 s e fecha a confirmação independente do layout horizontal do TV.

3. **Implementar os fixes no conversor (`VisionMap/python/tv_drawings_to_zonemap.py`)** conforme **§8.5 (Bug 1 → Bug 6)**, com análise §4.1 resumida já documentada acima (problema, alternativas, riscos e critérios de aceite nos testes abaixo). Resumo do escopo mínimo recomendado (ordem de execução):
   - **Fix 1 (`_render_slice` D e rect):** usar `pos1`/`pos2` em `x_map`, adicionar `pos1`/`pos2` ao item rect em `convert_capture`, culling de rect fora do canvas Y antes de clampar. *(Mudança pequena, sem risco de contrato — prova imediata: pixels de D e Z voltam a aparecer.)*
   - **Fix 2 (janela do mapa visível):** derivar `i0_win, i1_win` inteiros de `raw["bars"]` (`t_tv[0]` e `t_tv[-1]` mapeados via `t_tv + tz_offset` no `bars.index`, + duração da barra H2 final em M15, ± `--window-pad-bars` default pequeno e explícito ex. `16` barras M15 — **não usar `min/max(mapped_positions)` dos pontos de D/V**). Aplicar em `roi`, `time_anchors` (inteiros em `[i0_win, i1_win]`), `time_scale`, `time_range`, `image_size`, `_render_pages` (`range(i0_win, i1_win, step)` passado por parâmetro), `_render_overview` (`b0=i0_win, b1=i1_win` por parâmetro) e `meta["window"]`. **Não fatiar `bars`** e passar o mesmo `bars` para `build_source`/`iter_touches`.
   - **Fix 3 (extrapolação futura por calendário de negociação + `_pos_to_iso` sem clamp quando coberto):** máscara empírica `(weekday, hour, minute)` por maioria nas últimas ~4–6 semanas de `bars.index` (funciona até com fixture irregular) → grade M15 futura (e passada opcional) → `pos` de `_bar_position` nessa grade concatenada; `_pos_to_iso` estendido usando essa grade para `pos` fora de `[0, n-1]` em `verticals[].time`, `zones[].time_*`, `nodes[].time`, `annotations[].time`. Adicionar `verticals[].time_utc` com ISO UTC verdadeiro do ponto TV para leitura humana direta (campo aditivo extra — `ZoneMap` aceita extra).
   - **Fix 4 (`price_scale` da janela visível):** excluir `price` de `LineToolVertLine` de `point_prices`; calcular faixa de `high/low` de `bars[i0_win:i1_win+1]` + H próximas da faixa + **valores de cada D avaliados em `j_a/j_b` (interseção do segmento com `[i0_win, i1_win]`)**, margem ~6–8%. Garantir `p_lo < p_hi` (`a < 0`).
   - **Fix 5 (`tv.js` cores rect/text + `props_keys` diagnóstico)**: editar `DUMP_DRAWINGS` com `pickColor` fallback + `props_keys` filtradas quando aplicável e `fill_color`/`fill_transparency` se existirem; rodar `node --check` (sem abrir Chrome/CDP; validação ao vivo fica para quando o usuário quiser capturar de novo). No conversor, opcionalmente aceitar `dr.get("fill_color")` no `zones` se `color` nulo (fallback atual já preserva não-quebra).
   - **Fix 6 (warnings/`alinhamento_parcial`/`meta`)**: ajustar condições e textos para refletir o método real pós-fix (`matched_bars`, contagem real de pontos extrapolados por calendário).

4. **Testes (adicionar positivos + negativos em `VisionMap/python/tests/test_tv_drawings_to_zonemap.py` e manter os 3 existentes verdes, ajustando `test_convert_synthetic_end_to_end` sem enfraquecer tolerância `1e-6`):**
   - **Render D e rect por pixels (`cv2.imread`):** fixture com 1 D de cor única conhecida (`rgba(r,g,b,1)` → BGR exato) e 1 rect de outra cor única (e `color` não nulo via fixture de teste direta) posicionados **dentro da janela visível da fixture**. Abrir `overview.png` e a(s) `pages/page_*.png` com `cv2.imread` e contar pixels com aquela BGR (tolerância pequena se `LINE_AA`, ex. distância L1 < 30 ou checar cor exata para H/V/rect borda que usa `thickness=1` sem AA) → **deve ser > 0 e aparecer perto da coordenada X esperada** (`x_local ≈ x_map(pos)` na página correta; antes do fix dava **0** pixels — provar isso mentalmente no desenho do teste!). Incluir caso negativo de culling: rect totalmente acima do `price_scale` não pinta faixa na primeira linha útil (`y=PAD_TOP` ou `y=40` longe do header).
   - **Janela e ausência de look-ahead nos toques:**
     - Fixture com histórico `bars` de vários meses (ex. 2026-06 a 2026-12 com fins de semana), `raw["bars"]` cobrindo só a última janela visível (ex. últimas ~50 barras H2), H e D existentes. Após `convert_capture`:
       - `meta["pages"]` cobre apenas barras dentro de `[i0_win, i1_win]` (nº de páginas pequeno, coerente com `(i1_win-i0_win)`/`page_bars`), não começando em `bar_start=0` de meses atrás;
       - `build_source(zonemap_path, bars).t0` e `.t1` iguais a `bars.index[i0_win]` e `bars.index[i1_win]` (dentro de tolerância de unidade);
       - **`touch_catalog.csv` não tem NENHUM `ts` fora de `[bars.index[i0_win], bars.index[i1_win]]`** (ler CSV com `pandas.read_csv`, converter `ts` via `pd.Timestamp`/`_naive_ts` preservando dígitos, comparar contra `bars.index[i0_win]` e `bars.index[i1_win]`). Este teste **falha no código atual** (que produz toques 2 anos antes) e passa após o fix — excelente regressão!
   - **Extrapolação futura coerente e `verticals[].time` sem clamp:**
     - Fixture com 2–3 V futuras em datas distintas (ex. `+10`, `+22` e `+45` dias corridos após o fim do CSV) + V dentro da janela:
       - os `time` em `verticals[]` dos V futuros são **todos diferentes entre si** e **diferentes de `_iso_wall(bars.index[-1])`** (no código atual todos viram `bars.index[-1]` → falha antes do fix!);
       - `pixel_x` (`x(pos)`) **estritamente crescente** na ordem cronológica dos V;
       - os `time` (convertidos para `pd.Timestamp` naive preservando dígitos) têm **datas próximas das datas `t_utc` alvo + `tz_offset`** (tolerância máx de ~2–3 dias de calendário para cobrir fim de semana/feriado — e muito menor que os +16/+23 dias do bug!);
       - posições `pos = (pixel_x - intercept)/slope` dos V futuros têm diferença correspondente a **barras de negociação** (ex. distância de fim de semana entre dois V separados por 7 dias corridos ≈ 5 dias úteis de M15 na fixture, não 7 dias × 24h de minutos). Positivo e negativo (monotonicidade estrita + não igualdade de timestamps + fail-closed antigo preservado).
   - Rodar na sequência (workdir = raiz):
     - `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests/test_tv_drawings_to_zonemap.py -q`
     - `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests/test_zone_sources.py VisionMap/python/tests/test_touch_audit.py -q`
     - Suíte completa: `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q` com **timeout ≥ 300000 ms** (baseline **500 passed**, ~178 s; novo esperado 500 + novos testes, 0 falhas). `PythonAI/` não tocado → não obrigatório rodar `PythonAI/tests` (só se tocar lá).

5. **Regenerar lote real e verificar por pixels/geometria ANTES de devolver ao usuário:**
   - Comando: `.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.tv_drawings_to_zonemap --root magic/tv_mapas --mt5 --mt5-count 50000` (1 execução só — usa MT5 internamente uma vez).
   - Saída sobrescrita em `magic/tv_mapas/teste_bigmap/zonemap/tv_20261229_161603_teste_bigmap/` (`_render_pages` já remove `page_*.png` obsoletos — linhas 815–816).
   - Conferência automatizada por script Python (ler `zonemap.json`/`meta.json`/`touch_catalog.csv` e PNGs com `cv2.imread` — sem chamar `_load_bars` de novo no script de verificação!):
     - nº de páginas pequeno e cobrindo a janela do mapa (`ts_start` ~`2026-11-23` menos margem, `ts_end` ~`2026-12-29` fim da barra viva + margem); nenhuma página começando em `2024`/`2025`;
     - **diagonais desenhadas:** contar pixels pretos `(bgr ≈ (0,0,0)..(60,60,60))` ao longo da polilinha teórica de pelo menos 3 diagonais conhecidas dentro de uma página (ex. calculando `y_local` da reta `p(j)` para vários `j` da página via `price_scale.a/b` e `xfit` local da página) → **fração alta (ex. > 50% das amostras com pixel escuro num raio de ±2 px)** em vez de ~0 de antes; contagem de pixels de borda/cor do retângulo coerente com visibilidade Y (se rect fora da faixa de preço, confirmar que não pinta artefato no topo);
     - **V vermelha** BGR `(69, 54, 242)` (conversão de `rgba(242,54,69,1)` via `_rgba_to_bgr`) presente nas páginas que cobrem `pos` da V vermelha (`~47908`) — confirmar >100 px daquela cor na coluna esperada; **não** exigir V vermelha no `overview` se sua janela `i0_win` começar depois de `25/11` (verificar se ela entra no `roi` — `25/11` é DEPOIS de `23/11`, então **a V vermelha ESTÁ DENTRO da janela visível `[Nov 23, Dec 29]` do nosso `bars` M15**! Ela só estava fora da tela do `_chart.png` porque o TV tinha mais barras à esquerda carregadas naquela escala? — **espera: revisar isso com atenção!**).
       - **Nota de reconciliação importante sobre a V vermelha:** o TV tem barras `k=0..299` (`2026-11-23T10:00Z` a `2026-12-29T14:00Z`) e a V vermelha está em **`k=26` (`2026-11-25T14:00Z`)**, que **é uma barra presente em `raw["bars"]`**! Então por que `x(k=26)` com `barSpacing=4.5926` deu `-390 px` (fora da tela)?
         - Porque **a viewport renderizada do TV não mostra todas as 300 barras de `timeScale._points`** (ou `barSpacing` real é maior que `4.59`, ou `x=344.5`/`840.5` não são `k=186`/`k=294`!). Verificar: se o pane tem largura `910-56 = 854 px` e mostra barras de `k` a `299`, com `barSpacing=4.5926` o número de barras H2 que cabem em 854 px é **`854 / 4.59 = 186` barras H2** — ou seja, a tela mostra apenas **~186 das 300 barras** (`k` de `~113` a `299`, começando em ~`2026-12-08` e NÃO `2026-11-23`!) — ou as V visíveis são outras!
         - Alternativa: se `x=344.5` e `x=840.5` são **duas outras V** (ex.: V em `k=294` em `x=840.5` e V futura? Não, futuras são >299 e estariam à direita de `k=294` em `x>840.5` — poderiam `x=344.5` ser V de data anterior a `186`? V pretas entre 26 e 294 não existem na lista de 14 V! V pretas são em `2026-08-25`, `Oct 9`, `Sep 16`, `Nov 6`, `Sep 9`, `Sep 24`, `Jan 9 (fut)`, `Dec 29 (294)`, `Jan 20`, `Jan 31`, `Jan 28`, `Nov 6`, `Dec 15 (186)`, `Jan 28` — **as únicas V pretas entre Aug e Dec 29 são `Aug 25`, `Sep 9`, `Sep 16`, `Sep 24`, `Oct 9`, `Nov 6`, `Dec 15`, `Dec 29`**!). Pelo método H2-candles do passo 2 acima você descobre **exatamente** quais barras `k` estão visíveis no `_chart.png` (talvez o viewport visível comece em ~`k=113` (`2026-12-08`) e não em `k=0` (`11-23`), ou `barSpacing` seja ~`2.8 px` mostrando ~300 barras — **mas aí `x=344.5` e `x=840.5` não podem ser `186` e `294` com `barSpacing=2.8`**, pois o espaço seria `(294-186)*2.8 = 302 px` e não `496 px`!).
         - **Conclusão honesta do que está provado vs hipótese:** está provado que `x=344.5` e `x=840.5` estão a `496 px` uma da outra e são as duas únicas V pretas verticais cheias visíveis, e que a V vermelha não está visível. A identificação `x=344.5 ↔ k=186` e `x=840.5 ↔ k=294` é **a hipótese mais forte** (são as duas únicas V pretas na metade final do período, e `4.59 px/H2` casa com o espaçamento de wicks visto no ASCII), e implica que a tela visível mostra **~186 barras H2 (~últimas 4 semanas: `~08/12` a `29/12`)**, embora `timeScale._points` tenha 300 barras carregadas (muitas fora da tela à esquerda!). **Por isso o passo 2 (casar OHLC das velas com envelopes verticais) é ESSENCIAL antes de definir `i0_win` pela janela visível:**
           - Se o casamento confirmar `x_299 ≈ 863.5` e `barSpacing ≈ 4.59` com `x(k=113)` na borda esquerda (`k_vis_first ≈ 113`, `t_tv[113]` ≈ início de Dezembro), então a **janela realmente visível no screenshot do TV** é **`[x_px≥56]` em barras `k`, não `k=0..299` de `timeScale._points`!** Nesse caso, para o `roi`/janela do mapa bater com o que o usuário vê no `_chart.png`, convém usar **`k` visíveis inferidos pelo casamento dos candles** (ou expor `--tv-visible-from` opcional) — ou usar a janela completa `raw["bars"]` (`23/11..29/12`) sabendo que ela inclui ~3 semanas de barras `timeScale` carregadas fora da tela do PNG. Decidir com o número real do casamento de candles e explicar ao usuário! Se preferir manter o default simples e robusto sem depender de detector de velas: usar `raw["bars"]` inteiro (`k=0..299`, 23/11→29/12) já elimina os 80% de toques de 2024–2025 (cairia de 1.541 toques para algo da ordem de dezenas/centenas dentro de 2.284 barras — bem mais limpo que 2 anos) e mantém a V vermelha (`25/11`, dentro de `23/11..29/12`) e a V de `06/11` parcialmente fora só à esquerda. Documentar os dois números (`k` de `raw["bars"]` vs `k` visível por pixels) em `meta.json` e mostrar caminho ao usuário para ele escolher se quer `roi` mais curto igual ao recorte do screenshot.
     - `price_scale` `min/max` perto da faixa dos candles visíveis (~`3500..3850`, não `3288..4947`);
     - `touch_catalog.csv`: **0 linhas fora de `[i0_win, i1_win]`** (conferir comparando `ts` com `meta["window"]`); total de toques muito menor que 1.541 (sem história de 2024–2025);
     - V futuros em `zonemap.json["verticals"]` com `time` distintos e datas de Jan/Fev 2027 coerentes (não todos `2026-12-29`).
   - Entregar ao usuário em português (conciso, honesto): o que foi corrigido, suíte (`N passed`), caminhos completos de `overview.png` e `pages/page_*.png`, e orientação para **comparação visual com `_chart.png`** explicando quais desenhos não estão no recorte do screenshot do TV e por quê (H vermelha `4064.91` acima da tela; rect `3940–4197` e texto `TMT` `4127.4` acima da tela; V vermelha `25/11` possivelmente fora da viewport visível à esquerda conforme `barSpacing` — confirmar com o resultado do passo 2 antes de afirmar essa parte!).

6. **Fechamento da sessão (mesmo se não terminar tudo — protocolo «minha vez» §7.2 AGENTS):**
   - Atualizar este handoff (nova subseção §9 ou atualizar status no topo), `Colaboradores/CEO/README.md` (nova entrada no topo de `## Última atividade` com última atividade, o que está fazendo, próximo passo concreto e bloqueios) e `dica.txt` (append-only: resumo de resultado/testes/verificação).
   - **Commit/push SOMENTE se o usuário pedir explicitamente** (`[VISIONMAP]`, stage seletivo caminho a caminho, `.\sync.ps1` antes, suíte verde na hora). Nunca `git add -A`. Não alterar `DECISIONS.md` sem processo de gate (D56 atual; D57+ livre, fora do escopo desta tarefa). Não matar uvicorn `:8000`; não fazer reload em aba logada do TradingView.

---

## 8.9 VERIFICAÇÃO FINAL DO SALVAMENTO (2026-12-29 ~19:20) — só JSON/PNGs existentes, sem MT5; **prevalece sobre estimativas anteriores da §8**

Conferido direto em `magic/tv_mapas/teste_bigmap/tv_20261229_161603_teste_bigmap_drawings.json`, `.../zonemap/tv_20261229_161603_teste_bigmap/{zonemap.json,meta.json,pages/*.png,overview.png}` e fonte (`tv.js`, `tv_drawings_to_zonemap.py`, `zone_sources.py`), **sem chamar `_load_bars`/MT5** e sem editar código de produção/teste. Corrige 2 imprecisões minhas que estavam na §8 (cobertura das 14 D e identificação visual de pixels).

### 8.9.1 `barSpacing` e viewport real do TV — PROVADOS (não é mais hipótese; passo 2 do §8.8 vira só checagem opcional)
- `raw["bars"]` tem `300` entradas `index = 0..299` (`timeScale._points`), `t[0] = 2026-11-23T10:00:00Z` (`k=0`), `t[-1] = 2026-12-29T14:00:00Z` (`k=299`), `interval="120"` (H2).
- As 14 V têm `k` exato em `raw["bars"]` (ou estão fora de `k=0..299`):
  - Dentro de `k=0..299` (apenas **3 V**!): `4V24xJ` (**V vermelha**) `t=2026-11-25T14:00Z` → **`k=26`**; `IhVGez` (preta, `lw=2`) `t=2026-12-15T02:00Z` → **`k=186`**; `1Uc7U2` (preta, `lw=2`) `t=2026-12-29T04:00Z` → **`k=294`**.
  - Fora de `k=0..299` (11 V): `R4gh0N` (`Aug 25`, `lw=4`), `hv1dKq` (`Sep 9`), `EmQlvn` (`Sep 16`), `fWjNoJ` (`Sep 24`), `FJfRY9` (`Oct 9`, `lw=4`), `Vovqr7` (`Nov 6`) antes de `k=0`; `VWY7xN` (`2027-01-09`), `NJfM50` (`2027-01-20`), `InSFtU` (`2027-01-28`), `JvaHDp` (`2027-01-31`), `3ML2DC` (`2027-02-11`, `lw=4`) depois de `k=299`.
- No `_chart.png`, os **2 únicos segmentos verticais pretos cheios** estão a `496 px` de distância (`x=344.5` e `x=840.5`), e são as V de `k=186` (`Dec 15`) e `k=294` (`Dec 29` — as únicas 2 V pretas entre Nov 6 e o fim, e ambas dentro da tela à direita):
  - **`barSpacing = 496 / (294 - 186) = 496 / 108 = 4.59259259... px` por barra H2** (valor exato racional `124/27`).
  - **`x_tv(k_logical) = 840.5 + (k_logical - 294) * (496/108)`** → `x_tv(299) = 863.46` (última barra `k=299` fica a `~46.5 px` da borda direita do pane `x≈910`, ou seja `~10` slots H2 de margem futura à direita: `910` corresponde a `k_logical ≈ 309.13`).
  - **V vermelha (`point.index=26`, `k=26`) na tela do TV:** `x_tv(26) = 863.46 - 273*4.592593 = -389.3 px` → **fora da tela à esquerda** (por isso o usuário não vê a V vermelha no `_chart.png`, embora ela seja o eixo central dos desenhos!).
  - **Borda esquerda visível do pane no `_chart.png`** (`x_pane_left ≈ 56 px`): `k_logical_left = 294 + (56 - 840.5)/4.592593 ≈ 123.17` → primeiro `k` visível ≈ **`k=123` (`t = 2026-12-07T20:00Z`)** (`k=124` = `2026-12-07T22:00Z`, `k=125` = `2026-12-08T00:00Z`).
  - **Conclusão cravada:** `timeScale._points` (`raw["bars"]`, `k=0..299`, `23/11`→`29/12`) contém **~123 barras H2 (`23/11` a `07/12`, ~3 semanas) que NÃO estão visíveis no recorte do `_chart.png`** (estão carregadas na timeScale, rolada para fora à esquerda). Por isso:
    - Na **tela do TV** aparecem: só as **2 V pretas** (`Dec 15`, `Dec 29`), as **H dentro de `~3537..3841`**, os **trechos das D que passam pela janela `~Dec 7 → Dec 29` e `~3537..3841`** (as 4 esquerdas `D2,D9,D10,D12` terminam em `25/11` → estão 100% à esquerda do recorte do `_chart.png`, fora da tela!). Ou seja, na tela do TV há **~10 D visíveis** (6 longas + 4 direitas) e nenhuma das 4 esquerdas.
    - Na **janela `raw["bars"]` (`k=0..299`)** do nosso mapa (default recomendado): entram as **3 V** (`V1` vermelha `25/11` perto da esquerda em `(47911-47708)/(49999-47708) ≈ 8.8%` da largura, `V9` `15/12`, `V5` `29/12`) e em cada lado da V vermelha aparecem 10 D (6 longas + 4 daquele lado). Explicar isso ao usuário na entrega — não é bug, é janela `timeScale._points` vs recorte de tela; se ele preferir `roi` igual ao recorte exato do `_chart.png`, usar `k` inicial `123` (`2026-12-07T20:00Z`, ou expor CLI `--tv-visible-from-k`/`--window-start-utc`).
  - **Opcional no `tv.js` (BUG 5 / captura futura):** gravar também `out.bar_spacing` e `out.visible_logical_range` lidos por `try/catch` de `m.timeScale()` (`ts.barSpacing()`/`ts._barSpacing`; `ts.getVisibleLogicalRange()`/`ts.visibleLogicalRange()`/`ts._visibleLogicalRange`, convertendo `{from,to}` ou `[from,to]` com `unwrap`) — nas próximas capturas via `tv.ps1` o conversor passa a ter o range visível exato sem precisar inferir por pixels. Validar com `node --check` apenas; **não** abrir Chrome/CDP nem dar reload na aba logada sem avisar o usuário. O passo 2 do §8.8 (casar velas H2 com pixels para estimar `barSpacing`) fica **desnecessário** (já sabemos `barSpacing = 4.592593` exato e `x_299 = 863.46`); só rode se quiser confirmar `x_299` em candles independentemente.

### 8.9.2 Mistério de `point.index` RESOLVIDO (regra exata verificada em todos os 45 pontos com `time_utc`) — continuar ignorando `point.index` para `pos`, usar `t_utc`
- Os pontos brutos têm chaves `index`, `price`, `time_utc`, `interval` — **exceto os 18 pontos H (`LineToolHorzLine`, 18×1 = 18 pontos) que têm `time_utc: None` e `point.index: 0`** (48 desenhos, total de pontos = 63; 45 com `time_utc`, 18 sem `time_utc` — confere com 12 pontos de D/V dentro de `raw["bars"]` + 33 fora = 45).
- **Regra de TV para `point.index` (0 divergências nos 45 pontos):**
  1. **`t` dentro de `raw["bars"]`** (12 pontos de V/D, `k=0..299`): `point.index == k` exato (`point.index - k = 0` em **12/12**). `k` é o índice lógico de **barra negociada H2** na `timeScale` (pula fds).
  2. **`t < t_tv[0]`** (18 pontos: todos os de `Aug 25`, `Sep 9/16/24`, `Oct 9`, `Nov 6`): `point.index == (t - t_tv[0]) / 7200s` exato em **18/18** (extrapolação linear em **horas de parede de 2h** a partir de `k=0`; ex.: `Aug 25 00:00Z` → `-1085`).
  3. **`t > t_tv[-1]`** (15 pontos: todos os de `Jan 2027` e `Feb 2027` mais os D com pontos futuros): `point.index == 299 + (t - t_tv[-1]) / 7200s` exato em **15/15** (horas de parede de 2h a partir de `k=299`; ex.: `2027-01-09T00:00Z` → `424`, `2027-02-11T08:00Z` → `824`).
  4. `point.interval` **NÃO** indica timeframe confiável do ponto: varia até dentro do mesmo desenho (`05JwDC` tem `interval="1D"` num ponto e `"120"` no outro; `R4gh0N` tem `"240"`). Não usar.
- **Por que isso não muda nosso design (e reforça o fix Bug 3):** `u` em `_tv_ordinal` já reproduz `u = (m-1) + (t - t_tv[-1])/7200` para futuros (= `point.index - 299` relativo a `k_last`) e `u` interpola em parede entre barras; o erro de posicionamento futuro do código atual vinha de multiplicar `u` por `alpha=7.65018` (fit linear único sobre passos M15 8 e 4) em vez de posição de barra M15 real de sessão, e de `_pos_to_iso` clampar tudo em `n-1`. Manter `time_utc` como fonte (`t_corr = t_utc + tz_offset`) + **calendário de negociação estendido `cal_index`** (Bug 3) continua sendo a solução exata e consistente com as velas M15 e `ZoneMapSource`.

### 8.9.3 Geometria real das 14 D — leque espelhado nos DOIS polos da V vermelha `V1` (`4V24xJ`, `pos=47911.0`, `t_utc=2026-11-25T14:00Z`)
`pos` abaixo foi recalculado exato de `zonemap.json` por `(pixel_x - PAD_X)/px_per_bar` com `PAD_X=80.0`, `px_per_bar=4.0` (`pos` em linhas M15 do `bars` de 50.004 linhas):

| `id` zm | `tv_id` | span `t_utc` (`min→max`) | `pos1` | `pos2` | lado de `V1` (`pos=47911`) |
|---|---|---|---|---|---|
| D0 | `05JwDC` | `08-25 00:00 → 2027-02-11 10:00` | `41797.0` | `54021.2` | longa inteira |
| D1 | `y7vpjX` | `08-25 00:00 → 2027-02-11 06:00` | `41797.0` | `54005.9` | longa inteira |
| D2 | `COrnk6` | `08-25 00:00 → 11-25 14:00` | `41797.0` | `47911.0` | **esquerda** (termina em `V1`) |
| D3 | `1cGW5U` | `11-25 14:00 → 2027-02-11 06:00` | `47911.0` | `54005.9` | **direita** (começa em `V1`) |
| D4 | `uSYyYb` | `08-25 00:00 → 2027-02-11 08:00` | `41797.0` | `54013.5` | longa inteira |
| D5 | `jQSMe4` | `11-25 14:00 → 2027-02-11 06:00` | `47911.0` | `54005.9` | **direita** |
| D6 | `U6XOSH` | `11-25 14:00 → 2027-02-11 10:00` | `47911.0` | `54021.2` | **direita** |
| D7 | `KD2HIT` | `08-25 00:00 → 2027-02-11 08:00` | `41797.0` | `54013.5` | longa inteira |
| D8 | `rAnqte` | `08-25 00:00 → 2027-02-11 10:00` | `41797.0` | `54021.2` | longa inteira |
| D9 | `3VRyAB` | `08-25 00:00 → 11-25 14:00` | `41797.0` | `47911.0` | **esquerda** |
| D10 | `2oHhIR` | `08-25 00:00 → 11-25 14:00` | `41797.0` | `47911.0` | **esquerda** |
| D11 | `6a6Wuv` | `08-25 00:00 → 2027-02-11 08:00` | `41797.0` | `54013.5` | longa inteira |
| D12 | `pWYACp` | `08-25 00:00 → 11-25 14:00` | `41797.0` | `47911.0` | **esquerda** |
| D13 | `uF8seW` | `11-25 14:00 → 2027-02-11 08:00` | `47911.0` | `54013.5` | **direita** |

- Todas as 14 D são `color = rgba(0, 0, 0, 1)` (**pretas**, `lw=2`, `linestyle=0`, `extendLeft`/`extendRight` não capturados no `tv.js` atual — `null`).
- **Dois polos de preço exatos sobre a V vermelha (`t_utc=2026-11-25T14:00Z`):**
  - **Polo baixo `~3427.51`** (`3427.5051..3427.5137`): chegam 2 raios da esquerda (**D2** de `4700.60` e **D12** de `4064.93`) e partem 2 raios para a direita (**D3** para `4700.63` em Fev/11 e **D13** para `4065.57` em Fev/11).
  - **Polo alto `~4700.61`** (`4700.5999..4700.6222`): chegam 2 raios da esquerda (**D9** de `4064.93` e **D10** de `3427.56` em Ago/25) e partem 2 raios para a direita (**D5** para `4065.88` e **D6** para `3431.19` em Fev/11).
  - **3 colunas de referência V grossas (`lw=4`, pretas exceto a central vermelha):** `V0` `R4gh0N` `Aug 25` (`pos=41797`), **`V1` `4V24xJ` vermelha `Nov 25 14:00Z` (`pos=47911`)**, `V2` `3ML2DC` `Feb 11 08:00` (futura, `pos=54013.5` por extrapolação antiga — vai mudar com Bug 3). As 6 D longas ligam níveis `Aug 25` diretamente a níveis `Feb 11` cruzando a região entre os polos.
- **Domínio de `ZoneMapSource` (`zone_sources.py:264–305`):**
  - `t_lo/t_hi` = `_x_to_ns(x_from/x_to)` → `_pos_to_ns(pos)` que **clampa `pos > n-1` em `self._ts_ns[-1]`** (`bars.index[-1]`). Para D com `pos2 > n-1` (todas as longas e direitas), `t_hi` vira `bars.index[-1]` — **inofensivo dentro do `roi` da janela (`i1_win <= n-1`)**, e `price(idx) = m*idx + b` usa `m = (p1-p0)*s/(x2-x1)` em `idx` (posição de linha) → preço exato em qualquer `j` da janela.
  - Como `ZoneMapSource` **não** extrai preço de segmentos fora de `[t_lo, t_hi]` (`_price_fn` devolve `NaN` fora de `lo..hi` e `zones_at` filtra `t_lo <= t <= t_hi`), as 4 D esquerdas (`D2,D9,D10,D12`) **só geram toques até `2026-11-25 15:00` (rótulo)** e as 4 D direitas (`D3,D5,D6,D13`) **só a partir de `2026-11-25 15:00` (rótulo)** — **consistente com o desenho em segmento finito de `_render_slice`** (`_clip_segment` entre `(x(pos1),y(p1))` e `(x(pos2),y(p2))` após Bug 1). Não estender reta infinita em nenhum dos dois!

### 8.9.4 Mapa exato das 14 V (`V#` zm ↔ `tv_id`, `pos` exato, `time` antigo defeituoso) e rect/texto
| `id` zm | `tv_id` | `t_utc` | `pos` atual | `time` atual em `zonemap.json` (Bug 3) | `lw` | cor |
|---|---|---|---|---|---|---|
| V0 | `R4gh0N` | `2026-08-25T00:00Z` | `41797.0` | `2026-08-25T01:00:00Z` | 4 | preta |
| V1 | `4V24xJ` | `2026-11-25T14:00Z` | `47911.0` | `2026-11-25T15:00:00Z` | 4 | **`rgba(242,54,69,1)` → BGR `(69,54,242)`** |
| V2 | `3ML2DC` | `2027-02-11T08:00Z` | `54013.5` | `2026-12-29T17:00:00Z` (clamp!) | 4 | preta |
| V3 | `FJfRY9` | `2026-10-09T06:00Z` | `44847.0` | `2026-10-09T07:00:00Z` | 4 | preta |
| V4 | `VWY7xN` | `2027-01-09T00:00Z` | `50953.5` | `2026-12-29T17:00:00Z` (clamp!) | 4 | preta |
| V5 | `1Uc7U2` | `2026-12-29T04:00Z` | `49955.0` | `2026-12-29T05:00:00Z` | 2 | preta |
| V6 | `NJfM50` | `2027-01-20T04:00Z` | `51978.6` | `2026-12-29T17:00:00Z` (clamp!) | 2 | preta |
| V7 | `JvaHDp` | `2027-01-31T00:00Z` | `52973.1` | `2026-12-29T17:00:00Z` (clamp!) | 2 | preta |
| V8 | `Vovqr7` | `2026-11-06T06:00Z` | `46683.0` | `2026-11-06T07:00:00Z` | 2 | preta |
| V9 | `IhVGez` | `2026-12-15T02:00Z` | `49132.0` | `2026-12-15T03:00:00Z` | 2 | preta |
| V10 | `EmQlvn` | `2026-09-16T14:00Z` | `43315.0` | `2026-09-16T15:00:00Z` | 2 | preta |
| V11 | `hv1dKq` | `2026-09-09T16:00Z` | `42863.0` | `2026-09-09T17:00:00Z` | 2 | preta |
| V12 | `fWjNoJ` | `2026-09-24T10:00Z` | `43851.0` | `2026-09-24T11:00:00Z` | 2 | preta |
| V13 | `InSFtU` | `2027-01-28T18:00Z` | `52766.6` | `2026-12-29T17:00:00Z` (clamp!) | 1 | preta |

Nota: as `pos` de V futuras acima (`54013.5`, etc.) ainda são da extrapolação antiga (`alpha*u+beta`); após Bug 3 elas mudam para posições de barra M15 do calendário estendido (maiores/mais à direita conforme sessão) — as `pos` de **V0,V1,V3,V5,V8,V9,V10,V11,V12** (dentro do CSV) são exatas e não mudam.
- **18 H:** 17 pretas (`lw=4`: 11; `lw=1`: 4; `lw=2`: 2) e **1 H vermelha** (`rgba(242,54,69,1)`, `lw=4`) em **`price = 4064.9056945769507`** (acima da faixa visível do TV `3537–3841`).
- **Rect `UITiZY` (`Z0`):** pontos `(2026-11-06T04:00Z, 4196.8884)` e `(2026-12-15T08:00Z, 3940.5014)` → `pos1=46675.0, pos2=49156.0`, `x1=186780.0, x2=196704.0`, `price_top=4196.888`, `price_bottom=3940.501`, `color=None`, `lw=2` (`zones[0]["color"]` saiu `'rgba(180, 0, 0, 1)'` de fallback `_NAV`). Na `price_scale` antiga (`3288.26..4946.92`, `a=-2.51313`, `b=5122.84`, `y_top=70`, `y_bottom=730`), o rect cai em **`y=368.45..470.47` (DENTRO do canvas Y!)** — ele sumiu **somente** por causa do duplo `x_map` (Bug 1), não por Y antigo! Após Bug 4 (`price_scale` ~`3500..3850`), `3940.5` e `4196.9` ficam **acima de `p_hi`** (`y` negativo) → a guarda de culling Y do BUG 1 passa a ser essencial para não pintar faixa de 1 px no topo (`y=0`). Idem **texto `TMT` (`zjc5iz`)**: `t_utc=2026-11-16T06:00Z` (`pos≈47232`, antes de `i0_win≈47708` → fora da janela default e fora da tela do TV), `price=4127.40` (acima da `price_scale` nova → não desenha por Y).
- **Outros valores da `price_scale`/`roi` atuais:** `price_scale = {'min': 3288.259, 'max': 4946.923, 'step': 39.9757, 'y_top': 70.0, 'y_bottom': 730.0, 'a': -2.5131275, 'b': 5122.842}`, `roi = {'x0': 80.0, 'y0': 70.0, 'x1': 200092.0, 'y1': 730.0}` (`x(n-1) = 80 + 50003*4 = 200092`). Constantes do converter (`linhas 55–75`): `PAD_X=80, PAD_TOP=70, PAD_BOTTOM=70, PAD_RIGHT=80, CANVAS_H=800, OVERVIEW_MAX_W=8000, PAGE_OVERLAP=0.05`, `_BUY=(0,180,0)` (verde), `_SELL=(0,0,220)` (vermelho-alaranjado BGR), `_GRID=(235,235,235)`, `_NAV=(0,0,180)`.

### 8.9.5 Verificação por pixels nos PNGs defeituosos atuais — prova real e armadilhas de contagem
Medido com `cv2.imread` (sem MT5):
- **BUG 1 confirmado (0 D e 0 rect desenhados em todos os 36 arquivos e no `overview.png`):** prova analítica fechada para D (`x1_buggy = x_map(it["x1"])` mínimo fica `> 474.000` px em todas as páginas, `xmax ≈ 5995`, logo `_clip_segment` (`linha 345: if x2 < xmin or x1 > xmax: return None`) devolve `None` sempre) e para rect (`x1_buggy > x2` em todas as páginas, `if x1 <= x2` falso — mesmo em `page_034/035` onde o rect cairia em `y=368..470` e X local ~`700–1200` px se estivesse certo).
- **Armadilha de contagem de cor (não caia nessa na verificação):**
  - `(0,0,0)` aparece com **~390 mil pixels por página** — NÃO são D! São as **17 H pretas** (`11` de `lw=4` + `4` de `lw=1` + `2` de `lw=2` ≈ `312 mil` px de largura cheia) **mais as V pretas** (`lw=4/2/1`, até ~`12–20 mil` px por página onde cruzam) e bordas/anti-aliasing. As **velas são verdes `(0,180,0)` e BGR `(0,0,220)`** (`_BUY`/`_SELL`), não pretas (`~5–6 mil` px cada cor por página), e marcadores de toque somam mais `(0,180,0)`/`(0,0,220)`/`(0,0,255)`.
  - `(69, 54, 242)` (BGR da vermelha `rgba(242,54,69,1)`) aparece com **~29.000–33.500 px em TODAS as páginas** — porque existe a **H vermelha `4064.9057` (`lw=4`)** que pinta as linhas **`y = 419..423`** na largura inteira de todas as páginas! Na `page_035.png`, porém, contando por **colunas com >200 pixels vermelhos**, encontrei exatamente **`x = 3090..3094` (5 colunas de largura, máx. `710` pixels vermelhos na coluna `3090`, de ~770 linhas úteis)** → **a V vermelha `V1` ESTÁ corretamente desenhada na `page_035`** na posição exata esperada (`x_local = x_map(47911.0) = 80 + 4*47911 - 47158*4 = 3092`). Nas páginas sem V vermelha (`page_033`, `034`, `036`), não há colunas com >200 px vermelhos (só a faixa horizontal de 5 linhas).
  - **Regra para verificação pós-fix no lote real (atualizar mentalmente o item 5 do §8.8):**
    - **D preta em PNG real:** não contar `(0,0,0)` global; contar amostras **sobre a polilinha esperada** `y_local = (p(j)-b)/a`, `x_local = (PAD_X + j*px_per_bar - b0*px_per_bar)` (na página/overview correta), preferencialmente em `j` longe de `±4 px` das linhas H (`y` das H dentro de `price_scale`) e de colunas de V (`±4 px`), exigindo fração alta (`> 60%`) com pixel escuro (`max(BGR) < 90`) num raio de `±2 px` — e opcionalmente pintar D de teste sintético com **cor RGB única não preta e não vermelha** (ex. `rgba(10, 120, 220, 1)` → BGR `(220, 120, 10)`) para teste pixel-exato isolado de H/V/candles. Para rect em teste sintético, usar cor única própria (`color` não nulo no dict de teste) e checar contorno na caixa esperada.
    - **V vermelha no lote real regenerado:** exigir coluna vertical com **`> 400` pixels vermelhos (`dist L1 a (69,54,242) < 40`)** numa página cuja janela de barras contenha `pos` da V (`~47911`, se `roi` default `raw["bars"]` for usado) — na `overview` também haverá coluna vermelha com centenas de pixels se a altura não comprimir muito (`overview` com janela curta tem `sx` próximo de 1 ou `0.7+` → também visível). Conferir também que **não** há pixels de contorno do rect acima de `PAD_TOP` (culling Y) nem artefato na linha `y=0..70`.
  - **Performance de verificação por pixels:** **NUNCA** usar `np.unique(crop.reshape(-1,3), axis=0)` em PNGs de `5996×800` (estourou timeout de 60 s nesta sessão — custo de sort lexicográfico sobre 4,8M linhas); usar código inteiro 1D `code = (R<<16)|(G<<8)|B` (ou `(b<<16)|(g<<8)|r`) + `np.unique(code, return_counts=True)` ou `np.bincount` (<0,5 s para dezenas de páginas). Escrever scripts temporários de verificação em `C:\Users\Noturno\AppData\Local\Temp\opencode\*.py` (via `write`, evitando aspas do PowerShell) e rodar `.\PythonAI\.venv\Scripts\python.exe` com timeout adequado.

### 8.9.6 Segurança / segredos — ATENÇÃO antes de qualquer commit
- Os arquivos `VisionMap/study/Tradingview/*_state.json` (storageState Playwright) contêm **cookies de sessão (`jwt_refresh`, `jwt_refresh` de múltiplos paths, cookies Google/Facebook etc.)** e **3 deles JÁ ESTÃO RASTREADOS no git** (commitados antes desta sessão):
  - `VisionMap/study/Tradingview/tv_20261228_232859_teste1_state.json`
  - `VisionMap/study/Tradingview/tv_20261228_233307_teste2_state.json`
  - `VisionMap/study/Tradingview/tv_20261228_233426_coldstart_state.json`
- O novo `magic/tv_mapas/teste_bigmap/tv_20261229_161603_teste_bigmap_state.json` está **untracked e NÃO é ignorado** por `.gitignore` (`git check-ignore` não retornou match).
- **Regras imediatas:** nunca `git add` com wildcard/`git add -A` que pegue `*_state.json`; nunca colar conteúdo de `_state.json` em docs/`dica.txt`/resposta ao usuário (nesta janela um print parcial do JSON apareceu só na saída de ferramenta interna — não replicar). Se o usuário pedir commit desta linha de trabalho, fazer **stage caminho por caminho só de** `VisionMap/python/tv_drawings_to_zonemap.py`, `VisionMap/python/tests/test_tv_drawings_to_zonemap.py`, `VisionMap/study/Tradingview/tv.js` (e `tv.ps1`/`README.md` só se intencional e revisado no `git diff`), `Docs/status/HANDOFF-TV-MAPAS-20261229.md`, e artefatos de `magic/tv_mapas/` somente se o usuário quiser commitar imagens/JSON de mapa (excluindo explicitamente `*_state.json`). **Propor ao usuário** (só executar com OK explícito, pois mexe em git/.gitignore e arquivos de sessões anteriores): `git rm --cached` dos 3 `*_state.json` rastreados + entrada `*_state.json` em `.gitignore` (com aviso prévio em `dica.txt`, §2 AGENTS) e orientação de renovar sessão/login do TV/Exness se tokens ativos foram enviados a remoto.

### 8.9.7 Estado do repo/sessão no momento do STOP final (19:2x)
- **Nenhum código de produção/teste modificado nesta janela pós-§7** — `VisionMap/python/tv_drawings_to_zonemap.py` (`904` linhas) e `VisionMap/python/tests/test_tv_drawings_to_zonemap.py` (`3` testes, última suíte completa **500 passed** em ~178 s) estão exatamente como na §7.
- Scripts de diagnóstico preservados em `magic/tv_mapas/_diag/` (`diag_tv_geom4.py`, `diag_tv_x.py`, `diag_tv_x2.py`, `diag_tv_candles.py`, `diag_clock.py`, `diag_clock2.py`, `diag_clock3.py`, `diag_clock4.py`, `diag_ascii.py`, `diag_ascii2.py`, `diag_points.py`). **Aviso:** `diag_points.py` chama `_load_bars(mt5=True, mt5_count=50000)` na linha 12 — **não rodar em paralelo com outro processo MT5**; os resultados dele já estão consolidados aqui (§8.4/§8.9), então o novo chat **não precisa** rodá-lo de novo. Para a checagem pós-fix do lote real, ler só JSON/CSV/PNG (sem MT5).
- Porta CDP **9222 fechada** no fim desta janela (não abrir/reload sem avisar). API/uvicorn em **`:8000`** pode estar rodando — **não matar**. Outra sessão/sessões anteriores deixaram `dica.txt` com entrada D55/score/HFT e `VisionMap/DECISIONS.md` sujo (`D56`; próximo livre `D57+`, **não tocar** sem processo de gate). `sync.ps1` **não** foi rodado neste STOP final (ordem explícita do usuário de salvar e parar imediatamente).



## 8.10 STOP «salve tudo detalhado e para! tudo(stop) vamos continuar depois em outro chat!!!» (2026-12-29 ~20:30 — FIXES 1–6 CODADOS, TESTES NOVOS ESCRITOS, 3 NOVOS TESTES AINDA FALHANDO, LOTE NÃO REGENERADO, NADA COMMITADO)

### 8.10.1 O que foi feito nesta janela («minha vez» §8.8/§8.9)
- `git pull origin feature/boom-strategy` → `Already up to date`; `git status --short --branch` (sujo alheio intacto); `STREAM A assumida por CEO (opencode) em 2026-12-29 20:05 ...` anexada ao fim de `dica.txt` (append-only UTF-8; possivelmente 2 linhas idênticas — primeira `Add-Content` OK, segunda OK após erro de heredoc `python - <<'PY'` no PowerShell: `Missing file specification after redirection operator` / `The '<' operator is reserved for future use`).
- **Segurança §8.9.6 (autorizada pelo usuário «sim vamos» / «sim isso mesmo»):**
  - `git rm --cached` nos 3 arquivos rastreados com cookies `jwt_refresh`: `VisionMap/study/Tradingview/tv_20261228_232859_teste1_state.json`, `VisionMap/study/Tradingview/tv_20261228_233307_teste2_state.json`, `VisionMap/study/Tradingview/tv_20261228_233426_coldstart_state.json` (deleções **staged no índice**, sem commit).
  - `.gitignore` ganhou `# Cookies de sessão CDP do TradingView (jwt_refresh); nunca versionar` + `*_state.json` (arquivo modificado, não staged).
  - Nenhum `*_state.json` foi commitado nem colado em docs/resposta.
- **`VisionMap/python/tv_drawings_to_zonemap.py` (untracked; antes 904 linhas) — Fixes 1–4/6 aplicados, `py_compile` OK:**
  - `_pos_to_iso(index, pos, cal: SimpleNamespace | None = None)` (~linha 102): quando `cal` dado e `pos` fora `[0,n-1]`, interpola em `cal.index` com `p_cal = p + int(cal.past_count)`; fallback ao clamp antigo.
  - Novos `_session_labels(index, window_days=42)` (~133) e `_build_cal_index(index, min_sec, max_sec, *, step_min=15)` (~156) → `SimpleNamespace(index=cal, past_count, n_future, step_min)`; máscara `(weekday,hour,minute)` em ≥50% das semanas; extensão por ticks inteiros conforme `unit` do índice. **Correções já aplicadas:** `Timestamp` não tem `.asi8` → `int(index[0].value)` / `int(index[-1].value)`; `pd.DatetimeIndex(ticks, unit=unit)` falha → `pd.DatetimeIndex(pd.to_datetime(ticks, unit=unit))`.
  - `_point_pos(..., cal=None)` (~370): tenta barra exata em `bars.index` por `time_utc`, depois em `cal.index - cal.past_count`, só depois fallback linear `alpha*u+beta`.
  - `_render_slice` (~442): **Fix 1** — `rect` usa `x_map(it["pos1"])`, `x_map(it["pos2"])` + culling Y (`if bot_raw < 0 or top_raw > height - 1: continue`, linha 483); `D` usa `_clip_segment(x_map(it["pos1"]), ..., x_map(it["pos2"]), ...)` (505–507).
  - `convert_capture(..., window_pad_bars: int = 16)` (~551):
    - `t_corr_all` = `tv["t_arr"]` + `delta_sec` + todos `point.time_utc` + `delta_sec`; `cal = _build_cal_index(...)`; contador `n_extrapolated_points`.
    - Itens: `D` guarda `pos1/pos2`; `V` ganha `"time_utc": pt.get("time_utc")`; `rect` ganha `"pos1": min(pa,pb)`, `"pos2": max(pa,pb)`; annotations `time` usa `_pos_to_iso(..., cal)`.
    - **Fix 2 (janela, sem fatiar `bars`):** `p_vis0/p_vis1` de `tv["t_arr"][0]/[-1] + align["delta_sec"]` via `_bar_position`; `step_min_csv` da mediana de diff; `interval_sec = float(align.get("step_tv_sec", 7200.0))` (**correção: `align["interval_sec"]` não existe → `KeyError`**); `extra_bars = max(0, round(interval_sec/(step_min_csv*60))-1)`; `i0_win=max(0, floor(p_vis0-pad))`, `i1_win=min(n, ceil(p_vis1+extra_bars+pad)+1)`, fallback `0,n` se `<2`; `roi`, `image_size["w"]`, `time_anchors` (np.linspace em `[i0_win, hi_anchor]`), `t_start/t_end`, `time_scale` (`x_left=x(i0_win)`, `x_right=x(i1_win)`), `nodes` todos na janela. `time_range` e `meta["csv_range"]` = `[t_start,t_end]` da janela.
    - **Fix 4 (`price_scale`):** `c_lo/c_hi` de `bars[i0_win:i1_win]`, `near_lo/near_hi = c_lo/c_hi ± 0.15*span_c`; H em banda + D interpolados em `[i0_win,i1_win]` em banda; `margin=max(0.5, 0.06*(p_hi-p_lo))`.
    - **Fix 3:** `verticals[].time` via `cal`, `verticals[].time_utc` aditivo; `zones.time_start/time_end` via `pos1/pos2` + `cal`.
    - **Fix 6:** warnings revisados (`matched_bars`, `max_resid_bars > 1.0` como diagnóstico, `n_extrapolated_points > 0`), `alinhamento_parcial` usa `align.get("matched_bars", len(tv["t_arr"])) < len(tv["t_arr"])`; `meta` ganha `"window"` (`i0`,`i1`,`ts_start`,`ts_end`,`pad_bars`) e `"n_extrapolated_points"`.
  - `_render_overview(..., *, b0_win, b1_win)` e `_render_pages(..., *, b0_win, b1_win)` iteram direto na janela; CLI ganhou `--window-pad-bars` (`type=int`, `default=16`).

- **`VisionMap/study/Tradingview/tv.js` — Fix 5 aplicado, `node --check` OK:**
  - Lê `timeScale().barSpacing()` → `out.bar_spacing` e `getVisibleLogicalRange`/`visibleLogicalRange`/`_visibleLogicalRange` → `out.visible_logical_range = {from,to}`.
  - `pickColor(...keys)`; `colorKeys`: `LineToolText` `['linecolor','color','textcolor']`, `LineToolRectangle` `['linecolor','color','bordercolor']`, outros `['linecolor']`; rect/text também `fill_color` (`backgroundcolor`/`backcolor`/`fillcolor`) e `item.props_keys` (top-level + objetos de 1 nível casando `/color|width|style|background|border|fill/i`).

### 8.10.2 Testes (`VisionMap/python/tests/test_tv_drawings_to_zonemap.py`, untracked)
- Adicionado `import cv2`, helpers `_long_bars()` (2026-06-01..12-18, weekdays 88 barras M15/dia, sem Sáb/Dom) e `_count_color(path, bgr, tol=20)`, e 3 testes novos.
- **`py_compile` OK; `node --check` OK.**
- **3 testes originais: `3 passed` (10.18 s)** após as 3 correções de implementação acima (`.value`, `pd.to_datetime`, `align.get("step_tv_sec", 7200.0)`).
- **3 testes novos: `3 failed` (6 passed, 3 failed em 8.23 s)** — **ESTADO EXATO NO STOP**, cada um com causa diagnosticada:
  1. `test_render_diagonals_and_rect_pixels_and_y_culling`: `assert all(_count_color(p, (23,22,21)) == 0 for p in pngs)` falhou → o rect `z_culled` (preços `9000/8000`, cor `rgba(21,22,23,1)` = BGR `(23,22,21)`) **ainda está sendo desenhado**. Causa provável: `point_prices` (linhas ~581/603) inclui preços de **todos** os pontos, inclusive rect fora da banda → `price_scale` esticou até 8000–9000 e o culling Y não disparou. **Correção:** excluir preços de `LineToolRectangle` (e de `LineToolVertLine`, já excluído pela Fix 4) de `point_prices`/`price_scale` — usar só candles + H + D interpolados na banda.
  2. `test_window_no_lookahead_touches`: `KeyError: 'ts'` em `r['ts']` — a coluna real do `touch_catalog.csv` é **`timestamp`** (header confirmado: `timestamp,bar_index,zone_id,zone_kind,zone_price,close,wick_bar,wick_price,lado,n_toque_na_zona,bars_in_touch,touch_end_bar,label,direcao,label_event_bar,latencia_bars,reaction_atr,atr14,angle_deg,price_rising,ratio,source`). **Correção:** trocar `r['ts']` → `r['timestamp']` no teste. (`win['i0'] > 0`, `win['i1'] < n`, `pages` e `source.t0/t1` já passaram — só faltou a checagem de timestamps.)
  3. `test_future_extrapolation_calendar`: `assert len(fut) == 3` → `4 == 3`. O filtro `v.get('time_utc','') > '2026-12-18'` pegou também a V in-window `V0` (`time_utc='2026-12-18T16:00:00Z'`, `time='2026-12-18T16:00:00Z'`). **Correção:** filtrar `v.get('time_utc','').startswith('2027')` (ou `> '2026-12-18T23:59:59Z'`). As 3 V futuras estão com `time` distintos, `pixel_x` monotônico e escala por calendário (não parede) — a lógica de extrapolação em si funcionou.

### 8.10.3 Pendente exato para o próximo chat («minha vez»)
1. `.\sync.ps1` + `git status --short` + anúncio `STREAM A` em `dica.txt` (append-only UTF-8). **Não tocar** sujo alheio, `DECISIONS.md` D56/next D57, `MQL5/**` pausada, API `:8000`, nem `*_state.json` (já ignorados; 3 deleções staged no índice).
2. Aplicar as 3 correções de §8.10.2 (excluir rect prices de `point_prices`; `r['timestamp']`; `startswith('2027')`) e rodar `pytest VisionMap/python/tests/test_tv_drawings_to_zonemap.py -q` → `6 passed`.
3. Regressão `test_zone_sources` + `test_touch_audit`, depois suíte completa `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q` (timeout >=300000 ms; baseline 500 passed antes destes 3 testes novos → esperado 503).
4. **Regenerar lote real 1x**: `--root magic/tv_mapas --mt5 --mt5-count 50000` (comando exato conferir no README/handoff §7; alternativa sem MT5 `--csv dataset/XAUUSD_M15.csv --since 2026-11-01`). Verificar por script Python só-JSON/CSV/PNG (sem `_load_bars` de novo): D e rect desenhados (cor única), janelas/toques só em `[t0,t1]` sem look-ahead de H, V futuras com `time` distintos e `time_utc` aditivo, `fit.max_resid < 1e-6`, `fit.n_anchors >= 2`, `meta["window"]`, `price_scale` não achatado. Conferência visual do usuário de `overview.png`/`pages` vs `_chart.png` em PT.
5. Commit/push **só** com pedido explícito e stage seletivo (nunca `*_state.json`); avisar que as 3 deleções `*_state.json` já estão staged no índice por `git rm --cached`.


### 8.11 STOP 2 (2026-12-29 ~21:00) — "salve e para AGORA! tudo(stop)"
- **Ordem do usuário:** parar e salvar tudo; **NADA commitado nesta janela**; `sync.ps1` **NÃO** rodado no STOP (ordem de parar + outra sessão CEO ativa). Commit anterior `15ee1cb` JÁ está commitado e pushado (`a8aa1a3..15ee1cb`): Fixes 1-6 + Fix 5 `tv.js` + segurança `*_state.json` + handoff/README/dica; mensagem declara honestamente `3 testes originais passed, 3 novos com causas cravadas na secao 8.10.2 (correcoes pendentes), lote nao regenerado`.
- **Editado nesta janela (working tree sujo, NÃO commitado):** `VisionMap/python/tests/test_tv_drawings_to_zonemap.py` recebeu as 3 correções da §8.10.2:
  1. `_count_color(path, bgr, tol=20)` -> `tol=3`. **DIAGNÓSTICO CORRIGIDO (o item 1 da §8.10.2 estava errado):** `z_culled` **NÃO** é desenhado — `price_scale` já usa só candles da janela + H + D interpolados em `[i0_win,i1_win]` (`scale_vals`), não `point_prices`. O `assert all(_count_color(p,(23,22,21))==0)` falhava porque `tol=20` (L1) capturava **anti-aliasing da diagonal** `(3,2,1)` (`cv2.LINE_AA` -> `(26,25,24)`, L1=9 < 20). Evidência (diags em `C:\Users\Noturno\AppData\Local\Temp\opencode\diag_test1.py` / `diag_colors.py`): `price_scale={'min':3224.43,'max':4047.07}`, `Z1(z_culled).y_top=-3903.69, y_bottom=-3101.40`; com `tol=3`: `D(3,2,1)=13425` em overview, `z_inside(13,12,11)=176` (overview/page_002), `z_culled(23,22,21)=0` em TODOS os PNGs. **Nenhuma alteração em produção foi necessária para este caso.**
  2. `r['ts']` -> `r['timestamp']` (coluna real do `touch_catalog.csv`).
  3. Filtro de V futuras: `> '2026-12-18'` -> testado `startswith('2027')` (deu `2 == 3`: a V de +10 dias é `2026-12-28T20:45:00Z`) -> **final `> '2026-12-18T23:59:59Z'`** (`len(fut)==3` e `meta['n_extrapolated_points']>=3` OK).
- **Estado exato dos testes no STOP:** `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests/test_tv_drawings_to_zonemap.py -q` -> **`5 passed, 1 failed` (12.18 s)**. Único failing: `test_future_extrapolation_calendar` em `assert len(set(times)) == 3` -> `1 == 3`, `times = ['2026-12-18T21:45:00Z'] * 3`.
- **BUG REAL REVELADO (NÃO corrigido):** as 3 V futuras têm `time_utc` distintos (`2027-01-09T20:45:00Z`, `2027-02-01T20:45:00Z`, ...) e `pixel_x` monotônico, mas **`verticals[].time` sai clampado no último rótulo de `bars.index` (`2026-12-18T21:45:00Z`)**. Investigar em `_pos_to_iso` (`tv_drawings_to_zonemap.py:102-130`), `_build_cal_index` (`:156-193`), `_point_pos` (`:370-389`) e no loop que monta `verticals` (~`:725+`): `verticals[].time` provavelmente está chamando `_pos_to_iso(bars.index, pos)` sem `cal` ou com `pos > n-1` caindo no clamp `p=min(max(p,0),n-1)` -> `index[-1]`; conferir também se `_build_cal_index` gerou `fut_idx` não-vazio para `_long_bars()` (`_session_labels`, 88 barras/dia, tail 42 dias). **Correção esperada:** passar `cal` a `_pos_to_iso` em `verticals[].time` (Fix 3 já previa isso — verificar onde foi omitido), garantindo `time` distinto e coerente com `time_utc` aditivo.
- **NÃO FEITO / próximo chat («minha vez»):**
  1. `.\sync.ps1` + `git status --short` + anúncio `STREAM A` em `dica.txt` (append-only). **Não tocar** sujo alheio (`DECISIONS.md` D56, `d55_*`, `MQL5/**` pausada, `Dashboard/**`, `Config/**`, API `:8000`, `*_state.json`).
  2. Corrigir `verticals[].time` com `cal` -> `pytest VisionMap/python/tests/test_tv_drawings_to_zonemap.py -q` -> `6 passed`.
  3. Regressão `test_zone_sources` + `test_touch_audit`; depois suíte completa `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q` (timeout >=300000 ms; baseline 500 + 3 novos = esperado 503).
  4. Regenerar lote real 1x (`--root magic/tv_mapas --mt5 --mt5-count 50000`, conferir comando no §7; alternativa `--csv dataset/XAUUSD_M15.csv --since 2026-11-01`) + checagem por script sem `_load_bars` 2x no mesmo processo + conferência visual do usuário em PT.
  5. Commit/push **SÓ** com pedido explícito, stage seletivo, nunca `*_state.json`. HEAD atual = `15ee1cb`; as 3 edições de teste acima estão **não commitadas**.

## 8.12 CONCLUSAO (2026-12-30 00:05) - "minha vez": BUG verticals[].time RESOLVIDO, SUITE VERDE, LOTE REAL REGENERADO E VALIDADO; NADA COMMITADO

- `\.\sync.ps1` OK (pull up-to-date/Everything up-to-date); `git status --short` sujo alheio intacto; anuncio STREAM A anexado em `dica.txt` (append-only UTF-8); HEAD = `15ee1cb`.
- **Causa real do bug de §8.11 nao foi `verticals[].time` sem `cal`** (Fix 3 ja passava `cal` em `:755`), mas `_build_cal_index` (`tv_drawings_to_zonemap.py:156-193`) que calculava `tick_step` e `ticks` em `unit` do index (`us`) enquanto `min_sec/max_sec`/`idx_sec` estao em **segundos** -> grade futura vazia/errada -> `_pos_to_iso(..., cal)` clamava em `cal.index[-1]` = `bars.index[-1]`. **Correcao ja presente no working tree (untracked/diff vs HEAD):** `tick_step = int(step_min) * 60 * 10 ** 9` e `ticks` em `ns` + `pd.DatetimeIndex(pd.to_datetime(ticks, unit="ns")).as_unit(unit)`. Com isso `cal` gera a grade de sessao futura correta e as 3 V futuras ganham `time` distintos e monotonicos. Nenhuma edicao adicional em producao foi necessaria nesta janela.
- **Testes:** `pytest VisionMap/python/tests/test_tv_drawings_to_zonemap.py -q` = **6 passed** (8.89 s); regressao `test_zone_sources` + `test_touch_audit` = **33 passed**; **suite completa `VisionMap/python/tests -q` = 514 passed, 2 warnings (108.02 s)** (baseline 500 + 3 novos TV MAPAS + 11 Fase A d55_prob_score). `PythonAI/` nao tocado.
- **Lote real regenerado 1x** (`python -m VisionMap.python.tv_drawings_to_zonemap --root magic/tv_mapas --mt5 --mt5-count 50000`) sob `magic/tv_mapas/teste_bigmap/zonemap/tv_20261229_161603_teste_bigmap/`:
  - `meta["window"] = {i0:47676, i1:50000, ts_start:2026-11-23T07:00:00Z, ts_end:2026-12-29T21:00:00Z, pad_bars:16}`; `tz_offset=+60`, `matched=299/300`, `n_extrapolated_points=15`.
  - `drawn = H=18 D=14 V=14 Z=1 T=1 nodes=33`; `touches = 162 (D=49 H=113)` em vez de 1541; **0 toques fora da janela** (`min=2026-11-23 13:45`, `max=2026-12-29 10:30`, dentro de `[ts_start, ts_end]`).
  - `price_scale min/max = 3398.13 .. 3927.44` (nao achatado); `fit_x_by_bar` sobre 12 anchors: `n_anchors=9, max_resid=5.82e-11, slope=4.0, intercept=63180.0`.
  - **2 paginas** (`page_001.png` 5996x800 bar 47676..49135; `page_002.png` 3904x800 bar 49063..49999) + `overview.png`.
  - **D desenhadas (prova por pixels):** D0/D8/D11/D12 = 100% de pixels escuros ao longo da polilinha esperada na page_001, D13 = 88%; antes do Fix 1 era 0. **V vermelha BGR (69,54,242):** coluna com **726 px** em `x_local=942` na `page_001` (posicao exata de V1 `pixel_x=191648`, `x_local=944`), sem artefato de rect cullado. **V futuras** em `zonemap.json` com `time` distintos e coerentes com `time_utc + 60min` (V2 `2027-02-11T09:00Z`, V4 `2027-01-09T01:00Z`, V6 `2027-01-20T05:00Z`, V7 `2027-01-31T01:00Z`, V13 `2027-01-28T19:00Z`), nao mais clampadas em `2026-12-29T17:00Z`.
- **Pendente:** conferencia VISUAL do usuario comparando `overview.png` + `pages/page_001..002.png` contra `tv_20261229_161603_teste_bigmap_chart.png` (este modelo nao le imagem). A janela default `raw["bars"]` (`23/11..29/12`) inclui ~3 semanas de barras carregadas na timeScale do TV mas fora do recorte visivel do `_chart.png` (que comeca em ~`k=123`, `07/12 20Z`, por `barSpacing=4.592593 px/H2`, §8.9.1) -> por isso `page_001` mostra a V vermelha `25/11` e 10 D que o usuario nao ve no screenshot; se preferir `roi` identico ao recorte do screenshot, usar `--window-start-utc 2026-12-07T20:00:00Z` ou expor `--tv-visible-from-k`. H vermelha `4064.91`, rect `3940..4197` e texto `TMT` `4127.4` ficam acima da `price_scale` e sao culladas por Y (como no TV).
- **Commit/push SO com pedido explicito** (stage seletivo: `VisionMap/python/tv_drawings_to_zonemap.py`, `VisionMap/python/tests/test_tv_drawings_to_zonemap.py`, `Docs/status/HANDOFF-TV-MAPAS-20261229.md`, `Colaboradores/CEO/README.md`, `dica.txt`; nunca `*_state.json`). **Nao tocar:** sujo alheio (`MQL5/**` pausada, `Dashboard/**`, `Config/**`, `magic/**` deletions), `DECISIONS.md` D56 (proximo D57), `d55_*`, API `:8000`, `*_state.json` (ja ignorados e 3 removidos do indice em `15ee1cb`).

## 9. STOP 2026-12-30 ~13:25 — "salva tudo e pare vamos rodar um mapa novo!" (APROVACAO VISUAL DO USUARIO + OVERVIEW MAIS ALTO = 1600px; SUITE 515 PASSED; NADA COMMITADO)

### 9.1 Aprovacao visual do usuario (fechou a §8.12)
- Usuario: **"parece que a ideia do tv funcionou, overview.png agora temos uma view enorme com testes!"** = aprovou o `overview.png` regenerado (12:37, conteudo identico ao run das 00:05: janela `[47676,50000]` 23/11..29/12, 2 paginas, 162 toques). Confirmacao registrada em `dica.txt`.
- Checagem programatica deste modelo (sem MT5, so JSON/CSV/PNG — este modelo NAO le imagem): overview **8000x800**, pages 5996x800 / 3904x800, **162 toques 0 fora da janela** (D=49 H=113; REJECT=84 BREAK=57 NONE=21; buy=61 sell=80 none=21), `price_scale 3398.13..3927.44`, `anchors_fit max_resid=5.82e-11`, V futuras `2027-01-09..2027-02-11` sem clamp.

### 9.2 Pergunta "esta achatado ou e so parte do mapa?" — medicoes (nao adivinhar)
- Overview = **janela INTEIRA do mapa desenhado** (2.324 barras M15 23/11..29/12, todas 14 D/18 H/14 V); so e parte do **CSV completo** (50.004 barras / 2 anos) — por design (Fix 2).
- **Horizontal:** 3,39 px/barra no overview (sx=0,846 de full_w=9452; nativo 4,0) — 2.324 barras em 8.000px = corpos M15 viram fio (achatado real, esperado no indice).
- **Vertical:** 1,25 px/dolar; velas 3426..3854 (427 USD) ocupam **534 de 660px uteis (81%)** da faixa 3398..3927 — NAO ha bug de escala; 9 H acima de 3927 + rect 3940..4197 + texto TMT ficam cullados (igual ao TV).
- Escolha do usuario (question tool): **"Overview mais alto"** (pages continuam 800).

### 9.3 Implementado (uncommitted, working tree)
- `VisionMap/python/tv_drawings_to_zonemap.py`:
  - Nova constante **`OVERVIEW_H = 1600`** (ao lado de `CANVAS_H=800`, `OVERVIEW_MAX_W=8000`).
  - `convert_capture(..., overview_height: int = OVERVIEW_H)` com **fail-closed**: `ValueError("overview_height invalido...")` se `< 2*PAD_BOTTOM+100` (=240), antes de escrever qualquer saida.
  - Novo **`_zm_for_height(zm, height)`**: recomputa `price_scale.a/b` (`a=-(p_hi-p_lo)/(y1-y0)`, `b=p_hi-a*y0`), `roi.y0/y1` (`PAD_TOP` .. `height-PAD_BOTTOM`) e `image_size.h` para a altura pedida; **identidade** (`is zm`) quando `height==CANVAS_H` (pages intactas). So o PNG do overview usa o zm escalado — `zonemap.json` salvo continua com o price_scale canonico 800.
  - `_render_overview(..., height=OVERVIEW_H)` usa `_zm_for_height` + `height=int(height)` no `_render_slice` (candles/H/D/V/marcadores/grid calculados por `a/b` — escalonam juntos; header 28px fixo ok).
  - `meta["overview_height"]` novo; CLI **`--overview-height`** (default 1600) repassado em `main`.
- `VisionMap/python/tests/test_tv_drawings_to_zonemap.py`: novo **`test_overview_height_custom`** — `overview_height=1440` → `meta["overview_height"]==1440`, `overview.png` 1440px de altura, `pages[0]` continua 800, mapeamento de preco exato (`max->PAD_TOP`, `min->height-PAD_BOTTOM` com tol 1e-6), `_zm_for_height(zm,CANVAS_H) is zm`, `ValueError` com `overview_height=10` sem gravar `zonemap.json`, default `== OVERVIEW_H` com overview 1600px.

### 9.4 Verificacao (suites — esta janela)
- `py_compile` OK; `pytest test_tv_drawings_to_zonemap.py -q` → **7 passed** (6 + 1 novo).
- Regressao `test_zone_sources`+`test_touch_audit` → **33 passed**.
- **Suite completa `pytest VisionMap/python/tests -q` → 515 passed, 2 warnings (129,77s)** (baseline 514 + 1; warnings sklearn `C` pre-existentes da Fase A). `PythonAI/` nao tocado.

### 9.5 Estado no STOP / PROXIMO (pedido do usuario: "vamos rodar um mapa novo!")
- **Nada commitado** (HEAD `15ee1cb`); stage seletivo p/ PEDIDO: `VisionMap/python/tv_drawings_to_zonemap.py`, `VisionMap/python/tests/test_tv_drawings_to_zonemap.py`, `Docs/status/HANDOFF-TV-MAPAS-20261229.md`, `Colaboradores/CEO/README.md`, `dica.txt`; **nunca `*_state.json`**. Sujo alheio intacto; `DECISIONS.md` D56 (proximo D57), `d55_*`, MQL5 pausada, API `:8000` intocados. `sync.ps1` rodou no inicio da sessao (up-to-date).
- **Lote atual do teste_bigmap foi gerado com overview 800px** (regenerado 12:37 ANTES desta mudanca) — na proxima regeneracao ele sai com **1600px**.
- **PROXIMO EXATO («minha vez» / mapa novo):**
  1. `.\sync.ps1` + `git status --short` + anuncio `STREAM A` em `dica.txt`.
  2. Captura do mapa novo no TV: `.\VisionMap\study\Tradingview\tv.ps1 -Tag <nome_do_mapa> -OutDir magic\tv_mapas\<nome_do_mapa>` (perfil CDP `%LOCALAPPDATA%\Quan5TV\cdp_profile` ja logado; exit 5 `NEED_LOGIN` = pedir login ao usuario; a aba do TV/Exness precisa estar aberta com o mapa desenhado).
  3. Converter: `.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.tv_drawings_to_zonemap --root magic/tv_mapas --mt5 --mt5-count 50000` (default = ultima captura por mapa; `--all` = todas; alternativa sem MT5 `--csv dataset/XAUUSD_M15.csv --since 2026-11-01`; `--overview-height` default ja 1600).
  4. Mostrar caminhos do `overview.png` (agora 1600px) + `pages/page_*.png` para conferencia visual do usuario; se ele pedir, commit `[VISIONMAP]` stage seletivo.
- `DECISIONS.md` D56 intacto (proximo D57); nenhum gate/estrategia/risco alterado nesta janela.

## 10. MAPA NOVO "mapa2" RODADO (2026-12-30 14:12-14:15) - captura + conversor --mt5 OK, OVERVIEW 1600px; conferencia visual pendente; NADA COMMITADO

- **Captura:** `tv.ps1 -Tag mapa2 -OutDir magic\tv_mapas\mapa2` -> `tv_20261230_141240_mapa2_*` (CHART_READY; DRAWINGS ok n=63, symbol=XAUUSDm, bars=1744, bar_src=timeScale._points). CDP logado, sem NEED_LOGIN.
- **Conversor:** `python -m VisionMap.python.tv_drawings_to_zonemap --root magic/tv_mapas --mt5 --mt5-count 50000` processou as 2 pastas (default = ultima captura por mapa; **teste_bigmap tambem regenerado** com overview 1600px agora: 167 toques, 2 paginas).
- **Saida `magic/tv_mapas/mapa2/zonemap/tv_20261230_141240_mapa2/`:**
  - `overview.png` **8000x1600** (OVERVIEW_H=1600 da 9.3 funcionando; `meta.overview_height=1600`), `pages/page_001..010.png` (5996x800 x9 + 3692x800), `zonemap.json`, `touch_catalog.csv`, `meta.json`.
  - Janela: `window i0=36637 i1=50003` = **2026-06-08 10Z .. 2026-12-30 13Z** (~7 meses, mapa bem maior que o teste_bigmap); `pad_bars=16`.
  - Mapeamento: `tz_offset_min=0`, `matched=1702/1744` (42 barras TV sem M15 exata - interpoladas por indice), `mt5_clock_shift_min=-60`, `n_extrapolated_points=22`.
  - `anchors_fit`: slope=4.0, intercept=80.0, **max_resid=1.75e-10**, n_anchors=12 (geometria x exata).
  - `drawn`: H=18 D=14 V=22 Z=8 T=1 nodes=286; **touches=729** (D=194 diagonal, H=535 horizontal), **0 fora da janela** (ts 2026-06-09T15:30 .. 2026-12-30T01:00).
  - `price_scale` canonico (800): a=-2.16218, b=4928.42, y0=70 y1=730.
  - warnings (3): (1) 42/1744 barras interpoladas por indice; (2) fit linear residuo 8.10 barras = **diagnostico, nao usado** (pontos mapeados por timestamp); (3) 22 pontos fora do range do CSV -> calendario de negociacao estendido (futuros).
- **PENDENTE:** conferencia VISUAL do usuario: `magic/tv_mapas/mapa2/zonemap/tv_20261230_141240_mapa2/overview.png` + `pages/page_001..010.png` vs `magic/tv_mapas/mapa2/tv_20261230_141240_mapa2_chart.png`.
- **Commit/push SO com PEDIDO** (stage seletivo; nunca `*_state.json`); HEAD `15ee1cb`; DECISIONS D56 (proximo D57), d55_*, MQL5 pausada, API :8000, sujo alheio intactos.

## 11. CORES DAS VELAS IGUAIS AO TV (2026-12-30 14:46-15:00) - series_style capturado + conversor renderiza estilo TV; SUITE 518 passed; LOTE mapa2 REGERADO; NADA COMMITADO

- **Reclamacao do usuario:** "nao parece o mesmo grafico aberto (as cores das velas sao diferentes)" — o overview do mapa2 saiu com velas verde/vermelho fixas (`_BUY`/`_SELL` em `tv_drawings_to_zonemap.py`) enquanto o TV mostra velas **monochrome: alta = corpo branco + borda preta, baixa = corpo preto, wicks pretos**.
- **Diagnostico (probe CDP %TEMP%\opencode\probe_colors.js, so leitura):** `mainSeries().properties().candleStyle` ativo (`style: 1` = candles): `upColor rgba(255,255,255,1)`, `downColor rgba(0,0,0,1)`, `borderUp/borderDown rgba(0,0,0,1)`, `wickUp/wickDown rgba(0,0,0,1)`, `drawBody/drawBorder/drawWick true`. Confirmado no screenshot `tv_20261230_141240_mapa2_chart.png` (velas pretas/brancas).
- **Fix 1 — `VisionMap/study/Tradingview/tv.js`:** `DUMP_DRAWINGS` agora grava `series_style` no drawings.json (`style`, `upColor/downColor/borderUpColor/borderDownColor/wickUpColor/wickDownColor`, `drawBody/drawBorder/drawWick`); `pr` iada para o escopo da funcao; `node --check` OK.
- **Fix 2 — `VisionMap/python/tv_drawings_to_zonemap.py`:**
  - `HEX_RE` + `_rgba_to_bgr` aceita `#rgb`/`#rrggbb` alem de `rgba()` (hex das bordas do TV).
  - Novo `_candle_style(raw)`: `series_style` presente e `style==1` -> cores TV em BGR (`source: tv_series_style`); ausente/estilo diferente/invalido -> `_DEFAULT_CANDLES` byte-identico ao comportamento antigo (corpo cheio `_BUY`/`_SELL`, sem borda, wick = cor do corpo).
  - `_render_slice(..., candles=None)`: corpo (fill + borda 1px quando `draw_border`) e wick com as cores do dict; `_render_overview`/`_render_pages` recebem e repassam; `convert_capture` calcula 1x e grava `meta["candle_style"]` (source + cores css + flags) p/ verificacao.
- **Testes (3 novos; alvo 10 passed):** `test_candle_style_render_unit` (pixel exato: corpo/borda/wick alta e baixa com cores sinteticas + fallback identico ao antigo), `test_candle_style_parse_from_series_style` (ausente/estilo 2/style invalido -> default; rgba+hex; borda default = up), `test_series_style_end_to_end_and_fallback` (e2e: TV preto/branco -> **0 px** exato de `_BUY`/`_SELL` em overview+pages e corpos pretos presentes; captura sem `series_style` -> fallback com verde/vermelho; `meta["candle_style"]["source"]`).
- **Suites:** alvo `test_tv_drawings_to_zonemap.py` = **10 passed**; regressao zone_sources+touch_audit = **33 passed**; **SUITE COMPLETA `VisionMap/python/tests -q` = 518 passed, 2 warnings em 101.44s** (baseline 515 + 3). `PythonAI/` nao tocado.
- **Re-captura + lote regenerado:** `tv.ps1 -Tag mapa2` 14:46:33 (`tv_20261230_144633_mapa2_*`, 65 desenhos, bars=2374, `series_style` preto/branco gravado) -> conversor `--mt5 --mt5-count 50000`:
  - `magic/tv_mapas/mapa2/zonemap/tv_20261230_144633_mapa2/`: `candle_style.source=tv_series_style` (branco/preto), overview **8000x1600**, **14 pages** 800px, janela **2026-03-24..2026-12-30** (~9 meses, bars=2374), **1049 toques 0 fora da janela** (D=195 H=854), H=19 D=14 V=23 Z=8 T=1 nodes=304.
  - Pixel: 0 px exato de `_BUY`/`_SELL` (so ~100s de px esparsos de AA de marcador sobre corpo preto, nao corpos); corpo preto confirmado sob tint de rect (preto+12% roxo = (21,5,19) observado).
  - `teste_bigmap` regenerado tb (167 toques, 2 pages; 1a tentativa falhou com `[Errno 22]` em `overview.png` = arquivo lockado, retry OK).
- **Aviso:** `magic/tv_mapas/mapa2/zonemap/` tem **2 subpastas** — `tv_20261230_141240_mapa2` (ANTIGA, velas verde/vermelho) e `tv_20261230_144633_mapa2` (**ATUAL** com cores do TV); entregar so a atual ao usuario.
- **PENDENTE:** conferencia visual do usuario (overview 1600px + 14 pages vs `_chart.png`); README do kit TV atualizado com `series_style`. **Commit/push SO com PEDIDO** (stage seletivo: `VisionMap/study/Tradingview/tv.js`, `VisionMap/study/Tradingview/README.md`, `VisionMap/python/tv_drawings_to_zonemap.py`, `VisionMap/python/tests/test_tv_drawings_to_zonemap.py`, handoff, `dica.txt`; nunca `*_state.json`). HEAD `15ee1cb`; DECISIONS D56 (proximo D57), d55_*, MQL5 pausada, API :8000, sujo alheio intactos.

## 12. STOP 2026-12-30 ~16:00 - "salve tudo detalhado e para! tudo(stop) vamos continuar depois em outro chat!!!" (RECLAMACAO PAGES/OVERVIEW, 2 DECISOES OBTIDAS, GEOMETRIA DO chart.png MEDIDA; **NADA CODIFICADO; NADA COMMITADO**)

### 12.1 Reclamacao do usuario + 2 decisoes obtidas (question tool)

- Reclamacao literal: `mapa2\zonemap\tv_20261230_144633_mapa2\overview.png` **"ate passa so grafico um pouco falso"**, mais `...\pages` **"esta horrivel tudo achatado, desnecessario"**.
- **DECISAO 1 - pages: REMOVER** (opcao escolhida "Remover as pages (Recomendado)"). Nada consome as pages hoje: so geradas pelo conversor + asserts de teste + menoes em docs (`grep` de `pages`/`overview` em `*.py` so achou o proprio conversor, `wyckoff_charts.py` (independente) e os testes).
- **DECISAO 2 - overview falso:** resposta literal do usuario: *"Ele deve realmente capturar o grafico real da exness se nao teremos problemas e grafico e perfeito minimo erro e temos resultados errados"*. Apos o diagnostico da 12.2 perguntou-se o que "capturar o grafico real" deve mudar; usuario escolheu **"Ambos"**:
  - (a) **recortar o overview ao viewport do screenshot** (mesmo tempo + mesmo preco do `chart.png` -> identico ao grafico real), e
  - (b) **fidelidade das velas** (corpo de verdade, nao linha);
  - **`zonemap.json` / `touch_catalog.csv` / `meta.window` continuam com a janela inteira - so o PNG do overview muda.**

### 12.2 Diagnostico MEDIDO (nao adivinhar)

**Saida atual** `magic/tv_mapas/mapa2/zonemap/tv_20261230_144633_mapa2/`:
- `overview.png` **8000x1600**; **14 pages 5996x800** (page_014 = 824x800) -> razao **7,5:1** = o "achatado".
- Janela do mapa (`meta.window`): `i0=31806 i1=50003` = **2026-03-24..2026-12-30** (18.197 barras M15), `step_px=4` -> `full_w = 72.944 px` -> `sx = 0,1097` -> **px/barra = 0,44**.
- `zonemap.price_scale` = **3338,68..4977,67** (1.639 USD) -> em 1600px (1.460 uteis) = **0,89 px/USD** -> vela M15 tipica com 2-4 px de altura.
- `tv_drawings_to_zonemap.py` `_render_slice` (~linha 514): `thin = px_bar < 1.5` -> **nao desenha corpo**, so `cv2.line` de pavio por barra; 2,3 barras caem na mesma coluna -> **linha fina = "grafico falso"** que o usuario viu. (Os pontos verde/vermelho na imagem sao **marcadores de toque**, nao velas.)

**chart.png real** `magic/tv_mapas/mapa2/tv_20261230_144633_mapa2_chart.png` (1314x441) - geometria medida por script nesta janela:
- **ROI do plot: x=[56,1177], y=[46,412]**. Evidencias: toolbar esquerda escura ocupa x=0..55 (`g[100,0..55]` escuro); faixa do eixo de tempo preta y=413..436 (`darkfrac` 0,79) termina em **x=1177**; escala de precos com fundo branco comeca em **x=1178** (`img[200,1115..1300]=(255,255,255)`); toolbar flutuante de desenhos do TV cobre **y=46..62** (parece linha H em y=61-62 - **nao e H**).
- `bar_spacing = 1.0450245808001895 px/barra H2` (do `drawings.json`).
- **Calibracao x -> indice TV** - ancoras = colunas de altura total no plot (V pretas + bordas de rect roxo `#9c27b0`), todas com `index` conhecido no `drawings.json`:
  `107`(V idx1929 06/11) `276`(rect idx2091 25/11) `379`(V 2188 08/12) `442`(V 2249 15/12) `484`(V 2288 18/12) `553`(V 2355 29/12) `691`(rect idx2487-2490 09/01) `831`(V 2621 20/01) `939`(V 2724 28/01) `966`(V 2751 31/01) `1039`(V 2819 05/02) `1110`(V 2887/rect 2888 11/02).
  Ajuste com slope fixo = `bar_spacing` (so intercepto): **`x = 1,0450246*idx - 1907,9`** (b por ancora em `-1908,8..-1906,9`, residuo <=1 px). Cross-check independente: rotulo **vermelho** do eixo de tempo = `"qua, 25 Nov '26"` centrado em x≈256..276 = idx2091 25/11 ✓.
- **Viewport derivado**: `idx_from = (56+1907,9)/1,0450246 = 1879,3 (~01/11/2026)`; `idx_to = (1177+1907,9)/1,0450246 = 2951,9 (~17/02/2027)`. Velas visiveis = idx **1879..2373** (01/11..30/12) + **~579 barras de futuro vazio** (30/12..17/02) = o chart real mostra **~54% da largura como futuro vazio** (batem x=572 onde as velas terminam).
- **Calibracao y -> preco** - linhas H de largura total detectadas em `y=122,171,240,301,5,361` <-> H `3682,983 / 3642,137 / 3585,791 / 3535,615 / 3486,592` (do drawings.json):
  **`preco = 3783,23 - 0,82172*y`** (residuo <1 USD). Confirmacao independente: linha vermelha do ultimo preco detectada em `y=308` -> **3530,14** vs rotulo vermelho da escala **3.530,826** (erro 0,7 USD). Logo `y=46 -> 3745,4` e `y=412 -> 3444,6` (bate com os rotulos 3.747,529 / 3.450,000 da escala de precos).
- **Faixa de preco visivel do grafico real = 3444,6 .. 3745,4.**

### 12.3 PENDENCIA CRITICA (NAO CONFIRMADA) - SUSPEITA: os dados do CSV nao batem com o chart

- Chart real (janela 01/11..30/12): envelope visivel **≈3445..3745**; em 06/11 (idx1929, x≈107) as marcas escuras ficam em `y=98..361` -> ≈**3703..3487** (*mediacao contaminada por H/diagonais - ver 12.5*).
- `dataset/XAUUSD_M15.csv` (load **sem** `--mt5`: 33.691 barras, 2025-07-18..2026-12-20, arquivo gravado 21/12): 06/11 high/low = **4106,99 / 4026,71**; pico **4148,65 em 09/11**; minimo **3426,48 em 25/11**; ultimo 3662,49 em 20/12. Janela 01/11..20/12 = **3426..4148** -> **nao casa com 3445..3745 do chart**.
- Janelas do CSV testadas (01/11..30/12, 18/11.., 20/11.., 25/11.., 01/12.., 14/12..20/12): **nenhuma** reproduz o envelope do chart (o CSV tem highs 3778-3854 em 03-13/12, acima do topo visivel 3745,4).
- Nao ha shift de datas que resolva: o CSV contem 4000-4150 em nov/2026 e o chart **nunca** mostra esses precos na janela visivel (escala toda = 3445..3745).
- **Por que e grave:** se o CSV nao e o feed do chart, toques/zonemap/qualquer resultado derivado estao errados - exatamente "temos resultados errados" do usuario. **Tratar como BLOQUEANTE antes de confiar em numero algum.**
- Hipoteses a testar no proximo chat, nesta ordem: (a) CSV e de outro feed/symbol/stale (termina 20/12); (b) **o run usou `--mt5 --mt5-count 50000`** e o `meta` mostra `bars_csv=50004` com `csv_range 2026-03-24..2026-12-30` = **178 barras M15/dia - impossivel para M15 (max 96/dia, ~48 em sessao)** -> investigar `_load_bars` (linha 300) e o merge MT5 (duplicatas/overlap?); (c) MT5 (Exness) e o feed certo e bate com o chart - conferir no MT5 o fechamento de **30/12 = 3530,826** (valor do chart) e o high de 09/11.

### 12.4 Plano exato de implementacao (NADA foi codificado nesta janela; ordem sugerida)

1. **Remover pages (DECISAO 1):** apagar `_render_pages` (linhas 1034-1073), a chamada em `convert_capture` (~linha 923), `meta["pages"]` (~972), CLI `--max-page-width` + parametro `max_page_width` (servem so para pages) e trocar a limpeza de `pages/page_*.png` (1046-1049) por remocao do dir `pages/` (senao fica lixo velho). Atualizar os asserts de pages nos testes: linhas **139, 188, 201, 245, 309-311, 341, 345-347, 388, 420, 425, 446, 554, 572, 575** de `tests/test_tv_drawings_to_zonemap.py`.
2. **Viewport do overview (DECISAO 2a):** novo modulo (ex. `VisionMap/python/tv_viewport.py`, funcoes puras + testes): `detect_plot_roi(chart_png)` (faixa preta do eixo -> x1; borda da toolbar -> x0; toolbar flutuante -> y0), `calibrate_x(drawings, chart_png)` (votacao/LS de `x = bar_spacing*idx + b` so sobre colunas de altura total = V pretas + bordas de rect - so falta `b`), `viewport_from(...)` -> `[idx_from, idx_to]` -> tempos via `bars[]`. Fallbacks: (i) `visible_logical_range`/`logicalRange` do `drawings.json` quando existir (12.6); (ii) sem ancora detectavel -> janela atual + `warnings` no meta.
3. **`_render_overview` (DECISAO 2a):** usar a janela do viewport (`b0/b1` podem exceder `len(bars)` para incluir o futuro vazio - o loop ja faz clamp em `min(len(bars), b1)`) e **price_scale proprio = min low / max high so das velas visiveis** (auto-scale do TV; `_zm_for_height` ja recalcula `a/b` - estender para aceitar `p_lo/p_hi`). `zonemap.json`, `touch_catalog.csv`, `meta.window` **inalterados**.
4. **Velas fiéis (DECISAO 2b):** substituir o flag `thin` por largura de corpo proporcional `bw = max(1, round(px_bar)-1)` (em px/bar=4 da 3px = igual hoje; em 1,69 da 1px = velas finas distintas como o TV; em 0,44 ainda desenha 1px + pavio = envelope cheio em vez de linha). Conferir `test_candle_style_render_unit`.
5. **tv.js:** `visible_logical_range` (linhas 151-159) **nunca aparece** em nenhum dos 3 `*_drawings.json` (testado) - provavel `ts.getVisibleLogicalRange`/`visibleLogicalRange`/`_visibleLogicalRange` inexistentes neste embed; adicionar `ts.logicalRange` na cadeia. Porta CDP **9222 fechada** agora -> re-captura so quando o usuario abrir o Chrome com o chart.
6. Testes novos: ROI/calibracao/viewport (fixture de `chart.png` sintetico com V/rect/H conhecidos), overview com janela reduzida + preco so das velas visiveis, ausencia de pages, largura de corpo.
7. Regenerar o lote **1x** (com aviso em `dica.txt` antes de disparar) + conferencia visual do usuario; **suites verdes antes de qualquer commit**.

### 12.5 Armadilhas de medicao ja descobertas (NAO repetir)

- Envelope de "velas" contaminado por: **linhas H de largura total** (`y=122,171,240,301,5,361`), **diagonais**, **bordas de rect** (`x=276/691/1111`), **V pretas**. Regra usada: coluna com `dark.mean()>0.75` = linha vertical, **nao** vela; mascarar as 5 linhas H antes de medir min/max.
- Toolbar flutuante de desenhos do TV cobre `y=46..62` -> a "linha" em `y=61-62` **nao e uma H**.
- O rotulo **vermelho** do eixo de tempo e `"qua, 25 Nov '26"` (data da V/rect em x≈276), **nao** e o "hoje" - nao usar como marcador de tempo atual.
- `detect_chart_roi()` de `axis_calibration.py` **nao serve** aqui (devolveu `ROI(1,1,273,412)`, confundiu a toolbar com a borda direita).
- `raw["bars"]` (`timeScale._points`) = barras **carregadas** (24/03..30/12 = 2374 H2), **nao** o viewport visivel - por isso o overview atual mostra 9 meses.

### 12.6 Estado no STOP

- **Nenhuma linha de codigo alterada nesta janela** (so leituras + medicoes + scripts de diagnostico em memoria). Working tree = estado anterior: `VisionMap/python/tv_drawings_to_zonemap.py`, `tests/test_tv_drawings_to_zonemap.py`, `study/Tradingview/tv.js`, `study/Tradingview/README.md`, `Docs/status/HANDOFF-TV-MAPAS-20261229.md`, `Colaboradores/CEO/README.md`, `dica.txt`, `magic/tv_mapas/teste_bigmap/**` sujos + `magic/tv_mapas/mapa2/` **untracked**.
- **`sync.ps1` NAO rodado** nesta janela (nao houve pull/push; STOP antes). HEAD = **`8d4e807`** (commit de integracao de 2026-12-30) com sujo por cima. Nada commitado; nenhum `*_state.json` tocado; DECISIONS D56 intacto (**proxima entrada D57: registrar la as 2 decisoes da 12.1 - append, reler o fim do arquivo imediatamente antes**).
- **Proximo chat («minha vez»), nesta ordem:** (P1 = BLOQUEANTE) investigar a **12.3** (`_load_bars` + merge `--mt5` + conferir fechamento MT5 de 30/12 = 3530,826 vs chart); (P2) implementar **12.4.1** (remover pages) + **12.4.2-4** (overview = viewport + velas fiéis); (P3) suites verdes + regenerar lote 1x + conferencia visual; (P4) tv.js `logicalRange` + re-captura quando houver CDP; registrar D57.

## 13. P1 CONCLUIDO (2026-12-30 ~16:40) - §12.3 DESFEITA: BLOQUEANTE REMOVIDO, MESMO FEED CONFIRMADO; NADA CODIFICADO, NADA COMMITADO

> **§12.3 prevalecia como BLOQUEANTE; esta §13 a resolve e prevalece sobre ela.**
> Diagnostico em `%TEMP%\opencode\diag_p1{,b,c}.py` (venv, so leitura; MT5 terminal vivo PID 14020).

### 13.1 Veredito das 3 hipoteses da §12.3

- **(a) CSV de outro feed/symbol/stale - REJEITADA.** CSV canonico e MT5 `XAUUSDm` sao o **mesmo feed**: envelope nov/26 **identico** nos dois (low 3426,481 / high 4148,654; high 09/11 = 4148,65 nos dois); overlap 33.687 barras com diffs de **arredondamento de tick** (close: 8.704 nao-zero, mediana **0,021**, p99 0,156; open/high/low idem, max 5,9). Unico achado real: **ultima linha do CSV (20/12 23:00) e barra incompleta** (open/low iguais ao MT5, high/close defasados 6,4/2,0 = bar gravada no meio) - nao afeta a janela do mapa.
- **(b) merge com duplicatas / 178 barras por dia - REJEITADA (leitura errada da meta).** `meta.csv_range` **nao** e o range do array: e o range da **JANELA** (`t_start/t_end = _iso_wall(bars.index[i0_win/i1_win])`, linhas 794/937 do conversor). O array merged tem **50.004 barras UNICAS em 775 dias (2024-11-15 .. 2026-12-30) = 64,5 barras/dia, max 92/dia <= 96**. Merge `_load_bars` saudavel: `pd.concat([local, fresh])` 83.691 -> `duplicated(keep="last")` -> **50.004, 0 dups**; `clock_shift=-60min` estavel em todos os meses testados (2025-08..2026-12, err 0,00-0,02 = sem problema de DST). Cross-check: i0=31806 = 494 dias x 64,5/dia a partir de 2024-11-15 = 2026-03-24 ✓.
- **(c) MT5 (Exness) e o feed do chart - CONFIRMADA.** Provas:
  1. **Preco atual:** linha vermelha do chart = **3530,826** (30/12 ~14:46, captura) vs MT5 30/12: 14:30 close **3529,67** / 14:45 **3538,46** (tick do screenshot no meio) ✓.
  2. **Densidade de velas no PNG** (`tv_20261230_144633_mapa2_chart.png`, ROI x=[56,1177] y=[46,412], dark<80): velas **AUSENTES em x=56..216** (dark 0,005-0,012) e **surgem em x≈216 = idx2032 ≈ 18/11**; MT5: 16-17/11 low 3832-3837 > topo da escala, **18/11 low 3719,7 < 3745 = primeira barra visivel**; 17/26 dias de nov/26 tem high>3745; 25/11 low 3426 -> y=434 (clipado abaixo do plot y=412). Transicao da densidade casa **exatamente** com o primeiro low MT5 dentro da escala.
  3. Consequencia: a **escala de precos do chart esta PANADA/fixa em ~3445..3745** (nao auto-fit; labels 3.747,529/3.450,000 + vermelha y=308 = calibracao y da §12.2 **correta**). Por isso "nenhuma janela do CSV reproduz o envelope" (§12.3) - o viewport de preco mostra so ~3450..3747 DOS DADOS; os highs 3778-4148 de nov/dez estao **acima do topo visivel**, nao ausentes do feed.

### 13.2 Implicacao para os "resultados errados" do usuario

- **Toques/zonemap NAO estao errados por feed:** barras do run `--mt5` = mesmo feed do chart (Exness XAUUSDm ≈ webtrading); CSV canonico ≈ mesmo feed (ticks). A percepcao de "grafico falso/resultados errados" vem de (1) **render `thin`** = so pavios a 0,44 px/barra (§12.2) e (2) **comparar o overview full-window (envelope 3426..4890) contra o chart com escala panada (3445..3745)** - divergencia de ESCALA, nao de dado.
- **§12.4 (P2) segue valida e sem bloqueante:** remover pages + overview c/ viewport + velas fiéis + tv.js logicalRange + testes + regenerar 1x.

### 13.3 Achados colaterais (para o P2; nao bloqueiam)

1. `meta.csv_range` enganoso (= janela) -> gravar o range completo `bars.index[[0,-1]]` (ou renomear para `window_ts`) no proximo passo de codigo.
2. `keep="last"` apos `sort_index` (quicksort instavel) **mistura** CSV/MT5 nas 8.704 barras com diff (7.557 ficam com valor csv, 7.485 com mt5 - amarras de ~centavos) -> para determinismo, fazer `fresh` vencer no overlap (ex.: concat([fresh, local]) ou marcador de fonte).
3. Ultima barra CSV 20/12 23:00 incompleta (6,4 de high/close vs bar fechado) - opcional: descartar a ultima linha do CSV em `_load_ohlcv`/export.

### 13.4 Estado no fim do P1

- **Nenhuma linha de codigo alterada** (so scripts de diagnostico em `%TEMP%`). Working tree = estado anterior da §12.6 (sujo TV MAPAS + `ref_levels.py` da Cort 1 + `zones/zonemap_cort1.json` untracked + `magic/tv_mapas/mapa2/` untracked - **intocados**).
- `sync.ps1` rodou no inicio da sessao (pull+push up-to-date); HEAD **`8d4e807`**; nada commitado; DECISIONS D56 intacto (**D57 ainda nao registrado**); MQL5 pausada, API `:8000`, `*_state.json` intocados.
- **Proximo («minha vez»):** (P2) implementar **§12.4** (1 remover pages -> 2 `tv_viewport.py` -> 3 overview c/ viewport + price_scale so das velas visiveis -> 4 `bw=max(1,round(px_bar)-1)` -> 5 tv.js `logicalRange` -> 6 testes -> 7 regenerar 1x com aviso) + os 3 itens colaterais da §13.3 se couber; (P3) suites verdes + conferencia visual; (P4) registrar **D57** em `DECISIONS.md` (append, reler o fim imediatamente antes) com as 2 decisoes da §12.1.

## 14. STOP 2026-12-30 - "pare tudo vamos continuar depois em outro chat!!!" (P2 �12.4 NO MEIO: C�DIGO EDITADO, N�O TESTADO, NADA COMMITADO)

> Detalhe completo na entrada STOP correspondente de `dica.txt` (prevalece junto com esta �14). Nada compilado/testado/executado nesta janela apos as edicoes.

### 14.1 Feito (working tree, uncommitted)

- **NOVO** `VisionMap/python/tv_viewport.py`: `detect_plot_roi` (sonda no chart real do mapa2 = x0=56 y0=46 y1=413..436 x1=1177, igual a �12.2), `calibrate_x` (bar_spacing do JSON + votacao de `b` por cluster deslizante tol 3px sobre colunas altura-total >0.75 x index V/rect - sonda: 11 colunas, b=-1907.85), `viewport_from`, `_index_time_table` (tabela `bars` se >=80% concorda com pares index+time dos pontos: mapa2 46/46; senao pares dos pontos), `time_at_index` (extrapola pelas extremas), `compute_viewport` (fonte primaria chart.png), `viewport_from_logical_range` (fallback i), `ViewportError` fail-closed.
- **`tv_drawings_to_zonemap.py`**: �12.4.1 pages REMOVIDAS (`_render_pages` apagada, CLI/param/meta/print fora, `rmtree(pages/)`); �12.4.2/3 cadeia viewport (chart.png -> logicalRange -> janela carregada + warning) + overview com `ov_b0/ov_b1` (`_point_pos` nos tempos do viewport, `b1` pode exceder `n` = futuro vazio) + `price_scale` proprio `ov_p_lo/ov_p_hi` = min low/max high so das velas visiveis (`_zm_for_height(p_lo=,p_hi=)`); �12.4.4 `bw=max(1,round(px_bar)-1)` sem modo thin (borda so se bw>=3); �13.3.1 `csv_range` = range completo do array; �13.3.2 `sort_index(kind="stable")` no merge (MT5 vence); meta ganhou `viewport`/`overview_window`/`overview_price_scale` e perdeu `pages`; titulo do overview traz a faixa visivel.
- **`tv.js`**: cadeia do range logico com `ts.logicalRange` como ultima tentativa (�12.4.5).

### 14.2 NAO FEITO (ordem exata da retomada "minha vez")

1. Atualizar `tests/test_tv_drawings_to_zonemap.py`: remover `max_page_width=1200` (linhas 139,201,309,341,388,420,446,554,572) e `--max-page-width` (245); asserts de pages 188 (`assert not (out_dir/'pages').exists()`), 311/345-347/425/556-557/574-575 (so overview); `test_candle_style_render_unit`: x_map step 20 -> 4.0 (bw=3 preserva asserts x�1).
2. Testes NOVOS �12.4.6: fixture chart.png sintetico (toolbar+faixa eixo+3 colunas altura-total com V indices conhecidos) p/ ROI+calibracao+viewport; overview com janela reduzida + `overview_price_scale` so das velas visiveis; pages ausente/lixo removido; largura de corpo (px_bar 4->3px, 1.69->1px, 0.44->1px).
3. `py_compile` nos 2 .py + `node --check tv.js` (EDICOES NAO VERIFICADAS).
4. pytest alvo -> regressao zone_sources+touch_audit -> SUITE COMPLETA `VisionMap/python/tests -q` (baseline 518 passed).
5. Regenerar lote 1x COM AVISO PREVIO em `dica.txt` (`TREINO: iniciando...`): `python -m VisionMap.python.tv_drawings_to_zonemap --root magic/tv_mapas --mt5 --mt5-count 50000`; conferir no JSON: `meta.viewport.source=chart_png`, `meta.overview_window` ~ idx 1879..2952 (01/11..17/02), `overview_price_scale`, `pages/` inexistente, titulo do overview com a faixa.
6. Conferencia VISUAL do usuario; atualizar esta handoff + README CEO + dica; **P4: D57** em `DECISIONS.md` (append, reler o fim antes) com as 2 decisoes da �12.1.
7. Commit/push SO COM PEDIDO, stage seletivo, nunca `*_state.json`.

### 14.3 Armadilhas resolvidas nesta janela (nao redescobrir)

- Colunas altura-total do chart real = **11** (nao 12): V1929 (x=107) e borda de rect2091 (x=276) nao passam no frac 0.75; votacao com os 11 bate b=-1907.85.
- Votar `b` por **cluster deslizante tol 3px** (arredondar quebra o cluster em -1908/-1909).
- Espaco de indice drawing == tabela `bars` no mapa2 (46/46), mas **nao** no teste_bigmap (�8.9.2) - por isso o fallback p/ pares index+time dos pontos.
- Faixa do eixo tem gaps de texto (runs 413-425/427-429/432-436): merge de runs com gap<=5.

---

## 15. STOP 2026-12-31 - RENDER POR ZONA (decisoes do usuario) no meio; codigo PARCIAL, runtime QUEBRADO; nada commitado

> Usuario: «pare tudo vamos continuar depois!!!». Detalhe em `dica.txt` (linha STOP) e
> `Colaboradores/CEO/README.md`. Prevalece esta sec 15 sobre o plano da 14.2.

### 15.1 Decisoes obtidas nesta janela (question tool)

1. **1 PNG por zona** = TODOS os `rect`/Z da janela (nao so 1), gravados em `zones/`.
2. **Canvas 1366x641** por zona = tela cheia real do Exness (prova: `magic/tv_mapas/ideia/ideia.png` 1366x641 e `ideia2.png`; gráfico Exness webtrading com 8 partes coloridas 4x2 = rects Z do zonemap).
3. **`overview.png` REMOVIDO** (supera a decisao 2a da 12.1: sem recorte ao viewport - o render por zona ja e a tela); `pages/` continua removida (decisao 1).
4. `zonemap.json` / `touch_catalog.csv` / `meta.window` continuam com a **janela inteira** - so a saida de imagem muda.

### 15.2 Feito (uncommitted) em `VisionMap/python/tv_drawings_to_zonemap.py`

- Constantes: `OVERVIEW_H`/`OVERVIEW_MAX_W` -> **`ZONE_W = 1366`, `ZONE_H = 641`, `_HEADER_H = 28`**; header de `_render_slice` usa `_HEADER_H`.
- `convert_capture`: **sem** param `overview_height` e sem validacao `min_ov_h`; limpeza apaga `pages/` **e** `overview.png` velho.
- Bloco viewport: `ov_*` -> `vp_*`; agora grava `bar_from`/`bar_to`/`future_bars`/`price_scale` dentro de `meta["viewport"]`; warnings reescritos (viewport vira so diagnostico/marcador de zona visivel).

### 15.3 QUEBRADO NO RUNTIME (`py_compile` passa)

- Linha ~986 ainda chama `_render_overview(..., height=overview_height)` -> **NameError**; `_render_overview` continua no arquivo.

### 15.4 NAO FEITO (ordem de retomada «minha vez»)

1. Remover a chamada + `_render_overview` + CLI `--overview-height` (e seu pass-through em `main`).
2. `_zm_for_height` ganhar `y0`/`y1` opcionais (identidade exige os dois None).
3. NOVA **`_render_zone`**: reusa `_render_slice`; `x_map(pos) = (pos-pos1)/(pos2-pos1)*(width-1)` pela caixa tempo da zona; `b0=max(0,floor(pos1))`, `b1=min(n,ceil(pos2)+1)`; escala de preco full-bleed com `y0=_HEADER_H`, `y1=ZONE_H-1`; titulo com `ZONE <id>`; saida `zones/zone_<id>.png` com limpeza de `zones/`; skip de zona degenerada com warning; meta `zones_png: [{id,file,bar_start,bar_end,price_top,price_bottom,width,height,in_viewport}]` (`in_viewport` = interseccao com `vp_b0`/`vp_b1`).
4. Testes: tirar `max_page_width` (linhas 139/201/309/341/388/420/446 + 554/572 + `--max-page-width` 245); asserts de `pages`/`overview` -> `zones/` + `meta["zones_png"]`; trocar `test_overview_height_custom` por `test_zone_png_*` (1366x641 + `_zm_for_height` full-bleed); largura de corpo (px_bar 4->3px, 1.69->1px, 0.44->1px); negativo sem rect. Baseline do alvo hoje = **8 failed / 2 passed**.
5. `py_compile` + `node --check` tv.js + pytest alvo -> regressao `test_zone_sources`+`test_touch_audit` -> **suite completa** (baseline 518 passed / 8 failed = WIP).
6. Aviso `TREINO:` em `dica.txt` antes de regenerar lote 1x: `python -m VisionMap.python.tv_drawings_to_zonemap --root magic/tv_mapas --mt5 --mt5-count 50000`; conferir `zones/` + `meta["zones_png"]`.
7. Docs: esta handoff + `Colaboradores/CEO/README.md` + `dica.txt` + **D57** em `DECISIONS.md` (append, reler o fim antes) com as 4 decisoes da 15.1.
8. **Commit/push SO COM PEDIDO**, stage seletivo, nunca `*_state.json`.

### 15.5 Intactos nesta janela

`DECISIONS.md` (D57 pendente), `MQL5/**` pausada, API `:8000`, `*_state.json`, sujo alheio; `sync.ps1` NAO rodado no STOP.
---

## 16. STOP 2026-12-31 (2a vez) - RENDER POR ZONA CONCLUIDO (codigo+testes+lote); parado no .999999 e antes das docs

> Usuario: «pare tudo vamos continuar depois!!!». A §15 ficou SUPERADA em 15.4
> (tudo executado). Esta §16 prevalece sobre a 15.4. Detalhe em `dica.txt`.

### 16.1 O que está pronto (uncommitted)

- `VisionMap/python/tv_drawings_to_zonemap.py`: **`_render_zones()`** -
  1 PNG por `rect` em `zones/zone_<Zid>.png`, **1366x641**, `x_map` da
  caixa tempo da zona (`(pos-pos1)/span*(ZONE_W-1)`), escala de preço
  full-bleed `y0=_HEADER_H .. y1=ZONE_H-1`, título com faixa + `viewport`,
  `in_viewport` por posição vs `vp_b0/vp_b1`; **zonas futuras renderizam
  SEM velas** (clamp do loop de candles + aviso `sem velas na janela
  carregada`), rótulos por `_pos_to_iso(pos, cal)`; `zones/` é limpado a
  cada conversão. `_zm_for_height(y0=,y1=)` (identidade só com tudo None);
  `convert_capture` sem `overview_height`/validação, limpa `pages/` e
  `overview.png`, `meta["zones_png"]` + `meta["viewport"]`
  (`bar_from/bar_to/future_bars/price_scale`), **sem** `overview*`;
  CLI sem `--overview-height` (print com `Z=`).
- Testes `VisionMap/python/tests/test_tv_drawings_to_zonemap.py`: **10
  passed** (`max_page_width` fora; asserts de pages/overview → `zones_png`;
  `test_overview_height_custom` → `test_zone_png_fullbleed_and_stale_cleanup`
  com negativo de rect degenerado; `test_candle_style_render_unit` com
  `x_map` passo 4.0 (`bw=3`); série style via `_tinted()` (blend
  0.88/0.12 do retângulo); culling Y por zona própria).
- Prova: `py_compile` OK · `node --check tv.js` OK · regressão
  `test_zone_sources`+`test_touch_audit` **33 passed** · **suíte completa
  528 passed / 0 failed** (113s).
- Lote regenerado 2x (aviso `TREINO:` em `dica.txt`), 2a com `--all`:
  3 capturas · mapa2 144633 **8/8** · mapa2 141240 **8/8** · teste_bigmap
  **1/1** · todas `(641,1366,3)` · **nenhuma** com `overview.png`/`pages`
 /meta `overview*` · Z3/Z6 futuras (pos 50627..52789 de 50004) sem candles
  + aviso · `in_viewport` True para zonas dentro do recorte do chart.png
  (`future_bars=4383` → vp vai até 2027-02-16).

### 16.2 Label cosmético CONCLUÍDO (2026-12-31, retomada)

- `_pos_to_iso` (l.129-130 e 140-141) faz `int(round(ns))` em `float` ns
  (~256ns de erro) → rótulo `2027-01-09T03:59:59.999999Z`.
- **Fix:** nova `_iso_round_second(iso)` (arredonda p/ segundo com
  `Timestamp.round("s")`), aplicada **só no `_render_zones`** em `t0`/`t1`
  (título + `meta.zones_png.bar_start/bar_end`); `_pos_to_iso` intacto
  (alimenta os `verticals` com tolerância).
- Testes: `test_iso_round_second_cosmetic_label` (`.999999` → `:00`,
  `.400000` → `:59`, idempotente) + regex `HH:MM:SSZ` em
  `bar_start`/`bar_end` no `test_zone_png_fullbleed_and_stale_cleanup`.
- Prova: alvo **11 passed** · **suíte completa 529 passed / 0 failed**
  (217s) · `py_compile` OK.
- Lote regenerado 3a vez (`--all`, aviso `TREINO:` em `dica.txt`): 3
  capturas · **17/17 PNGs** (641,1366,3) · **0** labels com fração ·
  nenhuma com `overview.png`/`pages`/meta `overview*` · Z3/Z6 futuras
  sem candles + aviso · `in_viewport` 6/8+6/8+1/1.

### 16.3 Pendências restantes

1. ~~Fix do `.999999` (16.2) + pytest~~ **CONCLUÍDO**.
2. **Conferência VISUAL do usuário** dos PNGs em
   `magic/tv_mapas/<mapa>/zonemap/<cap>/zones/` (17 arquivos).
3. ~~Docs~~ **CONCLUÍDO** (2026-12-31): handoff §16, README CEO,
   `dica.txt`, `VisionMap/study/Tradingview/README.md` (linha do
   overview → zones/) e **D57** em `VisionMap/DECISIONS.md` (append).
4. **Commit/push SO COM PEDIDO**, stage seletivo (`VisionMap/python/` +
   `magic/tv_mapas/` se o usuário quiser os PNGs), nunca `*_state.json`.

### 16.4 Intactos

`DECISIONS.md` (D57 pendente), `MQL5/**` pausada, API `:8000`,
`*_state.json`, sujo alheio; `sync.ps1` NAO rodado neste STOP.
---

## 17. FIX 2026-12-31 - VELAS DO RENDER AGREGADAS AO INTERVALO DO TV (120min)

> Problema reportado na conferencia dos 17 PNGs: as velas saiam em M15
> (px/bar ~0,44 -> corpo 1px, "rabisco") e nao batiam com o grafico do TV
> ao vivo (referencia `magic/tv_mapas/ideia/ideia2.png`). A sessao B
> (Fortuna) homologou as 2 perguntas: (1) SIM agregar a 120min; (2) docs
> agora, commit so com `PEDIDO`.

### 17.1 Analise (AGENTS 4.1) - alternativas

- **(A) AGREGAR M15 -> intervalo do TV antes de desenhar** - ESCOLHIDA:
  reproduz a ideia2 (mesma contagem de velas do chart ao vivo).
- (B) aumentar o bw minimo - REJEITADA: continua rabisco e nao bate com o
  TV (a largura sem a agregacao mente sobre o tempo de cada vela).
- (C) render em resolucao maior - REJEITADA: D57 fixou 1366x641.

### 17.2 Codigo (`VisionMap/python/tv_drawings_to_zonemap.py`)

- **`_aggregate_candles(bars, interval_sec, anchor_sec)`** (nova, antes de
  `_render_slice`): 1 vela por intervalo do TV com OHLC (open 1a, high max,
  low min, close ultima) + `i0/i1` (indices M15 inclusos). Fronteiras de
  **TEMPO** ancoradas na 1a barra TV visível (`t_arr[0]+delta_sec`) - gaps/
  fim de semana nao desalinham as velas das do chart (agrupar por indice
  desalinharia: no fixture sintetico, p. ex., so ha 4 barras por 2h).
- `convert_capture`: `factor = interval(step_min_csv)` so se `interval` do
  JSON for numerico, >=2x o passo do CSV e **inteiro**; senao **fator 1 =
  comportamento de sempre** (sem `candle_bars`, byte a byte). Passa
  `candle_bars` para `_render_zones` -> `_render_slice`; `meta` ganha
  **`candle_interval`** (min da vela desenhada, null se sem agregacao) e
  **`candle_factor`** (8 nas 3 capturas atuais).
- `_render_slice`: param opcional `candle_bars`; x da vela no **centro do
  grupo** em espaco M15 (toques/linhas continuam no indice M15 e caem
  dentro da vela que os contem); corpo `bw = round(px_bar * span) - 1`
  (span=1 = formula de sempre; 8 M15 -> ~3px com borda na escala das
  zonas atuais) + cull pela extensao do corpo so no caminho agregado.
  Marcadores/itens intactos (espaco M15).

### 17.3 Prova

- Testes novos em `test_tv_drawings_to_zonemap.py` (11 -> **13**):
  `test_candle_aggregation_8m15_to_1_ohlc_and_body_px` (8 M15 -> 1 vela,
  OHLC exato nos 2 grupos, corpo 79px >= 3px com borda no fixture de
  escala + fiação e2e: fator 8/120 e PNG diferente do M15) e
  `test_no_interval_tv_factor_1_keeps_current_render` (sem `interval` ou
  `interval=15` -> fator 1, pixels identicos ao M15 abaixo do header).
- **Suíte completa 536 passed / 0 failed** (baseline da arvore 534 + 2
  novos; o 529 do D57 era de antes do trabalho de gates que segue
  uncommitted). Conversor: 13 passed.
- Lote 4a regeneracao (`--all`, aviso `TREINO:` em `dica.txt`): 3
  capturas · **17/17 PNGs** (641,1366,3) · todas com
  `candle_interval=120`/`candle_factor=8`.
- Conferencia da sessao: zoom pixel do Z0 do mapa2 (corpos ~3px com
  borda, nao rabisco) + conta: span 3058 M15 -> px_bar 0,44 (M15 bw=1)
  vs agregado 8x0,44=3,6 -> **bw=3** = ideia2. **Conferencia VISUAL
  completa do usuario dos 17 PNGs continua pendente** (16.3 item 2).

### 17.4 Follow-ups SEPARADOS (nao misturar neste commit)

1. **Viewport do teste_bigmap**: caiu no fallback `viewport=janela`
   (falta `bar_spacing` no JSON da captura) - investigar no `tv.js`.
   **CAUSA DIAGNOSTICADA 2026-12-31 (commit desta sessao):** nao e bug
   do `tv.js` - a captura `tv_20261229_161603` (29/12 16:16) e
   ANTERIOR ao fix que adicionou `bar_spacing`/`series_style` ao dump
   (commit `15ee1cb`, 29/12 21:50); o `drawings.json` antigo nao tem
   a chave. Proxima captura (com o `tv.js` atual) grava `bar_spacing`
   e o viewport sai de `chart_png` como no mapa2. Sem codigo a mudar.
2. **Zonas "vazias" por faixa de preco = CORRETO**: quando o preco sai de
   `price_bottom..price_top` da zona (ex. Z0 do mapa2 cai para fora em
   4064.9), as velas somem - comportamento do full-bleed, nao bug.

### 17.5 Estado

Codigo+testes+docs **commitados** (`6497018` render por zona, `57d2d48`
agregacao 120min). **PNGs do lote (zones/ 17/17 + mapa2 + ideia)**
commitados nesta janela junto com os sujos de `magic/tv_mapas/` (pedido
do usuario "termine tudo que esta pendente"). **Conferencia VISUAL
dos 17 PNGs pelo usuario ainda e o ultimo gate** (16.3 item 2).
`*_state.json` nunca entra (gitignore). Intactos: `MQL5/**` pausada,
API `:8000`, sujo alheio.
