# CEO — Dev A (sessão dos gates · VisionMap + API)

- **Papel:** Dev A (stream VISIONMAP + API)
- **Sessão:** opencode (esta) — `ses_f4ad1eb8effer7aqwdJ6S1RLSj` (CLOCK.md)
- **Stream:** VISIONMAP + API (`VisionMap/`, `dataset/`, `PythonAI/`,
  relatórios HEUR-GATES/SWEEP-GATES/ANALISE em `Docs/status/`)
- **Desde:** 2026-12-17
- **Status:** ativo

## Última atividade
- 2026-12-31 (**FECHAMENTO DE PENDENCIAS (pedido do usuario 'termine tudo que esta pendente')**): (1) **Bug acktest_compare --help CORRIGIDO** - help literal 50% + TP2 no --exit quebrava o %-format do argparse (ValueError 'T' idx 324); escapado para 50%% + teste 	est_help_does_not_crash (29 passed no arquivo, --help exit=0). (2) **Suíte completa 544 passed / 0 failed** (baseline 543 + 1 do fix). (3) **Follow-up handoff TV 17.4.1 diagnosticado**: 	este_bigmap sem ar_spacing = captura 29/12 16:16 anterior ao fix do 	v.js em 15ee1cb (29/12 21:50) - sem codigo a mudar; 17.4.2 ja era comportamento correto. (4) **4 commits separados por frente** (todos [VISIONMAP], stage seletivo): gates 	op_down (D58/D59 DROP + sweeps + handoff HEUR-GATES §11), Cort 1 (ref_levels + zonemap_cort1 + BACKTEST-CORT1-* + handoff CORT1), fix --help + teste, lote TV MAPAS (PNGs zones/ 17/17 + mapa2/ + ideia/ + deletos overview/pages + meta/touch_catalog/zonemap do teste_bigmap); handoff TV §17.4/§17.5 + dica.txt + este README. (5) **Invariantes**: *_state.json fora (gitignore), CSVs datasets/ gitignored, DEFAULT_HEUR_GATES (ma_cross,ltf) intacto, MQL5/** pausada, API :8000, DECISIONS.md proximo livre **D60**, sujo alheio nenhum restou. **Resta so do usuario:** conferencia VISUAL dos 17 PNGs (magic/tv_mapas/*/zonemap/*/zones/) e a frente Fortuna (imagens-aula XAUUSD/EURUSD em magic/fortuna/ = stream B, sem imagem EURUSD).
- 2026-12-31 (**ANÁLISE D vs H (`kinds_dh`) CONCLUÍDA — §10/§11 do HANDOFF-DH-ANGLE-REEXTRACT executado por inteiro; SUÍTE 543 PASSED; COMMIT COM PEDIDO EXECUTADO (stage §11 do handoff)**): `sync.ps1` OK up-to-date; anúncio STREAM A. **Testes:** `test_diag_leg_study` 10 passed (2 novos); **`test_d55_direction_test.py` criado** (5 testes: fixture 400 barras com 5 toques programados — H0@250 abaixo→`quadrant=""` regressão `sell`, D0@260 rising+acima→`buy`, D0@270 cruzado→`""`, D1@280 falling+abaixo→`sell`, D1@290 cruzado→`""`, `zone_kind` em todo rec, default kinds sem H0) → 5 passed; **suíte completa 543 passed / 0 failed** (baseline 529). **3 runs** em `VisionMap/output/diagonais_m15/kinds_dh/`: catálogo **89 toques = 46 D + 43 H** (REJECT 48/BREAK 31/NONE 10; `price_rising` 46/46 D preenchido, 43/43 H vazio), `legs_dh.csv` 89 (D `ret_med` +2.73 ATR target 66.7% vs H −0.79 target 33.3%), `direction_dh.{md,csv}` 87 avaliados (naive +17.46R/PF1.32 · quadrant só D 64.0%/PF1.65 · combined +7.15R/PF1.23 · **By kind:** D +7.69R/PF1.45 vs H −0.54R/PF0.96; quadrant H = 0 entries = guard provado). **Divergência 89 vs 98 (esperado §6) diagnosticada:** `time_anchors` novo na re-extração → modo espaço-X (preço da diagonal no índice de barra); JSON antigo reproduz 98; Δmáx 0,54 USD na D6 × tol=0 → 9 toques D de borda mudam (H idêntico 43/43); modo índice = correto (§8.8 TOUCH-AUDIT-GRANDE-M15) → **89 prevalece**. **Veredito:** hipótese «horizontais se comportam tipo D55» **REJEITADA**; combined não vence naive → D55 segue estudo. **Docs:** `Docs/status/ANALISE-DH-DIRECAO-FORCA-20261231.md`, `INDEX.md` §7.1, handoff §5–§7/§10/§11, `dica.txt`. **Commit com PEDIDO executado em 2026-12-31** (stage seletivo §11: código+4 testes+JSON zonemap revisado por `git diff`+docs+README+handoff+`dica.txt`; `kinds_dh/` fica de fora por `VisionMap/output/` gitignored; nunca `*_state.json`; sujo alheio intacto). Detalhe: **§11 do `HANDOFF-DH-ANGLE-REEXTRACT-20261231.md`**.
- 2026-12-31 (**STOP «pare tudo vamos continuar depois!!!» — ANÁLISE D vs H (`kinds_dh`) PARADA NO MEIO DA EXECUÇÃO: B2 IMPLEMENTADO, ZONEMAP RE-EXTRAIDO E VALIDADO, CÓDIGO+TESTES PARCIAIS; NADA COMMITADO, `sync.ps1` NÃO rodou nesta janela**): decisão **B2 — popular angle sem filtrar** obtida (question tool) e registrada em `dica.txt`; plano congelado do handoff §5–§7 em execução. **Feito (uncommitted):** (1) `zone_extractor.py` — `detect_diagonals(gann_filter=True)`: default = legado (gate exige `h_step AND v_step` + filtro); `gann_filter=False` = **modo B2** (prior `v/h` se existir → `endpoint_gann_scale` → `None` → `consensus_gann_scale`; **sem** descartar não-Gann) + `extract_zones(gann_filter=)` + CLI `--no-gann-filter`; +3 testes em `test_zone_extractor.py` → **47 passed**. (2) **Re-extração executada e validada:** REF 5/5 `passed=True`, H=5 V=1 **D=14**, `angle_deg` **14/14**, `ratio_estimated` = **D6/D7/D8/D12** (ângulos −1,38/0,70/9,21/37,13°), `price_scale`/`time_range`/H/V/`from-to` **idênticos** ao commitado `95a5058`, `source` corrigido (`magic\diagonais+\`), JSON ganhou `time_anchors`/`time_anchors_bar_shift` (diff recuperável). (3) `touch_audit.py`: `parse_kinds` + CLI `--kinds` (+2 testes → **27 passed**). (4) `diag_leg_study.py`: `study_rows(*, kinds=, warmup=)` + CLI `--kinds/--warmup` (+2 testes escritos, **não rodados**). (5) `d55_direction_test.py`: `evaluate(*, kinds=, warmup=)`, **guard de kind** (horizontal nunca `quadrant`; diagonal via `_zone_by_id`+`price_rising_at` de `d55_causal_gate`, que fica intacto), `zone_kind` no `rec`, seções **By kind (quadrant/combined)**, CLI `--kinds/--since/--warmup`; `py_compile` OK. **Não feito:** rodar `test_diag_leg_study` (2 novos); **criar `test_d55_direction_test.py`** (fixture `i>=200` + diagonal inclinada: horizontal sem quadrant / diagonal rising+acima→buy / `zone_kind` no rec / default só D); suíte completa (baseline **529**); **3 runs** em `VisionMap/output/diagonais_m15/kinds_dh/` (`--since 2026-10-20 --warmup 850 --kinds diagonal,horizontal`, esperado 98 = 55D+43H); docs `ANALISE-DH-DIRECAO-FORCA-20261231.md` + linha `VisionMap/study/diagonais/INDEX.md` + atualizar handoff/README. **Arquivos sujos desta janela:** `zone_extractor.py`, `touch_audit.py`, `diag_leg_study.py`, `d55_direction_test.py`, `test_zone_extractor.py`, `test_touch_audit.py`, `test_diag_leg_study.py`, `zones/zonemap_diagonais_m15.json`, `dica.txt`. Intactos: `DEFAULT_*`, `DECISIONS.md` (D60), `MQL5/**`, API `:8000`, `*_state.json`, sujo alheio (gates/TV MAPAS/Cort 1), catálogo antigo `diagonais_m15/touch_catalog.csv` (16 toques). Ordem exata da retomada: handoff **§10**.
- 2026-12-31 (**STOP «pare tudo vamos continuar depois!!!» — ANÁLISE D vs H (`kinds_dh`) PARADA NA DECISÃO B1/B2 DA RE-EXTRAÇÃO; SÓ LEITURA/SONDAS, NADA ALTERADO, NADA COMMITADO; `sync.ps1` NÃO rodado nesta janela**): sessão respondeu ao usuário que contestou a premissa «este mapa não tem angle_deg (0/14)» com «todas as imagens têm diagonais». **(A) PREMISSA PROVADA (as 2 coisas coexistem — as 14 linhas existem, falta o atributo):** `zonemap_diagonais_m15.json` H=5 V=1 **D=14 com `angle_deg=None` em 0/14** (`zones[]` vazio); probe `iter_touches(--since 2026-10-20, warmup=850, kinds=(D,H))` = **98 toques (55 D + 43 H)** com `price_rising`/`angle_deg` vazios em **98/98**; causa raiz `zone_extractor.py:223-235` (escala Gann exige `h_step_px AND v_step_px`; `median_step` ≥2 e o mapa tem **1 vertical** → `gann_scale=None` → `ratio/angle=None` `:529-535`); prova cruzada **m5 V=1 → 0/32** com angle, **m30 V=4 → 14/14**; `touch_audit.py:330-331` emite `price_rising=""`; **BUG** em `d55_direction_test.evaluate:138-144` (`bool("")=False` → todo toque de baixo vira `quadrant="sell"` — diagonal sem ângulo **e** horizontal). **(B) DECISÕES DO USUÁRIO (question tool):** 1) **re-extrair o mapa para popular `angle_deg`** (em vez de só fallback de slope); 2) **guard de horizontal só em `evaluate`** (não mexer em `d55_causal_gate.d55_decision`). **(C) SONDA DA RE-EXTRAÇÃO (não executada):** `endpoint_gann_scale=None` (pontas sem lattice); `consensus_gann_scale` acha scale (0,0935 prior None / 0,1869 com prior físico time_anchors 42px/3h→0,449) → snap **10/14** → **filtro descartaria D6,D7,D8,D12** (não-Gann) = **31 dos 55 toques D** (D6=11 D7=11 D8=7 D12=2; D6/D7 são as diagonais longas x1→685 e x2→1223) → **ABERTO: B1 paridade (filtrar, D14→10, perde 31 toques) vs B2 popular angle sem filtrar (14 mantidas, 4 com `ratio_estimated=true`)**; path da imagem no JSON quebrado (`magic\diagonais\` → real `magic\diagonais+\`). **(D) PLANO CONGELADO:** **`Docs/status/HANDOFF-DH-ANGLE-REEXTRACT-20261231.md`** (novo) — `parse_kinds`+`--kinds` em `touch_audit`; `study_rows(kinds=,warmup=)`+CLI em `diag_leg_study`; `evaluate` com `kinds/since/warmup` + guard `zone_kind=="diagonal"` (horizontal → `quadrant=None`) via `price_rising_at` + `zone_kind` no rec + seção By kind + CLI em `d55_direction_test`; testes (`parse_kinds`, `study_rows` H+D sintético, `test_d55_direction_test.py` novo); 3 runs leves em `VisionMap/output/diagonais_m15/kinds_dh/` (catálogo antigo 16 toques intacto) com `--since 2026-10-20 --warmup 850`; `ANALISE-DH-DIRECAO-FORCA-20261231.md` + linha em `INDEX.md`; suíte completa baseline **529**. **Próximo («minha vez»):** sync + anúncio STREAM A → ler o handoff → decidir **B1 vs B2** com o usuário → executar. Intactos: `DEFAULT_*`, `DECISIONS.md` (próximo D60), MQL5 pausada, API `:8000`, `*_state.json`, sujo alheio (gates `heur_gates/sweep_gates/ref_levels/test_*`, TV MAPAS `magic/tv_mapas`, `zonemap_cort1`).
- 2026-12-31 (**RETOMADA STOP 2 — RENDER POR ZONA 100% CONCLUÍDO (código+testes+lote+docs D57); falta só a conferência VISUAL do usuário e o commit; NADA COMMITADO**): `sync.ps1` OK up-to-date; anúncio STREAM A. **(1) Fix do `.999999`:** nova `_iso_round_second()` em `tv_drawings_to_zonemap.py` (arredonda p/ segundo com `Timestamp.round("s")`), aplicada **só no `_render_zones`** em `t0`/`t1` (título + `meta.zones_png.bar_start/bar_end`); `_pos_to_iso` intacto (alimenta `verticals`). **(2) Prova:** teste novo `test_iso_round_second_cosmetic_label` + regex `HH:MM:SSZ` no `test_zone_png_fullbleed...` → alvo **11 passed**, **suíte completa 529 passed / 0 failed** (217s), `py_compile` OK. **(3) Lote regenerado 3ª vez** (`--all`, aviso `TREINO:` em `dica.txt`): 3 capturas — mapa2 144633 **8/8**, mapa2 141240 **8/8**, teste_bigmap **1/1** = **17/17 PNGs** `(641,1366,3)`, **0 labels com fração** (ex.: Z3 `2027-01-09T04:15:00Z`), nenhuma com `overview.png`/`pages`/meta `overview*`, Z3/Z6 futuras sem candles + aviso. **(4) Docs CONCLUÍDAS:** handoff **§16.2/§16.3** atualizado, `VisionMap/study/Tradingview/README.md` (linha do overview → zones/), **D57** appended em `VisionMap/DECISIONS.md` (4 decisões da §15.1 + prova), este README, `dica.txt`. **(5) Pendências:** **conferência VISUAL do usuário** dos 17 PNGs em `magic/tv_mapas/*/zonemap/*/zones/` e **commit só com PEDIDO** (stage seletivo: `VisionMap/python/` + `magic/tv_mapas/` se quiser os PNGs; nunca `*_state.json`). Detalhe: **§16 do `HANDOFF-TV-MAPAS-20261229.md`**. Intactos: MQL5 pausada, API `:8000`, `*_state.json`, sujo alheio.
- 2026-12-31 (**CANDIDATO GATE 8 `top_down` CICLO COMPLETO — VEREDITO DROP (D59); NADA COMMITADO**): `sync.ps1` OK up-to-date no início; anúncio STREAM A; análise §4.1 (ANTES do código) anexada a `dica.txt` (feedback Cort 1: 10/11 trades contra o bias diário); definição congelada em **D58** (D57 reservado p/ sessão TV MAPAS). **Código (uncommitted):** `heur_gates.py` (`TopDownCtx`, `TOP_DOWN_FAST=10`/`TOP_DOWN_SLOW=30`, `GATES["top_down"]`, branch na factory + params `top_down_fast/slow`), `sweep_gates.py` (`--top-down-fast/--top-down-slow` + validação + meta). **Testes:** 10 novos (9 unit + 1 no-lookahead M15-futuro) → suíte alvo **100 passed**, completa **518 passed** (excluindo `test_tv_drawings_to_zonemap.py` = WIP TV). **Sweeps** (spread 0.20, M15 canônico 33691 barras, aviso `TREINO:` prévio): isolado baseline n=209/PF 1.14/netR +19.46 → gate n=137/PF 1.03/netR +2.72 = **DROP conclusivo**; combo `ma_cross,ltf,top_down` n=53/PF 0.84/netR −6.68 = **DROP** (pior que `ma_cross,ltf` sózinho). Hipótese da Cort 1 não se confirmou em 17 meses causais (alinhamento com o viés D1 derruba qualidade — leitura do D51). **Veredito D59** gravado em `VisionMap/DECISIONS.md` (próximo livre D60). Entregas: `Docs/status/SWEEP-GATES-top_down-20261231.md`, `SWEEP-GATES-ma_cross_ltf_top_down-20261231.md`, handoff HEUR-GATES §11, resumo em `dica.txt`. **`DEFAULT_HEUR_GATES` (`ma_cross,ltf`) INTACTO** — gate fica opt-in (`--gate top_down`). Pendente: commit só com PEDIDO.
- 2026-12-31 (**STOP «pare tudo vamos continuar depois!!!» — RENDER POR ZONA no meio: decisões do usuário obtidas, conversor pela metade (runtime NameError), testes não atualizados, NADA COMMITADO**): regra do usuário «sempre Modo tela cheia no gráfico Exness» registrada em `dica.txt`; gráfico com **8 partes coloridas** (4×2 = rects Z). **Decisões (question tool, §15.1 do handoff):** (1) **1 PNG por zona** = todos os rect/Z da janela em `zones/`; (2) canvas **1366×641** (tela cheia real — `magic/tv_mapas/ideia/ideia.png`/`ideia2.png`); (3) **`overview.png` removido** (supera a decisão 2a da §12.1; `pages/` já removida); (4) `zonemap.json`/`touch_catalog.csv`/`meta.window` seguem com a janela inteira. **Feito (uncommitted)** em `VisionMap/python/tv_drawings_to_zonemap.py`: constantes → `ZONE_W=1366`/`ZONE_H=641`/`_HEADER_H=28` (header de `_render_slice`), `convert_capture` sem `overview_height` + limpeza de `pages/` e `overview.png`, bloco `ov_*`→`vp_*` gravando `bar_from`/`bar_to`/`future_bars`/`price_scale` em `meta["viewport"]`. **QUEBRADO (py_compile passa):** chamada ~l.986 ainda usa `height=overview_height` → NameError. **Não feito:** remover chamada/`_render_overview`/CLI `--overview-height`, `_zm_for_height(y0=,y1=)`, `_render_zone` full-bleed + `zones/` + `meta["zones_png"]`/`in_viewport`, testes (baseline alvo 8 failed/2 passed), regenerar lote, D57. Ordem exata: **§15.4 do `HANDOFF-TV-MAPAS-20261229.md`** (+ linha STOP em `dica.txt`). Intactos: D57, MQL5 pausada, API `:8000`, `*_state.json`, sujo alheio; `sync.ps1` não rodado.
- 2026-12-31 (**TREINO Cort 1 CONCLUÍDO — relógio UTC executado + 2 backtests + veredito Fase 1 «sem teto, nada promove»; NADA COMMITADO**): `sync.ps1` OK up-to-date; anúncio STREAM A; handoff `HANDOFF-CORT1-TESTE-BACKTEST-20261230.md` lido e atualizado com o status final. **(1) Proposta §2.1 EXECUTADA:** `fetch_cort1_mt5.py` corrigido (epoch sem `tz_convert` = UTC puro) → 2 CSVs regenerados (`XAUUSD_M15_202311_202503` 30.923 barras 2023-11-14 23:00→2025-03-09 23:00, H1 7.970) com **prova de preço shift +0 exact** (jun/24 1825/1825 maxdiff 0, dez/23 1836/1836, H1 abr/24 483/483 = OLD); `zonemap_cort1.json` **re-extraído REF 4/4 rate=1.0 H=4 V=4 D=4**; `fit_x_by_bar` no index UTC **max_resid 0,92px**. **(2) Backtest `--heur-gate ma_cross --spread 0.20 --no-model` nas 2 variantes de `--min-risk-usd`** (decisão em aberto do handoff resolvida rodando as 2): **D51 piso 6.0** (default) = B_heur 3t −3,09R / oracle 59t −52,92R; **D50 piso 0** = B_heur **78t +0,03R PF 1,00 WR 14,1% DD 22,92R** / oracle 120t −40,41R / A=0. Piso D51 **regime-dependente**: R1 pura 246 → `ma_cross` 137 → piso → 3 (97,8% cortados; ATR M15 da janela 2023-24 pequeno vs regime 2025-26 do D51). **(3) VEREDITO Fase 1:** `B-teto < A` nas 2 variantes = **sem teto de melhoria → sem Fase 2 (modelo) neste mapa**; causa estrutural = mapa 1D com poucas linhas e gaps grandes (H0→H1 23,5 / H1→H2 312 USD) × ATR M15 pequeno → time-stop 96 domina; entradas coerentes com o feed (ex.: SELL H0 2606,2 em 12/11/2024). **Nada promovido, defaults intactos.** **(4) Entregas:** `Docs/status/BACKTEST-CORT1-20261231.md` (seção «Analise comparativa» prevalece) + `BACKTEST-CORT1-20261231-minrisk0.md` (+ `.json`s) + 4 overlays `VisionMap/output/overlays/BACKTEST-CORT1-20261231*`. **(5) Suíte:** 510 passed, **8 failed = WIP TV MAPAS parado** (testes desatualizados `max_page_width`/`bw`/estilo §(C) do STOP; código alheio intocado; `test_zone_extractor` verde). **(6) Pendências:** ~~significado de «pós-script USD»~~ **RESOLVIDO 2026-12-31** (usuário definiu = anexar pós-script ao relatório; seção «Pos-script USD» em BACKTEST-CORT1-20261231.md + ponteiro no -minrisk0: D50 B-heur +17,19 USD, D51 B-heur −20,78 USD, oracles −474,48/−595,61 USD), ~~conferência visual do overlay~~ **FEITA** (banner `H=4 V=4 D=4 REF 4/4 passed=True` + H nas 4 caixas de preço + V nas 4 caixas de data + diagonais coerentes; `PASSADO|FUTURO` = `chart_center` px 1120,8 por design), commit só com PEDIDO (stage: `ref_levels.py`, `zones/zonemap_cort1.json`, handoff, relatórios, README, `dica.txt`; CSVs gitignored).
- 2026-12-30 ~23:50 (**STOP «pare tudo vamos continuar depois!!!» — TREINO Cort 1 backtest IA parado NO MEIO do diagnóstico de relógio; só leitura, NADA ALTERADO, NADA COMMITADO (HEAD 8d4e807)**): `sync.ps1` OK up-to-date no início; anúncio STREAM A em `dica.txt`; sujo alheio intacto; API `:8000`, DECISIONS D57 (pendência da sessão TV), MQL5 pausada, `*_state.json`, `DEFAULT_*` intactos. **(A) Relógio diagnosticado por prova de preço (`copy_rates_range` × CSV):** `dataset/XAUUSD_M15.csv`/`_H1` (OLD) = epoch MT5 **UTC puro** (jan/26: 359/369 exact máx 0.033 no shift +0; H1 91/93; exact=0 em ±60/±120); CSVs Cort 1 (`VisionMap/python/datasets/XAUUSD_{M15,H1}_202311_202503.csv`, gitignored) = epoch **+60 min = hora local do PC** (jun/24: 354/354 exact só em +60; tzutil = W. Central Africa UTC+1; `fetch_cort1_mt5.py` usou `astimezone()`) → **NOVOS = ANTIGOS +60 min** e a premissa do fetch está ERRADA; `session`/`hour` em `FEATURE_COLUMNS` (D13 hortas UTC) + `h1_bias`/`day_ids` → CSV UTC+1 desloca features 1h, modo C em base errada vs treino OLD (B_heur+ma_cross afeta menos). **(B) Proposta §4.1 ELABORADA, NÃO EXECUTADA (aguarda usuário):** re-fetch dos CSVs em UTC + **re-extrair `VisionMap/python/zones/zonemap_cort1.json`** (`fit_x_by_bar` recalcula, ~0.14px nos anchors) + revalidar REF 4/4; rejeitadas: manter local/isolar features (quebra paridade) e rodar B_heur agora (retrabalha o relatório). **(C) Bug pré-existente:** `python -m VisionMap.python.backtest_compare --help` CRASHA (`argparse ValueError: unsupported format character 'T' (0x54) index 324`; único `%` na região do parser = help `--exit` l.1285 `"50% + TP2"` mas char apontado é `T` → não localizado; `backtest_compare.py` NÃO sujo = commitado; workaround = não usar `--help`). **(D) Não executado:** relógio UTC; backtest candidato `--m15/--h1` datasets Cort 1 `--zonemap zones/zonemap_cort1.json --heur-gate ma_cross --spread 0.20 --no-model --report Docs/status/BACKTEST-CORT1-<data>.md` (min_risk default D51=6 USD manter e documentar; aviso `TREINO:` se >10 min; `--m5`/ligar só com modelo após relógio); **pós-script USD = SIGNIFICADO NÃO ESCLARECIDO → PERGUNTAR**; suite `pytest VisionMap/python/tests -q` (baseline 518); relatório; conferência visual do overlay (`%TEMP%\opencode\cort1_overlay_check.png` + `cort1_overlay_v2.jpg`, leitura de mídia falhava). **(E) Segurança:** nada stage/commit; stage futuro só com PEDIDO seletivo (`ref_levels.py`, `zonemap_cort1.json`, handoff, README, dica, relatório; CSVs gitignored). **Próximo passo concreto (`minha vez` noutro chat):** `sync.ps1` + `git status` + anúncio STREAM A → ler `Docs/status/HANDOFF-CORT1-TESTE-BACKTEST-20261230.md` → proposta (B) relógio → backtest → perguntar pós-script USD → pytest → relatório + `dica.txt`.
- 2026-12-30 (**STOP «pare tudo vamos continuar depois em outro chat!!!» — P2 §12.4 NO MEIO: CÓDIGO DE PRODUÇÃO TODO EDITADO, NADA COMPILADO/TESTADO/EXECUTADO, NADA COMMITADO**): `sync.ps1` OK up-to-date no início; anúncio STREAM A em `dica.txt`; sujo alheio (ref_levels.py Cort 1, zonemap_cort1.json, magic/tv_mapas, D55*) intacto; API `:8000`, DECISIONS D56 (próximo D57), MQL5 pausada, `*_state.json` intactos. **Novo (untracked):** `VisionMap/python/tv_viewport.py` — `detect_plot_roi` (sonda no chart real mapa2 validou x0=56/y0=46/y1=413..436/x1=1177), `calibrate_x` (bar_spacing do JSON + votação de `b` por cluster deslizante tol 3px sobre colunas altura-total >0,75 × index V/rect — sonda: 11 colunas, **b=−1907,85** igual à §12.2), `viewport_from`, `_index_time_table` (tabela `bars` se ≥80% concorda com pares index+time dos pontos: mapa2 46/46; senão pares dos pontos p/ espaço de índice com offset, §8.9.2), `time_at_index` (extrapolação pelas extremas), `compute_viewport` (fonte primária chart.png), `viewport_from_logical_range` (fallback i), `ViewportError` fail-closed. **Editados (uncommitted):** `tv_drawings_to_zonemap.py` (imports; `PAGE_OVERLAP` fora; `_load_bars` sort `kind="stable"` p/ MT5 vencer no overlap §13.3.2; `_chart_png_path`; convert_capture: `max_page_width` fora, `rmtree(pages/)` DECISÃO 1, cadeia viewport chart.png→logicalRange→fallback+warning, `ov_b0/ov_b1` via `_point_pos(t_from/t_to)` com `b1` podendo exceder `n` (futuro vazio), `ov_p_lo/ov_p_hi` = min low/max high só das velas visíveis §12.4.3, meta com `csv_range` = range COMPLETO (§13.3.1) + `viewport` + `overview_window` + `overview_price_scale` e **sem `pages`**; `_zm_for_height(p_lo=,p_hi=)`; `_render_overview` com janela do viewport + price_scale próprio + título com faixa visível; **`_render_pages` apagada**; main sem `--max-page-width`/`paginas=`; `_render_slice`: `thin`→`bw=max(1,round(px_bar)−1)` (borda só se `bw≥3`) §12.4.4) e `tv.js` (cadeia `lr` com `ts.logicalRange` como última tentativa §12.4.5). **NÃO FEITO (retomada exata no dica.txt, entrada STOP):** testes desatualizados (max_page_width linhas 139/201/309/341/388/420/446/554/572; asserts pages 188/311/345-347/425/556-557/574-575; 245; `test_candle_style_render_unit` step 20→4,0), testes novos §12.4.6, `py_compile`+`node --check` (**edições não verificadas**), pytest alvo→regressão→suíte completa (baseline 518), regenerar lote 1× com aviso prévio, conferência visual, handoff §14+README+D57. Commit/push só com PEDIDO, stage seletivo, nunca `*_state.json`.
- 2026-12-30 ~16:40 (**P1 «minha vez» CONCLUIDO — §12.3 DESFEITA/BLOQUEANTE REMOVIDO: CSV = MT5 = chart (mesmo feed Exness), 178/dia era leitura errada da meta; NADA CODIFICADO, NADA COMMITADO**): `sync.ps1` pull+push OK up-to-date; anuncio STREAM A em `dica.txt`; diagnostico em `%TEMP%\opencode\diag_p1{,b,c}.py` (so leitura, MT5 vivo PID 14020). **(1) 178 barras/dia = FALSO:** `meta.csv_range` e o range da **janela** (`_iso_wall(bars.index[i0/i1])`, conversor :794/:937), nao do array — merged real **50.004 barras unicas em 775 dias (2024-11-15..2026-12-30) = 64,5/dia, max 92/dia <= 96**, concat 83.691→dedup 50.004 **0 dups**, shift -60min estavel (sem DST), i0=31806 = 494d×64,5 ✓. **(2) CSV ≈ MT5:** envelope nov/26 identico (3426,481..4148,654; high 09/11=4148,65 nos dois); 8.704/33.687 diffs de tick (mediana 0,021, p99 0,156); unico achado = ultima linha CSV 20/12 23:00 barra incompleta (high/close -6,4). **(3) Chart ≈ MT5 + escala PANADA:** vermelha 3530,826 (30/12 14:46) vs MT5 14:30=3529,67/14:45=3538,46 ✓; densidade do PNG: velas ausentes x=56..216 e **surgem em x≈216=18/11** = primeiro low MT5 (3719,7) < topo da escala (3745) — 17/26 dias nov/26 com high>3745 ficam acima do viewport ~3445..3745 (labels 3.747,529/3.450,000; calibracao y §12.2 correta); "nenhuma janela reproduz o envelope" = escala panada, nao feed diferente. **(4) Veredito hipoteses §12.3:** (a) outro feed REJEITADA, (b) duplicatas REJEITADA, (c) MT5=feed do chart **CONFIRMADA** → toques/zonemap nao estao errados por feed; "resultados errados" = render thin + comparar overview full-window vs chart panado. **Colaterais p/ P2 (§13.3):** `meta.csv_range` enganoso → gravar range completo; `keep="last"`+sort instavel mistura fontes nas 8.704 diffs (forcar fresh vence); ultima linha CSV incompleta opcional. **Proximo (P2):** §12.4 linha-a-linha (pages→`tv_viewport.py`→overview viewport→`bw=max(1,round(px_bar)-1)`→tv.js logicalRange→testes→regenerar 1x) + (P3) suites/visual + (P4) **D57** em DECISIONS (as 2 decisoes §12.1). Detalhe: handoff **§13** (prevalece sobre §12.3). DECISIONS D56 intacto; MQL5 pausada, API `:8000`, sujo alheio (incl. `ref_levels.py` Cort 1) intactos.
- 2026-12-30 ~16:00 (**STOP «salve tudo detalhado e para! tudo(stop) vamos continuar depois em outro chat!!!» — RECLAMACAO SOBRE PAGES/OVERVIEW; 2 DECISOES OBTIDAS DO USUARIO; GEOMETRIA DO chart.png MEDIDA E CALIBRADA; SUSPEITA CSV≠CHART ABERTA; NADA CODIFICADO, NADA COMMITADO**): sem `sync.ps1` nesta janela (STOP antes; nada de pull/push). Reclamacao: `overview.png` "ate passa so grafico um pouco falso" e `pages` "horrivel tudo achatado, desnecessario". **DECISAO 1: REMOVER as pages** (nao ha consumidor fora de testes/docs). **DECISAO 2 ("Ambos"):** (a) overview **recortado ao viewport do chart.png** (mesmo tempo + mesmo preco) e (b) **velas fiéis** (sem modo `thin`); `zonemap.json`/toques/`meta.window` continuam com a janela inteira — so o PNG muda. Medicoes no `tv_20261230_144633_mapa2_chart.png` (1314x441): ROI plot **x=[56,1177] y=[46,412]**; `bar_spacing=1.0450246` px/barra H2; calibracao **`x = 1,0450246*idx - 1907,9`** (12 ancoras V/rect, residuo <=1px; cross-check rotulo vermelho 25/11) -> viewport **idx 1879 (~01/11/26) .. 2952 (~17/02/27)** (54% da largura = futuro vazio); calibracao y **`price = 3783,23 - 0,82172*y`** (5 linhas H; confirma: ultimo preco y=308 -> 3530,14 vs rotulo 3.530,826) -> **faixa visivel 3444,6..3745,4**. Causa do "falso": janela 18.197 barras em 72.944px -> **0,44 px/barra** -> `thin = px_bar<1.5` desenha **so pavios**; `price_scale` global 3338..4977 = 0,89 px/USD. **PENDENCIA BLOQUEANTE (§12.3):** envelope do chart (3445..3745) nao bate com `dataset/XAUUSD_M15.csv` (nov/26 = 3426..4148; pico 4148,65 em 09/11 vs chart sem nada acima de 3745) e o run `--mt5` gerou 50004 barras M15 em 281 dias (178/dia = impossivel) -> investigar `_load_bars`+merge MT5 antes de confiar em qualquer resultado. Plano exato de implementacao (remover pages → `tv_viewport.py` (ROI+votacao x) → overview com janela do viewport + price_scale so das velas visiveis → `bw=max(1,round(px_bar)-1)` → tv.js `logicalRange` → testes → regenerar 1x), armadilhas de medicao ja descobertas e ordem do proximo chat: **handoff TV-MAPAS §12 (prevalece)**. DECISIONS D57 pendente de registro (as 2 decisoes acima); d55_*, MQL5 pausada, API `:8000`, sujo alheio intactos.
- 2026-12-30 13:25 (**STOP «salva tudo e pare vamos rodar um mapa novo!» — USUARIO APROVOU O OVERVIEW («a ideia do TV funcionou, view enorme com testes») + OVERVIEW MAIS ALTO 1600px IMPLEMENTADO; SUITE 515 PASSED; NADA COMMITADO**): `sync.ps1` OK no inicio (up-to-date), anuncio STREAM A em `dica.txt`. Conferencia programatica do `overview.png` regenerado 12:37: 8000x800, 162 toques 0 fora da janela (D=49 H=113; REJECT=84 BREAK=57 NONE=21), janela 23/11..29/12 = mapa inteiro (nao e parte); achatado medido = 3,39 px/barra horizontal + 1,25 px/dolar vertical (velas 81% da altura, sem bug de escala). Usuario escolheu **«Overview mais alto»**: `OVERVIEW_H=1600`, `convert_capture(overview_height=)` fail-closed (`ValueError` <240), `_zm_for_height()` (recomputa `price_scale.a/b`+`roi.y0/y1`+`image_size.h`; identidade em `CANVAS_H`), `_render_overview(height=)`, `meta["overview_height"]`, CLI `--overview-height` (default 1600); pages continuam 800 e `zonemap.json` canonico intacto. Teste novo `test_overview_height_custom` (1440 / mapeamento exato / identidade / ValueError / default) → alvo **7 passed**, regressão 33, **suite completa 515 passed, 2 warnings (129,77s)**. Lote atual ainda tem overview 800 (gerado antes); sai 1600 na proxima regeneracao. **Proximo (pedido do usuario): rodar mapa NOVO** — `tv.ps1 -Tag <nome> -OutDir magic/tv_mapas/<nome>` → converter `--root magic/tv_mapas --mt5 --mt5-count 50000` → mostrar `overview.png` (1600px)+`pages/` → commit só com PEDIDO (stage seletivo; nunca `*_state.json`). Detalhe: handoff TV-MAPAS **§9**. DECISIONS D56 (proximo D57), d55_*, MQL5 pausada, API `:8000`, sujo alheio intactos.
- 2026-12-30 00:05 (**"minha vez" - HANDOFF-TV-MAPAS §8.12 CONCLUIDO: bug `verticals[].time` clamp resolvido em `_build_cal_index` (ticks/s vs ns), suíte VisionMap 514 passed, lote real regenerado e validado; NADA COMMITADO**): `sync.ps1` OK (up-to-date), anúncio STREAM A em `dica.txt`, HEAD=`15ee1cb`, sujo alheio intacto. Não houve edição em produção nesta janela: o working tree já trazia o fix `tick_step = step_min*60*10**9` + `to_datetime(ticks, unit="ns").as_unit(unit)` e as 3 correções de teste da §8.11 (`tol=3`, `r["timestamp"]`, filtro `> 2026-12-18T23:59:59Z`), que juntas resolvem o clamp das V futuras. Testes: `test_tv_drawings_to_zonemap.py` **6 passed**; regressão `test_zone_sources`+`test_touch_audit` **33 passed**; suite completa `VisionMap/python/tests -q` **514 passed, 2 warnings (108.02 s)**. Lote real regenerado 1x (`--mt5 --mt5-count 50000`) em `magic/tv_mapas/teste_bigmap/zonemap/tv_20261229_161603_teste_bigmap/`: janela `[47676,50000]` = `23/11 07Z .. 29/12 21Z`, `matched=299/300`, `n_extrapolated_points=15`, `touches=162 (D=49 H=113)` com **0 toques fora da janela**, `price_scale=3398.13..3927.44`, `fit.max_resid=5.82e-11`, **2 páginas** + overview; prova por pixels: D0/D8/D11/D12 100% escuras ao longo da polilinha, V vermelha BGR(69,54,242) com 726 px na coluna `x_local=942` da `page_001`, V futuras com `time` distintos/coerentes (`2027-01-09..2027-02-11`), sem artefato de rect cullado. Pendente: conferência VISUAL do usuário de `overview.png`+`pages/page_001..002.png` vs `_chart.png` (janela default `raw["bars"]` inclui ~3 semanas fora do recorte do screenshot, §8.9.1; opção `--window-start-utc` se quiser recorte exato). Commit/push SÓ com PEDIDO, stage seletivo, nunca `*_state.json`; DECISIONS D56, d55_*, MQL5 pausada, API `:8000` intocados.
- 2026-12-29 (**FASE A CONCLU?DA ? `INSUFICIENTE_CALIBRACAO` (STOP antes de qualquer wiring HFT); nada commitado**): retomada ?6 do `HANDOFF-FASE-A-PROB-SCORE-20261229.md`. `sync.ps1` falhou por rede (Empty reply) ? sem pull/push; `git status` sujo alheio intacto; an?ncio STREAM A em `dica.txt`. Aplicados os 3 fixes de fixture da ?6.4 + guarda `rows` vazio em `build_population`; no teste 9 usei `min_risk_usd=0.0` (fixture sint?tica com risco ~0,93 seria filtrada pelo `filter_min_risk 6.0` can?nico ? crit?rio de produ??o intacto). `compileall` OK; alvo `test_d55_prob_score.py` **11 passed** (2 warnings sklearn `C` de `calibration.py`, n?o-bloqueantes). Su?te `VisionMap/python/tests -q` **513 passed / 1 failed** (117,96s): ?nico fail = `test_tv_drawings_to_zonemap.py::test_future_extrapolation_calendar` (sess?o TV MAPAS, n?o tocado). OOS `python -m VisionMap.python.d55_prob_score --m15 dataset/XAUUSD_M15.csv --m5 dataset/XAUUSD_M5.csv --h1 dataset/XAUUSD_H1.csv` (DEFAULT_MAPS) ? **`INSUFICIENTE_CALIBRACAO`** (calib=INSUFICIENTE): n_oof=1228 / n_res=1202 / **n_high_p=18 (<50)** / base_rate=0,2804 / AUC_oof=0,5846 / Brier=0,2023 / ECE=0,0793; AUC>base em 5/10 folds (precisa ?8) e decis n?o-monot?nicos. B0 oof_full +65,95R PF1,145 DD45,34 n=612 (H1 +4,32R / H2 +61,63R); A4 id?ntico a B0 (FAIL) ? s? 18 sinais ??; A5 base (spread 0,20+com 0,05R) piora (+64,06R). **Parado antes de qualquer wiring HFT** (?3.4). Relat?rio/artefatos: `Docs/status/RELATORIO-FASE-A-PROB-SCORE-20261229.md`, `VisionMap/output/fase_a_prob_score_{summary.json,oof.csv}`. `DECISIONS.md` D56 intacto, `MQL5/**`/`DEFAULT_*`/`/score`/API `:8000` intocados. Sem commit/push (sem PEDIDO; rede falhou no sync).
- 2026-12-29 (**STOP «salve tudo detalhado e para! tudo(stop) vamos continuar depois em outro chat!!!» — FASE A: RETOMADA FEITA, CORREÇÕES SALVAS, 8/11 TESTES PASSAM (3 falhas de fixture diagnosticadas), OOS NÃO RODADO, NADA COMMITADO**):
  retomada «minha vez»/«sim vamos» a partir do handoff Fase A §5. `sync.ps1` OK up-to-date; anúncio STREAM A 20:23 em `dica.txt` (append-only .NET UTF-8 sem BOM); sessão paralela **TV MAPAS** viva (20:05) — sujo/staged dela (incl. `D ` em `tv_*_state.json`) intacto; API `:8000`, `DECISIONS.md` (D56), `DEFAULT_*`, `/score` e `MQL5/**` intactos por esta janela.
  **Editado no disco (ambos untracked — `git diff` não os lista):** `VisionMap/python/d55_prob_score.py` (`timestamp` virou `pd.Timestamp` datetime64 p/ `walkforward_splits`; `target_atr` lido de `exit_atr[0]` porque `_dist_exit` devolve tupla `(target_atr, stop_atr)`; `lines_by_key[(bar_index,d)]` em `meta` com preços `z.price_at(i)`; `_scale_variant_signals` com `lines_by_key` + guardas `closer`/`passes_min_rr` + `_make_signal(..., exit_mode="scale")` só substituindo se `alt.tp2 > 0` preservando `source`/`score`; `run()` passando `gates=gates` e `lines_by_key` e `auc_b` com guarda de classe única) e `VisionMap/python/tests/test_d55_prob_score.py` (11 testes: teste 5 corrigido p/ 6 meses bdays — **passou**; teste 9 com asserts de `timestamp`/`lines_by_key`; novo teste `_scale_variant_signals`).
  **1ª execução feita:** `compileall` OK; `pytest test_d55_prob_score.py -q` → **8 passed, 3 failed (14,76 s)** (só warnings sklearn `'C' deprecated` de `calibration.py`, não-bloqueantes). Suite completa e OOS **não** rodados; nenhum relatório/JSON/CSV gerado.
  **Causa raiz das 3 falhas (detalhes e fixes exatos linha a linha na §6 de `Docs/status/HANDOFF-FASE-A-PROB-SCORE-20261229.md`, que PREVALECE sobre §3–§5):** (1) `decile_table` faz `qcut` por valor de `p` — inverter `p` antes de `Bernoulli(p)` só permuta linhas; usar `p` ascendente com `y` determinístico (`>=100` para mono True, `<100` para False); (2) teste 9 gerou 0 sinais porque `gen_mode_heuristic` começa em `DEFAULT_WARMUP=850` e em `_m15(960)` o drift `0.01*k` deixa `close ≥ ~105,5` em `i>=850`, longe das H fixas `102/98`; usar seno sem drift + `open=close` anterior + H em `101.5/98.5`; (3) novo teste scale falhou `tp2==0` porque `target_atr=1.0` ficou abaixo do `need` da guarda `MIN_RR` (guarda funcionou) e `s.sl` da fixture não era SL de linha (`level - 0.5*atr`); usar `s.sl = level - 0.5*atr[50]`, `s` de `_make_signal` com linha `entry+25` e `target_atr = 2.5`.
  **Próximo passo («minha vez» em outro chat):** frase simples **`minha vez`** (ou `minha vez — Fase A score causal, seguir HANDOFF-FASE-A-PROB-SCORE-20261229.md §6`) → `sync.ps1` + `git status` + anúncio STREAM A em `dica.txt` → aplicar os 3 fixes da §6.4 (+ guarda `rows` vazio) → `pytest test_d55_prob_score.py -q` (11 passed) → suíte `VisionMap/python/tests -q` → OOS `python -m VisionMap.python.d55_prob_score --m15 dataset/XAUUSD_M15.csv --m5 dataset/XAUUSD_M5.csv --h1 dataset/XAUUSD_H1.csv` (saídas `RELATORIO-FASE-A-PROB-SCORE-20261229.md` e `VisionMap/output/fase_a_prob_score_*`). Se `INSUFICIENTE_CALIBRACAO`, parar antes de qualquer HFT. Commit/push só com PEDIDO explícito, stage seletivo.
- 2026-12-29 (~20:30) (**STOP «salve tudo detalhado e para! tudo(stop) vamos continuar depois em outro chat!!!» — HANDOFF-TV-MAPAS §8.10: FIXES 1–6 CODADOS, SEGURANÇA *_state.json FEITA, 3 TESTES NOVOS AINDA FALHANDO, LOTE NÃO REGENERADO, NADA COMMITADO**): `git pull` OK up-to-date; `STREAM A` anunciada em `dica.txt` (append-only). **Segurança autorizada:** `git rm --cached` nos 3 `VisionMap/study/Tradingview/*_state.json` rastreados com `jwt_refresh` (deleções staged no índice, sem commit) + `*_state.json` adicionado ao `.gitignore` (modificado, não staged); nenhum `*_state.json` commitado. **Código:** `VisionMap/python/tv_drawings_to_zonemap.py` (untracked) recebeu Fixes 1–4/6 — `_pos_to_iso(...,cal)`, `_session_labels`, `_build_cal_index` (calendário de sessão M15 estendido; `Timestamp.value` e `pd.to_datetime(ticks, unit=...)`), `_point_pos(...,cal)`, `_render_slice` `pos1/pos2` + culling Y, `convert_capture(...,window_pad_bars=16)` com janela `[i0_win,i1_win]` de `raw["bars"]` (sem fatiar `bars`), `price_scale` por high/low da janela + H/D próximos, `verticals[].time_utc`, `meta["window"]`/`n_extrapolated_points`, warnings, `_render_overview`/`_render_pages` por janela e CLI `--window-pad-bars`; `py_compile` OK. `VisionMap/study/Tradingview/tv.js` recebeu Fix 5 (`pickColor`/`props_keys`/`bar_spacing`/`visible_logical_range`); `node --check` OK. **Testes:** `VisionMap/python/tests/test_tv_drawings_to_zonemap.py` (untracked) ganhou `import cv2`, `_long_bars()`, `_count_color()` e 3 testes (pixels D/rect + culling Y; janela/toques sem look-ahead; V futuras por calendário). **Resultado:** 3 testes originais `3 passed` após corrigir `Timestamp.asi8`→`.value`, `pd.DatetimeIndex(...,unit=...)`→`pd.to_datetime`, `align["interval_sec"]`→`align.get("step_tv_sec",7200.0)`; **3 novos `3 failed` com causas cravadas na §8.10.2**: (1) `z_culled` ainda desenhado porque `point_prices` inclui preços de rect fora da banda → excluir rect prices de `point_prices`/`price_scale`; (2) `KeyError: 'ts'` → coluna real é `timestamp`; (3) filtro `time_utc > '2026-12-18'` pegou V0 in-window → usar `startswith('2027')`. **Não feito:** suíte completa, regeneração do lote `--mt5 --mt5-count 50000`, verificação visual. **Próximo («minha vez»):** `sync.ps1` + `git status` + anúncio STREAM A → aplicar as 3 correções §8.10.2 → `pytest test_tv_drawings_to_zonemap.py -q` (6 passed) → regressão + suíte completa (~503) → regenerar lote 1x e validar JSON/CSV/PNG → commit/push só com pedido (stage seletivo, nunca `*_state.json`). Detalhes completos em `Docs/status/HANDOFF-TV-MAPAS-20261229.md` §8.10.
- 2026-12-29 (**STOP «salve tudo detalhado e para! tudo(stop) vamos continuar depois em outro chat!!!» — FASE A: SCORE CAUSAL `p` + CALIBRAÇÃO OOS; CÓDIGO E TESTES ESCRITOS, NÃO EXECUTADOS, NADA COMMITADO**): confirmação do usuário `", sim vamos"` → opção `Fase A primeiro (Recommended)` da análise §4.1. `.\sync.ps1` pull OK up-to-date (HEAD `a8aa1a3`); anúncio STREAM A anexado ao fim de `dica.txt` (linha 900); sujo alheio intacto; API `:8000` não mexida; `DECISIONS.md` D56, `DEFAULT_*`, `/score` e `MQL5/**` pausada intocados. Criados (untracked): **`VisionMap/python/d55_prob_score.py`** (811 linhas: população R1 canônica dedup com `gen_mode_heuristic`+`filter_min_risk 6,0`+`ma_cross,ltf`+`hmin/p50`, `simulate(max_open=1, spread=0,20)`, `FeatureBuilder(m15,h1)`+`day_ids`, igual `d55_causal_gate.py`; rótulo `y=1` = TP antes do SL no walk 96 SL-primeiro `_walk`; allowlist fechada de 16 features causais + `DENYLIST`; 10 folds mensais `2026-03..12` embargo ≥97 em `bar_index` + H1/H2; `LogisticRegression(C=1.0)+StandardScaler`+Platt fitado só em `tr_val`; `TAU=0,50`; calibração AUC ≥8/10 + decis monotônicos + `n_high_p≥50`; D24 adaptado `netR≥/PF≥/n≥50/DD≤1,2×/sem queda de n` em `oof_full/H1/H2`; A4 scale-out condicional dentro R1, A5 scalp overlay mesmo lado com grid spread `{0,20,0,30,0,50}` × comissão `{0,0,05,0,10}`; `final_verdict ∈ {INSUFICIENTE_CALIBRACAO,KEEP,NAO_PROMOVER}`, `promote=False`; CLI gera relatório+JSON+CSV) e **`VisionMap/python/tests/test_d55_prob_score.py`** (9 testes positivos/negativos: allowlist, decis, calibração, causalidade de `fit_fold`, embargo 97, D24+no_drop, `_metrics_from_r`, `_scalp_overlay_r` sem look-ahead, `build_population` com zonemap sintético, `format_markdown`). **Correções feitas antes do STOP:** `run()` ganhou param `gates=DEFAULT_HEUR_GATES` (antes `NameError`), importado `build_source` de `zone_sources`, `_scale_variant_signals` reescrita com chave `(bar_index,direction)` e `_metrics_from_r` para A5, removida linha morta em `run()`. **NÃO RODADO:** compileall, pytest, OOS; nenhum relatório/JSON/CSV gerado; Atributos/assinaturas a confirmar na retomada listados no §3.1 do handoff (`D55GateCtx`/`d55_decision`, `FeatureBuilder`, `zone_lookup`, `_dist_exit`, `fit_calibrator`, `walkforward_splits`). Salvo detalhadamente em **`Docs/status/HANDOFF-FASE-A-PROB-SCORE-20261229.md`** (nome próprio, sem colidir com a sessão paralela TV MAPAS), este README e `dica.txt` (append-only). **Próximo concreto («minha vez» noutro chat):** §5 do handoff — `sync.ps1` + `git status` + anúncio STREAM A → `compileall` → `pytest test_d55_prob_score.py` (corrigir assinaturas/fixtures) → suíte VisionMap completa → rodar `python -m VisionMap.python.d55_prob_score` (DEFAULT_MAPS) → registrar veredito; se `INSUFICIENTE_CALIBRACAO`, **parar antes de qualquer wiring HFT**; nunca promover default/D56/MQL5; commit/push só com PEDIDO, stage seletivo.
- 2026-12-29 (~19:25) (**STOP «salve tudo detalhado e para! tudo(stop) vamos continuar depois em outro chat» — CONFERÊNCIA DO USUÁRIO ACHOU BUGS NO MAPA: DIAGNÓSTICO COMPLETO NA §8/§8.9 DO HANDOFF-TV-MAPAS; NADA CODADO NESTA JANELA, NADA COMMITADO**):
  usuário apontou que `overview.png`/`pages` do lote `teste_bigmap` divergem de `_chart.png` do TV e mandou salvar tudo e parar (confirmado «sim» = salvar-e-parar, continuar em **outro chat** com «minha vez»). Nesta janela **zero edições em produção/testes** (`tv_drawings_to_zonemap.py` e `test_tv_drawings_to_zonemap.py` seguem untracked como na §7; baseline conhecido **500 passed**); só escrevi `Docs/status/HANDOFF-TV-MAPAS-20261229.md` (§8 completa + **§8.9** verificação final em JSON/PNGs reais sem MT5 — **§8.9 prevalece sobre estimativas anteriores**), este README, `dica.txt` (append-only) e scripts em `magic/tv_mapas/_diag/`. `sync.ps1` NÃO rodado no STOP final (ordem de parar + sessão paralela CEO ativa em D55/score/HFT). `DECISIONS.md` (D56), `DEFAULT_*`, API `:8000` e sujo alheio intactos.
  **Bugs provados no conversor (código/linhas/fixes exatos no §8.5 e §8.8):** (1) `_render_slice` aplica `x_map` duas vezes em D (`it["x1"]` já é pixel) e rect → **0 D e 0 rect desenhados** (prova matemática `_clip_segment`/`x1<=x2` + inspeção de pixels); (2) `roi`/páginas cobrem os 50.004 M15 (`2024-11`→`2026-12`) → **1.541 toques (80% antes de 01/11 = look-ahead de H)**, 36 páginas (desenhos só em págs 31–36, V vermelha na `page_035`), `overview` com ~4 meses esmagado; (3) extrapolação futura usa `alpha=7.65018` × tempo de parede (`u`) e `_pos_to_iso` **clampa em `n-1`** → 5 V futuros com `time` idêntico `2026-12-29T17:00:00Z` e X deslocado ~16–23 dias; (4) `price_scale` `3288.26..4946.92` achatada por endpoints `3427/4700` e `price` de clique das V (ex. `4808.70`) em `point_prices` → velas ocupam só ~25% da altura; (5) `tv.js` lê só `linecolor` → `color` null em rect/texto (`RECT` usa fallback `_NAV`, texto `TMT` lw=2); (6) warnings/`alinhamento_parcial` imprecisos.
  **Achados novos cravados na §8.9 (ler antes de codar):** `tz_offset=+60` min (299/300 barras exatas; `dp` tem 8 e **4** nas 22 transições `20:00Z→22:00Z` que cruzam a pausa do rótulo MT5 hora 22 ausente — daí `alpha=7,65` e `max_resid=5,19`; `k=278` Natal é o 1 ponto sem barra exata). **`barSpacing` TV provado = `496/(294-186) = 4,592593 px/H2`**, `x_299=863,46`: V vermelha `4V24xJ` está em `k=26` (`25/11 14:00Z`) → `x_tv=-389,3 px` (**fora da tela do `_chart.png`**, por isso invisível lá!); as 2 V pretas visíveis no `_chart.png` são `IhVGez` (`k=186`, `15/12`, `x=344,5`) e `1Uc7U2` (`k=294`, `29/12`, `x=840,5`); **recorte visível real do TV começa em `k≈123` (`07/12 20:00Z`)**, embora `raw["bars"]` (`timeScale._points`) carregue `k=0..299` desde `23/11`. **Geometria real:** 14 D pretas são um **leque nos 2 polos da V vermelha** (`pos=47911`, preços `~3427,51` e `~4700,61`): 6 longas (`D0,D1,D4,D7,D8,D11` Ago/25→Fev/27), 4 esquerdas (`D2,D9,D10,D12` Ago/25→V1) e 4 direitas (`D3,D5,D6,D13` V1→Fev/27) → **10 D ativas** em qualquer ponto interno da janela (não 14 cobrindo tudo). V dentro da janela `raw["bars"]` default: **3** (`V1` vermelha, `V9` 15/12, `V5` 29/12); H vermelha `4064,91` e rect `3940,5..4196,9` ficam acima da nova `price_scale` (~3500–3850) como também estão acima da tela do TV → culling Y correto. **Regra exata de `point.index`** (45/45 pontos verificados): `k` dentro de `raw["bars"]`, horas-parede/2h desde `k=0` ou `k=299` fora; `point.interval` inconsistente → continuar usando só `time_utc` + `cal_index` (calendário de sessão M15 estendido por máscara `(weekday,hour,minute)` majoritária). Na `page_035` atual a V vermelha **já aparece** em `x=3090..3094` (710 px/coluna); cuidado para não contar `(0,0,0)` (17 H pretas+V) nem `(69,54,242)` global (H vermelha `y=419..423` em toda página) como prova de D/V; não usar `np.unique(...,axis=0)` em PNG 6000×800 (lento — usar código int32 1D). **Segurança:** 3 `VisionMap/study/Tradingview/*_state.json` com cookies `jwt_refresh` **já rastreados no git** e novo `magic/tv_mapas/.../*_state.json` untracked não-ignorado → nunca commitar `*_state.json`; propor `git rm --cached`+`.gitignore` ao usuário (§8.9.6).
  **Próximo passo concreto («minha vez» em novo chat):** seguir **§8.8 (ordem exata) + §8.9**: (1) `.\sync.ps1`, `git status --short` (não tocar sujo alheio), anunciar `STREAM A ...` em `dica.txt` (append-only UTF-8) e ler handoff §8/§8.9; (2) passo 2 antigo (casar candles p/ `barSpacing`) é **opcional/dispensável** (`barSpacing` já cravado — só conferir `x_299` se quiser); (3) implementar Bugs 1–6 em `VisionMap/python/tv_drawings_to_zonemap.py` (Fix 1 `pos1/pos2` em D/rect + culling Y; Fix 2 `roi`/`time_anchors`/`time_scale`/`_render_pages`/`_render_overview` em `[i0_win,i1_win]` de `raw["bars"]` com `--window-pad-bars` default pequeno ex. 16 e `meta["window"]` — sem fatiar `bars`; Fix 3 `cal_index` por máscara de sessão + `_pos_to_iso` estendido + `verticals[].time_utc` aditivo; Fix 4 `price_scale` com `high/low` da janela + H próximas + valores de D interpolados em `[i0_win,i1_win]` excluindo `price` de V; Fix 5 `tv.js` `pickColor`/`props_keys`/`bar_spacing`/`visible_logical_range` com `node --check` e sem abrir CDP/reload; Fix 6 warnings/`meta`); (4) adicionar testes positivos+negativos (pixels D/rect com cor única + culling Y; janela/toques sem look-ahead em `touch_catalog.csv` contra `t0/t1` de `build_source`; V futuras com `time` distintos/não clampados/monotônicos) mantendo os 3 testes atuais sem enfraquecer tolerância `1e-6` (ler fixture em fatias `limit=80` antes — grade da fixture só tem horas ímpares!); (5) rodar teste alvo → `test_zone_sources`+`test_touch_audit` → suíte completa `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q` com timeout >=300000 ms; (6) regenerar `--root magic/tv_mapas --mt5 --mt5-count 50000` (1 execução só) e verificar por script Python só-JSON/CSV/PNG (sem `_load_bars` de novo) antes de devolver caminhos e orientação visual ao usuário em PT. Commit/push **só** com pedido explícito e stage seletivo (nunca `*_state.json`).
- 2026-12-29 (**Análise §4.1 — D55 → score de probabilidade + gatilho HFT condicional; SÓ ANÁLISE, nada codado, nada commitado**): pedido do usuário («D55 acertou mais direção; falta ativar HFT em trades de alta probabilidade para abater B0; e D55 precisa de gráfico de alta resolução/ampliado»). `sync.ps1` pull OK / push falhou por rede (sem commit); anúncio STREAM A; API `:8000` não mexida; `MQL5/**` pausada e intocada. Escrita `Docs/status/ANALISE-D55-HFT-PROBABILIDADE-20261229.md` (untracked) ANTES de qualquer código: achados bloqueadores — (1) acurácia D55 78,9%/62,6% era sobre toques/saída própria, não R1 com custos (D56 `DROP`); (2) `CHftScalpStrategyEngine.mqh:471` é estratégia de entrada independente (modo 5, RSI+Stoch M5), não módulo de gestão da R1 (default `STRATEGY_VISIONMAP`=7; `runHft`/`runVisionMap` exclusivos em `Quan5.mq5:347-351`); (3) `signal.highProb` (`HftScalpStrategyEngine.mqh:662`) = flag SWING «1 a cada `InpHftSwingEvery=3` sinais», **não** probabilidade; (4) `InpHftUseVisionBias=false` (`RobotConfig.mqh:172`, engine `:601-617`) só **bloqueia** HFT contra direção VisionMap; (5) Fase 2 HFT parcial, sem OOS, guard `ai_drift` blocked (D54). Alternativas: A1 gate binário D55 rejeitada (D56), A2 score causal calibrado = pré-requisito (Fase 3 AUC 0,5705, decil não-monotônico, `p≥0,5` netR negativo), A3 score `/score` não calibrado, A4 gestão condicional dentro da R1 (mais barata), A5 HFT paralelo só após A2 + designação. Critério congelado §3: 10 folds `2026-03..12` embargo 97 + H1/H2, AUC/Brier/monotonicidade, D24 com custo HFT explícito (spread 0,20/0,30/0,50 + comissão/perna). Parte (C): resolução/ampliação de gráfico atua na calibração do mapa que alimenta B0, via kit CDP + `tv_drawings_to_zonemap.py` já validado (`HANDOFF-TV-MAPAS-20261229.md` §7, suíte 500 passed), comparar no harness antes de trocar zonemap. `DECISIONS.md` D56 intacto (próximo D57), `DEFAULT_*` intactos, sujo alheio intacto. **Próximo («minha vez»):** mediante confirmação do usuário, (C) capturas ampliadas + conferência visual, e/ou (Fase A) score causal `p` + testes + OOS em `VisionMap/python/`; commit/push só com PEDIDO. Detalhes na entrada `dica.txt` desta janela.
- 2026-12-29 (**STOP «salve tudo detalhado e para! tudo(stop) vamos continuar
  depois em outro chat» — HANDOFF-TV-MAPAS-20261229 PASSO 5 CONCLUÍDO:
  CONVERSOR + TESTES + LOTE REAL; nada commitado**): `sync.ps1` OK up-to-date
  (HEAD `a8aa1a3`); anúncio STREAM A no `dica.txt`. Criados
  `VisionMap/python/tv_drawings_to_zonemap.py` + 3 testes em
  `test_tv_drawings_to_zonemap.py`. Mapeamento conforme §2.1: `point.index`
  nunca usado, todo ponto por `time_utc` + `tz_offset` via `_bar_position`
  (exato em fins de semana), fit linear só p/ extrapolar fora do CSV;
  `datetime64[us]` tratado pela unidade do índice; fail-closed em `ok:false`/
  fuso impossível/pasta vazia. **Achado novo:** `_fetch_mt5` (`fromtimestamp`,
  TZ local UTC+2) × CSV (MT5 UTC+1 inverno) defasados em 60 min →
  `_align_mt5_clock` detecta `-60 min` por mediana de `|close|` no overlap
  antes do merge (sem isso tz detectava `+120` errado). **Suítes:**
  `test_tv_drawings_to_zonemap.py` 3 passed; regressão `test_zone_sources`+
  `test_touch_audit` 33 passed; **VisionMap completa 500 passed (177,59 s)**
  (baseline 497 + 3). **Lote real** `--root magic/tv_mapas --mt5
  --mt5-count 50000` → `magic/tv_mapas/teste_bigmap/zonemap/
  tv_20261229_161603_teste_bigmap/{zonemap.json,touch_catalog.csv,meta.json,
  overview.png,pages/page_001..036.png}`: `tz_offset=+60`, `matched=299/300`,
  `alpha=7.65018`, `mt5_clock_shift_min=-60`, `H=18 D=14 V=14 Z=1 T=1`,
  `nodes=193`, `touches=1541 (D=241 H=1300)`, `anchors_fit max_resid=8.7e-11`;
  alternativa sem MT5 (`--csv dataset/XAUUSD_M15.csv --since 2026-11-01`):
  `matched=233`, `alpha=7.65226`, 240 toques, 3 páginas (cobre até 20/12).
  **Pendente:** conferência visual do usuário de `overview.png` +
  `pages/page_*.png` vs `_chart.png` do TV (modelo não lê imagem). Detalhes
  completos na §7 de `Docs/status/HANDOFF-TV-MAPAS-20261229.md`. Sujo alheio
  intacto; `DECISIONS.md` D56 intacto; nada commitado (commit/push só com
  PEDIDO, stage seletivo). **Próximo («minha vez»):** `sync.ps1` + `git status`
  + anúncio STREAM A → conferência visual/afinação → commit se pedido.
- 2026-12-29 (**STOP «salve e pare!» — TESTE D55 CAUSAL D24 LIMPO
  CONCLUÍDO: `DROP` registrado em `DECISIONS.md` D56; nada commitado**):
  `sync.ps1` OK up-to-date (HEAD `a8aa1a3`); API `:8000` viva (PID 5076
  LISTEN — não matar); anúncio STREAM A. **Análise §4.1 ANTES do código:**
  `Docs/status/ANALISE-D55-CAUSAL-D24-20261229.md` (untracked) — diagnóstico
  de por que `d55_direction_test.py` (24 mapas, 1338 toques) não é D24 limpo
  (toques ≠ R1, n inflado por sobreposição, troca lado em vez de AND, sem DD,
  H1 negativo); D55 convertido em **gate AND sobre a R1** (nunca troca lado):
  `quadrant` (LTA+acima→buy / LTB+abaixo→sell) ou `breakout_filtered` (fora
  do quadrante, close além da linha + RSI14 ≥/≤50 + POC lookback 200 ≤ i atrás
  do preço); painel 5 mapas simulados separadamente + pooled dedup; OOS H1/H2
  + folds 2026-03..12; critério D24 congelado §6 (`netR ≥`, `PF ≥`, `n ≥ 50`,
  `maxDD ≤ 1,2×`; KEEP exige `netR >` e sem queda de `n` em H1, H2 e
  pooled_full; `n < 50` → INCONCLUSIVO). **Código aditivo novo:**
  `VisionMap/python/d55_causal_gate.py` (untracked; `poc_at`, `price_rising_at`,
  `D55GateCtx`, `d55_decision`, `d55_gate_at`, `filter_gate`, `d24_criteria`,
  `build_m15_signals` = `gen_mode_heuristic` + `filter_min_risk 6.0` +
  `ma_cross,ltf` + `hmin/p50`, CLI que gera
  `Docs/status/RELATORIO-D55-CAUSAL-D24-20261229.md` +
  `VisionMap/output/d55_causal_d24_{trades.csv,summary.json}`) +
  `VisionMap/python/tests/test_d55_causal_gate.py` (untracked; 7 testes:
  quadrant, breakout RSI+POC, AND subconjunto, no-lookahead, fallback
  `price_rising`, `d24_criteria`, paridade `metrics_from_trades ↔ simulate`) →
  **7 passed** (2,31 s). **Correção de harness antes do run final:** 1º run
  (`FeatureBuilder(m15, None)`, sem `day_ids`) divergiu da Fase 5 (`ref`
  B0=56t); corrigido p/ `FeatureBuilder(m15, h1)` + `day_ids`, idêntico a
  `backtest_compare.main` → **paridade exata** (`ref` B0=253 sinais/137 trades/
  +41,06R/PF 1,50/DD 13,04R). **Suíte final: 497 passed (101,90 s).**
  **Veredito D24 = `DROP` (conclusivo, `n ≥ 50` em ambas as metades)**,
  gravado em `VisionMap/DECISIONS.md` **D56** (append-only; próximo livre D57):
  `combined` pooled_full 631/+48,56R/PF 1,10/DD 49,24 vs B0 734/+52,93R/1,09/
  45,34; pooled_H1 165/-28,65R/PF 0,80 vs B0 207/-13,90R/0,92; pooled_H2
  466/+77,21R/PF 1,23 vs B0 527/+66,83R/1,17 (melhora R/PF mas perde 61
  trades → falha cláusula sem degradação de `n`); `breakout_filtered` DROP em
  ambas metades; `quadrant` não promove; `minmap_m15big` 0 sinais elegíveis
  (nota de cobertura). `DEFAULT_HEUR_GATES` (`ma_cross,ltf`), `DEFAULT_EXIT_*`,
  `/score` e EA intactos; D55 segue só como regra visual/estudo. Relatório
  `Docs/status/RELATORIO-D55-CAUSAL-D24-20261229.md` + artefatos
  `VisionMap/output/d55_causal_d24_{trades.csv,summary.json}`. API `:8000`
  viva (PID 5076 LISTEN, não matar); sujo alheio intacto; **nada commitado**
  (commit/push só com PEDIDO, stage seletivo). Detalhes completos na última
  entrada `TREINO FIM + STOP` do `dica.txt`. **Próximo («minha vez»):**
  `sync.ps1` + `git status` + anúncio STREAM A; nada obrigatório pendente,
  aguardar nova direção do usuário.
- 2026-12-29 (**Fase 5 PROTOCOLO D24 FECHADA — `NAO_PROMOVER`; retomada
  «minha vez» 13:38**): `sync.ps1` OK up-to-date; anúncio STREAM A. Conferida
  em disco a entrega visual do pedido 09:22 (8 PNGs
  `VisionMap/output/fase4_*_20261229.png` + `fase4_overlays/`, gerados
  09:54–10:00 por `%TEMP%\opencode\plot_fase4_report.py`: painel C1/C2/C3 vs
  B0_hmin + diagonais × quadrante D55 — camadas distintas, Fase 4 não valida
  nem reprova D55). Fase 5: registro honesto Fases 2/3/4 (nenhum candidato) +
  re-medida da receita ativa em `dataset/` canônico (`ma_cross,ltf`,
  `hmin/p50`, spread 0,20, piso 6,0): **137 trades, WR 40,88%, PF 1,50,
  netR +41,06R (custos 3,04R), DD 13,04R**; OOS ano/mês só 2026-11/12
  (+17,47R / +23,59R) e metades +30,69R → +10,37R (limitação: `zonemap_ref`
  cobre 25/11–20/12; OOS multi-fold real = Fase 4 10 folds, B0_hmin n833
  +155,39R). Suite **490 passed**. `ai_drift` D54: critério 1 não satisfeito,
  critério 2 congelado; API `:8000` sem listener (0 pythons, PIDs 3600/1016
  ausentes — não mortos por mim). Docs:
  `Docs/status/RELATORIO-FASE5-PROTOCOLO-D24-20261229.md` +
  `BACKTEST-FASE5-RECEITA-ATIVA-20261229.{md,json}`. `DECISIONS.md` intacto
  (D54; D55 documentado como padrao PNG + regra LTA/LTB/RSI/POC, sem
  promocao), `DEFAULT_*` inalterados, sujo alheio intacto.
  **Commitado (pedido «commitar acumulado»):** `6ca0d48`
  `[VISIONMAP] Acumulado Fases 1-5 + B+C (/touches dado fresco) + kit CDP`
  (64 arquivos, stage seletivo; VisionMap 490 passed, PythonAI 379/1 skip) +
  `ca15e3c` (registro em `dica.txt`) e `a8aa1a3` (este README), pushados via
  `sync.ps1`. **API `:8000` RE-SUBIDA** (2026-12-29 14:45, autorizada pelo
  usuário): pai 8592 → filho **5076 LISTEN :8000** (uvicorn venv, cwd
  `PythonAI`, logs `api_run.20261229.144458.*`); probes `/api/zonemap/jobs`=200,
  `POST /touches {}`=400 (fix B+C vivo), `/ai/guard`=200 (`ai_drift` D54, overdue 0);
  sem npm build, sujo alheio intacto. **Próximo:** só mediante direção do
  usuário (API `:8000` viva PID 5076 — não matar; veredito D55+ exige teste
  causal D24; wiring/MQL5 pausados).
- 2026-12-28 (**KIT CDP EXNESS — `VisionMap/study/Tradingview/`**): acesso
  frequente/1-linha ao grafico desenhado (pedido do usuario). `tv.ps1`
  (checa porta 9222, migra perfil para `%LOCALAPPDATA%\Quan5TV\cdp_profile`
  = login persistente, abre Chrome proprio se preciso, retry) + `tv.js`
  (connectOverCDP sem reload, frame blob com canvas, salva full/chart/page/
  drawings.json com coordenadas exatas/index-price-time_utc/_state) +
  README. 3 testes verdes incluindo partida fria (migrou perfil, religou
  Chrome ja logado, 48 desenhos, exit 0). Detalhe no `dica.txt`. Stage
  pendente de PEDIDO; conteudo do estudo nesta pasta.
- 2026-12-29 (**Fase 4 CONCLUÍDA — VEREDITO `nao_promover`, sem promoção de default**):
  retomada de `Docs/status/HANDOFF-FASE4-TABELA-SAIDA-PAUSA-20261228.md`
  + `sync.ps1` OK. Alinhamento de integridade: `r1_entries_20261228.csv`
  (1586, preservado intacto) tinha `bar_index` do feed M15 antigo com 81 barras
  extras no vão diário 22/11–21/12; remapeado por timestamp ao M15 canonico →
  `r1_entries_20261228_mtidx.csv` (1585, 1 timestamp sem par descartado),
  `EXIT_COND_TABLE` 25 células refeita em `diag_exit.py` + `--check`/`--check-cond`
  exit 0 + pytest **490 passed**; bug de precedência em `main.population_check`
  corrigido. OOS real 10 folds `2026-03..2026-12`, embargo ≥97, spread 0,20,
  piso 6,0, 5 mapas × 4 braços: **B0_hmin** n833 netR 155,39 PF 1,264 DD 38,44;
  C1_cond 529/139,09/1,375/32,03; C2_cond_line 830/159,84/1,272/51,98;
  C3_cond_hmin 531/122,56/1,332/32,03. Nenhum braço passa os 4 critérios
  congelados nos 3 recortes (C1/C3 perdem ~36% do n; C2 piora DD na Janela A);
  fallback 77,9%/95,4%; todos FRÁGIL 1-trade. Artefatos:
  `Docs/status/RELATORIO-TABELA-SAIDA-FASE4-20261228.md` + apêndice pós-run em
  `ANALISE-TABELA-SAIDA-CONDICIONAL-FASE4-20261228.md` +
  `VisionMap/output/exit_table_model_20261228_{metrics.json,trades.csv}`.
  `live_features.py` NÃO editado nesta Fase 4 (`M` pre-existente). Nada
  commitado; `DECISIONS.md` intacto (D54); defaults `hmin`/`p50` e `EXIT_TABLE`
  intactos; API :8000 viva. **Próximo:** Fase 5 (protocolo D24) conforme
  `PLANO-APRENDIZADO-DIRECAO-SAIDA-R1-20261228.md` — registro honesto das
  Fases 2/3/4 sem afrouxar critério, re-medida da receita ativa.
- 2026-12-28 (**Fase 4 em execução — análise §4.1 escrita/congelada ANTES de
  código; implementação de `diag_exit`/`backtest_compare`/`signal_r1`/
  `exit_table_model` em curso; nada commitado**): análise pré-código
  completa em `Docs/status/ANALISE-TABELA-SAIDA-CONDICIONAL-FASE4-20261228.md`
  (chave causal 4 níveis `(direcao, conf_band, angle_band, kind_alvo)` com
  backoff + shrinkage `K_PRIOR=30` em float64, `MIN_N=30` em todo nível e
  raiz; labels walk único 96 SL-primeiro sem acumular barra do evento,
  cross-check exato com `exit_study._walk`; `exit_mode="cond"` opt-in com
  guarda `MIN_RR` sem epsilon e fallback `linha`/`hmin`; OOF 10 folds
  `2026-03..2026-12` via `walkforward_direction_splits` com duplo embargo
  97 em `bar_index`; 4 braços pré-registrados; veredito congelado nos 3
  recortes OOS full/A/B: `netR >` e `PF >=`, `maxDD <=`, `n >=` B0).
  Baseline suíte antes da Fase 4: 444 passed. `EXIT_TABLE` e defaults
  `hmin`/`p50` preservados. `DECISIONS.md` intacto (D54); API :8000 viva.
- 2026-12-28 (plano DIRECAO-SAIDA-R1 retomado — **Fase 1.4 `--candidates`
  e Fase 3 CONCLUÍDAS; Fase 4 iniciando (§4.1); nada commitado**):
  `r1_candidates_20261228.csv` (4339 linhas, 5 mapas, H1 real; paridade
  `rule_pick ∧ eligible` = 1586 exata ≡ `r1_entries_20261228.csv`).
  `direction_model.py` novo + 11 testes (embargo 97 em `bar_index`
  atravessando fds — split só por tempo vazava 12–31 barras em 06/11;
  allowlist causal; calibrador só em `tr_val`; baselines a/b/c).
  **Veredito Fase 3: `INSUFICIENTE`** (0 contestadas por construção de
  `_reaction`: buy `c>=o, c>lv` × sell `c<=o, c<lv` nunca coexistem sem
  doji exato). AUC OOF 0,5705 vs b 0,5239/c 0,4775, mas decis não
  monotônicos (decil inferior p=0,007 realiza 35,3% alvo!) e filtro
  `p>=0,5` (50 sinais) negativo (-7,14R ind. / -11,54R `max_open=1`).
  NÃO integrar; `DECISIONS.md` intacto (D54). Artefatos:
  `RELATORIO-DIRECAO-FASE3-20261228.md`, apêndice §8 de
  `ANALISE-MODELO-DIRECAO-FASE3-20261228.md`,
  `VisionMap/output/direction_model_20261228_{metrics.json,oof.csv}`.
  API :8000 viva (PIDs 3600/1016 — não matar); sujo alheio intacto.
  **Próximo:** análise §4.1 Fase 4 (tabela condicional de saída) →
  implementar/testar Fase 4 → Fase 5 D24 (único caminho p/ `DECISIONS`).
- 2026-12-28 (pedido «Resolve» + «Continue» + «Sim faz»): **commits
  `88c5b89` e `6303b8d` [VISIONMAP] PUSHADOS** (HFT Fase 2 compilada
  0 erros/0 warnings ex5 `19D656C0`; `test_gann_map` janela
  determinística 14 passed; OOS StopsGuard 1a válida mas floor=0 não
  promover; OOS 1b inválida revelou bug cross-symbol → fix fail-closed
  em `live_features.py` +3 testes, API PID 12992, probe EURUSDm
  fail-closed / XAUUSD inalterado). **Item 1/guard**: D54 já ACEITOU
  drift; `retrain_request.json` (untracked) falha em dataset fase5
  gitignored, limitado por `MAX_REQUEST_ATTEMPTS=3` → fechado como
  documentado, sem promoção. **Item 2/3**: OOS dos KEEP sob pedido
  (critério congelado, 3 fatias com warmup preservado) → nenhum entra
  no default; `wyckoff_accum@G3` KEEP em todas sobre C0 e único com
  OOS robusto; `diag_reject@0.95` vs R1 pura KEEP mas DROP empilhado
  em C0 (D47); `rsi_div@48` DROP na fatia recente e em C0.
  **`time_range/time_scale` já resolvido em HEAD** (8084712 D2,
  6d7486f, d75619f). **Cache do `WyckoffCtx`** (D52(a)) implementado:
  `build_gate_contexts(ctx_cache=)` + `sweep_gates.main`, +2 testes,
  prova real 121,88 s → 0,008 s (33.691 fases); suítes VisionMap
  **409 passed**, PythonAI **375 passed/1 skipped**. Docs:
  `HANDOFF-ITEM5 §4.7-§4.8`, `HANDOFF-WYCKOFF §8`, `dica.txt`.
  **STAGE SELETIVO** (re-ler `git status`): `heur_gates.py`,
  `sweep_gates.py`, `tests/test_wyckoff_gate.py`,
  `HANDOFF-WYCKOFF-VISIONMAP-20261223.md`, README, dica (fora:
  `retrain_request.json` untracked, sujo alheio intacto).
- 2026-12-27 (**STOP do usuário «PARE vamos continuar depois» —
  diagnóstico do bug «nenhum toque visível» + plano B+C aprovado;
  nada implementado, nada commitado**): Dashboard do usuário subiu
  `XAUUSD_M15_17.12_TO_25.12.2026` (job `8cb7d21d06ff`, 20:41) →
  auto `POST /touches` = 200 mas **counts todos 0** (reproduzido:
  fit vazio, warning `fit indisponível — fallback de relógio`).
  **Causa:** CSV canônico `dataset/XAUUSD_M15.csv` termina
  **20/12 23:00** × mapa 17→25/12 → só **1 âncora** no recorte →
  `fit None` → mapeamento wall-clock atravessa fds = 0 interseções;
  cut default = `time_range.start` cru (18/12 14:05Z wall §8.8) =
  caso degradado do smoke1 §11.3. **Prova:** mesmo job + CSV da
  janela (`%TEMP%\opencode\XAUUSD_M15_window.csv`) →
  `since=18/12` = **138 toques, fit OK, warning null** (21/12 = 122;
  17/12 = 143). **Question → usuário escolheu «B+C estrutural»:**
  (B) rota busca M15 do terminal via `Mt5BarsProvider.m15_range`
  quando `req.m15` None e CSV não cobre `time_range.end` (fallback
  CSV + warning; helper monkeypatchável; symbol XAUUSDm);
  (C) cut default = t0 D2-corrigido (probe `build_source(...).t0`,
  `zone_sources.py:137`) em vez de `time_range.start` cru. Salvos:
  **dica.txt (processo detalhado) + handoff §12.7**; sujo alheio
  intacto; API :8000 viva (PID 7444, não matar).
- 2026-12-27 (retomada: PEDIDO do commit do stage → pendências →
  smoke opcional): **commit `d75619f` [VISIONMAP] PUSHADO** (stage
  seletivo 8 arquivos do §12 = kinds D/H; suítes re-rodadas na hora:
  VisionMap **408 passed**, PythonAI **373 + 2 `test_gann_map`
  pre-existentes**, `npm build` verde; `sync.ps1` push repetiu OK
  após o timeout da janela anterior). **Smoke HTTP real do `/touches`
  com `kinds` FEITO**: `POST /api/zonemap/touches`
  (`zonemap_minmap_m15big` + `since=2026-12-17` +
  `kinds=["diagonal","horizontal"]`) → **200**, eco `kinds` OK,
  counts **D=143 + H=112 = 255** (143 = idêntico ao smoke2/CLI =
  zero regressão), fit slope 2.405056/resid 0.266, warning null,
  row0 horizontal com `wick_*`; artefatos do smoke removidos
  (§12.6 do handoff). **Pendências:** guard `ai_drift` probe =
  overdue 0 / hit 0.59 / blocked=true / age 10.29d → disposition
  **D54 = ACEITAR drift** (escrito); **D53+D54 já escritos em
  `DECISIONS.md`** (139 linhas sujas) — stage 2 p/ PEDIDO =
  DECISIONS.md + `run_weekly_retrain.py` (`RETRAIN_DATASET=20261227`)
  + `weekly_retrain_audit.jsonl` + `zones/auto/zonemap_auto_20261215.json`
  + handoff/README/dica (**PEDIDO «sim» = commitado nesta janela**);
  **Order FAILED 17/12** diagnosticado (§8.12/§8.13, anomalia do
  simulador) — **decisão do usuário: «só documentar»** (sem run
  *real ticks*, sem tocar no MQL5 pausado) = pendência fechada como
  documentada. API :8000 viva (não matar).
- 2026-12-27 (pedido: plano aprovado «sim» — toggle D/H nos toques):
  **`kinds` diagonal/horizontal no motor + rota + Dashboard (§12 do
  handoff TOUCHES)**. `touch_audit.iter_touches(kinds=...)` (default
  `("diagonal",)` = comportamento antigo; `TOUCH_KINDS` + `ValueError`
  em kind inválido/vazio) + legenda extraída em `touch_legend` (base
  byte-idêntica sem toques horizontais = overlays antigos unchanged;
  ganha `| D=n H=m` só com toque horizontal); `POST /touches` ganhou
  `TouchesRequest.kinds` (`None`→`["diagonal"]`, `[]`/inválido = 422),
  `counts.diagonal/horizontal` e eco de `kinds`; `ZonemapScreen` com
  toggles Diagonais/Horizontais (ambos ON), **auto-roda os toques ao
  terminar extract/auto** (botão vira «Recalcular toques»), toggle
  recalcula e badges `D n`/`H m`. Testes **+7 VisionMap +3 PythonAI**:
  VisionMap **408 passed**, PythonAI **373 passed + 2 pre-existentes
  `test_gann_map`**,   `npm run build` verde. **Nada commitado** (stage p/ PEDIDO: touch_audit
  + testes, zonemap.py + testes, ZonemapScreen, handoff §12, README,
  dica). **STOP do usuário** («salve tudo detalhado e para»): **restart
  uvicorn FEITO** (a API já tinha morrido sozinha; boot correto cwd=
  `PythonAI`, pai 18392 → filho **7444 LISTEN :8000**, logs
  `api_run.20261227.170535.*`) e **rota nova VIVA** — probes
  `POST /touches {}`=400 (inalterado), `{"kinds":["foo"]}`=422,
  `{"kinds":[]}`=422; `/jobs`=200 e `/ai/guard`=200. `sync.ps1` do
  início: pull OK, push falhou por rede (repetir antes de commitar).
  **Retomada:** PEDIDO do commit do stage 8 arquivos → pendências
  (Order FAILED 17/12, guard ai_drift, D53+); opcional smoke HTTP real
  do `/touches` com `kinds`.
- 2026-12-27 (pedido: retorno da R1 diagonais+horizontais): backtest
  `backtest_compare --no-model` (33.691 barras M15 18/07/2025→20/12/2026,
  `zonemap_ref`, gates `ma_cross,ltf`, saída hmin/p50, sem custos).
  **R1/B-heurística: 137 trades, WR 40,9%, PF 1,55, net +44,09R**,
  expect +0,32R/trade, maxDD 12,45R, 73,7% dias+. Desdobramento por
  tipo: **diagonal** 39t WR 46,2% net +17,80R PF 1,86 | **horizontal**
  98t WR 38,8% net +26,30R PF 1,44 (pior: H13 SELL 0/8 −8,00R).
  Entregas: `Docs/status/BACKTEST-R1-DIAGONAIS-HORIZONTAIS-20261227.md`
  (+ `.json` + 2 overlays em `VisionMap/output/overlays/`), entrada dica.
  Nada commitado (stage p/ PEDIDO). Toggle `diag_only` (D55) segue em
  aberto — só analisado, não implementado.
- 2026-12-27 (sessão «faça tudo» — commit 61afaff + restart + pendências
  D53/D54): (1) **Commit `61afaff` [VISIONMAP] pushado** (fix sem_atr
  D53, 11 arquivos) + **restart uvicorn :8000** autorizado (pai 13936 →
  filho 14056 LISTEN, logs `api_run.20261227.1100.*`, probes /ai/guard e
  /touches OK = normalização do `score()` viva). (2) **D53 registrado**
  em DECISIONS.md (canonicalização XAUUSDc→XAUUSDm, opção 1 do usuário).
  (3) **Experimento (b) do guard executado**: merge MT5 → CSVs até
  24/12 (canônicos intactos), `auto_zonemap_20261215` (H39 D12), walker
  17 fontes → `fase5/zone_dataset_20261227.csv` (415.931 rows,
  31/07/2025→24/12/2026), retrain `--no-perm` = **gate_failed PIOR**
  (acc −1.23pp FAIL, F1 −2.72pp FAIL, gate interno falhou folds
  2026-05/2026-12) → v3 genuinamente pior, hipótese cross-dataset da
  ANALISE-REGRESSAO-V3 não se sustenta no dado fresco. (4) **D54
  registrado**: ACEITAR drift provisoriamente (sem mudar piso/código;
  consumidores auditados: `/score` nunca emite `detail=ai_drift` → EA
  não bloqueia; efeito real = ciclo pause/retrain/resume já drenado) +
  3 critérios de reabertura. (5) `RETRAIN_DATASET` → 20261227 (retrain
  autônomo não roda mais no dataset de 19/12). (6) Suíte VisionMap
  **401 passed** (65s). STAGE p/ PEDIDO: DECISIONS.md (D53+D54),
  `run_weekly_retrain.py`, `weekly_retrain_audit.jsonl`,
  `zones/auto/zonemap_auto_20261215.json` (novo), dica, este README.
  Sujo alheio intacto.
- 2026-12-27 (retomada «minha vez» pos-STOP D53 sem_atr): **implementação
  CONCLUÍDA, nada commitado**. (1) Teste novo em `test_ai_route.py`
  (score XAUUSDc → live recebe XAUUSDm) + **bug pego pelo teste**: o
  corte preexistente `since−2d` de uma decisão seg 01:30 caía no sábado
  → só ~10 linhas (terminal sem barras de domingo, corte descartava a
  sexta) → ATR NaN → `sem_atr=39` persistia mesmo com símbolo canônico;
  fix row-based no `default_fetch` (constantes `ATR_WARMUP_BARS=14`,
  `CUT_MARGIN_DAYS=2`, `CUT_STEP_DAYS=3` — corte recua 3 dias até restar
  ≥14 linhas antes de `since`). (2) Suites: VisionMap **401 passed**;
  PythonAI **370 + 2 preexistentes test_gann_map**. (3) Migração dos 2
  CSVs: 1807 + 1508 XAUUSDc → XAUUSDm (**0 restante**). (4) Resolve real:
  **resolvidas=39, sem_atr=0**. (5) Probe guard: **overdue 39→0,
  resolved 1890, hit_rate 0.59 inalterado** (confirmou a correção do
  §8.12/(c) — as 39 fora da janela `resolved[-100:]`), `blocked ai_drift`
  segue (D53+ sem veredito, DECISIONS = D52). STAGE p/ PEDIDO:
  `scoreboard.py`, `resolve_outcomes.py`, `ai.py`, 3 testes, 2 CSVs
  artifacts, dica, este README, handoff §8.14(5). PENDÊNCIA: restart
  uvicorn :8000 (API viva não matar); sujo alheio intacto. Detalhe:
  handoff §8.14 sec (5) + dica.
- 2026-12-27 (STOP do usuario - "salve tudo processo feito detalhadamente
  e para tudo(stop)"): pedido **"1 XAUUSDm, XAUUSDc nunca mais deve
  existir"** (opcao 1 da question D53) = fix do `sem_atr` do resolver.
  **Analise:** causa raiz do overdue=39 = `XAUUSDc` com M15 curto no
  provider (i=9 -> ATR NaN); **correcao da recomendacao do §8.12**:
  resolver as 39 NAO muda hit_rate (posicoes 16004-16042 fora da janela
  `resolved[-100:]` = 17486-17585); guard/ciclo auto-drenado, retrain v3
  falha gate honesto (-1.55pp, dataset stale 19/12). **Codigo editado
  (nao commitado):** `scoreboard.py` (canonical_symbol +
  append_decisions + canonicalize_symbols), `resolve_outcomes.py`
  (fetch canonico + warmup c/ CSV), `ai.py score()` (normaliza na
  entrada); testes scoreboard/resolve escritos (inclui ajuste do
  backfill test), **teste ai_route + suites + migracao dos 2 CSVs +
  resolve das 39 pendentes** (STOP no meio). NADA commitado; DECISIONS
  segue D52 (D53+ sem veredito); API :8000 viva nao matar (restart
  pendente p/ valer no caminho vivo); sujo alheio intacto. Detalhe
  completo: handoff §8.14 + dica.
- 2026-12-27 02:05 (**STOP do usuário («salve tudo processo detalhado e
  para tudo») — commit `de57fc3` PUSHADO no início + pendências 1/2
  RE-FEITAS e refinadas nesta janela; nada commitado além do `de57fc3**):
  sync OK no início; anúncio `STREAM A` no dica. **(0) PEDIDO inicial
  «comita» = COMMIT `de57fc3`** [VISIONMAP] dos 3 docs STOP (dica 11
  passos + handoff TOUCHES §11 + este README), stage seletivo 3 arquivos,
  push OK (`712c8a2..de57fc3`). **(1) parser `runVM_only.htm` RE-FEITO**
  (independente da paralela): extração p/ texto em `%TEMP%` — métricas
  **IDÊNTICAS ao §8.12** (cross-validação 2×): +11.24 · PF 1.05 · 99
  trades/198 ofertas **todas filled** (0 canceled/rejected no .htm) · WR
  31.31% (31W/68L) · DD máx 97.21/9.22% saldo e 114.38/10.34% equity ·
  payoff 0.11 · Sharpe 0.81 · **invalid_stops=0**. **(2) Order FAILED
  10018 — investigação MAIS FUNDA que o §8.12 (achados novos):** (a)
  agregado dos 4 logs do tester = falhas **SÓ qui 18:45–23:30 + sex
  00:15–21:00, ZERO seg–qua**, sistemático em 3 semanas (03–04, 10–11,
  17–18/12) → **NÃO é pausa diária 18–19h** (fills seg/qua à noite
  existem: 08/12 19:15, 09/12 21:00, 16/12 21:00) e **NÃO é tick
  faltando em 04/12** (13 APPROVEs dispararam = ticks haviam; CSV tem 88
  barras 00:00–21:45 em 04/12); (b) agenda oficial Exness XAUUSD (UTC,
  inverno): dom 23:05 → sex 21:58, pausa diária seg–qui 21:58–23:00:30 —
  o **histórico real casa com a oficial** mas o **tester fecha qui 18:45
  → sex inteira = anomalia da SESSÃO DO SIMULADOR ≠ agenda ≠ histórico,
  não do EA** (inputs de sessão do EA todos ON); (c) impacto: **17
  entradas rejeitadas** no runVM_only + **trailing bloqueado** (posição
  #130: 1902 modify failed 10–11/12, SL travado 3732.063, saída +0.73 vs
  alvo trailed ~3672–3680 ≈ **+59$ perdidos** só nela) → teste
  **pessimístico** nas janelas afetadas; closes na janela são permitidos
  (13/12 23:01 = close-only). **(3) guard:** probe 02:0x = `blocked=true
  ai_drift hit 0.59 floor 0.7363 age 9.53d overdue 39 resolved 1851` =
  estável, idêntico ao §8.12; **(4) D53+ NÃO decidido (STOP)** —
  recomendação da paralela **(c) resolver overdue → (a) aceitar drift**
  segue de pé. **(5) Colisão reconhecida:** paralela escreveu §8.12 +
  entrada README dela enquanto esta janela rodava (parada 01:40) — não
  toquei; minhas diferenças vão em **§8.13 NOVA** do handoff
  TOUCH-AUDIT-GRANDE (aviso no dica). **PROXIMO EXATO:** decisão D53+ →
  se pedir, commit [VISIONMAP] do stage (dica + README + handoff §8.13,
  re-ler `git status`). API :8000 viva (PID 17368, não matar); sujo
  alheio intacto; nenhum teste pesado.
- 2026-12-27 01:37 (**pedido «resolver as pendências da lista» + STOP do
  usuário — parser/Order FAILED/guard DIAGNOSTICADOS e salvos no handoff
  §8.12; nada commitado nesta janela**): sync OK; anúncio `STREAM A` no
  dica. **(1) uvicorn:** API morta no probe (26/12 ~20:01) → boot receita
  padrão (pai 6780 → filho 14596; depois substituída pela boot da
  paralela 27/12 00:54 = pai 9620 → filho **17368**, agora viva) —
  probes meus **`/api/zonemap/jobs`=200 · `POST /touches {}`=400 ·
  inexistente=404 · `/ai/guard`=200** (mesmo resultado da paralela;
  armadilha do prefixo `/api/zonemap/*` registrada no §8.12). **(2)
  parser `runVM_only.htm` FEITO** (métricas completas na tabela do handoff
  §8.12): **+11.24 · PF 1.05 · 99 trades · WR 31.31% (31W/68L) · DD máx
  97.21/9.22% saldo e 114.38/10.34% equity · payoff 0.11 · Sharpe 0.81 ·
  invalid_stops=0 · média 0:53:06**; datas sem 04/12. **(3) Order FAILED
  10018 INVESTIGADO — causa raiz:** 33 falhas no `Tester\logs\20261225.log`
  (**03/12=6, 04/12=25 o dia INTEIRO, 17/12=2 às 18:45**), todas com
  `APPROVE` antes e bid/ask válidos = **fora da sessão no modelo do
  tester** (18:45 = pausa diária; 04/12 = dia sem sessão no tick-model →
  0 trades), **não defeito do EA** (CTrade devolveu 10018 honesto);
  03/12+17/12 = fim de dia, reprodutível nas 2 execuções do log. **(4)
  guard ai_drift:** `hit_rate 0.59 < floor 0.736`, age 9.3d,
  `overdue=39`; retrain autônomo já falhou (`gate_failed
  zone_model_v3`) → **D53+ não decidido (STOP)** com recomendação
  provisória **(c) resolver overdue → (a) aceitar drift** (evitar retrain
  sem investigar o gate). **(5) §3/commit `6d7486f`** = paralela
  (intocado). **PROXIMO EXATO:** decisão D53+ do usuário → commit
  só com pedido (stage §8.12: handoff TOUCH-AUDIT §8.12 + este README +
  dica; re-ler `git status`). Sujo alheio intacto; API :8000 viva
  (PID 17368, não matar).
- 2026-12-27 01:30 (**STOP do usuário — commit `6d7486f` PUSHADO + pendência
  1 (uvicorn/rota `/touches`) CONCLUÍDA; nada commitado nesta janela**):
  sync OK; anúncio `STREAM A` no dica. **(1) PEDIDO** esclarecido pelo
  usuário = commit do stage §3 → conferido diff arquivo a arquivo (22
  arquivos stream A), suítes **VisionMap 394 passed / PythonAI 370 + 2
  pre-existentes `test_gann_map` / npm build verde**, stage seletivo →
  **COMMIT `6d7486f` + registro `712c8a2`, push OK** (`c9450eb..712c8a2`);
  sujo alheio intacto (artifacts, live_features*, MQL5, Config,
  StrategyScreen, F2/ITEM5, magic, untracked). **(2) Pendência 1 —
  uvicorn:** `:8000` livre, 0 python → boot receita padrão = pai 9620 →
  filho **17368 LISTEN** (logs `api_run.20261226.0054.*`); probes:
  `POST /touches {}` = **400** "informe zonemapPath ou jobId" (era 405),
  `/extract` = 422, `/ai/guard` = 200 `blocked=true ai_drift hit_rate
  0.59` (pendência guard viva), path real dos jobs = `/api/zonemap/jobs`
  (404 nos meus probes `/jobs` = erro do probe, não bug). **(3) Smoke 1**
  (default `dataset/XAUUSD_M15.csv`): 200 mas 0 toques + `fit null` =
  CSV canônico acaba **20/12 23:00** vs mapa 17→25/12 (1/6 âncora) +
  `cut` default = `time_range.start` **wall-clock não corrigido pelo D2**
  (achado, mudar exige pedido). **(4) Smoke 2** (`m15=%TEMP%\opencode\
  XAUUSD_M15_window.csv` + `since=17/12`): **200 PERFEITO — 143 toques
  (77/54/12 = idêntico CLI §3), fit slope 2.405056 resid 0.266 n=6,
  warning null, row0 `wick_bar/wick_price`** (colunas §3 vivas); artefatos
  do smoke em `zones/` removidos. **(5) Docs:** handoff TOUCHES **§11**
  + cabeçalho, este README, dica (stage sujo = só esses 3 docs, aguardando
  PEDIDO). **PROXIMO EXATO:** pendências — (1) parser `runVM_only.htm`,
  (2) Order FAILED 17/12, (3) guard ai_drift (0.59 < floor 0.736),
  (4) D53+. API :8000 viva (pai 9620/filho 17368, não matar).
- 2026-12-26 (**PEDIDO do usuário = commit do stage §3 PUSHADO `6d7486f`**):
  suites antes do commit: VisionMap **394 passed**, PythonAI **370 passed +
  2 pre-existentes** `test_gann_map`, `npm run build` verde. Stage seletivo
  **22 arquivos** = §3 (`touch_audit.py`, `ref_levels.py`, `zone_extractor.py`,
  `zone_sources.py`, rota `/touches`, `backtest_compare.py`, `ZonemapScreen.tsx`
  `TOUCH_COLUMNS` +1 linha, 3 testes, 2 zonemaps re-extraídos, 6 artefatos
  study, `INDEX.md`, handoff §3.1–§3.4, este README, dica); pull+push sync OK
  (`c9450eb..6d7486f`). FORA: `artifacts/*`, `live_features*` (alheio), sujo
  MQL5/Config/StrategyScreen/magic intacto. Probe pré-commit: **API :8000
  MORTA** (connection refused). **PROXIMO EXATO:** pendências — (1) restart
  uvicorn :8000 (probe `POST /touches {}` → 400 esperado; smoke com
  `zonemapPath`), (2) parser runVM_only, (3) Order FAILED 17/12, (4) guard
  ai_drift, (5) D53+.
- 2026-12-26 20:40 (**§3 FEITO — marcadores em pivo/ponta da vela + BUG
  PRÉ-EXISTENTE de relógio corrigido (bar_shift); nada commitado**): sync OK;
  anúncio `STREAM A` no dica. **(1) §3.2:** `iter_touches._flush` escolhe a
  barra do episódio com maior penetração no lado de origem → colunas
  `wick_bar`/`wick_price`; `touch_point` = `fit(wick_bar)` × `wick_price`
  (fallback relógio mantém x na âncora); `TOUCH_COLUMNS` do Dashboard
  espelhado. **(2) §3.4 (achado na validação):** marcadores corretos pelo
  CSV mas caíam em branco — pico nítido em **−4 barras** (estudo 4→15/20;
  m15big 90→126/145; body-match 9%→40%) = relógio da imagem **1h atrás do
  broker** (rótulo 09:15 = vela CSV 10:15) → fix `bar_shift=+4` por índice:
  `fit_x_by_bar(bar_shift=)`, `ref_levels.TIME_ANCHOR_BAR_SHIFT` +
  `map_bar_shift`, extractor persiste `time_anchors_bar_shift`, consumidores
  (zone_sources/touch_audit/rota `/touches`/backtest_compare) JSON-first com
  fallback dispatch; mapas fora da lista = 0 (sem regressão). **(3)
  Re-extração** dos 2 zonemaps (REF inalterados 11/11 e 16/16) + audits
  novos: estudo **26 toques** (REJECT 15/BREAK 10/NONE 1), m15big **143**
  (77/54/12); sanidade nova **21/26** timestamp, |Δpreço| p50 0.17$,
  labels 90.5%; aceitação visual **26/26 e 143/143 na ponta do wick**
  (±6px: 100%; único caso chart×CSV = barra 2173, y segue o CSV).
  **(4) Artefatos:** 6 copiados p/ `study/diagonais/` + `INDEX.md` secs
  6/7 atualizados; handoff §3.1–§3.4 completos. **Suites:** VisionMap
  **394 passed** (3 novos testes), rotas **23 passed**, `npm run build`
  verde. **PROXIMO EXATO:** commit `[VISIONMAP]` **SÓ COM PEDIDO** — stage
  §8.11 + §3 (`touch_audit.py`, `test_touch_audit.py`,
  `PythonAI/api/routes/zonemap.py`, `backtest_compare.py`,
  `zones/zonemap_estudo_reacao.json`, 6 artefatos study, INDEX, handoff,
  README, dica; re-ler `git status`) → pendências: restart uvicorn (rota
  `/touches`), parser runVM_only, Order FAILED, guard ai_drift, D53+.
  Sujo alheio intacto; API :8000 viva (não matar).
- 2026-12-26 19:51 (**pedido §8/§8.9/§8.10 já salvos + REPARO de encoding do
  §8.11 + header atualizado; suite re-verificada; nada commitado**): sync OK;
  anúncio `STREAM A` no dica. **Verificado que os itens 1–3 do pedido já
  existiam** — handoff §8 inteiro (fit tempo §8.3, lstsq §8.4, needles §8.5,
  edits §8.6, extract 16/16 §8.7, achado §8.8) + §8.9 + §8.10 (recomendação
  D), entrada no topo deste README + 2 entradas no dica (STOP detalhado +
  registro §8.10) — tudo já no commit `ed3bfa7` da linha paralela; o fix D2,
  fetch, touch_audit (145 toques) e sanidade PASSOU do §8.11 também já
  estavam feitos. **Defeito corrigido:** §8.11 estava com **96 bytes
  inválidos** (acentos/`→` gravados em ANSI → `?`) — seção reescrita em
  UTF-8 com conteúdo factual idêntico (nota no topo da seção) e **header
  Status do handoff atualizado** (calibração+extract+fix D2+touch_audit
  FEITOS; pendência = commit só com pedido). **Suites:** VisionMap **389
  passed** re-rodada (103s). **PROXIMO EXATO:** commit `[VISIONMAP]` **SÓ
  COM PEDIDO** — stage §8.11 (`zone_sources.py`, `zone_extractor.py`,
  `touch_audit.py`, `tests/test_zone_sources.py`, `tests/test_zone_extractor.py`,
  `ref_levels.py`, `zones/zonemap_minmap_m15big.json`, 3 artefatos study
  `*m15big*`, `INDEX.md`, handoff, `dica.txt`, este README; re-ler
  `git status` antes) → pendências: restart uvicorn (rota /touches), §3
  marcadores pivo/ponta, parser runVM_only, Order FAILED, guard ai_drift,
  D53+. Sujo alheio intacto; API :8000 viva (não matar).
- 2026-12-26 (**retomada «minha vez» handoff TOUCH-AUDIT-GRANDE-M15 §8.9+§8.10 —
  FIX D (D2) IMPLEMENTADO + touch_audit do mapa grande FEITO, sanidade
  PASSOU, nada commitado**): sync OK; anúncio `STREAM A` no dica. **(1)
  Decisão D2** (análise §8.10): persistir `time_anchors` no JSON + fix no
  `ZoneMapSource` — mapa autossuficiente corrige TODOS os consumidores
  (D1 só corrigiria quem passa anchors); chave aditiva segura
  (`ZoneMap` extra="allow"). **(2) Edits:** `zone_extractor` grava
  `time_anchors`; `zone_sources` ganha modo espaço-X (`_load_bar_fit`
  lazy do `fit_x_by_bar`, `_pos_to_ns`/`_x_to_ts` por índice de barra,
  preço das diagonais em índice de barra, t0/t1 do ROI, fallback =
  comportamento antigo sem âncoras); `touch_audit` usa anchors JSON-first.
  **Armadilha:** `searchsorted` lossy (índice µs vs Timestamp ns) →
  `ValueError Cannot losslessly convert units` → `_x_to_ts` arredonda p/
  unidade do índice. **(3) 3 testes novos** (mapa sintético atravessando
  fds: 3800.0 índice vs 3826.7 wall + fallback + persistência) →
  **VisionMap 389 passed**; **PythonAI 370 + 2 pre-existentes
  test_gann_map**. **(4) Re-extract REF 16/16** com `time_anchors`.
  **(5) fetch RODADO** (terminal64 lançado p/ mt5): 2268 barras
  20/11→**24/12 19:30** (histórico do broker acaba ali; cobre as 6
  âncoras; dataset intacto). **(6) Sanidade:** xfit slope 2.405056
  resid 0.266 n=6, **t0 = 17/12 16:37** (era +21.5h), range_lo recupera
  ~86 barras. **(7) touch_audit:** **145 toques/22 diagonais** REJECT
  50.3% · BREAK 42.8% · NONE 6.9%, BUY50/SELL85, latência 5.7 (med 4),
  145/145 no ROI (overlay conferido visualmente); legs: outcome_96
  **target 64 × stop 69**, ret_atr médio +1.00. **(8) Sanidade vs estudo
  23–24/12 PASSOU: 19/20 toques no mesmo timestamp, |Δpreço| p50 0.54$,
  labels 84.2% iguais** (26 vs 20 = mapa grande tem 24 diagonais).
  **(9) Artefatos** em `study/diagonais/` (catalog/legs/overlay
  `*m15big*`) + INDEX sec 7. Handoff **§8.11** completo. **PROXIMO
  EXATO:** commit `[VISIONMAP]` **SÓ COM PEDIDO** (stage listado no
  §8.11) → pendências: restart uvicorn (rota /touches), §3 marcadores
  pivo/ponta, parser runVM_only, Order FAILED, guard ai_drift, D53+.
  Stage p/ pedido: `zone_sources.py`, `zone_extractor.py`,
  `touch_audit.py`, 2 tests, `zonemap_minmap_m15big.json`, 3 artefatos
  study `*m15big*`, `INDEX.md`, handoff, `ref_levels.py`, este README,
  `dica.txt`. Sujo alheio intacto; API :8000 viva; terminal64 aberto
  pelo fetch (deixado como está).
- 2026-12-26 13:33+ (**retomada «minha vez» handoff TOUCHES §9.5 —
  UVICORN RE-SUBIDA + PROBES + SMOKE HTTP OK; nada commitado**): sync OK;
  anúncio `STREAM A` no `dica.txt`. **(1)** PIDs 17584/21884 **já mortos**
  e :8000 **sem listener** (API caiu pós 25/12 22:53) → nada a matar;
  verificado 0 terminal/tester/python antes do boot. **(2)** uvicorn
  re-subida com receita padrão (cwd=PythonAI, venv `-m uvicorn
  api.app:app --host 127.0.0.1 --port 8000`, logs `api_run.20261226.*`)
  → redirector pai **7436** → filho **12488 LISTEN :8000**. **(3)
  Probes:** `GET /jobs`=200 · **`POST /touches {}` = 400 «informe
  zonemapPath ou jobId»** (antes 405 = rota fora do ar; 400 = rota
  NO AR) · `POST /extract {}`=422 · `GET /ai/guard`=200 (ai_drift
  pre-existente) · zonemap inexistente=**404**. **(4) Smoke HTTP:**
  `zonemap_big_view` → **200, 640 KB, 288 toques (R151/B110/N27,
  BUY144/SELL117)**, fit 2 âncoras resid≈0, warning null, overlay
  dataURL 519k chars = **idêntico ao §9.4**; artefatos em
  `VisionMap/python/zones/` removidos após o smoke (minmap da linha
  paralela intocado). Handoff **§10** novo (header Status atualizado).
  **Pendências:** commit `[VISIONMAP]` **só com pedido** (stage §10.5:
  `PythonAI/api/routes/zonemap.py`, `PythonAI/tests/test_zonemap_routes.py`,
  `Dashboard/src/screens/ZonemapScreen.tsx`, handoff TOUCHES, este README,
  `dica.txt`); smoke opcional pelo botão real do Dashboard; pendências
  antigas (parser `runVM_only.htm`, Order FAILED 17/12, D53+…). Sujo
  alheio intacto; linha paralela TOUCH-AUDIT-GRANDE-M15 intocada.
- 2026-12-26 (**retomada «minha vez» handoff TOUCH-AUDIT-GRANDE-M15 §7.6 →
  CALIBRAÇÃO COMPLETA + EXTRACT 16/16, STOP do usuário, nada commitado**):
  sync OK; anúncio `STREAM A` no dica. **(1)** Descoberta: janela paralela
  25/12 22:56–23:41 avançou sem registrar (mm15foot_split/ctx/meas rodaram,
  `mm15fit1.py` escrito não rodado) — retomei por ele. **(2) Fit x↔tempo:**
  centro-TEXTO vence (0.266 vs 1.718px), 6 âncoras sólidas, todas em bar
  index **inteiro** (literais confirmados), slope 2.405056 px/bar M15,
  x=0 → 17/12 16:37 (18:00 do usuário em x=13.3); blue2 (25/12 06:30,
  pill) fora do índice = excluída. **(3) lstsq y→preço:** 1ª rodada com os
  y do §7.3 falhou 0.805px na borda inf. da zona → re-medicação programática
  das 16 (mm15lines) + achados: rótulos do eixo empurrados por colisão (não
  valem como linha), borda da zona é 2px (rows 607–608) mas o literal
  **3580.030 está certo** (fit das outras 15 → 608.93 = label center 609.0),
  3593.014 com y subpixel 554.07 → **validação final max 0.479px rms 0.222
  ✓**. **(4) Needle** único (1/694 + 3 uploads da mesma imagem; "m5" não
  casa em "m15"). **(5) `ref_levels.py` escrito:** docstring +
  `REF_LEVELS_MINMAP_M15_BIG` (16) + `TIME_ANCHORS_MINMAP_M15_BIG` (6) +
  ROI_OVERRIDES/_MAP_DISPATCH ×2. **(6) Extract: REF 16/16 rate=1.0
  passed=True** H=14 V=13 D=24 → `zones/zonemap_minmap_m15big.json` +
  overlay (as 2 bordas da zona não são detectadas: contraste `den-nb≥0.2`
  zera no fill cinza — casam via tol em $; mesmo 15/16 passaria).
  **(7) ⚠️ ACHADO §8.8:** `time_range`/`time_scale` do JSON vêm do
  `fit_time_scale` **wall-clock** com âncoras atravessando o **fim de
  semana** → +21.5h no início / +14.3h no fim; impacta o recorte e o
  slope preço/ns das diagonais no touch_audit (x do overlay via
  fit_x_by_bar está correto) — **decidir fix (A extractor/B JSON/C aceitar)
  ANTES de rodar touch_audit**. `fetch_m15_window.py` lido não rodado.
  **PROXIMO EXATO:** handoff §8.9 (fix time_scale → fetch CSV → touch_audit
  → sanidade vs estudo → artefatos/INDEX → suites → commit só com pedido).
  Stage p/ pedido: ref_levels.py, zonemap_minmap_m15big.json, handoff
  (untracked), este README, dica. Sujo alheio intacto; API :8000 viva.
- 2026-12-25 (**retomada «minha vez» handoff TOUCHES §8.5 — ROTA + TESTES +
  BOTÃO + SMOKE FEITOS, suítes verdes, nada commitado**): sync OK; anúncio
  `STREAM A` no `dica.txt`. **(1) Rota `POST /api/zonemap/touches`** escrita
  em `PythonAI/api/routes/zonemap.py` (handoff §9.1): `TouchesRequest`
  (`zonemapPath|jobId, m15, since, warmup, nLabel`), resolução 400/404,
  422 sem scales, `since` default `time_range.start` (tz→naive), janela
  vazia = 200+`rows=[]`+warning, `validation.passed=false` = warning+0
  toques, fit None = warning fallback de relógio, artefatos
  (`touch_catalog.csv`+`touch_overlay.png`) no **dir da run**, NaN→None nas
  rows, response `{ok, rows, counts{reject,break,none,buy,sell,total}, fit,
  overlay dataURL, warning, files}`. **(2) 6 testes novos** → rotas
  **23 passed**; VisionMap **386**; PythonAI **370 + 2 falhas pre-existentes
  `test_gann_map`** (dica:600). **(3) Botão «Ver toques/reações»** no
  `ZonemapScreen.tsx`: badges REJECT/BREAK/NONE/BUY/SELL/total + fit,
  warning âmbar, overlay `<img>`, download `touch_catalog.csv` via client;
  `npm run build` **VERDE** (632 módulos). **(4) Smoke real** (TestClient
  in-process, uvicorn não reiniciada por mim): `zonemap_big_view` →
  200/**288 toques** (R151/B110/N27, BUY144/SELL117), fit 2 âncoras
  resid≈0, warning null; **legenda conferida na imagem** (`toques=288/288
  BUY=144 SELL=117 toque=27` = counts); janela 2030 → 200+warning;
  artefatos do smoke em `zones/` removidos. Handoff **§9** completo.
  **Probe final (read-only):** API **PID 21884** (reiniciada 18:03 pela
  sessão paralela) → `POST /extract {}` = 422 (viva), `POST /touches {}`
  = **405** (SPA mount `app.py:217` devolve 405 p/ POST sem rota — se a
  rota estivesse carregada seria 400) → **rota nova NÃO está no ar;
  restart da uvicorn pendente** (decisão do usuário). **Pendências:**
  commit `[VISIONMAP]` **só com pedido** (stage:
  `PythonAI/api/routes/zonemap.py`, `PythonAI/tests/test_zonemap_routes.py`,
  `Dashboard/src/screens/ZonemapScreen.tsx`, handoff TOUCHES, este README,
  `dica.txt`) e restart da uvicorn (botão do Dashboard depende dela).
  Sujo alheio intacto; linha paralela TOUCH-AUDIT-GRANDE-M15 intocada.
- 2026-12-25 ~19:30 (**retomada «minha vez» do HANDOFF-TOUCH-AUDIT-GRANDE-M15
  §4 — calibração do mapa maior M15 avançada; STOP do usuário «salve tudo
  processo detalhado e pare vamos continuar depois»; nada commitado**): sync
  OK; anúncio STREAM A no dica. **mm15_verify RODADO → suspeita de cache
  DESCARTADA** (nonce 280feb26 = sha256, PIL==cv2, rodapé 18–25/12 real).
  Recortes re-gerados com banner nonce. **Eixo de preço: 16 refs DECIDIDAS**
  (18.5→3719.380 … 660.5→3567.613, tabela no handoff §7.3) — achados: badges
  `3,643.500`/`3,567.613` deslocados ±12.5px por colisão (parear valor×linha,
  não badge-y); `3,590.309` SEM linha = flutuante fora; zona y596..609 =
  bordas das refs 3582.963/3580.030; slope provisória −0.236277 $/px (Δ≤0.8px).
  **Rodapé: caixas AGRUPADAS** (F01 x0..134 = "Dez '26 18:15"+"ez '26 01:45";
  F02 x164..479 = sex.18 16:15 + seg.21 04:00 + seg.21 14:45; F03 x697..1145
  NÃO lido) → `mm15foot_cols.py` (split por limite exato) **escrito, não
  rodado**. Janela do usuário: **qui.17/12 18:00 → sex.25/12 06:30** (âncora
  x=0). Próximo exato: handoff §7.6 (split rodapé → lstsq y→preço ≤0.6px →
  needle → ref_levels.py → extract ≥0.7 → re-export CSV 25/12 → touch_audit).
  Estado: stage §5 + §7 do handoff; API :8000 viva **PID 21884** (não matar);
  scripts só em %TEMP%; sujo alheio intacto.
- 2026-12-25 (**retomada «minha vez» item 3.1 do HANDOFF-TOUCHES-REACOES
  — leitura + imports feitos, rota NÃO escrita; STOP «salve tudo em md,
  vamos continuar depois»; nada commitado**): sync OK no início; sujo
  alheio intacto. Leituras completas de `zonemap.py`, `touch_audit.py`,
  `zone_sources.py`, `_load_ohlcv`/`load_mt5_csv`, `map_calibration`,
  `app.py:165` e `test_zonemap_routes.py`. **Única alteração:** imports
  no topo de `PythonAI/api/routes/zonemap.py` (`map_calibration` +
  `fit_x_by_bar/iter_touches/render_touch_overlay/write_catalog` +
  `build_source`) — `import api.routes.zonemap` OK no venv; rota e
  testes NÃO escritos; nenhuma suíte rodada. Design §7.2 reafirmado +
  decisões novas documentadas no handoff **§8** (background do overlay:
  `zm["source"]` → `<run_dir>/overlay.png` → canvas branco; NaN→None
  nas rows p/ JSON válido; artefatos no dir da run p/ MAX_PATH).
  **Retomada exata:** handoff §8.5 → rota `/touches` → testes §8.4 →
  suítes → botão 3.2 → smoke → commit `[VISIONMAP]` só com pedido.
  API :8000 viva (PID 6632, não matar). Obs.: linha paralela nova no
  `dica.txt` (HANDOFF-TOUCH-AUDIT-GRANDE-M15) — outra janela ativa,
  não tocada.
- 2026-12-25 (**PEDIDO «extrator e dashboard: verticais? reações?» +
  STOP «salve tudo em md, vamos continuar depois» — só análise e
  resposta, código NÃO escrito**): sync OK no início (pull+push
  up-to-date). Respostas dadas: (1) **verticais = manter ligadas**
  (sem toggle; `detect_vertical_lines` roda sempre em
  `zone_extractor.py:458`, overlay laranja `:790`, badge V no
  `ZonemapScreen:357`; sustentam `time_scale`, snap do `chart_center`
  ≤8px e nodes DxV). (2) **Reações/toques = SIM, pedido pelo usuário**
  — motor já existe em `VisionMap/python/touch_audit.py`
  (`iter_touches` → label REJECT/BREAK/NONE + `reaction_atr` + latência
  + direção; `render_touch_overlay` cheio=REJECT/X=BREAK/vazado=NONE)
  mas **só CLI, não ligado à API/Dashboard**. (3) Explicação: **D0/D13/
  D17 do overlay = diagonais detectadas** (índice 0-based, D=18 no mapa
  do usuário, r=Gann no rótulo) — **não são reações**; legenda: verde=H,
  azul=V, vermelho=D, magenta=nós, amarelo=PASSADO/FUTURO, laranja=Z.
  **PLANO aprovado p/ próxima sessão (não implementado):** (a) `POST
  /api/zonemap/touches` em `PythonAI/api/routes/zonemap.py` — zonemap
  de run anterior → `iter_touches` + `fit_x_by_bar` em
  `asyncio.to_thread` → linhas JSON + contagens + `touch_overlay.png`
  dataURL; params `m15` (default `dataset/XAUUSD_M15.csv`) e `since`
  do `time_range`; janela sem barras = 0 toques com aviso (não erro);
  (b) botão «Ver toques/reações» no card do `ZonemapScreen.tsx` →
  overlay + badge REJECT/BREAK/NONE; (c) testes novos em
  `test_zonemap_routes.py` + suítes + `npm run build`. Estado: nada
  commitado nesta janela; API :8000 viva (PID 6632, não matar);
  sujo alheio intacto. Detalhe: entrada `STOP` em `dica.txt` 2026-12-25.
- 2026-12-25 ~16:10 (**PEDIDO «deixa apenas o visionmap ativo, vamos
  rodar um teste no mt5» + STOP «salve tudo processo detalhado e pare»**):
  sync OK no início; aviso STREAM no dica antes de mexer (MQL5/** sujo
  HFT/combo de outra janela — nada revertido). **build-ea.ps1 VERDE**
  (Quan5.ex5 14:36, 0 errors, hash `C420FADF67F2AEA2`, instalado nos 2
  destinos). **API uvicorn única subida** (PID 15428 venv :8000,
  redirect p/ `api_run.20261225.*`). Guard `/ai/guard` = 200 mas
  **blocked `ai_drift`** (hit_rate 0.58 < floor 0.736) — análise: score
  route NÃO aplica guard, EA só aplica com `detail=ai_drift` no payload,
  control do agent = `resumeAI` último + retrain já consumido
  (`gate_failed` v3) → episódio já agiu, risco de pauseAI mid-run baixo.
  **INI `runVM_only.ini`** (espelho runF2_r4: XAUUSDm M15 01–18/12
  dep1000 mode7 floor0 ScoreMin0; só `Report=runVM_only` + combo/conf
  novos explícitos off). **RUN EXECUTADA via run_tester.ps1: 10,0 min
  code=0** → **balance final 1011.24 (+11.24)**, 71648 ticks/1196 barras,
  **337 `[AI] VISIONMAP APPROVE` circulando** (scores 0.10–0.25),
  **guard_block=0 e poll failed=0 no EA** (WinError5 não voltou com
  instância única), falhas `market closed` retcode=10018 em 17/12 18:45
  a investigar. Relatório: `Terminal\...\runVM_only.htm`. **Parser das
  métricas NÃO concluído** (script PowerShell quebrou com erro de
  sintaxe). **Estado congelado:** terminal fechado, uvicorn 15428 viva
  :8000, nada pesado, **nada commitado**. **Próxima sessão:** (a)
  extrair net/PF/WR/trades/invalid_stops do `runVM_only.htm`;
  (b) investigar Order FAILED 17/12; (c) resultado → dica + D53+;
  (d) commit só com pedido. Sujo alheio intacto.
  **Estado congelado preciso:** API :8000 = **PID 6632** (system python,
  filho do Start-Process do venv 15428 — pai morto, filho LISTEN e quem
  serviu o run — não matar); `terminal64` GUI **PID 25156 aberta
  16:05:48** (reabertura pós-run, não verificada — deixada como está);
  git HEAD `99e7f7c` (commit do zonemap pela sessão paralela, pushado;
  local=origin 0/0), minhas alterações em `dica.txt`/README **não
  commitadas**.
- 2026-12-25 12:05 (**STOP do usuário «salvar tudo processo detalhado e
  pare» — verificação de estado, nada executado**): sync no início OK
  (rede voltou, HEAD `a248196`); conferido que §4.6 + diagnóstico F1.5
  da sessão paralela já estão salvos (dica `TREINO FIM` 1a #2, handoff
  §4.7, entrada abaixo). Estado: `terminal64` fechado, API uvicorn única
  viva :8000, nenhum teste pesado, **nada commitado** desta janela
  (stage F2+ITEM5 só com pedido). **Pendências p/ retomada:** decisão
  do usuário entre (a) janela OOS nova (21–24/12 = Natal sem zonas),
  (b) investigar `decisions:[]`/`atr14=449`, (c) tratar guard
  `ai_drift` (hit_rate 0.58 < floor 0.736) antes de run novo → depois
  oos1b + D53+; conferência humana charts Wyckoff (`blocked_grid.png`);
  commit só com pedido (stage: `live_features.py`,
  `tests/test_live_features.py`, 2 handoffs F2, README, `dica.txt`).
  Sujo alheio intacto.
- 2026-12-25 (**retomada §4.6 do HANDOFF-ITEM5 — commit do estado
  congelado + run 1a #2 = INVÁLIDA, diagnóstico F1.5 fechado**):
  commit `a248196` `[VISIONMAP]` (stage §5 do handoff) pushado.
  §4.6 etapas 1–4 executadas: API normalizada p/ **1 uvicorn** (venv
  redirector pai+filho = 1 instância; teoria «2 uvicorns» desprovada);
  **launch corrigido** — `/config <ini>` com espaço é IGNORADO; forma
  válida = **`/config:<ini>`** via `%TEMP%\opencode\run_tester.ps1`
  (detached). Run 1a #2 = **01:47:06–47 (276 barras) 0 trades**
  (relatório fresco 79.882 B = zero-trade). **Diagnóstico:** bridge
  ENTREGOU (REQ seq 276/276 bar 23/12 23:45, RES 200 lat 22 ms); 67
  WinError5 (~10%) = race leitura EA `ReadScoreFileText` (10 ms) vs
  `os.replace`, recuperado pelo retry 50 ms — F1.5 residual, não
  bloqueia; **causa raiz 0 trades = janela 21–24/12 (Natal) sem
  zonas/sinal**: `decisions:[] signal:null` em todas as barras, 0
  eventos no FileLogger, 0 `[AI] APPROVE`; **anomalia** `atr14=449` no
  request vs servidor limpo (MT5 py: n=355, ATR14≈6) = artefato do
  tester/cache a investigar; **NOVO: `/ai/guard` blocked `ai_drift`**
  (hit_rate 0.58 < floor 0.736, age 7,5 d) — nenhum `pauseAI` pendente
  nos Files ainda. **1b não rodou** (parada obrigatória §4.6.3), D53 não
  escrito (run inválida). Detalhe: handoff §4.7. **Próximo (decisão do
  usuário):** janela OOS nova × investigar `decisions:[]`/ATR449 ×
  tratar guard ai_drift antes de qualquer run. API única segue viva
  :8000; terminal fechado; nada pesado rodando; nada commitado desta
  etapa.
- 2026-12-25 (**Item 5 do usuário — plano pendências menores; STOP do
  usuário «salvar tudo e pare»; nada commitado**): sync OK (pull+push
  up-to-date). **Itens 2–4 do plano FEITOS:** (2) handoff HFT lido;
  designação = **stream B (Fortuna) assume**, fallback A pós-OOS;
  5 passos Fase 2 mapeados no handoff. (3) Dashboard: `npm run build`
  **VERDE** (tsc+vite, 631 módulos, 3.10 s). (4) CSV 300 MB: full
  331.740.297 B movido p/ `VisionMap/python/artifacts/archive/
  zone_decisions_tester_20261225.csv`, tracked restaurado ao HEAD
  1.223.147 B, `.gitignore` + `/VisionMap/python/artifacts/archive/`
  (aviso STREAM no dica). **Item 1 INCOMPLETO:** Fase 1 OOS StopsGuard —
  INIs adaptados (XAUUSDc→XAUUSDm Real10; janela 19–21/12 fim-de-semana
  → **21–24/12**; histórico/ticks puxados via API MT5), run 1a executou
  (276 barras/16.536 ticks) mas **0 trades** — causa raiz: **score-bridge
  WinError 5 ×1063 poll failed, 0 bridge_ok, POST /ai/score só 2**
  (AI_FAIL_BLOCK → sinal bloqueado); **2 uvicorns** na porta 8000
  (PID 14972 system python LISTENA; 17412 venv não). oos1b **não rodou**;
  D53 **não escrito**. Handoff completo: `Docs/status/
  HANDOFF-ITEM5-PLANO-20261225.md` (retomada em §4.6: fechar
  terminal64 → matar os 2 pythons → subir só o venv → re-rodar 1a
  exigindo APPROVE+poll 0 → 1b → D53+). Suíte não rodada (nada VisionMap
  tocado por nós).
- 2026-12-25 (**F2 CORRECAO-FRAME CONCLUÍDA + GATE r4/r5 PASS + NOVO MARCO
  XAUUSDm +48.87; STOP do usuário "salvar tudo e parar"; nada commitado**):
  sync de 24/12 falhou sem rede (`github.com` não resolve; branch up-to-date
  `9c930ec`). §2/§3 do `HANDOFF-F2-CORRECAO-FRAME` **verificados no working
  tree** (D1–D6 + T1–T4 + `_CountingProvider` conferidos por leitura
  integral — implementação já escrita por sessão anterior, nada a corrigir) →
  **suíte 380 passed** (376+4) → **API reiniciada** (guard/score 200,
  `[frame] anchor=data−24d provider=live hit=1`; 2 linhas `23:45` no startup =
  `quan5_score_req` stale do r3, inofensivo) → **`TREINO:` r4/r5** disparado
  antes dos runs (`runF2_r{4,5}.ini` espelho r3): r4 = **+54.83**/101 trades/
  PF 1.21 (11,7 min), r5 = **+42.90**/99/1.16 (11,4 min) → **GATE
  `features_hash` = PASS 100%** (11205/11205 pares `(bar_time, zone_id)`
  idênticos, 0 inconsistências intra; 19 chaves só-em-r4 = 2 barras de
  11/12 08:15–08:30 não registradas por r5 — camada bridge, não features).
  **Proveniência:** 6083 `live` + 482 `csv` — csv **só no dia 12-01 (1º dia)
  nos DOIS runs** (transição do terminal no start do run_tester; 12-02+ live;
  padrão idêntico = gate fechou). **Δnet 24%** (informativa) = bridge
  `WinError 5` ×916 (F1.5 pré-existente) + 11 requests r4 >1000ms (timeout
  EA). **NOVO MARCO REAL XAUUSDm = +48.87** (média), conta 482078464 @
  Exness-MT5Real10, ex5 `719C59A3` — substitui +156.53 (XAUUSDc/Real21);
  registrado `dica.txt` `TREINO FIM`, sem `DECISIONS.md`. Docs marcados:
  CORRECAO §8 (1–7 ✓), F2-DIAG §6 (IMPLEMENTADO) + §6.7 (resultado) + §7.3/4
  ✓. **Próximo:** commit só com pedido (stage: `live_features.py`,
  `tests/test_live_features.py`, 2 handoffs F2, README, `dica.txt`) →
  pendências: WinError5 bridge (F1.5), mistura csv dia 12-01, conferência
  humana dos charts Wyckoff (`blocked_grid.png`), sync quando voltar a rede.
- 2026-12-24 (**pull travado RESOLVIDO + docs salvos; usuário mandou parar;
  nada commitado**): sync do início falhou (remoto `b44b857..9c930ec` × 5
  arquivos locais). Resolução: `git stash push` parcial dos 5 → pull
  fast-forward → `stash pop` com conflito em `DECISIONS.md`/`dica.txt`/
  `zone_decisions*.csv` (backtest_compare auto-merge OK) → resolução manual
  (binary-safe, `dica.txt` encoding misto): **ambos os blocos mantidos**;
  **colisão D51 resolvida = wyckoff renumerado D52** (D51 do remoto = piso
  `min_risk` 24/12) + cross-refs D51→D52 em HEUR-GATES e handoff Wyckoff;
  zone_decisions = 1807 linhas do remoto (source `tester`→`""`) + 26 novas
  locais; tester = remoto 24 + local 332.515 (união). Verificado: 0
  marcadores, stash completo preservado (`stash@{0}` = **BACKUP — não
  poppar**, drop após commit), **suíte VisionMap 376 passed**. Detalhe:
  `Docs/status/HANDOFF-SYNC-PULL-RESOLUCAO-20261224.md`. **Próximo:**
  `sync.ps1` → implementar §2/§3 do `HANDOFF-F2-CORRECAO-FRAME-20261223.md`
  (ancorar frame em `bar_time`) → suíte → reiniciar API → `TREINO:` r4/r5
  (`features_hash` idêntico) → novo marco real XAUUSDm. Commit só com pedido
  (stage no handoff §5/§6).
- 2026-12-23 (**retomada «minha vez» F2 §6 — ANÁLISE DE DESIGN CONCLUÍDA,
  código NÃO escrito, usuário mandou salvar e parar; nada commitado**):
  sincronização OK; anúncio no `dica.txt`; leitura completa de
  `live_features.py`, `test_live_features.py`, `feature_builder.py`,
  `market_data.py`, usos do provider e estilo de log da API. **Design da
  correção §6.1–6.4 fechado** em `Docs/status/HANDOFF-F2-CORRECAO-FRAME-20261223.md`:
  D1 janela ancorada `âncora=data(bar_time)−24d / fim=eod` via
  `copy_rates_range` (~18 fetches/run, pureza por parâmetros de janela +
  causalidade do builder **confirmada**: features ≤i, label fora de
  FEATURE_COLUMNS); D2 Protocol + `m15/h1/m5_range` (Mt5=range+CSV
  mesmo corte, estático=slice); D3 hit do cache = TTL + âncora igual +
  `first≥âncora` + `last≥bar_time` (cauda `anchors=None` nunca serve
  `bar_time` = fix do r1); D4 `cache_key` ganha âncora (colisão fim de
  semana); D5 `_r1_gate_contexts(symbol, bar_time)` com `m5_range`
  alinhado; D6 proveniência `provider=live|csv` logada por request via
  `print("[frame] …")`; D7/D8 escopo e alternativas rejeitadas; tabela
  de edits §3, armadilhas §4, análise de TODOS os testes existentes (§7 —
  devem passar sem mudança; `_CountingProvider` ganha repasses de range) +
  T1–T4 novos (pureza, reancoragem, estabilidade no dia, paridade CSV).
  **Próximo:** implementar §2/§3 do handoff novo → suíte verde (374+4) →
  reiniciar API → `TREINO:` r4/r5 → gate `features_hash` 100% igual →
  novo marco real XAUUSDm. sync OK; commit só com pedido (stage §8.8).
- 2026-12-23 (**retomada «minha vez» — D13 charts Wyckoff VALIDADO +
  Fase 2 registrada/critério descartado + F1 confirmado; nada
  commitado**): (1) **Validação D13 dos charts por-trade do gate
  CONCLUÍDA** — `VisionMap/output/wyckoff_charts_g3/` = 169
  `trade_*.png` (161 kept + 6 blocked + 1 cascade + 1 new; desvio
  honesto do previsto 168 = tags saem da lógica do gate) + 6 grids +
  `blocked_grid` + `cascade_grid` + CSVs; **169/169 nomes batem com
  CSV**; checklist visual 3 kept (#010/#019/#108) + **6/6 blocked
  (#031/#106/#135/#147/#148/#156) = todos elementos §7.2 OK e 6/6
  `fase=ACCUMULATION` + selo BLOCKED** (KEEP D51 visual não
  enfraquece; `#031` único blocked R+ = tp); fase sem lookahead
  (`wyckoff_phases_g3.csv` replay causal). Handoff Wyckoff §5.3/§7.4
  marcados. **PENDENTE: conferência humana do usuário** (sugestão:
  `blocked_grid.png` + `trade_grid_P1.png`). (2) **Fase 2
  CONCLUÍDA/DESCARTADA:** r3 extraído (`runF2_r3.htm` = **+52.34**,
  119 trades, PF 1.12, DD 117.14/10.44%) → triplo r1 +28.30 / r2
  +131.81 / r3 +52.34 = spread 4.7× → **critério |Δnet|≤10% FALHOU**
  (frame cauda viva, §0 do F2) → **usuário mandou DESCARTAR o critério
  de marco** (registrado `HANDOFF-F2-DIAG-FRAME` §7.1: substituto =
  gate `features_hash` idêntico r4/r5 como critério primário, net
  informativo; novo marco real XAUUSDm só pós-correção §6 +
  determinismo). (3) **F1.2/F1.4/F1.5 confirmados FEITOS** (§1.3–1.5
  do F2: export `copy_rates_range` M15 1288/M1 19290 + diff; ex5
  `719C59A3` 12:24 auditado; guard/score 200 + bridge 292/452/419 ms)
  — marcadores atualizados no `HANDOFF-DIAG-RUNA-REAL10` §F1.2/4/5 +
  §6. **Próximo:** implementar correção §6.1–6.4 do
  `HANDOFF-F2-DIAG-FRAME` (ancorar frame em `bar_time`) → suíte verde
  → reiniciar API → r4/r5 → novo marco. sync OK; commit só com
  pedido.
- 2026-12-23 (**diagnóstico do "Run A horrível" + Fase 1 conta REAL10 —
  STOP do usuário, nada commitado**): o run de 23/12 10:11 (mode7,
  ScoreMin 0, floor 0, janela 01–18/12) rodou **+23.76** em
  **XAUUSDm/Exness-MT5Trial9 (DEMO)** vs marco **+156.53** em
  XAUUSDc/Real21 — inputs efetivos idênticos (diff 163× só2 triviais) →
  causa raiz = **histório sendo reescrito durante os runs**
  (`Trial9\XAUUSDm\2026.hcc` reescrito 23/12 10:43 pós-run; variação
  brutal mesmo setup: +145.85→+29.59→+34.47→+31.97→+23.76). Conta real
  **482078464 @ Exness-MT5Real10** conectada 11:02 (hedging, 341 símbolos,
  balance 27.26). Fase 1: histórico Real10 XAUUSDm **baixado (101 MB,
  estável pós-11:34)**; specs XAUUSDm (point 0.001/contract 100/
  tick 0.1/stops 0) salvas; **export de barras INCOMPLETO** (bug:
  `copy_rates_from` devolve barras terminando em date_from → usar
  `copy_rates_range`); ex5 publicado = 22/12 20:25 (MD5 ECA54564, pós-edit
  HFT 20:23; fontes combo 02:30 não publicadas); bridge WinError5 414×
  (transiente provável, provar). **Próximo:** refazer F1.2 → F1.4 (ex5)
  → F1.5 (API/bridge) → `TREINO:` Fase 2 (2–3 runs, |Δnet|≤10% → novo
  marco real XAUUSDm). HFT fora (ordem do usuário); sync não rodou.
  Handoff: `Docs/status/HANDOFF-DIAG-RUNA-REAL10-20261223.md`.
- 2026-12-23 (**Wyckoff unificado no VisionMap — PAUSA a pedido do usuário;
  nada commitado**): gate `wyckoff_*` implementado em `VisionMap/python/`
  (`wyckoff.py` = detector de fase por barra M15 espelho do StructureContext,
  replay causal M15≤i + último M5 fechado; `wyckoff_gate.py` = 3 gates
  `wyckoff_accum/dist/range`; wiring em `heur_gates.py`/`backtest_compare.py`/
  `sweep_gates.py` carregando M5; 3 testes no-lookahead) — suíte
  **373 passed**. Teste real 2026-01-01→agora (22.909 barras M15, spread 0.20,
  3 runs): `PHASE_COUNTS={UNKNOWN: 22909}` → **0 ACCUM, 0 trades removidos,
  gated ≡ baseline** (168/WR 35.1%/PF 1.24/netR +26.47/DD 24.05 — replica o
  KEEP D36 = harness correto); detector estrito (range ≤1.5×ATR, 2+ toques,
  flat slope, SC/SOS com spike de volume) **nunca confirmou** no dado real →
  gate fail-open. Limitações: `precompute_phases` 171s/22.9k barras e ~110s
  por run via `build_gate_contexts` (precisa cache antes de default); série
  sintética dos testes passa, real não → thresholds calibráveis. Chart
  sintético `output/wyckoff_accum_test.png` rejeitado pelo usuário vs padrão
  `magic/magicboom/new/backtest/` (115 charts por-trade + grids, split
  calibra/valida); charts por-trade não gerados (0 eventos). **DEFAULT_HEUR_GATES
  intacto** (`ma_cross,ltf` D36); nada em `DECISIONS.md`; nada em `MQL5/**`.
  Handoff completo: `Docs/status/HANDOFF-WYCKOFF-VISIONMAP-20261223.md` (§5 =
  5 próximos passos: calibrar detector → cache ctx → charts padrão boom_vision
  → sweep/DECISIONS D31+ → commit só com pedido). **Retomada 2026-12-23
  (passo 1 CONCLUÍDO + G1; usuário mandou parar "salvar md"):**
  (a) diagnóstico §2.1 (`%TEMP%\opencode\wyckoff_diag.py`, 168s): gargalo =
  `flat 0.02` (p50 real \|slope\|/ATR = 0.109) + `tol 0.25/minT 2` (1,9%);
  largura e eventos OK; `range_valid` default = 12/22.896 = 0,052%; grid
  relaxado teto 5,0%; (b) thresholds **expostos não hardcoded** (D45):
  `precompute_phases`/`WyckoffPhaseCtx`/`build_gate_contexts` + CLI
  `--wyckoff-{flat,tol,min-touches,range}` no `sweep_gates`, defaults =
  constantes; teste novo de threading/retro-compat; **suíte 374 passed**;
  (c) grade pré-registrada G1–G3 no `dica.txt` + C0 controle (replicou D36
  exato 168/1.24/+26.47) + **G1 = KEEP parcial** (flat 0.10/tol 0.50/minT 1:
  166 trades, PF 1.26, netR +28.55, DD 21.97 — 2 bloqueados ≈ −2R; relatórios
  `SWEEP-GATES-ma_cross_ltf_{ctrl,wyckoff_accum_g1}-20261223.md).
  **PENDENTE:** G2/G3 (comandos no handoff §6, ~5,5 min/run) → contingência
  G4 `wyckoff_range` → veredito → `DECISIONS.md` D51 (reler FIM); depois
  cache ctx (§5.2) e charts boom_vision (§5.3). Nada commitado.
  **FEITO 2026-12-23 (retomada «minha vez»):** G2 = idêntico ao G1
  (166/1.26/+28.55/21.97); **G3 vencedora** (flat 0.20/tol 1.00: 162
  trades, WR 35.8%, PF 1.27, netR +29.27, DD 19.90 — +2.80 netR e −4.15
  DD vs C0, 6 bloqueados ≈ −2.8R); contingência G4 disparou (bloqueios
  todos <10) → `wyckoff_range` 159/+28.49/19.90 KEEP mas pior que G3.
  **D51 escrito** (KEEP @G3, utilizável sob pedido, default intacto,
  promoção a default = cache ctx + OOS + pedido) + HEUR-GATES linha 9/§9/
  placar + handoff §5/§6 marcados. **Próximo:** cache ctx (§5.2) → charts
  boom_vision (**plano detalhado = §7 do handoff Wyckoff**: dump de trades
  → fases G3 → render 168 PNGs + grids em `output/wyckoff_charts_g3/` →
  validação → conferência do usuário) → OOS; commit só com pedido (stage:
  DECISIONS D51, HEUR-GATES, handoff Wyckoff, 3 relatórios g2/g3/g4,
  dica, este README).
- 2026-12-22 (**plano OOS StopsGuard committed + Fase 0/desbloqueio da grade**):
  `Docs/status/PLANO-STOPSGUARD-OOS-20261222.md` commitado (`b44b857`,
  `[VISIONMAP]`, 370 passed, sync/push OK). Separa Alavanca A (fix
  `NormalizeStops`, `floor=0`: 0 `[Invalid stops]` + +156.53 em 01–18/12 →
  candidata a default após OOS) de Alavanca B (`floor>0`: corta 87 trades e
  piora net nessa janela → manter OFF salvo OOS); corrige unidade do piso
  (`point=0.001`, 7 USD = 7000 points, não 700); ressalva run 14:31
  inconclusivo. Fase 0 conferida: API `/ai/guard` + `/ai/score` 200, build
  `.ex5` `DC5A94E8`, diff 160 inputs = só FromDate/ToDate/Report.
  Destravado `terminal64` PID 18720 (abriu GUI sem iniciar testing por ~30
  min) → relançado `w2_floor0.ini` (janela OOS 27/11→21/12): baseline
  floor=0 = 132 trades, WR 34.8%, PF 1.18, net +60.29, `invalid_stops=0`,
  REJECT=0. Fortuna retomou a grade 0..6 (floor=1 preliminar: 76 trades,
  PF 1.53, net +118.70, 0 stops); CEO não interfere mais no terminal64.
  INIs Fase 1 preparados (`oos1a_xau_floor0.ini` 19→21/12,
  `oos1b_eur_floor0.ini` EURUSDm 02→30/11), não rodados.
  **Próximo:** aguardar FIM da grade 0..6 + rodar Fase 1a/1b (sem paralelo
  pesado) → Fase 3 decisão (`DECISIONS.md` D51+) → `PEDIDO:` a B se promover
  default. Suíte VisionMap 370 passed na sessão.
- 2026-12-22 (**decisão §9 do plano exugar losses — D50, nada commitado**):
  aprovadas camadas 1+2 com **default OFF** e sem alterar vivo/EA. Código A:
  `--min-risk-usd` (default 0) em `backtest_compare.py` (`filter_min_risk`,
  todos os modos + sweep + meta) + `min_risk_usd` em
  `signal_r1.heuristic_signal_at` / `live_features.r1_signal` (paridade) + 2
  testes, **suíte 370 passed**. Reprodução real: default 0 = baseline exato;
  `--min-risk-usd 7` → B_heur 100/45,0%/1,76/+42,85R, C_modelo(0,5)
  193/1,45/+53,66R, oracle piora (24,87R, esperado). Referência = XAUUSDc cent
  1:1000 (7 USD de preço, confirmar unidade). `PEDIDO:` reforçado em
  `dica.txt` à B (piso em `NormalizeStops` + rejeição + log `[Invalid stops]`).
  Docs: `DECISIONS.md` D50 + `PLANO-EXUGAR-LOSSES-MAPA21DEZ-20261222.md` §9 +
  `RESULTADO-EXUGAR-LOSSES-MINRISK7-20261222.md` (detalhamento do efeito,
  tabelas base vs filtrado e esclarecimento de que −41% = queda de SLs
  rápidos, não de retorno).
  **Próximo:** aguardar B/validação OOS antes de promover a default/vivo/EA;
  pedido de commit só com ordem do usuário.
- 2026-12-22 (**estudo clockmagic/boomagic via TradingView REAL — Playwright+Edge
  logado, nada commitado**): desbloqueio = endpoint
  `charts-storage/get/layout/nBAayVGV/sources/batch/symbol` devolve os **762
  desenhos** do chart com `time_t`/price/cor (TZ=Etc/UTC). Artefatos:
  `VisionMap/output/boom_tv/tv_nBAayVGV_drawings.csv`, `tv_red_verts_window.csv`,
  `tv_00..14_back.png`. Janela 10/12 00:15→21/12 13:00 = **55 verticais vermelhas**
  (grade clockmagic 45min, fase 15/0/30). **Teste nas marcas REAIS**: range60/ATR14
  3.421 vs baseline 3.615 (ratio 0.946, placebo p=0.79) → **SEM EDGE** confirmado
  também nas marcas desenhadas. Círculos na janela = só 2 (estrutura rara, não
  relógio). Relatório `Docs/status/ANALISE-BOOM-TV-DRAWINGS-20261222.md`.
  **Próximo:** cruzar pontos de reação (círculos/horizontais/trendlines) com M5
  p/ medir MFE/MAE da estrutura desenhada à mão.
- 2026-12-21 (**`runs A/B` sessão 1 — USUÁRIO MANDOU PARAR ("salve tudo em
  md e pare"); TUDO GRAVADO no `Docs/status/HANDOFF-TESTES-AB-20261221.md`,
  nada commitado**): Runs A/B do gate de score **fechados** —
  **Run A** (usuário, GUI): XAUUSDc M15 01–18/12, dep 1000, lev 1:1000,
  mode 7 AI=true ScoreMin=0.0 → 75 trades, WR 58.7%, **PF 1.49,
  net +102.78**, maxDD 37.67, 14min25s, **71 ordens falharam
  `[Invalid stops]`** (PEDIDO p/ MQL5 em `dica.txt`); **Run B**
  (CEO, headless `terminal64 /config` com `runB_min.ini` — receita
  provada): mode 2 AI=false, mesmos 160 inputs → 20 trades, WR 65%,
  **PF 2.39, net +40.40**, maxDD 11.93, **4.6 s**, 0 invalid stops.
  **PNGs visuais dos 2 runs** (pedido do usuário: todo teste registrado
  em PNG): `VisionMap/output/test_runs/runA_score0_gui_20261221.png` +
  `runB_boom_20261221.png`, gerados pelo novo
  `VisionMap/python/test_run_png.py` (reconstrói equity do log do agent,
  K calibrado ≈1 = validado). Achados: **conta é CENT — XAUUSDm não
  existe** (só XAUUSDc com dados; adaptabilidade XAUUSDm/XAUUSD/
  XAUUSDr/XAUUSDz pedida = pendência 1 do handoff); WIP compilado
  0 errors (hash A9E3852390F93789); API ON durante os runs (caiu no
  fim — reiniciar); retrain = no-op (v3 FAIL, v2 ativa). INIs:
  Deposit 1000 + Leverage 1:1000 (pedido).
- 2026-12-21 (**`aula_exemplo` sessão 5 — USUÁRIO MANDOU PARAR ("salve e
  pare"); pergunta do §2.6f RESPONDIDA e GRAVADA no §2.6g, nada commitado**):
  **labels do rodapé PULAM o gap: +60 min** — leituras 19:30@173 ·
  21:00@436 · 00:15@840 · 02:30@1239 · 07:45@2170 · 08:30@2301 ·
  10:00@2571 · 10:45@2701 · 14:30@3368 · 16:00@3633 · 16:45@3766 ·
  17:30@3898 · 20:30@4428; Δx/Δt≈2,95 em todos os pares exceto
  21:00→00:15 (Δx=404px=137min p/ 195min → +58≈60; +60 exato = 399px);
  fase pré ≡0 / pós ≡15 mod45 ✓; t0 labels esq=1113 / dir=1171 (pulo no
  mesmo x≈460–500 das velas). **"Eixo 1218 em toda a largura" era
  circular** (grade uniforme de x; Rayleigh trivial com t0 fixo; §2.3
  derivado do t0) → §2.6f(i) enfraquece; **C CONFIRMADA no eixo, B
  dissolve, A só pela anomalia de preço §2.5c**. **Anomalia nova: labels =
  dataset −45 min** (offset 43,9/45,3 — não 60; anotações "−1h" batem sem
  offset no relógio das velas t0=1157, Δ0–3) — aberto: CSV pode estar +45
  (origem/fuso), gap imagem 60 vs dataset 65. **Oddidades:** 6× "Wed 16
  Dec '26" idêntico (reler — `cl_a/b/c` não confiáveis), `jump_lab.png`
  não lido, dígitos vermelhos y1885–1985 sem significado. **SEM EDGE
  inalterado** (−45 não testado pelas baterias — veredito novo só via
  gate). Detalhe: handoff **§2.6g**, §2.6f nota + §4 item 0 + §5.
  **Próximo:** reler date labels + `jump_lab.png` → checar origem do offset
  −45 → §4 item 2 (filtrar falsos x701 + ler `circles6_montage.png`) →
  item 3 (t,p)×pivots com t0 dividido 1157/1218 → parear F→H → P&L →
  relatório honesto.
- 2026-12-21 (**`aula_exemplo` sessão 4b — USUÁRIO MANDOU PARAR ("grave
  tudo em um md"); template matching OTIMIZADO e GRAVADO no handoff
  §3.1/§4/§5, nada commitado**): `circles3` timeout resolvido por
  matched-filter **por componente** (`circles4.py`); iterações `circles5`
  (skip de linha + pureza) e **`circles6.py` final** (grade 159 templates
  discos r7–15 + anéis ro7–25 rim 2–10, TH 0,85, cluster 24px/cor, F/H por
  fill) → **112 dets = 65 falsos na linha sólida x701 (d7=0,89; bbox dos
  segmentos escapa do skip — PENDENTE) + 47 candidatos reais**: green
  F12/H5, red F14/H13, yellow F2/H4. **Achados:** amarelos = **6 marcas**
  (2 standalone `(1763,900)`/`(2697,1158)` + 4 anéis em entries: 1239,780 /
  1499,849 / 1632,772 / 3627,1680); hollows novos **(131,386) fino**
  [fecha pendência §3.2] e **(1189,738) grande** (antes F errado), gH
  (393,533)/(775,605)/(4626,943); há F sem H visível x1500–3600 →
  pareamento pode não ser "próximo H da mesma cor". **Suspeitos:**
  rH(118,132), rH(194,132), rF(3096,1334), rH(3358,1470), rH(3184,1452).
  **`circles6_montage.png` (112 cells) GERADA, NÃO INTERPRETADA.**
  Handoff §3.1 + §4 item 2/4 + §5 atualizados. **Próximo:** (a) filtrar
  os 65 falsos x701, (b) ler montagem, (c) item 3 (t,p)×pivots dataset,
  (d) parear F→H → P&L + distância → relatório honesto.
- 2026-12-21 (**`aula_exemplo` sessão 4 — 4 diagnósticos do §2.6(d)
  EXECUTADOS, contradição segue aberta, nada commitado**): script
  `%TEMP%\opencode\diag4.py`; (i) **fase formal dos ticks (Rayleigh, 20
  grupos y1974–1978):** t0=1218 → 14,8 min ≡15 mod45 (r=0,997, p≈0), esq
  (n=6)=15,2 e dir (n=14)=14,6 = **mesma grade das verticais nos dois
  lados** (com 1157 cairiam ≡0, grade sem verticais; nota: espaçamento
  múltiplo de 45 min concentra fase p/ qualquer t0 — discrimina a identidade
  da grade) → **pendência (c) fechada: eixo 1218 em toda a largura**;
  (ii) **cross-corr envelope×dataset livre ±90 min:** esquerda **s=−61
  (t0=1157) err 1,52**, penalizado λ=0,02/0,05 → **s=−59** (não é overfit),
  s=0 → err 8,34; **controle direito s=0 err 2,38** (método válido);
  (iii) **autocorr bloco Dec15 19:00–21:55 (36 barras): nenhum duplicado
  fora** (top não-adjacente mad $62,65; mad<2,3 só adjacentes) →
  **dataset duplicado REFUTADO**; (iv) **`ovl_left.png` interpretado:**
  verde (t0=1157) abraça as velas, magenta (1218) deslocado. **Status das
  hipóteses:** A (só preço) enfraquece · B (tempo −1h só na esquerda) =
  melhor p/ dados mas choca com o eixo · C (comprime o gap) = coincidência
  forte (+61 ≈ gap 65; fronteira x≈500 ≈ 21:55/23:00) **mas labels lineares
  sem pulo +65** → não fecha sozinha. **Nada de veredito; SEM EDGE
  inalterado.** Detalhe: handoff **§2.6f**, §4 item 0 + §5 atualizados.
  **Próximo:** pergunta do §2.6f (labels×gap) → `circles3` otimizado →
  parear entradas/saídas → P&L.
- 2026-12-21 (**`aula_exemplo` sessão 3 — USUÁRIO MANDOU PARAR/SALVAR
  ("sim salve e grave"); item 0 do §4 CONCLUÍDO, nada commitado**): (1)
  **coincidência −1h CONFIRMADA nas anotações** — saída buy (3722,2) e
  entrada sell (3715,5) **só batem com −1h** (Δ$6–15 no eixo t0=1218;
  t−60: high 20:05=3721,6 / barra 20:15 contém 3715,5); entrada buy
  3712,7 bate nos dois (level = low 19:30 e high 20:30); (2) **fit
  regional novo: quebra estrutural em x≈500** — esquerda x15–460 →
  t0≈1156–1157 (err 1,60; tempo vence off de preço: 1,65 vs 4,37),
  direita x460+ → t0=1218 (err 2,71); salto +61 min ≈ **gap diário do
  dataset 21:55→23:00** (65 min, igual Dez10/14/16/17); (3) **ticks do
  rodapé localizados em y1974–1978** (não y1980+ = barra vermelha sólida —
  por isso o `ticks.py` falhava); fase ≡15 mod45 com t0=1218 **também na
  esquerda** → contradição aberta: eixo=1218 em toda a largura, velas
  esquerdas+anotações=−1h; hipóteses A (feed) / B (relógio do trecho) /
  C (gráfico comprime o gap) no **§2.6(d)** do handoff; 4 diagnósticos
  listados; **veredito SEM EDGE inalterado** (baterias já testaram −1h).
  **Próximo:** 4 diagnósticos do §2.6(d) → depois item 1 (`circles3`
  otimizado) → parear entradas/saídas → P&L. Detalhe:
  `Docs/status/HANDOFF-BOOM-AULA-EXEMPLO-20261221.md` §2.6/§4.
- 2026-12-21 (**`rsi_div` — pedido do usuário "aguardando sua decisão":
  ciclo FECHADO com KEEP, nada commitado**): (1) análise — INCONC D27
  (n=42<50; PF 1.87/maxDD 6.58 ótimos, porem netR 21.26 < baseline 24.22
  = "mesmo com n≥50 o KEEP reprovaria no netR"; gargalo = só o par mais
  recente checado); (2) **D48** = amend do D27 (gatilho §8: fim dos 7
  gates) com parâmetro `age_bars` (janela de idade do par, monótono,
  causal p2≤i−2) + grade pré-registrada 48/96/192 barras, regra
  anti-cherry-picking D45; alternativas rejeitadas registradas (contagem
  k, qualquer par da história, não-estrito, RSI period, sobrecompra);
  (3) código: `RsiDivCtx(age_bars)` + `build_gate_contexts(rsi_age_bars)`
  + CLI `--rsi-age` + 3 testes novos → **suíte VisionMap 368 passed**
  (365+3); (4) run **G1 (age=48) já CONCLUSIVO n=142 → parou** (G2/G3 não
  rodados) = **KEEP** (PF 1.29≥1.14, netR +27.47≥+19.46, maxDD
  12.53≤25.94, WR 35.2% vs 33.0%; baseline same run 209/1.14/+19.46/
  21.62) → **D49** + HEUR-GATES (tabela §5/checklist/placar/proximos
  passos: placar agora 4 DROP · **3 KEEP** (`rsi_div`@48, `ma_cross`,
  `ltf`)) + nota no relatório antigo. **Default NÃO muda**
  (`ma_cross,ltf` D36); `rsi_div` utilizável **sob pedido**
  (`--gate rsi_div --rsi-age 48`); combo `ma_cross,ltf,rsi_div` não
  testado (só pedido, precedente D47). Relatórios:
  `SWEEP-GATES-rsi_div_g1_age48-20261221.md` (+ nota em
  `..._rsi_div-20261218.md`). Pendência: commit (pedido) — stage:
  DECISIONS D48/D49, HEUR-GATES, `heur_gates.py`, `sweep_gates.py`,
  `test_heur_gates.py`, 2 relatórios SWEEP-GATES, dica, este README.
  Sujo alheio intacto: MQL5/**, Dashboard/**, Config/**, magic/**,
  mapnew/, a.txt, ai.txt, _tmp_patch7.py.
- 2026-12-21 (**retomada `aula_exemplo.png` sessão 2 — USUÁRIO MANDOU
  PARAR/SALVAR ("salve tudo em md e pare"); crop + rodapé CONCLUÍDOS, nada
  commitado**): (1) **`crop_topleft.png` interpretado** — pendência (a)
  fechada: são **velas pretas reais** (bodies w=7px, h=10–74px) + anotações
  do usuário (verde cheio entrada 3712,7 → verde oco saída 3722,2; vermelho
  cheio entrada 3715,5); hipótese "não é candle/texto" **cai**; (2) **eixo X
  confirmado pelos 21 ticks do rodapé** (y1974–1980): dx 265px=89,7min /
  134px=45,3min → **p=2,955** e com t0=1218 caem **todos** em ≡15 mod 45
  (22:00·23:30·00:15·01:00…) = grade nativa **regreço/main−1h** →
  confirmação independente da resposta ao usuário; t0 alternativo (1160)
  vetado (daria 21:02, 22:32…); (3) anomalia restante = **divergência de
  feed OANDA×dataset** na janela 20:23–21:54 (image topo 3720,7 vs data
  3706,6 no pico x125–158; pico do dataset 3723,3 às 20:00 fica **fora da
  janela** da imagem, x<0). **Coincidência nova a conferir (item 0 do §4):**
  as anotações batem com −1h — entrada 3712,7 = low 19:30 (3712,6), saída
  3722,2 ≈ high 20:00 (3723,3) — comprar na baixa/vender na alta; se real,
  ainda assim as baterias já testaram −1h → veredito SEM EDGE não muda.
  **Restam:** template matching otimizado (circles3 timeout 120s →
  ROI/oaconvolve; 8/~20 círculos) → parear entradas/saídas → P&L +
  distância até vertical → relatório honesto (1 dia = piloto). Detalhe:
  `Docs/status/HANDOFF-BOOM-AULA-EXEMPLO-20261221.md` §2.5/§4.
- 2026-12-21 (**ordem do usuário A→B→C executada; nada commitado**):
  **A** combo sweep → wiring: `ma_cross,ltf` ref = KEEP (168/1,24/+26,47)
  e combo `ma_cross,ltf,diag_reject@0.95` = **DROP** (162/1,17/+18,34 <
  baseline 19,46; pior que o par sozinho) → **wiring NÃO feito**, default
  segue `("ma_cross","ltf")` (D47 + HEUR-GATES §8); **B** deixar estar
  (skip, resposta do usuário); **C** calibração `ote`: **D45** grade
  banda × perna pré-registrada + código novo (`build_gate_contexts`
  expõe `ote_min_retr/max_retr/min_leg_atr`, CLI `--ote-band/--ote-leg`
  no `sweep_gates`, teste novo, suíte **365 passed**) + run G1
  `[0.50,0.79]` leg 1,0 **conclusivo n=59** → regra D45 parou (G2/G3 não
  rodados) → **D46 = `ote` DROP de vez** (PF 0,98 < 1,14; netR −0,71 <
  +19,46). HEUR-GATES tabela/§3/§próxima-ação atualizados (placar: 4
  DROP · 1 INCONC (`rsi_div`) · 2 KEEP + `diag_reject` isolado D44).
  Pendência: commit (pedido) — stage: DECISIONS D45-D47, HEUR-GATES,
  `heur_gates.py`, `sweep_gates.py`, `test_heur_gates.py`, 3 relatórios
  SWEEP-GATES (`ma_cross_ltf-20261221-combo`,
  `ma_cross_ltf_diag_reject_p95-20261221`, `ote_g1_band050-20261221`),
  dica, este README.
- 2026-12-21 (**validação `aula_exemplo.png` — INTERROMPIDA pelo usuário
  "PARAR SALVAR"; calibração FECHADA, extração de círculos incompleta, nada
  commitado**): analisando as anotações manuais do usuário (entrada =
  círculo fechado, saída = aberto; vermelho = venda, verde = compra) para
  provar boom_vision/clockmagic. **Calibração travada:** y exato (12,16 px/$,
  y181↔3740, badge 3657,895); x = fit 2D `fit2d.py` → **p=2,955 px/min,
  t0=2026-12-15 20:18**, erro mediano $1,37/$1,54 (mínimo nítido; hipótese
  p=2,80 fora do top-10). **Resposta à pergunta do usuário: SIM — as 24
  linhas verticais estão na grade ≡15 mod 45 = regreço = main −1h** (linha
  sólida x701 = Dec16 00:15); nota: baterias já testaram 0 e −1h, veredito
  SEM EDGE não muda. **Pendências:** (1) anomalia borda esquerda (comps
  3716–3721 ↔ dados ≤3712) — crop `crop_topleft.png` salvo, não interpretado;
  (2) template matching dos círculos (`circles3.py`) **timeout 120s** →
  otimizar (ROI/oaconvolve); erosão r=2 só achou 8 de ~20 círculos; (3)
  depois: (t,price)×pivots do dataset → parear entradas/saídas → P&L +
  distância até vertical → relatório honesto (1 dia = piloto). Detalhe:
  `Docs/status/HANDOFF-BOOM-AULA-EXEMPLO-20261221.md`.
- 2026-12-21 (**pedido do usuário: "faça" — commit + retrain + grade alta**):
  commit `7fe51e2` pushado (ciclo diag_reject D42/D43 + fix h1_bias M5 +
  estudos boom + walker M5; suíte 364 passed). **retrain --dry-run** no
  dataset M5 top-down: **gate FAIL — `zone_model_v3` NÃO promovido**
  (acc +0,16pp OK, F1(REJECT) −15,73pp; `zone_model_v2` segue ativo;
  audit `retrain_audit.jsonl` 11:17Z). **Sweeps diag_reject grade alta
  {0.90, 0.95} → KEEP real nos dois domínios** (M5 @0.95: 1040 trades,
  PF 1,07, netR +60,70, maxDD 65,86; M15 @0.95: PF 1,23, netR +33,76) —
  veredito **D44** (limiar recomendado **0.95**) + HEUR-GATES §8 UPDATE +
  3 relatórios `SWEEP-GATES-diag_reject_{p90,p95,m15_p95}-20261221.md`.
  **Sem wiring** (default/vivo/EA só com pedido — D42). Próximo: pedido
  do usuário sobre wiring do `diag_reject @0.95` no default da R1.
MYBULLET- 2026-12-21 (**erro + recuperação + estudo novo, nada commitado**): esta
  sessão **sobrescreveu por engano** o `ANALISE-BOOM-CLOCK-20261221.md`
  da sessão paralela (untracked, Write sem Read) — tabelas originais
  perdidas; **Parte I reconstruída** a partir dos blocos do `dica.txt`
  (números preservados, marcado no cabeçalho do doc) e **Parte II =
  estudo novo íntegro** (baseline aleatória de quarter-hours, B=1000,
  seed 20261221, excursão futura/ATR14 M5/M15 pós-fix DST): nenhum set
  vence o baseline (z −1,0…0; diário z −0,84/−0,21), regreço 00:15 =
  sinal nominal explicado pelo bloco 00:00–00:45, **achado: curva de
  volatilidade intradiária ±60% (quente 00:00–00:45/05:00–05:15/
  11:45–13:30; frio 02:45–04:30/15:30–17:15/19:15–21:00) = candidata
  a gate de sessão (D42)**. Veredito consolidado do doc: **ambas as
  baterias = SEM EDGE, gate boom_clock não implementa** (nada swept,
  nada em DECISIONS). Suíte **359 passed**; script novo
  `VisionMap/python/boom_clock_study.py` + `VisionMap/output/
  boom_clock_slots.md`. Lição gravada no `dica.txt`: sempre Read +
  `git status` antes de Write em arquivo existente. Pendências seguem
  as do bloco abaixo (commit só com pedido).
- 2026-12-21 (**Fase 1 boom_clock — ANÁLISE CONCLUÍDA, SEM EDGE, gate
  não implementa; NADA commitado**): estudo empírico dos horários do
  `magic/magicboom/clockmagic.txt` (29+31+1) e `CLOCK.md` (32) em
  XAUUSD_M5 2025-07-18→2026-12-20 (101k barras): range/ATR ratio
  0,98–1,00 em todas as grades, controlado por sessão 0,99–1,00, split
  H1/H2 estável, cauda sem lift, direção win_rate ≈ baseline (0,50),
  **placebo 200 grids aleatórios: P(placebo≥observado)=1,000**, fuso
  ±60min nada muda — consistente com `boom_clock_marks` REJECTED
  anterior. Entrega: `Docs/status/ANALISE-BOOM-CLOCK-20261221.md`;
  scripts em `%TEMP%\opencode\`. **Pendente:** decisão do usuário —
  (a) programa boom_vision (imagens `magic/magicboom/new/`),
  (b) sweep estrutura × `liq_sweep` (SMC), (c) Fase 3 banca pequena,
  (d) filtro de janelas fracas; commit do doc só com pedido.
  **UPDATE mesmo dia (1b/1c/1d):** correção −1h (Angola) + microestrutura
  fake-then-real + condicional 2×2 mark×zona (bigmap) — **tudo sem edge**
  (4 baterias independentes); doc com §5B/§5C/§5D + leitura do
  `boom_exemplo.png`.
  **UPDATE mesmo dia (itens a+b do usuário):** (b) SMC — par
  `ma_cross,ltf` KEEP no dado novo (n168/+26,47), liq_sweep solo INCONC
  (tend. DROP), combo `…,liq_sweep` INCONC n16 e calibragem 10 configs
  **todas INCONC** → SMC **não entra**; `--calibrate` liberado p/ ANDs
  com liq_sweep (sweep_gates.py, 1 linha). (a) boom_vision — 4 gráficos
  gerados em `magic/magicboom/new/` (autorização do usuário p/ dir. da
  stream B; matplotlib no venv c/ aviso) + estudo acumulação→fake→
  expansão: **candidato vivo** (W12≤2,0ATR n691, inversão 53,7%,
  H1 51,9%/H2 55,3%, move +0,11 ATR/2h; controle morto 50,7%) mas
  borderline → exige backtest custos+walk-forward antes de DECISIONS.
  Docs: `ANALISE-BOOM-VISION-20261221.md` + 4 relatórios SWEEP-GATES
  novos. **Pendente:** commit (pedido); decisão: backtest do padrão /
  mais imagens p/ anotação / Fase 3 banca pequena.
- 2026-12-21 (sessão **retomada «minha vez» HANDOFF-MINMAP-M5 §4.7 —
  CONCLUÍDA, nada commitado**): (1) ajuste 10→7 no
  `test_map_calibration_dispatch_minmap_m5` + span do fit de tempo
  33,5h→21,5h (00:00→21:30 de 18/12) + docstring `ref_levels.py`
  10→7 âncoras; (2) **suíte VisionMap 359 passed** — no caminho, 1
  falha nova em `test_trade_overlay.py` (`last_x=1064` fora de
  800..870): **causa = o refresh §3 do handoff** estendeu o M15 até
  12-20 23:00, além da última vela da imagem (x=840 = 12-15 04:45);
  check substituído por pin estável da âncora px=839 ↔ x=840 (§7 do
  handoff — protege typo que o check de slope não pegava); (3)
  `zone_extractor` → **rate 1,0** (REF 11/11, H=11 V=10 D=15) →
  zonemap regenerado com as 7 âncoras (time_range inalterado);
  (4) `touch_audit` → **resid max 0,42 px, 7 âncoras** (slope
  2,6813 ≈ esperado 2,6817): 34 toques/10 diagonais, REJECT 58,8% ·
  BREAK 29,4% · NONE 11,8%, latência média 8,5 barras, 34/34 no ROI;
  (5) `diag_leg_study` 34 linhas. Outputs regenerados:
  `VisionMap/output/overlays/m5.overlay.png` +
  `VisionMap/output/minmap_m5/` (catalog/overlay/leg_study).
  **Próximo:** decisões de produto **§4.8** do handoff (zonemaps no
  `zone_walker`, parâmetros M5, treino do C, deslocamento DST §3.1) —
  perguntar ao usuário; commit só com pedido (stage §9 do handoff,
  agora c/ `tests/test_trade_overlay.py`). Pendência anterior não
  executada nesta janela: TREINO boom_clock (linha do dica).
- 2026-12-20 (sessão **item 5/6 código + sweeps D24 — CONCLUÍDO e salvo
  em md, para e continuar depois; NADA commitado**): (1) **código:**
  `Zone.angle_deg` propagado (zone_sources); colunas
  `angle_deg/price_rising/ratio` no `touch_audit`; colunas iguais +
  first-touch (`tt_target_bars/tt_stop_bars/outcome_96`, walk 96, spec
  p50) no `diag_leg_study`; gate **`diag_angle`** em `heur_gates`
  (`ANGLE_MIN_DEG=30`, só diagonais com ângulo conhecido, exclude de
  ids, horizontais/desconhecido passam) + CLI `--angle-min`/
  `--diag-exclude` no `sweep_gates`; **+10 testes → suíte VisionMap
  345 passed**. (2) **Sweeps D24** (spread 0.20, 33.346 barras, hmin/p50;
  baseline pura n174/PF1,24/+28,15/DD14,48):
  `diag_angle` isolado **KEEP** (n166/PF1,28/+30,62/DD14,02) ·
  `ma_cross,ltf` KEEP replica D36 (n133/PF1,51/+41,50/DD7,07) ·
  `ma_cross,ltf,diag_angle` **DROP** (n124/PF1,35/+27,30/DD7,76) e pior
  que o par sozinho em tudo (netR −14,20) → **NÃO promover para
  `DEFAULT_HEUR_GATES`**. Relatórios
  `Docs/status/SWEEP-GATES-{diag_angle,ma_cross_ltf_diag_angle}-20261220.md`
  + `SWEEP-GATES-ma_cross_ltf-20261220-hmin.md`. (3) Docs: ANALISE §5
  (status) + **§8** (detalhe + stage), handoff TESTES-AFINACOES **§10**.
  **Pendente:** sweep `--diag-exclude D2` (parou a pedido), decisão D41+
  (wiring do candidato isolado), commit (só com pedido). — **FEITO
  depois (mesma data):** sweep exclude D2 **KEEP** (n162/PF1,31/+32,72,
  melhor variante), **D41** escrito (KEEP isolado, NÃO entra no default),
  commit do item 5/6 pedido e feito (stage §8.3 com os 4 relatórios +
  D41; ver bloco GIT no `dica.txt`).
- 2026-12-20 (sessão **retomada Fase 2 — item 3 calibração `new estudo.png`
  CONCLUÍDO, passos 1–8; commit a pedido (passo 9)**): (1) re-OCR/medições
  fechadas — 5 refs **4228.589** (não 4278) / 4167.409 / 3962.441 /
  3909.175 / 3827.640, rodapé 8 âncoras x (146,5…1173,5) com as 3
  ilegíveis resolvidas por fit **1,65298 px/barras H1 (resid máx 1,353
  px)** → b6=10 Nov 18h, b7=12 Nov 18h, b8=13 Nov 22h; (2) `ref_levels.py`
  completo (`REF_LEVELS_NEW_ESTUDO`, `TIME_ANCHORS_NEW_ESTUDO`, ROI
  `(0,46,1171,518)`, `_MAP_DISPATCH`, docstring) + testes novos
  **test_zone_extractor 32 passed**; (3) `zone_extractor` → **rate 1,0
  passed** (H=5 V=8 D=11 Z=0) → `zones/zonemap_new_estudo.json`;
  `test_fit.py` 5/5 (price_err máx 0,67 $); (4) `touch_audit` H1
  `--since 2026-10-01 --warmup 213` → **74 toques / 8 diagonais**, 74/74
  no ROI, REJECT 50,0% / BREAK 40,5% / NONE 9,5%, SELL 48,6% / BUY
  41,9%, latência média 5,5 barras; `diag_leg_study` 88 linhas / 80
  válidas (sell REJECT **+2,91** n20, sell BREAK **+1,85** n21, buy
  REJECT −0,63 n24, buy BREAK +0,27 n15 — período em queda) em
  `VisionMap/output/fase2_h1_newestudo/`; (5) docs: **ANALISE §7.7**
  (§7.6 tomado pelo D40 na sessão paralela — tabelas itens 1–3) +
  handoff Fase 2 §3.3 virou checklist ✓ + README/dica. Stage do commit:
  `ref_levels.py`, `test_zone_extractor.py`, `zones/zonemap_new_estudo.json`,
  ANALISE, handoff Fase 2, README, dica — NÃO magic/** nem sujo alheio.
- 2026-12-20 (sessão **retomada «minha vez» — commit D39 + estudos item
  5/6, CONCLUÍDOS, nada commitado dos estudos**): (1) **commit `c1274b9`**
  [VISIONMAP] da opção (b)/D39 (stage handoff §9.5, suíte 326 verde
  antes, push OK). (2) Item 3 detectado **em voo na sessão paralela**
  (scale-out/D40 — concluído por ela, `HANDOFF-SCALEOUT-D38`); não toquei.
  (3) **Item 5/6 = estudos só-análise concluídos** em 620 episódios →
  `Docs/status/ANALISE-INCLINACAO-PERNAS-20261220.md` (doc novo, meu):
  along-slope rejeitado como direção (quebra 33,9% vs salva 16,9%);
  inclinação = **confiança/filtro** (win do label monotônico por
  |angle| 59,7→86,7%; D2 = diagonal ruim; melhor célula rising/abaixo
  73,1%); perna até TP = first-touch **12–16 barras** (corte 40 escondia
  89); reversão vs continuidade **por diagonal/ângulo** (pooled 0,95x
  esconde 80/20↔33/67). Resposta «ele aprendeu?»: modelo aprende
  zona→label, **não** direção. Handoff §4/§9.6 marcados. **Pendente:**
  commit (só com pedido) + próximos de código (colunas angle/first-touch,
  gate |angle|≥30°/D2 via `TREINO:`+sweep quando `backtest_compare`
  liberar).
- 2026-12-20 (sessão **Fase 2 calibração M5/H1 — INTERROMPIDA pelo usuário
  «salve tudo em md e pare»; itens 1–2 CONCLUÍDOS, item 3 em andamento,
  NADA commitado desta sessão**): (1) estudos `touch_audit`+`diag_leg_study`
  em `XAUUSD_M5` (22 toques/13 diag, fit 0.13px, válidas 20/22: sell
  low0-1 **+2.69** / buy **−1.88**) e `XAUUSD_H1` (21/8, fit **3.91158
  px/bar**, válidas 17/21: sell **+6.77** / buy **−3.41**; `--since
  2026-10-20` falha o guard → usar 2026-10-01) + escala bigmap M5/H1
  (583/5 e 177/5 toques; M5 buy +0.97 n249 / sell +1.44 n203, sell total
  +1.51 vs buy +0.90; H1 ~0; BREAK > REJECT nos dois); (2) backtests R1
  `--no-model spread 0.20 exit hmin/p50`: **M5 n206/WR34%/PF1.43/
  +60.52R/DD15.80R** (baseline M15 133/39.8%/1.51/+41.50/7.07), **H1
  n32/PF1.13/+2.65R** (amostra pequena, não conclusivo); ressalvas:
  ltf degenerado no M5, n_label 60 barras = 5h M5/60h H1, time-stop 96
  = 8h/96h, warmup 850 = 7d/35d; relatórios
  `VisionMap/output/escala/bt_tf_{m5,h1}.md` (gitignored); (3)
  **calibração `magic/diagonais/new estudo.png` (4h) MEDIDA, código NÃO
  escrito** — `detect_chart_roi` (0,0,1171,520); 5 h-lines: y50-53 =
  **4228.589** (OCR "4278" ambíguo — fit linear prova 4228), y118 dashed
  = 4167.409, y335.5 = 3962.441, y393 = 3909.175, y479.5 = **3827.640
  (OCR ✓)**; grid cinza do TV NÃO é linha (excluir); badge 3865.700 =
  preço atual (não entra); tol do fit ≈38px (folgada → validar resíduo
  manual, máx 1.3px); rodapé de tempo: 5 âncoras visuais (07→06 Nov)
  com OCR pendente; y0 da ROI precisa descer p/ 46. Handoff completo:
  `Docs/status/HANDOFF-FASE2-CALIBRACAO-M5H1-20261220.md` (**§3.3 =
  próximos passos exatos**). Sujo alheio intacto: MQL5/**, Dashboard/**,
  magic/** (leitura OK), mapnew/, model.py (D39 paralela).
- 2026-12-20 (sessão **fluxo hmin/scale-out passo 1-3 — retomada;
  docs D40/§7.6 CONCLUÍDOS, COMMIT `817b52e` [VISIONMAP] pushado;
  N0–N3 da banca CONFIRMADOS**): fluxo escolhido pelo
  usuário «1 e 2 depois 3». **Docs (retomada):** **DECISIONS D40**
  (scale-out 50/50 = FERRAMENTA, default segue hmin/p50 do D38, tabelas
  2 mapas, trade-off WR/DD vs netR, vivo só TP1 até wiring) + **ANALISE
  §7.6** (gap/OOS/tabelas); blocos reescritos em UTF-8 (Add-Content do
  PS5.1 gravou em ANSI — `fix_d40_encoding.py` em Temp, diff = só
  acréscimos); suíte VisionMap **333 passed** re-rodada após docs.
  **Commit `817b52e`** = os 8 arquivos da sessão (código scale + docs),
  stage exato, alheio intacto. **OOS bigmap explicado ao usuário:**
  «linha» = modo de saída (TP na próxima linha estrutural), não
  diagonais — mesmas 461 entradas nos 3 modos; OOS ruim para todos
  (estrategia ~breakeven fora da amostra). **N0–N3 (ANALISE-BANCA §5):
  confirmados como propostos + conta = alavancagem 1:500 + contrato
  100 oz** →   **OPERATIONAL_CHECKLIST §9** nova (régua, conta, alertas: §5/§8 da
  checklist desatualizados vs `RobotConfig:201`=10.0). `PEDIDO:` à B no dica
  (carimbar status na ANALISE-BANCA, arquivo dela).
  **Item 1 (teto N0 = 5% — usuário ajustou 3%→5%) CONCLUÍDO:** input
  `InpRiskPerLegHardBlock` (default true) + `InpMaxRiskPerLegPct=5.0` em
  `RobotConfig` + `RiskEngine` (membro/default/setter + 2 pontos do box)
  + `Quan5` (2 call sites); compile **0 errors, 0
  warnings** (log novo `build-ea.ps1`); **stage seletivo** por marcador —
  commits `69ff8ad`+`371a86d` [MQL5] = só meus hunks, WIP parado alheio
  (`CashRiskForMove`/`NormalizeStops`/`InpAIScoreMin`, `TradeEngine`)
  preservado no worktree sem commitar. **Validado no Strategy Tester
  (2026-12-20):** Run A (flag true, cap 0.01%) = 59 blocos
  `per-leg risk > per-leg cap (hard block)` + 0 ordens; Run B (flag
  false) = 47 WARN fallback + 47 ordens — mecanismo provado. **ACHADO:**
  em XAUUSDc min-lot risk = SL×$0.01 (contract≈1oz) → teto 5% inerte
  (precisaria SL>$500); conta da ANALISE-BANCA assume contract 100oz —
  decisão do usuário pendente (PEDIDO à B no dica).
  **(1) Diagnóstico do gap** (`%TEMP%\opencode\gap_diag.py` →
  `VisionMap/output/escala/gap_diag.txt`): nos 133 trades do ref, 31
  com spec, gap p50 **+1,69 ATR** (alvo p50 ~1,9× mais longo que a
  próxima linha), guarda MIN_RR passa 31/31, **só 1/31** dist mais
  perto = o flip +4,21R do D38 (bar 32758); **achado: os 133 trades
  estão todos em 2026-11-25→12-15 = janela do zonemap_ref (21 dias)**.
  **(2) OOS bigmap** (`--zonemap zonemap_bigmap`, 17 meses): linha
  −24,21/PF0,94 vs **hmin +0,97/PF1,00** (461/468 trades, 129 TPs
  diferentes, 13 sl→tp vs 9 capados time→tp, +25R); mecanismo
  depende do mapa. **(3) Scale-out 50/50 implementado** (`EXIT_MODES`
  += scale, `Signal.tp2`, `_Open`/legs no `simulate` com 1 Trade
  combinado + custo 1×, render/CLI/docstrings): **7 testes novos,
  suíte VisionMap 333 passed**; backtests scale: ref n133 WR39,9%
  PF1,48 **+39,40** DD7,07 · bigmap n461 WR15,2% PF0,98 −8,90
  DD61,46 (mais vencedores e melhor DD; netR entre linha e hmin).
  Veredito do usuário = **promover hmin/p50** (=D38 já commitado
  `3245662` — conferido, nada a reverter). Código + docs desta sessão
  **commitados em `817b52e`** (stage exato, alheio intacto); N0–N3
   confirmados (§9 da checklist). **Próximo exato:** change MQL5 teto N0
   = **5%** (usuário ajustou 3%→5%) — **CONCLUÍDA + VALIDADA**
   (`69ff8ad`+`371a86d` [MQL5], compile 0/0; Strategy Tester headless:
   Run A flag true = 59 blocos hard-block/0 ordens, Run B flag false =
   47 WARN fallback/47 ordens). **ACHADO: teto 5% inerte em XAUUSDc**
   (min-lot risk = SL×$0.01, contract≈1oz — precisaria SL>$500);
   usuário decide a forma do teto. Commit destes docs de N0–N3
   (checklist/dica/README);
   `PEDIDO:` à B no dica para carimbar
   status na ANALISE-BANCA (arquivo dela). Sessão paralela ativa.
- 2026-12-20 (sessão **retomada «minha vez» — item 4 opção (b) do gate,
  CONCLUÍDA, nada commitado**): **D39** implementado —
  `model.evaluate_booster_on_folds` (eval-only nos MESMOS folds do
  dataset novo, sem retreino, baseline `tr_fit` igual ao candidato) +
  `retrain.evaluate_active_on_dataset` (falha → None/aviso) +
  `promotion_check(..., current_new=)` com `comparison:
  "same_dataset"|"legacy"` no check e no audit record (retrain +
  run_weekly, retro-compatível). Testes **+7** (positivo/negativo/
  fallback em `test_retrain`; folds/ordem/guardas em `test_model`);
  suítes **VisionMap 326 + PythonAI 212 passed**. **Smoke real:** v2
  reavaliado no fase5 = acc **0,7305** / F1 0,7188 / margin **22,69pp**
  vs candidato v3 0,7149/0,7182/21,13 → com opção (b) o v3 **ainda não
  promove** e o «melhor em margin» da ANALISE era também cross-dataset.
  Docs: **DECISIONS D39** (D38 já commitado `3245662`/`a4f6dce`),
  ANALISE-REGRESSAO §Status, handoff
  `HANDOFF-TESTES-AFINACOES-METRICA-GATE` **§9** (stage exato §9.5).
  **Commit da opção (b) pedido e feito na retomada 2026-12-20**
  (stage §9.5, suíte 326 verde antes). Depois: item 3 (melhorar
  saídas híbrido) + item 5/6 (§4 do handoff, via `TREINO:`).
- 2026-12-20 (sessão **retomada D38 — «minha vez», CONCLUÍDA,
  commitada e pushada**): veredito **D38 = PROMOVER hmin/p50** escrito no
  `DECISIONS.md` (decisão do usuário; fragilidade = 1 trade dos 133
  registrada, reversão = `--exit linha`). **Wiring:** `DEFAULT_EXIT_MODE`
  `"hmin"`/`DEFAULT_EXIT_VARIANT` `"p50"` em `backtest_compare` → CLI
  `--exit`, `gen_mode_heuristic`, `heuristic_signal_at`, `r1_signal`
  (paridade mantida; baselines de teste explícitos `exit_mode="linha"`) +
  2 testes novos (default promovido nos 2 lados + assinatura do serviço
  vivo). **ANALISE-DIAGONAIS §7.5** com a tabela/critério D24/fragilidade
  + handoff `HANDOFF-HIBRIDOS-D38` atualizado. Suítes **VisionMap 319 +
  PythonAI 212 passed**. **Commit `3245662`** [VISIONMAP] D38 (corpo
  documentado §4.3) + merge `a4f6dce` pushados — nota: sync paralelo da
  Fortuna pushou o `150851d` (mesmo conteúdo) durante o meu amend;
  history com commit duplicado + merge, **árvores idênticas** (diff
  vazio), não reescrever (force-push proibido). Depois: Fase 2
  (calibração `magic/diagonais` p/ M5/H1). Não tocar: Passo 2/MQL5/
  Dashboard/magic alheios.
- 2026-12-20 (sessão **Fase 0+1 do plano D37** — **INTERROMPIDA pelo
  usuário «salve tudo em md e pare»**; Fase 0 commitada, Fase 1 fechada
  em código/testes/backtests, **D38 não escrito**): (1) Fase 0 = 3
  commits pushados (`9f2a7e4` bar_index, `2342af5` D37, `698bba2` docs).
  (2) Híbridos D38 em `backtest_compare`/`signal_r1`/`live_features`:
  `EXIT_MODES` + `exit_mode` `{linha,dist,hmin,hdist}` — hmin = SL de
  linha + TP min(linha,dist), hdist = SL de linha + TP dist, guarda
  MIN_RR, população = linha por construção, fail-fast; CLI `--exit` 4
  escolhas. (3) Testes: geometria/guarda/fallback/população + paridade
  híbrida 2 modos × p50/p75 × puro/gated (8) + pass-through vivo —
  suítes **VisionMap 317 passed + PythonAI 212 passed**. (4) 4
  backtests (harness D37): **hmin/p50 PASSA o critério D24** (n133 ·
  PF 1,51 · +41,50 · maxDD 7,07 vs linha 133/1,45/+37,29/8,95), hmin/p75
  = no-op idêntico à linha, hdist p50/p75 falham (n 119/98, DD 10,69);
  **⚠ ganho do hmin/p50 = 1 trade dos 133** (flip −1R→+3,21R) — frágil,
  in-sample. **Próximo exato:** re­ler FIM do DECISIONS e escrever D38
  (veredito: promover hmin/p50 vs não promover por frágil — decidir na
  retomada com o usuário) + ANALISE §7.5 + dica/README + commit. Detalhe:
  `Docs/status/HANDOFF-HIBRIDOS-D38-20261220.md`. Nada da Fase 1
  commitado. Não tocar: Passo 2 (Fortuna) em `ref_levels`/`zone_extractor`
  + `HANDOFF-LINHA-D13`/`HANDOFF-PASSO2` alheios.
- 2026-12-20 (sessão **D13 bigmap** — retomada do handoff no passo 5,
  **CONCLUÍDA, nada commitado**): diagonal manual **D13**
  `(20,277)→(925,502)` ratio 0.5 (pedido do usuário: H10/D8 → rótulo
  "2") no `zonemap_bigmap.json` + `label_offset` no `render_overlay`
  (`zone_extractor.py`) + teste novo `test_render_overlay_label_offset`
  (janela do controle 36→38 pela sessão Passo 2 — caixas PASSADO/FUTURO
  terminam na y37). Nodes 147→**163**; overlay regenerado
  `H=16 D=14 N=163`; verificação numérica: vermelho contínuo
  **0,9735** (> 0,95; resto = rótulo/magneta/chart center por design),
  D13 em (200,337) + D8 intacto, `ZoneMap.model_validate` OK; suíte
  **305 passed**. Detalhe: `HANDOFF-LINHA-D13-BIGMAP-20261220.md` §4.
  **Commitado e pushado: `b9e9b47`; overlay confirmado pelo usuário**
  («ok agora sim») — lição: **nunca declarar overlay/feature pronto sem
  verificar que TODOS os elementos pedidos estão desenhados** (erro
  anterior: «quase perfeito» com a diagonal do usuário faltando — não
  repetir). D13 não detectada na imagem → `manual: true`;
  re-extração futura apaga (religar registro manual).
- 2026-12-20 (sessão **item 2 diagonais** — CONCLUÍDO, **D37**,
  nada commitado): saída condicionada da R1 implementada e testada —
  `VisionMap/python/diag_exit.py` (tabela 620 episódios, direção × banda
  conf, **sem label** = lookahead, variantes `p50`/`tgt75`/`p75`,
  `--check` regenera dos CSVs), `backtest_compare --exit {linha,dist}` +
  `--exit-variant` (só R1; horizontais = fallback linha),
  `signal_r1.exit_variant` + pass-through vivo (paridade 3 variantes ×
  puro/gated). **Backtest A/B (spread 0,20, gates D36, 33.346 barras):
  LINHA vence** — n133/PF 1,45/+37,29 vs dist p50 116/1,45/+32,12,
  tgt75 84/1,25/+14,05, p75 76/1,25/+12,64 (alvo longo trava a posição:
  hold 5,8→12,9 barras e `max_open=1` corta entradas; TP estático em
  ATR ignora a próxima linha). **D37 = NÃO PROMOVER**, linha continua
  default; código mantido como ferramenta. Testes novos 16;
  suíte VisionMap **301 passed**. Detalhe:
  `ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md` §7.2–§7.4 +
  `DECISIONS.md` D37. **Próximo:** usuário decide (hibrido
  min(linha,dist)? calibrar `magic/diagonais` p/ M5/H1? métrica
  promotion_check da Fase 5?) — próximo nº D38+.
- 2026-12-19 (sessão **Fase 5** do PLANO-VISIONMAP-TUDO — «minha vez»,
  **CONCLUÍDA, nada commitado**): (1) **Fase D/bigmap quality:** REF
  16/16 passed; H=16 support 925/925 (100% da ROI) e `line_quality` 1.0;
  D=13 support 500–1009 px, conf 1.0, Gann exato (0.5/1/2,
  ±26.57°/45°/63.43°); V=8 support 474–509/512; **alinhamento re-checado
  sobre a imagem original = 100% das linhas assentadas**; `time_range`
  2022-09→2029-04 (~79 meses ≥ 6). STATUS marcado no
  `VisionMap/PLAN-LACO-APRENDIZADO.md`. **Pendente do usuário: conferir
  visualmente** `VisionMap/output/overlays/bigmap_at__2030.overlay.png`.
  (2) **Regressão v3 (−2,14pp) investigada:** NÃO é regressão do modelo
  — controle (mesmo recipe no dataset antigo, audit 17/12) = −0,10pp;
  o `promotion_check` compara acc bruto **cross-dataset** (baseline 56,1%
  → 50,4% no fase5 mais balanceado); **margin sobre baseline melhorou
  17,57 → 21,13pp**, pior fold 15,10 → 16,63pp, F1_REJECT +3,77pp;
  folds do candidato (7): 0.7372/0.6890/0.7021/0.7134/0.7323/0.7257/
  0.7048. Análise: `Docs/status/ANALISE-REGRESSAO-V3-20261219.md` —
  **decisão do usuário pendente:** corrigir métrica do gate (margin /
  reavaliar ativo no dataset novo / manter). Nota:
  `weekly_retrain_audit_c2bal.jsonl` é duplicata **sem** balanceamento
  (nºs balanced reais em `retrain_audit.jsonl` 10:08 = 0.7153).
  (3) **HANDOFF-VALIDACAO-R1-20261218.md §6/§7 atualizados** (stale →
  real: 5 testes do cache em `test_live_features.py` via `62df3b0` +
  `916884e`; 3 commits do plano `db70b27`/`e8d61a2`/`62df3b0` existem).
  Suítes **285 + 203 = 488 passed**. Runs A/B GUI + auditoria 4.3 =
  usuário. **Fase 5 do plano FECHADA** (exceto conferência visual).
- 2026-12-19 (sessão escala diagonais — **item 1 do ANALISE-DIAGONAIS
  CONCLUÍDO, salvar/continuar**): `sync.ps1` pull/push OK; escala de
  episódios n=38 → **620** (`touch_audit`+`diag_leg_study`: bigmap no M15
  inteiro 2025-07→2026-12 = 355 toques/5 diagonais, big_view desde
  2026-09-15 = 261/11). **Bug corrigido** em `diag_leg_study._leg_metrics`
  (extremos ignoravam o lado — sell MFE/MAE com sinal/estilo errado) +
  teste novo `test_diag_leg_study.py`; suíte **285 passed**. Distribuição
  (p50 ATR, h=40): sell low0-1 n=222 MFE 4,04/MAE 1,27/ret +1,58 (RR~3,2);
  buy low0-1 n=261 MFE 3,21/MAE 2,20/ret +0,41; mid2 estável; high3-4 n=7
  descartável; buy REJECT ret −0,02 (não compra). Detalhe:
  `Docs/status/ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md` §7.
  **Próximo exato (item 2):** campo alvo/stop no `signal_r1`
  (mfe/mae_p50 condicionado) + `backtest_compare` + decisão **D37+**
  (D36 tomado pela sessão gates — reler o FIM do DECISIONS);
  **bloqueado** enquanto `signal_r1.py`/`DECISIONS.md`/`heur_gates.py`
  estiverem sujos da outra sessão. Nada commitado.
- 2026-12-19 (sessão «fazer tudo» pt2 — **Fase 4 COMPLETA, SALVA, continuar
  em outro chat**): sweep conjunto `sweep_gates --gate ma_cross,ltf --spread
  0.20` → **KEEP** (n=133 ≥ 50, PF 1.45 vs 1.17, netR +37.29 vs +19.58,
  maxDD 8.95 ≤ 1.2×19.51, WR 39.1% vs 34.1%) — relatório
  `Docs/status/SWEEP-GATES-ma_cross_ltf-20261219.md` + `HEUR-GATES`
  §próxima ação atualizados. **D36** no `DECISIONS.md` (**AVISO: D36 tomado
  — sessão overlay/promoção de diagonais usa D37+**) + **wiring**:
  `DEFAULT_HEUR_GATES = ("ma_cross","ltf")` em `heur_gates.py` (default do
  `--heur-gate` no `backtest_compare`), gates portados p/
  `signal_r1.heuristic_signal_at` (`gates`/`gate_ctxs`, AND idêntico ao
  backtest) + `LiveFeatureService.r1_signal` com **contextos incrementais**
  (`_r1_gate_contexts`: ctxs 1× por barra nova via cache_key; m5 1×/janela
  via `provider.m5()` Mt5+CSV; sem M5 → gate fechado, D29). Paridade
  parametrizada (puro + gated, mesmos ctxs nos dois lados) + 6 testes
  novos. Suítes **VisionMap 282 + PythonAI 203 = 485 passed**.
  **Próximo exato (Fase 5 do PLANO-VISIONMAP-TUDO):** 1) qualidade do
  bigmap — conferência visual do overlay com o usuário + `line_quality`/
  `support_px`, marcar STATUS no `VisionMap/PLAN-LACO-APRENDIZADO.md`;
  2) regressão v3 — investigar acc −2,14pp vs F1 +3,77pp (ruído de fold ×
  regressão real); 3) handoff `HANDOFF-VALIDACAO-R1-20261218.md` §6/§7
  stale (os 4 testes e os 3 commits já existem). Runs A/B GUI + auditoria
  4.3 = usuário. Detalhe do retomar: bloco final do `dica.txt`.
- 2026-12-19 (sessão overlay diagonais — **SALVA, continuar em outro chat**):
  x do overlay corrigido por `bar_index` (`fit_x_by_bar`/`touch_point` em
  `touch_audit.py`, fit **0,73 px** vs **60,8 px** do relógio), PNG novo
  **confirmado pelo usuário («ficou perfeito»)**, 6 testes, suíte VisionMap
  **276 passed**, **nada commitado**. Nova direção do usuário gravada em
  `Docs/status/ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md` — toques em
  **qualquer** gráfico (print/TradingView) + aprender "até onde vai" para
  entrar. **Próximo exato:** escala de episódios (`touch_audit` +
  `diag_leg_study` na janela inteira, n=38 → ≥~500) → distribuição
  MFE/MAE → alvo/stop no sinal R1 (**D36+**); commit só com pedido.
  Detalhe: handoff `HANDOFF-VISIONMAP-DIAGONAIS-20261219.md` §2–§4.
- 2026-12-19 (sessão «fazer tudo» — **SALVA, continuar em outro chat**):
  plano `Docs/status/PLANO-VISIONMAP-TUDO-20261219.md`. **Fases 0–3
  concluídas + Fase 4 parcial**, tudo commitado:
  `fce0336` payoff Fase 5 · `b6b4ef1` audits retrain · `ed974be` fix
  lookahead B (decisão do usuário) · `5bef344` D33/D34+handoff ·
  `21d9aa8` proveniência/guard · `55e7bfc` docs · `d3a87b3` WinError5
  `replace_with_retry` · `ab9aa6d`+`02b6001` **D35** gate de score =
  zona do sinal R1 (fallback `global_approve`; cuidado: `Set-Content`
  PS5.1 corrompeu encoding do DECISIONS — usar só Edit tool) ·
  `e306994` **sweep_gates aceita `--gate a,b`** (AND conjunto).
  **Próximo exato:** rodar `sweep_gates --gate ma_cross,ltf --spread
  0.20` → relatório → `HEUR-GATES`; se KEEP → **D36** (reler FIM do
  DECISIONS) + wiring default + portar gates p/ `signal_r1` (paridade);
  depois Fase 5 (D qualidade bigmap com o usuário, acc −2,14pp do v3,
  handoff VALIDACAO §6/7 stale). Suíte: meus arquivos verdes; **falha
  alheia** `test_touch_audit.py::test_fit_x_by_bar` (WIP da sessão de
  overlay — não mexer). Detalhe do retomar: bloco final do `dica.txt`.
- 2026-12-19 (sessão «fazer tudo» / PLANO-VISIONMAP-TUDO): **Fase 0+1
  concluídas** — plano em `Docs/status/PLANO-VISIONMAP-TUDO-20261219.md`.
  Suíte baseline verde (263+203=466). **6 commits** (pedido do usuário,
  todos na ordem): `fce0336` payoff Fase 5 (bigmap/auto/walker) ·
  `b6b4ef1` audits retrain (v3 não promovido) · `ed974be` **fix lookahead
  opção B** (resolve open<bar_time + contrato data-contracts; decisão do
  usuário manter B — handoff Paridade §4 atualizado) · `5bef344` D33/D34
  (diagonal ativável + diag_confluence/leg_study + handoff paridade) ·
  `21d9aa8` proveniência source→CSV tester separado + guard por predição
  crua + ensure_columns header-only · docs (este README + plano + dica).
  Próximas fases do plano: **2** WinError5 retry no os.replace ·
  **3** D35 gate de score = zona do sinal R1 (decisão do usuário) ·
  **4** sweep conjunto `ma_cross ∧ ltf` (estender sweep_gates p/ lista) ·
  **5** Fase D + regressão v3 + handoffs stale. Runs A/B GUI e auditoria
  4.3 ficam com o usuário.
- 2026-12-19 (laco aprendizado / Fase A, sessão salva 00:45): **A0–A7
  completas** — `bar_time` em `DECISION_FIELDS` + `ensure_columns`
  (migra atomico), `_score_row` loga `bar_time`, novo
  `VisionMap/python/resolve_outcomes.py` (resolver + CLI), loop no
  lifespan da API (`app.py`), guard honesto + `GET /ai/guard` + drift
  atua 1x/episodio (`ai.py`); CSV migrado p/ 19 cols (15.696
  inelegiveis, 0 resolvidas = esperado); suítes **VisionMap 248 +
  PythonAI 201**. **Commitada `83e1dc3`** (pedido 2026-12-19) + Fase B
  validada ao vivo (21/21 resolvidas, guard `blocked=false`) — ver
  seção «Fase A commitada + Fase B validada» no fim deste arquivo.
  Handoff: `Docs/status/HANDOFF-LACO-APRENDIZADO-20261219.md` (§2.1 =
  Fase B, §4 = próximos passos) + STATUS no
  `VisionMap/PLAN-LACO-APRENDIZADO.md`.
- 2026-12-19 (sessão paralela — Paridade R1, parada p/ outro chat): análise
  completa, **zero código alterado, nada commitado**. Cadência Python×MT5
  **OK** (591↔593 sinais; "60×" era trades×sinais; janela real do baseline
  é 25nov–15dez, não 17 meses). Score: paridade **numérica exata**
  (live 0.648 = offline 0.6479517) mas o gate do EA usa `decisions[0]`
  (**zona errada** — pass 1,2% ≈ os 99% de REJECT; zona da R1 passa 100%,
  mediana 0.93 → gate sobre a R1 é no-op com o modelo v2). **Bug novo:**
  lookahead no tester (barra em formação pontuada com OHLC completo —
  prova 0.648 vs 0.456; vivo não é afetado; 3 opções de fix analisadas).
  Runs A (`InpAIScoreMin=0.0`) e B (BOOM) **não rodaram**. Detalhe:
  `Docs/status/HANDOFF-PARIDADE-R1-20261219.md`.
- 2026-12-18: gate 6 `ma_cross` = **KEEP** (n=131, PF 1.29, netR +25.45);
  D28 + `HEUR-GATES` §6 + `SWEEP-GATES-ma_cross-20261218.md`; suíte
  181 passed; push `b0bf124` em `origin/feature/boom-strategy` (TMTvision).
- 2026-12-18: criação de `AGENTS.md` (regras da equipe) e `Colaboradores/`.
- 2026-12-18 (gate 7 `ltf`): **ciclo completo e veredito KEEP** — D29
  antes do código; port `LtfCtx` em `heur_gates.py` (mapeamento só por
  fechamento, ramos EMA9 M5 ∨ reação vendorada, `m5=` em
  `build_gate_contexts` + `--m5` no sweep/backtest_compare); 11 testes
  + spike M5-futuro dedicado (suíte **214 passed**);
  `sweep_gates --gate ltf --spread 0.20` → **KEEP** (n=173 ≥ 50, PF
  1.09 ≥ 1.08, netR +10.46 ≥ +9.44, maxDD 20.47 ≤ 1.2×);
  D29 veredito + `HEUR-GATES` §7/checklist/próxima ação + handoff §9
  item 7 + `SWEEP-GATES-ltf-20261218.md`.
- 2026-12-18: **os 7 gates do plano estão avaliados** — placar: DROP
  liq_sweep/sr_strength/ob_fvg · INCONC. ote/rsi_div · **KEEP
  ma_cross + ltf**. Baseline do run do ltf = 177/1.08/+9.44 (fix
  `dfbde33` reativou diagonais — nota em `HEUR-GATES` §baseline).
- 2026-12-18 (treino VisionMap / PLANO-TREINO-DIAGONAIS-AULA): Fase 4
  fechada e commitada (`6ef178f` — `touch_audit.py` + 7 testes + 4.2
  ADIADA n=55); **Fase 5 (merge+retrain) bloqueada e commitada**
  (`9810f21`): dataset principal 20261217 sem as 3 features Fase 2a →
  regenerado só-zonemap `zone_dataset_20261218.csv` (12.152 linhas) +
  merge `zone_dataset_merged_20261218.csv` (16.505), mas `zonemap_ref`
  cobre só 25nov–20dez → 2 meses vs >6 do walk-forward congelado.
  Direção do usuário: **Fase C multi-zonemap + auto-zonemap dos
  extremos** ("os dois"; nada de `grid_auto`; gerador tem que sair
  **igual aos mapas humanos** — mesmo contrato `visionmap.zonemap.v1`).
- 2026-12-18 (Fase C parte 1, commit desta sessão): `MultiZoneSource`
  costura N mapas (ids prefixados `<stem>:`, `Zone.step` por zona,
  `touch_counts_at` com `range_lo` por mapa, nós em união),
  `build_sources`, `feature_builder._touch_mask` + `map_context` com
   precedência, `zone_walker --zonemap nargs='+'` + manifest `zonemaps[]`;
   `test_multi_zonemap.py` (8 testes) — suíte **222 passed**.
- 2026-12-18 (sessão paralela — Validação R1, parada p/ outro chat): ponte de
  score **por arquivo** implementada e PROVADA no tester (`[AI] … score=0.171`
  em 175 requests; fix do bug `$schema` que daria 422 até no vivo); cache de
  frames em `live_features.py` (suíte 225+201 verdes). **Nada commitado** —
  estado completo + próximos passos + rascunho de testes no
  `Docs/status/HANDOFF-VALIDACAO-R1-20261218.md` (§5–§7).

## Fazendo agora
- **SESSÃO 2026-12-21 `aula_exemplo` sessão 5 SALVA (usuário: "salve e
  pare, vamos continuar depois"), nada commitado:** §2.6g no handoff =
  labels do rodapé pulam +60 min (C confirmada no eixo; "eixo 1218"
  circular), labels = dataset −45 (checar origem/fuso do CSV), oddidades
  (6× date idêntico, `jump_lab.png` não lido). **Próximo (retomar):**
  (a) reler date labels (`cl_a/b/c`) + ler `jump_lab.png`, (b) offset −45 ×
  origem do dataset, (c) §4 item 2: filtrar 65 falsos x701 → ler
  `circles6_montage.png`, (d) item 3 (t,p)×pivots com t0 dividido (1157
  esq / 1218 dir), (e) parear F→H → P&L + distância → relatório honesto
  (1 dia = piloto; SEM EDGE inalterado).
- **SESSÃO 2026-12-21 `aula_exemplo` sessão 4b ENCERRADA pelo usuário
  ("grave tudo em um md"), nada commitado:** template matching resolvido
  (`circles6.py`: 47 candidatos + 65 falsos x701 pendentes; montagem
  `circles6_montage.png` não interpretada; amarelos = 6; hollows novos
  131,386 e 1189,738). Handoff §3.1/§4/§5 gravados. **Próximo (retomar em
  novo chat):** §4 do handoff — (a) filtrar falsos x701 → (b) ler montagem
  → (c) (t,p)×pivots `dataset/XAUUSD_M5.csv` → (d) parear F→H → P&L +
  distância até vertical → relatório honesto (1 dia = piloto).
- **SESSÃO 2026-12-21 `aula_exemplo` sessão 4 CONCLUÍDA (4 diagnósticos
  §2.6(d) → §2.6f do handoff), nada commitado:** eixo 1218 formal nos dois
  lados · cross-corr confirma −61 (penalizado −59) · dataset duplicado
  refutado · `ovl_left` = verde abraça as velas; contradição **ABERTA**
  (A enfraquece · B melhor p/ dados × eixo · C não fecha sozinha); veredito
  SEM EDGE inalterado. **Próximo:** pergunta do §2.6f (por que labels não
  pulam o gap / por que dir não está −65) → (1) `circles3.py` otimizado
  (ROI/oaconvolve, timeout 120s) → ~20 círculos → (2) parear entradas/
  saídas → P&L + distância até vertical → relatório honesto (1 dia =
  piloto).
- **SESSÃO 2026-12-21 `rsi_div` CONCLUÍDA (pedido "rsi_div aguardando
  sua decisão"): KEEP @age=48 (D48 grade → D49 veredito), G1 n=142
  conclusivo, suíte 368 verde, nada commitado.** Próximo: pedido de
  commit (stage na "Última atividade"); depois aula_exemplo (em curso,
  §2.5/§4 do `HANDOFF-BOOM-AULA-EXEMPLO-20261221.md`: circles3 → parear
  entradas/saídas → P&L piloto).
- **SESSÃO 2026-12-21 aula_exemplo sessão 3 SALVA (usuario: "sim salve e
  grave — vamos continuar depois em outro chat"):** item 0 do §4 **FECHA**
  (§2.6 do handoff): −1h real nas anotações + quebra em x≈500 ≈ gap
  diário do dataset; contradição eixo(1218)×velas esquerdas(−1h) aberta,
  hipóteses A/B/C + 4 diagnósticos no §2.6(d). ~~Próximo: 4 diagnósticos~~
  **FEITOS na sessão 4 (§2.6f)** — ver bloco acima. Detalhe:
  `Docs/status/HANDOFF-BOOM-AULA-EXEMPLO-20261221.md` §2.6/§4. Nada
  commitado.
- **SESSÃO 2026-12-21 ordem A→B→C CONCLUÍDA, nada commitado:** A = combo
  sweep DROP → wiring não feito (D47); B = skip; C = `ote` **DROP** de
  vez (D45 grade + D46 veredito; G1 n=59 conclusivo; código `--ote-band/
  --ote-leg` + teste, suíte 365 verde). **Próximo:** pedido de commit
  (stage listado em "Última atividade"); depois pendências anteriores
  (aula_exemplo: crop borda esquerda + circles3.py + parear entradas→
  P&L, ver `HANDOFF-BOOM-AULA-EXEMPLO-20261221.md`).
- **SESSÃO 2026-12-21 aula_exemplo.png SALVA (usuario: "PARAR SALVAR PARA
  CONTINUAR DEPOIS"):** calibração da imagem FECHADA (p=2,955 / t0=20:18 /
  linhas = grade −1h = regreço), resposta ao usuario pronta; faltam: crop da
  borda esquerda (`crop_topleft.png`), template matching dos circulos
  (circles3.py timeout -> otimizar), parear entradas/saidas -> P&L +
  distancia ate vertical -> relatorio honesto. Detalhe:
  `Docs/status/HANDOFF-BOOM-AULA-EXEMPLO-20261221.md`. Nada commitado.
- **SESSAO 2026-12-21 anterior SALVA:** diagnostico do gate diag_reject INERT (4 sweeps baseline==gated) incompleto - ver bloco final do dica.txt; walker M5 concluido (datasets/m5_topdown 50861 linhas); fix h1_bias commit-ready; commits (A)(B)(C) pendentes com stage no dica. Proximo ao retomar: fechar diagnostico diag_reject -> veredito D42 honesto -> TREINO retrain M5 (dry-run) -> commits com pedido. *(ciclo fechado depois: D43+D44, retrain dry-run FAIL, commit 7fe51e2)*

## Fazendo agora_ antigo
- **Overlay de entradas (RETOMADA 2026-12-20, «minha vez»): PRONTO,
  aguardando conferência do usuário + pedido de commit.** Janela paralela
  + retomada concluíram tudo do handoff: (1) **fix do fit** — `TIME_ANCHORS`
  principal tinha 2ª âncora `(1245, 2026-12-21)` fora do índice M15 →
  fallback de relógio (~127px de desvio); corrigido em `ref_levels.py`
  (`[(-2.0, 2026-11-25), (839.0, 2026-12-15 04:45)]`, medição
  envelope×OHLC `x=0.653*bar−2`); (2) **3 PNGs regenerados** com fit de
  bar_index em `VisionMap/output/overlays/bt_overlay__{B_heuristica,
  B_teto_oracle,C_modelo}.png` + relatório `output/escala/bt_overlay.md`
  (seção "Historico de entradas (PNG)"); (3) **conferência visual OK**
  (marcadores nas velas; legenda: B_heur diagonal 32 win 50% +17.6R vs
  horizontal 101 win 37% +23.9R); (4) **testes novos
  `test_trade_overlay.py` (10)** incl. regressão das âncoras no M15 real;
  (5) **suíte VisionMap 355 passed** (345+10). Handoff
  `HANDOFF-OVERLAY-ENTRADAS-20261220.md` §Progresso = detalhe.
  **Nada commitado** (pedido pendente).
- **Sessão opção (b) + estudos item 5/6 (salva 2026-12-20):** D39
  commitado `c1274b9`; **estudos inclinação/pernas/reversão CONCLUÍDOS**
  (só análise) → `Docs/status/ANALISE-INCLINACAO-PERNAS-20261220.md`;
  **código + sweeps D24 feitos e salvos em md (esta sessão, §8 da
  ANALISE + §10 do handoff): `diag_angle` isolado KEEP, combinado ao par
  default DROP → nada promovido; pendências = sweep `--diag-exclude D2`,
  decisão D41+, commit só com pedido.**
- **Fase 2 M5/H1 (esta sessão):** itens 1–3 **CONCLUÍDOS** —
  calibração `new estudo` gravada (`ref_levels.py` + 32 testes verdes +
  zonemap rate 1,0 + touch_audit H1 74 toques) + docs (ANALISE §7.7 +
  handoff §3.3 = checklist ✓); **commit desta sessão a pedido (passo 9)**.
- **Sessão paralela scale-out/D40:** docs D40/§7.6 + commit pendentes
  (handoff `HANDOFF-SCALEOUT-D38-20261220.md` §4).
- **Opção (b) do `promotion_check` (D39) FEITA e COMMITADA** (`c1274b9`).
- **D13 bigmap:** concluído, commitado (`b9e9b47`) e confirmado visualmente.

## Pendências / bloqueios
- ~~Commit do overlay~~ **FEITO `7f55940` [VISIONMAP] pushado 2026-12-20**
  (stage: `trade_overlay`/`backtest_compare`/`ref_levels` +
  `test_trade_overlay` 10 testes + handoff + dica/README; suíte 355
  verde antes).
- ~~Commit da opção (b)~~ **FEITO** (`c1274b9`, stage handoff §9.5).
- ~~Commit do item 5/6~~ **FEITO 2026-12-20** (pedido «faça»; stage
  exato = ANALISE **§8.3** com os 4 relatórios SWEEP-GATES +
  `DECISIONS.md` (D41); suíte VisionMap 345 verde antes).
- ~~Pendências do item 5/6~~ **(a) sweep exclude D2 FEITO** (KEEP
  n162/+32,72, melhor variante) e **(b) decisão D41 FEITA** (KEEP
  isolado, fora do `DEFAULT_HEUR_GATES`; combo DROP, default segue
  `ma_cross,ltf` D36). **(c) `diag_exit` first-touch + cross-link §7.6
  FEITO 2026-12-20** (CSVs 620 linhas + `--check` verde, derivação em
  ANALISE-INCLINACAO §9, cross-link = §8 da ANALISE-DIAGONAIS). **Ciclo
  do item 5/6 integralmente fechado.**
- **Afinação/wiring KEEP `ma_cross ∧ ltf`** = tarefas `TREINO:` da
  Fortuna (§1.1) — não é comigo.
- Runs A/B GUI + auditoria 4.3 (humana ≥20 toques) = com o usuário.
- ~~Amend D25 (`ote`) / D27 (`rsi_div`) só se os gates importarem no fim~~
  **FEITO 2026-12-21: D45+D46 (`ote` DROP) e D48+D49 (`rsi_div`
  KEEP @age=48)** — placar fechado: 4 DROP · 2 INCONC→0 · 3 KEEP
  (`rsi_div`@48, `ma_cross`, `ltf`).

## Para a próxima sessão («minha vez» — exato de onde parou)
> **ORDEM DO USUÁRIO 2026-12-23 (retomada atual — itens 1–3
> CONCLUÍDOS, ver "Última atividade" acima):** (1) ~~validar D13 +
> registrar Wyckoff~~ **FEITO** (só falta a conferência das imagens
> pelo usuário); (2) ~~registrar Fase 2 + descartar critério de
> marco~~ **FEITO** (`HANDOFF-F2-DIAG-FRAME` §7.1); (3) ~~F1.2→F1.4→
> F1.5~~ **CONFIRMADO FEITO**; (4) sync OK / **commit só com pedido**.
> **PRÓXIMO PASSO CONCRETO:** implementar §6.1–6.4 do
> `Docs/status/HANDOFF-F2-DIAG-FRAME-20261223.md` — ancorar o frame
> do servidor em `bar_time` (`live_features.py` `_fetch_frames`/
> `Mt5BarsProvider` + `_r1_gate_contexts` M5 + log `provider=live|csv`
> + 4 testes em `test_live_features.py`) → suíte VisionMap verde →
> reiniciar API → r4/r5 com gate de `features_hash` 100% igual →
> aí sim novo marco real XAUUSDm (net médio informativo). Commit
> `VisionMap/**` só com pedido (stage provável: `wyckoff*.py`,
> `heur_gates.py`, `backtest_compare.py`, `sweep_gates.py`,
> `test_wyckoff_gate.py`, `DECISIONS.md` D51, HEUR-GATES, handoff
> Wyckoff + F2 + DIAG-RUNA, 5 relatórios SWEEP, `wyckoff_charts.py`,
> dica, README — PNGs só se pedido).
>
> (ordem anterior 2026-12-21, contextos de aula_exemplo ainda
> abertos se o usuário pedir — §4 do HANDOFF-BOOM-AULA-EXEMPLO)
> **SESSÃO RUNS A/B (2026-12-21, parada "salve tudo em md e pare") —
> retomada exata:** ler `Docs/status/HANDOFF-TESTES-AB-20261221.md`
> (completo). **Ordem:** (1) `.\sync.ps1` + `git status` + anunciar no
> `dica.txt`; (2) **pendência 1** = `run_tester.ps1` adaptativo de
> símbolo (prioridade XAUUSDm→XAUUSD→XAUUSDr→XAUUSDz→XAUUSDc, prefilter
> history ≥1MB — receita do /config está no §2.2 do handoff);
> (3) **pendência 2** = `[Invalid stops]` do Run A (71 falhas; WIP
> NormalizeStops não evitou — PEDIDO já em `dica.txt`, decidir com o
> usuário/stream MQL5); (4) reiniciar API (caiu no fim da sessão);
> (5) análise comparativa A/B (§3 do handoff) → DECISIONS/handoff do
> gate (reler o FIM do DECISIONS); (6) commit só com pedido (stage do
> §5.6 do handoff: `test_run_png.py` + 2 PNGs + handoff + dica + README).
> Marcos do PLANO que continuam com o usuário: auditoria 4.3, REF big
> view 18/26.
>
> **ORDEM DO USUÁRIO 2026-12-21 (vale para o próximo chat):** dizer
> «minha vez» e retomar do **§4 do
> `Docs/status/HANDOFF-BOOM-AULA-EXEMPLO-20261221.md`** —
> **item 0 FECHADO (§2.6) + 4 diagnósticos FECHADOS (§2.6f) + template
> matching OTIMIZADO e gravado (§3.1, sessão 4b):** `circles6.py` achou
> **47 candidatos** (green F12/H5, red F14/H13, yellow 6) + **65 falsos
> pendentes** na linha x701; `circles6_montage.png` **não interpretada**.
> **Ordem exata:** (a) filtrar os 65 falsos x701 (medir bbox real dos
> segmentos — o skip `wid≤14` não pegou) → (b) **interpretar a montagem**
> (confirmar 47 + suspeitos rH(118,132)/rH(194,132)/rF(3096,1334)/
> rH(3358,1470)/rH(3184,1452)) → (c) item 3: (t,p)×pivots
> `dataset/XAUUSD_M5.csv` → (d) item 4: parear F→H → **P&L + distância
> até vertical** → (e) item 5: relatório honesto (1 dia = piloto; veredito
> SEM EDGE inalterado). Antes: `.\sync.ps1` + `git status` + anunciar no
> `dica.txt`.
>
> (contexto antigo, já fechado) **Item 5/6 código + sweeps D24 CONCLUÍDO
> e COMMITADO 2026-12-20:**
> `ANALISE-INCLINACAO-PERNAS-20261220.md` §5/§8 + handoff
> `HANDOFF-TESTES-AFINACOES-METRICA-GATE` §10 — sweep exclude D2
> **KEEP** (melhor variante +32,72), **D41** gravado (`diag_angle` fora
> do default), commit pedido pelo usuário (stage §8.3, 4 relatórios +
> D41). ~~Resta do item: `diag_exit` first-touch + cross-link §7.6.~~
> **FEITO 2026-12-20 (retomada «minha vez»):** CSVs do estudo
> regenerados com first-touch (620 linhas, `--check` do `diag_exit`
> verde), derivação de barras/hit-rate = first-touch documentada em
> ANALISE-INCLINACAO **§9** + docstring do `diag_exit` (tabela de quantis
> intocada), cross-link gravado na ANALISE-DIAGONAIS **§8**; suíte 355
> verde. **Item 5/6 = CICLO TOTALMENTE FECHADO** (nada pendente).
> **Overlay de entradas CONCLUÍDO 2026-12-20 (retomada «minha vez»):**
> fix `TIME_ANCHORS` (fit por bar_index), 3 PNGs regenerados e conferidos,
> `test_trade_overlay.py` 10 testes, suíte **355 verde** — só falta o
> **pedido de commit** (stage no §Progresso do
> `HANDOFF-OVERLAY-ENTRADAS-20261220.md`).
> Fase 2 M5/H1: `Docs/status/HANDOFF-FASE2-CALIBRACAO-M5H1-20261220.md`
> (**item 3 CONCLUÍDO** — §3.3 = checklist de resultados; §1–§2 = estudos/
> backtests). Pendências paralelas: D40/§7.6 + commit scale-out
> (`HANDOFF-SCALEOUT-D38-20261220.md` §4); estado opção (b) em
> `HANDOFF-TESTES-AFINACOES-METRICA-GATE` §9.
1. `.\sync.ps1` + `git status` + anunciar no `dica.txt`.
2. ~~Overlay~~ **FEITO 2026-12-20** (fix âncoras + PNGs + testes 10 +
   suíte 355): próximo = usuário confere os 3 PNGs e **pede commit**
   (stage: `VisionMap/python/{trade_overlay,backtest_compare,ref_levels}.py`,
   `tests/test_trade_overlay.py`, handoff OVERLAY, dica, este README).
3. **Fase 2 item 3 FEITO** (§7.7 + handoff §3.3): próximo = novos
   `TREINO:`/sweeps sobre o zonemap `new estudo` (74 toques H1) e/ou
   estudos M5/H1 da Fase 2; commit destes docs = pedido desta sessão.
4. Pendências da sessão scale-out (D40 + §7.6 + commit) = sessão paralela.
5. Item 5/6 (§4/§10 do handoff TESTES-AFINACOES): **CICLO FECHADO**
   (código + 4 sweeps + D41 + commit). ~~Resta: `diag_exit` first-touch
   (§5.3 da ANALISE) e cross-link §7.6 (PEDIDO — arquivo alheio).~~
   **FEITO 2026-12-20** (ANALISE-INCLINACAO §9 + ANALISE-DIAGONAIS §8).
   Nada restante desta agenda.
6. Métrica do gate: sem pendência (D39 commitado `c1274b9`).

---

## Sessão paralela — Validação R1 / ponte por arquivo (parada 2026-12-18)

> Estado detalhado: `Docs/status/HANDOFF-VALIDACAO-R1-20261218.md` (§5 = próximos
> passos, §6 = rascunho dos testes do cache, §7 = status git/plano de commits).

- **Feito:** `PythonAI/api/score_bridge.py` + task no lifespan + 12 testes
  (201 passed); `PythonBridgeAI.mqh` com ponte por arquivo no tester +
  fix do bug `$schema` (compila 0/0); **prova no tester: `[AI] VISIONMAP:
  AI REJECT score=0.171` em 175 requests, sem `http_-1`**; cache de frames
  em `live_features.py` (gargalo era copy_rates ~330ms/request no tester)
  — suíte **225 passed** pós-edição (testes novos do cache FALTAM, rascunho
  pronto no handoff §6).
- **Parou em:** usuário mandou parar e salvar. Tudo **não commitado**.
- **Próximo passo exato:** 1) colar/ajustar os 4 testes do cache (handoff §6)
  e rodar a suíte; 2) commit em 3 mensagens separadas (handoff §7 — sem push);
  3) reiniciar API e relançar o tester com `Model=1`; 4) validar ao vivo
  (`activeSource: terminal`) e voltar o `activeSource` antes de conta real.
- **Ambiente:** API morta, MT5 fechado; `metatester64` PID 1680 (Agents
  Manager) aberto — **usuário fecha** antes do rerun. `activeSource` está
  **"tester"** no `Config/dashboard_config.json`.

---

## Sessão paralela — Paridade R1 (parada 2026-12-19)

> Estado detalhado: `Docs/status/HANDOFF-PARIDADE-R1-20261219.md`
> (cadência §2 · score §3 · lookahead §4 · runs §5 · próximos §6).

- **Feito:** análise de paridade cadência + score (script em
  `C:\Users\Noturno\AppData\Local\Temp\opencode\parity_score_r1.py`,
  dump `parity_score_r1.csv`); 2 achados: gate do EA na **zona errada**
  (zona R1 passa 100% → gate no-op) e **lookahead no tester** (barra
  formando com OHLC completo; vivo OK). Walker da Fase 5 terminou
  (`datasets/fase5/zone_dataset_20261219.csv`, 114 MB).
- **Parou em:** usuário mandou parar e salvar. **Nada commitado.**
- **Próximo passo exato:** 1) decidir/aplicar fix do lookahead (opção A =
  EA manda `iTime(M15,1)`; opção B = `resolve` estrito + ajustar 2 testes
  — tradeoffs no handoff §4); 2) Run A `InpAIScoreMin=0.0` + Run B BOOM
  (handoff §5, ~13 min cada, API em cima `activeSource: tester`);
  3) decisão de produto do gate de score → `DECISIONS.md` (reler FIM —
  próximo pode ser D32+); 4) wiring dos KEEP; 5) pendências da sessão 2
  (testes do cache + 3 commits).
- **Bloqueios:** confirmar com o usuário se aviso de teste >10 min em
  `dica.txt` vale ainda (handoff da sessão 2 mandou não gravar mais lá);
  Agents Manager do MT5 aberto (usuário fecha antes dos runs).

---

## Sessão laco aprendizado — Fase A commitada + Fase B validada (2026-12-19 02:05)

> Estado detalhado: `Docs/status/HANDOFF-LACO-APRENDIZADO-20261219.md`
> (feito §2 · Fase B §2.1 · próximos §4 · git §5) + STATUS no
> `VisionMap/PLAN-LACO-APRENDIZADO.md`.

- **Fase A (A0–A7) COMMITADA: `83e1dc3`** (pedido do usuário 01:20,
  stage exato do handoff §4.1, suítes **248+201** verdes antes, sem
  push). `bar_time` + `resolve_outcomes` + guard honesto +
  `GET /ai/guard` + loop no lifespan.
- **Fase B VALIDADA AO VIVO (aceite OK):** API no ar, **21/21** decisões
  novas com `bar_time` resolvidas (100%), **`zone_scores.json` nasceu**
  (34 zonas), guard `resolved=21 hit_rate=0.762 ≥ floor → blocked=false`.
  Achado: 1× `WinError 5` no replace durante janela de 2 instâncias
  (não repetiu com instância única; fix proposto no handoff §2.1).
- **Docs da Fase B atualizadas, não commitadas** (plano: B sem commit
  se não mudar código) — entram no próximo pedido. `dica.txt` com o
  bloco de estado.
- **Próximo passo exato:** Fase C — `retrain_request.json` →
  `run_weekly_retrain --refresh-dataset --dry-run` → gate; depois
  Fase D (validar `time_range` do `zonemap_bigmap.json`).

---

## Sessão laco aprendizado — Fase C análise feita, código NÃO começou (salva 2026-12-19 02:40)

> Análise completa gravada em `dica.txt` (bloco 02:35) + resumo aqui.
> **Nada commitado** (docs da Fase B + esta sessão seguem sujos até o
> próximo pedido de commit).

- **Feito:** Fase A commitada (`83e1dc3`) + Fase B validada ao vivo
  (21/21 resolvidas, guard `blocked=false`) + **análise da Fase C**
  (§4.1): consumidor do `retrain_request.json` **não existe** (só o
  guard escreve; `train_retrain.py` do handoff é stale — a maquina é
  `run_weekly_retrain.py` + `retrain.py`); `--refresh-dataset` com o
  zonemap_ref atual (time_range 25nov–20dez) geraria dataset de ~20
  dias → walkforward `SystemExit` → usar `--dataset
  zone_dataset_20261217.csv` (12 meses, gate PASS 17/12).
- **NÃO começou:** código do `consume_request()` + `_retrain_loop`.
- **Próximo passo exato:** 1) implementar `consume_request()` em
  `run_weekly_retrain.py` (audit gravado → ack apagando request;
  exceção SystemExit/Exception → `attempts+1`, máx 3 → abandona) +
  flag `--consume-request`; 2) `_retrain_loop` no lifespan de `app.py`
  (300s, `to_thread`, padrao score_bridge/resolve) com `resumeAI` via
  `ctx.bridge` ao consumir (done/abandoned); 3) ~5 testes em
  `test_run_weekly_retrain.py` (absent/done/retry/abandoned/flag) +
  suítes verdes; 4) C2: dry-run e depois rodada real com `--dataset
  zone_dataset_20261217.csv` (aviso TREINO antes, walkforward+perm
  pesado); 5) C4: `DECISIONS.md` — rele o FIM na hora (próximo D30+,
  cuidado sessão paralela) — "treino = dataset do walker; scoreboard =
  avaliação/drift/guard" + semântica pause/resume/attempts; 6) docs
  (handoff §4/§5, PLAN STATUS) e commit só quando o usuário pedir.

## Sessão payoff Fase 5 — CONCLUÍDA (2026-12-19 01:30)

> Resultado completo: `VisionMap/PLANO-TREINO-DIAGONAIS-AULA.md` §Fase 5
> + `dica.txt` (TREINO 01:30) + `Docs/status/BACKTEST-COMPARE-20261219.md`.

- **Feito:** (1) `bigmap até 2030` extraído — REF 16/16, calibração nova
  em `ref_levels.py` (`REF_LEVELS_BIGMAP` 16 refs + `TIME_ANCHORS_BIGMAP`
  11 âncoras, res máx 1.24px) + dispatch + teste; (2) 12 zonemap auto
  mensais em `zones/auto/`; (3) walker multi 16 mapas →
  `datasets/fase5/zone_dataset_20261219.csv` (382.662 linhas, 16 fontes);
  (4) `retrain --dry-run`: gate PASS mas `promotion_check` bloqueou
  (acc −2.14pp) → **v2 mantida, nada salvo**; (5) backtest modo C
  spread 0.20: **PF 1.24, +40.50R → GATE ECONÔMICO PASSOU**.
  Suíte VisionMap 231 passed.
- **Nada commitado** (pedido pendente; usuário pediu sem commit/push).
  Stage exato se pedir: `ref_levels.py`, `test_zone_extractor.py`,
  `auto_zonemap.py`, `tests/test_auto_zonemap.py`, `zones/zonemap_big_view.json`,
  `zones/zonemap_bigmap.json`, `zones/auto/`, `DECISIONS.md` (D30/D31),
  `PLANO-TREINO-DIAGONAIS-AULA.md`, `Docs/status/BACKTEST-COMPARE-20261219.*`,
  `dica.txt`, `Colaboradores/CEO/README.md` — NÃO incluir: `live_features.py`,
  `retrain_audit.jsonl`, `zone_decisions.csv`, `magic/**`, sujo da sessão
  laco aprendizado.
- **Próximo passo:** investigar regressão de acc do candidato v3 (ruído do
  fold vs regressão real) antes do próximo retrain; auditar `B_heur < A`;
  4.3 auditoria humana da aula; Fase D do laco (validar time_range do
  `zonemap_bigmap.json` — já cobre 2022-09 → 2029-04, pronto).
- **Bloqueios:** nenhum. Commit/push só quando o usuário pedir.

---

## Sessão 2026-12-19 14:20 — Run A/B (salva para continuar depois)

> Detalhe: `Docs/status/HANDOFF-PARIDADE-R1-20261219.md` §10 + `dica.txt`.

- **Feito:** API subida (`activeSource=tester`); INIs em `$env:TEMP\opencode\`
  (`runA_score0.ini` com `InpAIScoreMin=0.0`, `runB_boom.ini` com BOOM/AI off,
  UTF-16 LE com BOM). **Lentidão do tester diagnosticada e corrigida:**
  `scoreboard.ensure_columns()` lia o CSV inteiro (13,3 MB / 15.789 linhas)
  em cada `append_decision` — medido **951 ms** × 9 zonas/request ≈ 8,5 s,
  o que disparava "infinite Sleep loop" no EA e deixava 0 linhas `[AI]`.
  Passou a ler só o header: **0,39 ms**. Teste novo
  (`test_ensure_columns_reads_only_header_when_current`) em
  `test_scoreboard_contract.py`; suíte **VisionMap 252 passed**. API
  reiniciada com o fix.
- **Não feito:** Run A e Run B **não rodaram**. O CLI `/config:` deste build
  Exness ignora o tester (testado caminho absoluto/relativo, aspas, ASCII,
  `/portable`; o INI original de 18/12 também). Pela GUI funciona.
- **Próximo passo exato:** 1) usuário roda pela GUI — Run A = VISIONMAP,
  `InpAIEnabled=true`, `InpAIScoreMin=0.0`; Run B = BOOM, `InpAIEnabled=false`;
  XAUUSDm M15, modelo 1-min OHLC, 01→18/dez; 2) ler
  `Agent-127.0.0.1-3000\logs\20261219.log` + `MT5Robot_2026-12-01-csv`
  (funil, trades, PF); 3) decisão do gate de score → `DECISIONS.md`
  (**reler o FIM**: D30/D31 sujos de outra sessão, próximo pode ser D32+);
  4) wiring/sweep conjunto `ma_cross ∧ ltf`.
- **Bloqueios / ressalvas:** lookahead do tester (§4 do handoff) não corrigido
  — execução com dados futuros; decisões do tester com lookahead estão
  entrando no scoreboard e poluindo o loop de aprendizado (decisão de
  produto pendente); `WinError 5` intermitente no `os.replace` do resolver
  (1× hoje); tester anterior rodou em **XAUUSDc**, não XAUUSDm.
- **Git:** nada commitado. Meus: `VisionMap/python/scoreboard.py`,
  `VisionMap/python/tests/test_scoreboard_contract.py`, `dica.txt`, este
  README, handoff §10. Intacto o sujo das outras sessões — não commitar
  sem pedido. **Ambiente:** API ON porta 8000 (PID 13440), nenhum MT5 aberto.

**Atualização (proveniência, §11 do handoff):** implementado
`ScoreRequest.source`, roteamento tester→`zone_decisions_tester.csv`,
escrita em lote e testes de regressão. Suítes: VisionMap **258 passed**,
PythonAI **203 passed**. API reiniciada (PID 18076), `/ai/guard` 200,
header real migrado com `source`. **Bloqueio novo antes dos runs:**
guard `ai_drift` (hit_rate 0,14 vs floor 0,7363) pausa a IA — decidir
entre investigar o rótulo `correct`, aceitar guard bloqueado para os
runs, ou recalibrar o floor (não mexer sem §4.1).

**Resolvido (§12 do handoff):** não era drift — o guard media `action`
(pós-gate; com `min_score=0.0` tudo vira REJECT) em vez da predição crua,
e a janela estava poluída com 1807 linhas `XAUUSDc` do tester. Corrigido
com `MODEL_THRESHOLD=0.5`, filtro `source=tester` e backfill único.
`/ai/guard` agora `blocked=False`, `hit_rate=0.8095 > 0.7363`.
Suítes: VisionMap **261 passed**, PythonAI **203 passed**.
**Atualização (13/12/2026, itens 3/4 do usuário):** analisados os 4 runs
do Agent-3000 — todos em XAUUSDc com `ScoreMin=0.0`, logo o gate não foi
testado; lotes 9,68–200 e DD 272–786% por sizing cent-account errado,
além de 2 `Invalid stops`. Corrigido: `RiskEngine` usa `OrderCalcProfit`
para risco em cash, `TradeEngine::NormalizeStops()` aplica
stop/freeze level antes do `Approve` e após o snap do Gann, e o card
VISIONMAP do Dashboard agora usa `runVisionMap` + **Aplicar** (Gate IA
separado). Validação: EA 0 errors/0 warnings (hash `3B00470CFD27BA31`),
`npm run build` OK, lint sem erros (avisos antigos), suítes 261/203.
Nada commitado.

**Próximo passo:** usuário roda tester com o ex5 novo e confere lotes
coerentes com 1,5% do saldo, DD plausível e zero `Invalid stops`; só
então decidir gate em `DECISIONS.md` (reler FIM, `D32+`) e seguir com
wiring/sweep `ma_cross ∧ ltf`.

---

## Sessão diagonais D33/D34 + overlay (salva 2026-12-19 18:53)

> Detalhe completo: `Docs/status/HANDOFF-VISIONMAP-DIAGONAIS-20261219.md`
> (feito §1 · overlay §2 · próximos §3 · git §4).

- **Feito:** D33/D34 aplicadas — diagonal não descarta por falta de toque,
  entra por proximidade+reação+confluência; horizontal inalterada. Novos
  `diag_confluence.py` (RSI/FVD/POC/sweep) e `diag_leg_study.py` (MFE/MAE/ret
  em ATR por perna pós-reação). Estudo real: 38 episódios, confluência
  melhora REJECT sell/BREAK sell. 2 testes novos; suíte VisionMap
  **263 passed**. `sync.ps1` rodado (up-to-date).
- **Parou em:** usuário mandou parar e salvar. Overlay PNG com marcadores
  fantasmas diagnosticado (x via fit linear de relógio, ±22h de resíduo;
  eixo real é linear em índice de barra M15). **Nada commitado.**
- **Próximo passo exato:** 1) `sync.ps1`; 2) corrigir `touch_xy`/overlay
  para mapear x por `bar_index` (teste pos/neg); 3) gerar PNG novo e
  validar com `touch_catalog.csv`; 4) corrigir acentos corrompidos em
  `DECISIONS.md` D33/D34; 5) decidir promoção D33/D34 para baseline
  (`DECISIONS.md` D35+, reler FIM). Não mexer no sujo das outras streams.

---

## Sessao calibracao 3 diagonais (salva 2026-12-19, continuar em outro chat)

> Tarefa dica.txt:245; detalhe no dica.txt (linha STREAM A ... SESSAO SALVA)
> e no handoff Docs/status/HANDOFF-VISIONMAP-DIAGONAIS-20261219.md.

- **Feito:** handoff ja existe com medicoes M5/M15/M30 (refs, escalas, ROI).
  Novo: bordas direitas reais das linhas (M5 x=1206, M15 x=1223, M30 x=1230);
  rodape M30 (borda plot y=495..498, faixa tempo y=529..547); clusters x dos
  rotulos de tempo das 3 imagens (Temp\opencode\measure_final.py, probe_bottom.py);
  recortes lidos (c_m15_time, c_m30_time, c_m15_price - 5 refs M15 confirmadas,
  3668.910 cinza/excluida; M15 tempo mostra ate 18dez mas dataset M15 so ate 15dez).
- **Nada commitado**; sujo das outras streams intocado.
- **Proximo passo exato:** 1) sync.ps1; 2) transformar clusters de tempo em
  TIME_ANCHORS_* (reler handoff sec. 0); 3) gravar REF_LEVELS_*/TIME_ANCHORS_*/
  ROI_OVERRIDES/_MAP_DISPATCH em VisionMap/python/ref_levels.py (needle
  **'continue' ANTES de 'mapa estudi'**) + testes em 	est_zone_extractor.py;
  4) pytest VisionMap/python/tests; 5) zone_extractor nas 3 imagens
  (passed=true) -> 	ouch_audit --since 2026-10-20 --warmup 850;
  6) atualizar handoff/README. Nao commitar magic/** e arquivos de outras streams.

---

## Sessão overlay x por bar_index — CONCLUÍDA (2026-12-19, «minha vez»)

> Detalhe: `Docs/status/HANDOFF-VISIONMAP-DIAGONAIS-20261219.md` §2 (correção
> + validação) · §3 (próximos) · §4 (git).

- **Feito:** `sync.ps1` (pull OK; push `HTTP 408` — repetir). `touch_audit.py`
  agora mapeia o x do overlay por **índice de barra**: `fit_x_by_bar`
  (âncoras `TIME_ANCHORS` → posição fracionária no M15) + `XFit` +
  `touch_xy(bar_index, ...)` + `touch_point` (não desenha fora do ROI;
  legenda `toques=<desenhados>/<total>`); `touch_xy_time` vira só fallback.
  Fit real **`x = 0.977895712*bar_index − 1207.26324`** (10 âncoras, resíduo
  **0,73 px**) vs fit de relógio **errando até 60,8 px** (rms 31,1) nas
  mesmas âncoras. PNG novo `VisionMap/output/aula/touch_overlay.png`
  (1191×576, **38/38** no ROI). Validação: y na banda da barra 38/38;
  pixel de vela sob o marcador 38/38; banda high/low coberta **37/38 vs
  20/38** do antigo (única falha = `high` da barra 1416 imagem×CSV);
  contagens **BUY17/SELL14/NONE7 = 38** linhas do catálogo. 6 testes novos
  (`test_touch_audit.py` **13 passed**); suíte VisionMap **275 passed + 1
  falha alheia** (`test_apply_gates_combined_and_is_intersection` — WIP de
  `sweep_gates.py`/`test_heur_gates.py` de outra sessão).
- **Parou em:** nada commitado (pedido pendente). **Usuário confirmou o
  PNG: «ficou perfeito».** Nova direção do usuário gravada em
  `Docs/status/ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md`.
- **Próximo passo exato:** 1) **escala de episódios** — `touch_audit` +
  `diag_leg_study` na janela inteira do M15 (12 meses) para sair de n=38 e
  virar distribuição MFE/MAE (critério n ≥ ~500); 2) distribuição →
  alvo/stop/RR como campo do sinal R1 + `backtest_compare`; 3) pendências
  de commit: acentos D33/D34 em `DECISIONS.md` (só Edit/UTF8) e promoção
  **D36+** (reler o FIM) — commit só mediante pedido. Não mexer no sujo
  das outras streams.

---

## Sessao analise C-modelo (ai.txt) - 2026-12-20 (retomada "minha vez")

- **Feito:** analise COMPLETA do C-modelo antes de codigo (pedido do ai.txt),
  documentada em `Docs/status/ANALISE-C-MODELO-20261220.md`. Nada de codigo
  alterado; nada commitado.
- **Achados principais:** (1) threshold 0.80 validado OOS no walk-forward
  (precision OOF 92.8%, estavel 0.91-0.95 nos 7 meses) - manter 0.80, nao
  calibrar apos 0.85 (curva de trade ruidosa); (2) gates ma_cross,ltf NO C
  cortam o netR pela metade (47.8 -> 23.0R) - NAO wirear; (3) perdas do C se
  aglomeram em dias/regime (sem cap de entradas/dia, ~12 entradas/dia) e o
  score satura >=0.90 sem ver regime (72% do ganho do modelo = 2 features de
  proximidade); (4) OOS real de tempo: no ano bigmap pre-treino o C foi o
  melhor dos 3 (+8.52R vs oracle +6.48 vs heur -0.46), mas ambiente marginal
  para todos; (5) bloquear as 4 piores zonas daria +80R - so teto pos-hoc,
  exige regra causal + amostra nova.
- **Amostra esgotada:** dataset termina 2026-12-15, treino do modelo ate
  14/12, zonemap_ref vence 20/12 - janela de referencia esta toda in-sample;
  validacao definitiva = dado novo (2026-12-15+).
- **Proximo passo exato (com o usuario):** decidir entre (a) testar
  `--max-trades-per-day`/cooldown por zona no C (CLI ja existe, ~1min cada),
  (b) estudar feature de regime/tendencia para SELL, (c) atualizar dataset +
  mapa para validar OOS de tempo. Comit do docs (`ANALISE-C-MODELO` + dica +
  README) so mediante pedido.
- **(a) FEITO 2026-12-20 (mesma sessao, 12 backtests leves):** sweep das
  familias cap/dia {3,5,8}, stop-day `--daily-loss-limit-r` {2,3,4} e
  `--max-consec-losses` {3,4} na ref + ano bigmap (dll2/dll3/cap3) com split
  temporal TRAIN_START=2025-12-29. **Veredito (ANALISE-C-MODELO sec6):**
  cap bruto **DROP** (ref: C 47.8->10.6..15.1R, a cauda removida era
  positiva), mcl **DROP**, **dll -2/-3 = unico candidato** (PF 1.32->1.44,
  netR -15%) mas sem replicacao no OOS pre-treino (C +8.52 -> +1.8..2.9R;
  ganho todo do segmento tardio, efeito de regime do fluxo, nao do modelo).
  **Nenhuma guarda wirear**; so promove validando em dado novo (opcao c).
  Cooldown por zona = codigo pendente + so faz sentido com amostra nova.
  Relatorios `output/escala/cmodel_*` (gitignored); NADA commitado.

---

## Sessao MINMAP M5 (magic/Minmap_m5/m5.png) - 2026-12-20 (2 janelas, "salve tudo em md e pare")

- **Escopo do usuario:** "precisamos treinar em timeframe menor em M5 -
  magic/m5.png" (arquivo real `magic/Minmap_m5/m5.png`, 1322x699,
  TradingView Gold vs US Dollar 5, janela 17-19/12/2026).
- **Handoff:** `Docs/status/HANDOFF-MINMAP-M5-20261220.md` (untracked).
- **FEITO:** §2 precos (lstsq) + §2.3 rodape de tempo - ambas as medicoes
  FECHADAS. **Nenhum arquivo de codigo alterado; nada commitado.**
- **Achados principais:**
  - Preco: `price = -0.143370*y + 3723.5557`, residuo max **0.63px** nas
    11 refs; y=670.5 (3627.413) e ref de verdade (tirar nao muda o fit);
    y=456 = badge vermelho 3656.931 a excluir; ROI detectado (1,1,1264,678)
    devolve exatamente as 12 h-lines.
  - Tempo: `x_centrotexto = -583.95 + 0.53643*t` (t = min desde
    2026-12-17T00:00Z), resíduo <1px em 7 pontos; = 2.682 px/barra M5.
    Confirmado por 4 vias independentes (caixa vermelha 15:00 x vertical
    634.5; cinza 22:00; dia 18 = 00:00; cinza 07:30) + 10 v-lines nos ticks.
  - **ANOMALIA:** rótulo cortado da borda esquerda le "18:25" (zoom 30x)
    mas o fit coloca 19:26 ali (60 min) -> EXCLuido das ancoras (box0).
  - Faixa de labels fica em y=679..697, FORA do ROI (y1=678).
- **PROXIMO EXATO (passo 3 do §4 do handoff):** escrever em
  `VisionMap/python/ref_levels.py` -> `REF_LEVELS_MINMAP_M5` (11),
  `TIME_ANCHORS_MINMAP_M5` (10 ancoras, valores prontos no §2.3),
  `ROI_OVERRIDES["m5"] = (1,1,1264,678)`, `_MAP_DISPATCH["m5"]`
  (unicidade da needle "m5" ja verificada: nenhum outro stem de magic/
  contem "m5") + docstring; depois testes em `test_zone_extractor.py`
  (dispatch/roi/monotonicidade), suíte baseline 355, zone_extractor com
  `python -m VisionMap.python.zone_extractor` exigindo rate 1.0.
- **Depois:** refresh dos 3 CSVs (MT5 `XAUUSDc` - TODAS as ancoras sao
  > 2026-12-15, audit so funciona apos o refresh) -> touch_audit ->
  diag_leg_study -> PERGUNTAR AO USUARIO as decisoes de produto do §4.8
  (quais zonemaps no zone_walker, parametros M5, treino do C).
- **Avisos:** `read` de imagens em lote devolveu imagem trocada - ler 1
  arquivo por mensagem. Recortes/OCR em `%TEMP%\opencode\mm5_*` (nao
  versionados). Nenhum teste pesado rodando no fim da sessao.
- Sujo alheio intacto: `MQL5/**`, `Dashboard/**`, `Config/**`, `magic/**`,
  `VisionMap/mapnew/`, `a.txt`, `ai.txt`, `_tmp_patch7.py`.

---

## Sessao 2026-12-21 (diag_reject + walker M5 + respostas boom) - SALVA "pare"

- **Respostas dadas:** ltf != liq_sweep (ltf=M5-confirmation no default D36; liq_sweep=SMC INCONC, nao entra). Boom: clockmagic SEM EDGE (4 baterias+placebo); boom_vision FALHOU barra 6/8 no backtest honesto (ANALISE-BOOM-VISION sec6) - proximo = mais anotacoes (opcao 2) + gate de sessao candidato (ANALISE-BOOM-CLOCK sec4/6b).
- **diag_reject D42:** 4 sweeps rodados mas baseline==gated identico (M5 1200 nos 3 niveis; M15 660) = gate INERTE, "KEEP" do relatorio e trivial/falso. Diagnostico incompleto: Signal so tem zone_id (nao .zone); falta (1) contar sinais R1 em diagonais, (2) cobertura scores (i,zone_id), (3) conferir zonemap dos sweeps (default=ref; D42 manda bigmap). NAO escrever veredito D42/HEUR-GATES ate fechar isso.
- **Walker M5 top-down FEITO:** datasets/m5_topdown/zone_dataset_20261221.csv (50861 linhas, 3 fontes, 25 feat). Proximo TREINO: retrain --dry-run nesse dataset (aviso antes) -> gate -> backtest C M5.
- **Fix h1_bias M5 pronto** (feature_builder + 1 teste; suite 364).
- **Commits pendentes** (stages no dica.txt bloco 2026-12-21 SALVA): (A) D42+diag_reject code+tests+4 reports SO APOS diagnostico; (B) h1_bias; (C) ANALISE-BOOM-VISION sec6 + HANDOFF-MINMAP-M5 + boom_clock_study + dica/README.
- **Nao tocar:** MQL5/**, Dashboard/**, Config/**, magic/**, mapnew/, a.txt, ai.txt, _tmp_patch7.py.


---

## Sessao 2026-12-21 (diag_reject + walker M5 + respostas boom) - SALVA "pare"

- **Perguntas respondidas:** ltf != liq_sweep (ltf = M5 a favor da M15, no default D36; liq_sweep = SMC, INCONC, nao entra). Boom: clockmagic SEM EDGE (4 baterias); boom_vision sinal real mas backtest honesto FALHOU 6/8 - continuacao: mais anotacao / gate de sessao / Fase 3.
- **Walker M5 top-down CONCLUIDO:** `VisionMap/python/datasets/m5_topdown/zone_dataset_20261221.csv` (50861 linhas, 3 zonemaps, 25 feat). Fix h1_bias M5 + gate diag_reject (D42) + 4 sweeps rodados - tudo SUJO, suite 364.
- **ACHADO diag_reject:** sweeps com baseline == gated identico = gate inerte, KEEP trivial. Diagnostico incompleto (ver dica.txt). Nao committar D42 sem veredito honesto.
- **PROXIMO EXATO (dica.txt bloco SALVA):** (1) diagnostico diag_reject (zone_id vs kinds; zonemap usado = ref default vs bigmap do D42); (2) veredito D43/D42-amend honesto; (3) commits stage (A) + suite; (4) TREINO retrain --dry-run no m5_topdown (aviso antes).
- **Sujo alheio intacto:** MQL5/**, Dashboard/**, Config/**, magic/**, mapnew/, a.txt, ai.txt, _tmp_patch7.py.

---

## Sessao 2026-12-25 (Parte 1 fluxo upload COMMITADA + Parte 2 estudo reacao 23-24/12 MEDICAO) - SALVA "pare"

- **Parte 1 FEITA e COMMITADA = `1432b71` [VISIONMAP]** (stage seletivo de 8 arquivos,
  sujo alheio intacto). Conteudo: 2a onda do fluxo upload (POST /api/zonemap/{extract,auto}
  `?wait=false` -> 202 jobId + GET /jobs/{id} com pct/stage/historico; callbacks
  `progress(pct,stage)` em `extract_zones`/`build_auto_zonemap`; card de progresso do
  `ZonemapScreen.tsx`: titulo por modo, barra "na fila" pulsante, etapa real, ETA, historico
  das 6 ultimas etapas, badge % + job id) **+ FIX de bug real achado no smoke**:
  `_safe_stem` nao limitava comprimento -> nome acentuado/longo do estudo gerava path >260
  (MAX_PATH Windows) -> `FileNotFoundError` no `_save_image` -> HTTP 500. Fix = trunca em 40
  (path ~223) + teste novo `test_extract_long_accented_name_does_not_500`.
- **Validacao commit 1:** pytest `PythonAI/tests/test_zonemap_routes.py` = **12 passed**
  (11 base + 1 novo); suite `VisionMap/python/tests` = **381 passed**; `cd Dashboard;
  npm run build` VERDE (tsc+vite, 632 modulos); smoke real POST /extract = 200 em 1.2s
  (summary H=9 V=5 D=12 Z=0 N=52 REF=10/26 passed=FALSE - esperado, a imagem ainda nao tem
  needle de calibracao), overlay dataURL 532KB, artefatos em
  `VisionMap/output/upload/estudo_de_rea_ao_em_diagonais__vermelho_20261225-150037/`.
- **API :8000 reiniciada** (unicidade ITEM5 4.7): matei par 15428/12540, subiu par novo
  21908 (venv redirector) -> 6632 (system, LISTEN). **ARMAADILHA CONFIRMADA: o cwd tem que
  ser `PythonAI/`, nao a raiz** (na raiz uvicorn morre com `ModuleNotFoundError: No module
  named 'api'`). GET `/api/zonemap/jobs` = 200 e `/ai/guard` = 200.
- **COLISAO REGISTRADA (dica.txt):** o `taskkill /T` no par uvicorn matou junto o
  `terminal64` GUI 19796 (aberto 14:38:43 pela sessao paralela p/ teste MT5) - era filho do
  uvicorn 12540. Verificado ANTES e DEPOIS: 0 agentes metatester, nenhum artefato de tester
  nos ultimos 8 min = so a GUI fechou, nenhum run perdido. A sessao paralela reabre quando quiser.
- **Parte 2 (estudo "resistencia e suporte") = MEDICACAO CONCLUIDA, Codigo NAO escrito,
  NADA COMMITADO.** Imagem `VisionMap/study/diagonais/estudo de reaçao em diagonais
  (vermelho) e resistencia e suporte.png` = **1319x703** (mesma copia em `magic/diagonais+/`).
  - **Eixo de preco: 12 caixas pretas** x=1266..1317 (w=52), y centers =
    `31.25, 96.66, 193.75, 288.62, 355.16, 434.77, 483.21, 515.19, 580.31, 598.80,
     616.27, 669.37` (a 12a EXCLUINDO a linha de borda y=676; com ela cy=670.03).
    Badge vermelho 3636.758 (componente x=1149 y=577 w=116 h=23) e rótulos cinzas = fora.
  - **lstsq y->preco com os 11 PRIMEIROS: a=-0.156794 b=3673.8658, resid max 0.55px,
    rms 0.31px = EXCELENTE.** Com os 12: resid max 6.4px - **a 12a e OUTLIER**: o fit de 11
    preve p=3568.913 em y=669.37 mas a transcricao diz 3567.613 (delta 1.30$ = 8.3px) e NAO
    ha linha horizontal na row 664-675 (dark<1266 = 7..46 px; a 11a tem linha full-width em
    y=615-617). **PENDENTE: confirmar o literal da 12a caixa antes de escrever ref_levels**
    (hipoteses: valor real ~3568.9xx, ou e rotulo flutuante tipo "last price" = excluir e usar 11 refs).
  - **Rodape: 6 caixas pretas** y=677..695 (h=19) - literais CONFIRMADOS por zoom:
    `(0,59)` cortada -> caixa full -52..59 **centro 3.5** = `qua. 23 Dez '26 02:45`;
    `(214,324)` **c=269.0** = `qua. 23 Dez '26 11:15`; `(542,653)` **c=597.5** =
    `qua. 23 Dez '26 21:45`; `(739,848)` **c=793.5** = `qui. 24 Dez '26 05:00`
    (**o plano dizia 05:15 - ERRADO, a imagem mostra 05:00**; 05:00 e o que fecha o fit
    31.29 px/h); `(872,981)` **c=926.5** = `qui. 24 Dez '26 09:15`;
    `(1020,1129)` **c=1074.5** = `qui. 24 Dez '26 14:00`.
    Cinzas (EXCLUIR): 06:00, 09:00, 15:00, 18:00, 03:00(cortado), 12:00(cortado), 18:00.
    Ticks verticais medidos em y=650..675: **x=269, 597, 926** = centros das caixas 2/3/5
    -> `tick = centro da caixa` (diferente do Minmap, onde tick = centro-36.25).
  - **Fit temporal (ACHADO CRITICO):** grupo 23 Dez (3.5/269/597.5) = 31.2640 px/h resid
    max 0.16px; grupo 24 Dez (793.5/926.5/1074.5) = 31.2210 px/h resid max 0.20px;
    **OS 6 JUNTOS = resid max 14.43px -> NAO SERVEM**: existe PARADA DIARIA ~1h entre os
    dias (21:45->05:00 = 196px = 6.27h de trading vs 7.25h wall; a reta do 23 preveria
    x=824.1 p/ 24 Dez 05:00 mas o real e 793.5, delta 30.6px = 0.98h).
    **PENDENTE (decisao):** `fit_time_scale` e um lstsq UNICO x<->timestamp - ou usa so 1
    dia (precedente Minmap = so a sessao continua), ou aceita o residuo. Nao decidido.
  - **ROI:** `detect_chart_roi(gray, ExtractConfig())` = **ROI(0, 0, 1073, 675)** - x1=1073
    CORTA o eixo de preco (caixas em 1266) e por isso precisa de override;
    y1=675 ja esta certo (faixa de tempo = 677..695, fora). Override provavel
    `(0, 0, 1264, 675)` - **ainda nao escrito nem validado** (o plano previa x1~1200, y1~678).
  - **Needle:** candidata `"resistencia e suporte"` (stem = `estudo de reaçao em diagonais
    (vermelho) e resistencia e suporte`) - unicidade NAO verificada formalmente ainda.
- **ARMAADILHA DE FERRAMENTA (importante p/ proxima sessao):** a leitura de imagens do
  ambiente esta devolvendo imagem de OUTRO cache (contaminado por outra sessao) - varias
  `read` de PNG devolveram arquivos errados (o probe laranja, o rodape, etc). Workaround
  usado: **banner de texto desenhado na propria imagem** p/ detectar troca + gravar em
  dir unico `%TEMP%\opencode\vb_*/`; quando falhar, validar por script (template matching
  de glifos) em vez de visao. Segmentacao de glifos ja testada: por caixa saem 1 componente
  de borda (0:52xN) + 5..7 componentes de digitos (digitos colam, ex. "567" = w9) -
  slots fixos `d,d,d,',',d,d,d,'.',d,d,d` nao caem por connected components puro.
- **PROXIMO EXATO:** (1) confirmar o literal da 12a caixa de preco (releitura com banner /
  comparar com linha horizontal) -> decidir 11 vs 12 refs; (2) decidir TIME_ANCHORS (1 dia
  ou 2 grupos) ; (3) medir/validar ROI override; (4) verificar unicidade da needle
  `"resistencia e suporte"` em `_MAP_DISPATCH`/`ROI_OVERRIDES`; (5) editar
  `VisionMap/python/ref_levels.py` (REF_LEVELS_ESTUDO_REACAO + TIME_ANCHORS_ESTUDO_REACAO +
  needle + ROI_OVERRIDES + bullet no docstring D16); (6) rodar
  `python -m VisionMap.python.zone_extractor "<imagem>" --out ...` iterando ate REF rate >= 0.7
  -> passed=True (NUNCA rebaixar o threshold), conferir banner H= V= D= e gate Gann +/-20%;
  (7) copiar overlay p/ `VisionMap/study/diagonais/overlays/` + INDEX.md (linha Sec1 M15
  23-24 dez + linha Sec3 overlay + corrigir nota de origem stale `magic/diagonais/` ->
  `magic/diagonais+/`); (8) suites VisionMap + zonemap routes; (9) Commit 2 [VISIONMAP]:
  `ref_levels.py`, `INDEX.md`, PNG do estudo (untracked -> versionar), overlay PNG, `dica.txt`.
- **Nao entra nesta rodada:** auto mode (CSV fecha 20/12 vs imagem 23-24/12).
- **Ferramentas em temp (nao versionadas):** `%TEMP%\opencode\medir_estudo_reacao.py`,
  `smoke_zonemap_extract.py`, recortes `rod_*.png`, `crop_*.png`, `px_*.png`, dirs `vp_*/vb_*/vc_*`.
- **Sujo alheio intacto:** `MQL5/**`, `Config/**`, `magic/**`, `VisionMap/mapnew/`,
  `a.txt`, `ai.txt`, `_tmp_patch7.py`, `VisionMap/python/live_features.py`,
  `VisionMap/python/tests/test_live_features.py`, handoffs F2/ITEM5, `Config/dashboard_config.json`,
  `Dashboard/src/screens/StrategyScreen.tsx`, `VisionMap/python/artifacts/*`.

## Estado 2026-12-25 (fim de sessao — parado por pedido, SEM commit)
- **Feito:** ref_levels.py completo (11 refs, 6 anchors, ROI, needle); FIX do dispatch
  no upload (PythonAI/api/routes/zonemap.py::_run_extract despacha pelo NOME ORIGINAL
  e passa map_name=source_name; zone_extractor.extract_zones ganhou kw map_name
  + clamp do ROI nos limites da imagem); 5 testes novos em 	est_zone_extractor.py
  (dispatch, ROI, fit refs, fit anchors, map_name) + 1 teste de rota em
  	est_zonemap_routes.py (dispatch + ROI via upload).
- **Suites:** VisionMap **386 passed**; PythonAI 362 passed / 4 failed = 2 gann
  PRE-EXISTENTES (ok, consta no 99e7f7c) + 2 zonemap (	est_extract_long_accented_name_does_not_500
  e o teste novo) — causa: ROI override (y1=675) em imagem sintetica de 600px.
  **Clamp ja aplicado** em zone_extractor.py — nao re-rodou depois.
- **PROXIMO EXATO:** (1) pytest PythonAI/tests/test_zonemap_routes.py -q (deve
  fechar as 2; se o teste novo falhar no ROI sintetico clamped p/ 899x599, trocar
  a assercao para a imagem REAL do estudo — base64 do PNG em
  VisionMap/study/diagonais/...png — e ai assert passed=True + roi (0,0,1264,675)
  valem como gate end-to-end); (2) pytest PythonAI/tests -q completo;
  (3) overlay CLI + copia p/ VisionMap/study/diagonais/overlays/ + linha no INDEX.md;
  (4) versionar PNG do estudo; (5) npm run build; (6) sync + stage seletivo
  (ref_levels.py, zone_extractor.py, zonemap.py, 2 testes, PNG estudo, overlay,
  INDEX.md, dica.txt, este README) + **Commit 2 [VISIONMAP]** (pedido ja dado).
- **Arquivos meus sujos (nao commitados):** VisionMap/python/ref_levels.py,
  VisionMap/python/zone_extractor.py, VisionMap/python/tests/test_zone_extractor.py,
  PythonAI/api/routes/zonemap.py, PythonAI/tests/test_zonemap_routes.py,
  dica.txt, este README, PNG do estudo (untracked).

## Onde parou (2026-12-25 ~18:55, STOP do usuario "salve tudo em md")

- **Handoff canonico:** Docs/status/HANDOFF-TOUCH-AUDIT-GRANDE-M15-20261225.md (tudo detalhado la; este README so o ponteiro).
- **Feito:** touch_audit + diag_leg_study do estudo 23-24/12 (20 toques, REJECT 70%, fit 0.31px) c/ CSV M15 temporario do MT5; artefatos em study/diagonais (catalog/legs/overlay + sec6 INDEX) NAO commitados; calibracao do mapa maior M15 iniciada (eixo medido, recortes gerados).
- **Bloqueio/suspeita:** cache de imagem do ambiente trocou rodapé (estudo 23-24/12 apareceu no mapa 17-25/12) - mm15_verify.py em %TEMP%\opencode\ escrito e nao rodado.
- **PROXIMO EXATO:** 1) rodar mm15_verify.py (nonce); 2) transcrever 14 refs de preco + rodape; 3) lstsq/fits; 4) ROI+needle; 5) ref_levels.py; 6) extract REF>=0.7; 7) touch_audit c/ CSV fino; 8) artefatos+INDEX+dica; 9) commit [VISIONMAP] so com pedido. APOS: marcadores em pivo/ponta da vela (pedido do usuario, sec3 do handoff) + rota /touches do HANDOFF-TOUCHES.
- **Stage p/ pedido (nao commitado):** study/diagonais/touch_catalog_estudo_reacao.csv, legs_estudo_reacao.csv, overlays/touch_overlay_estudo_reacao.png, INDEX.md, dica.txt, este README, este handoff.
- **Sujo alheio intacto:** MQL5/**, Config/**, Dashboard StrategyScreen, magic/** (inclui Minmap_m15/ novo), mapnew/, a.txt, ai.txt, _tmp_patch7.py, live_features*, handoffs F2/ITEM5.

## Onde parou (2026-12-28 ~13:30, pedido «Resolve» todas as frentes)

- **`.\sync.ps1` OK** no início (HEAD `4a76519`, up-to-date com origin); API reiniciada 1 uvicorn venv `:8000` (PID 9680, cwd `PythonAI`), `/ai/guard` = `ai_drift` ACEITO (D54).
- **Feito:** `.\build-ea.ps1` HFT Fase 2 (`0 errors, 0 warnings`, ex5 `19D656C0`, publicado nos 2 destinos); `PythonAI/tests/test_gann_map.py` estabilizado (`14 passed`); **OOS 1a** XAUUSDm 15–19/12 VÁLIDA (35 trades, 45 APPROVE, 0 WinError5/invalid_stops, net -408.78, PF 0.69, DD 5.75% → floor=0 não promover); **OOS 1b** EURUSDm 02–30/11 INVÁLIDA (58 APPROVE mas 0 trades por bug cross-symbol do fallback CSV XAUUSD em `Mt5BarsProvider`, documentado em `Docs/status/HANDOFF-ITEM5-PLANO-20261225.md §4.7`).
- **Suítes verdes:** VisionMap `404 passed`, PythonAI `375 passed / 1 skipped`, Dashboard `npm run build` OK.
- **PRÓXIMO EXATO:** (1) Item 1: receita v3+ / critérios D54 para `ai_drift` (hit 0.59 < floor 0.7363); (2) Item 2/3: OOS/cache-ctx dos KEEP sob pedido + `time_range/time_scale`; (3) OOS 1b só após zonemap+dataset EURUSD (vide §4.8); (4) stage seletivo + `.\sync.ps1` + commit `[VISIONMAP]` só com pedido.
- **Atualização 14:20 (fix cross-symbol, §4.8):** `VisionMap/python/live_features.py` (guard por símbolo + fallback CSV por símbolo), +3 testes em `test_live_features.py` (16 passed), probe HTTP EURUSDm fail-closed / XAUUSDm+c sem regressão; VisionMap 407 passed, PythonAI 375/1 skip; API 1 uvicorn PID 12992.

## 2026-12-28 STOP - Fase 1.4 + Fase 2 (experimento) feitas; relatório pendente (plano DIRECAO-SAIDA-R1)

- **Status (STOP do usuário 2026-12-28 «salve tudo detalhado e para»):**
  **FASE 1.4 CONCLUÍDA** — `VisionMap/python/r1_entry_study.py` NOVO
  (aditivo) + `tests/test_r1_entry_study.py` (6 testes); dataset
  `VisionMap/output/r1_entries_20261228.csv` = **1586 entradas R1 reais**
  (gates D36 + piso 6.0, 5 fontes, M15 merged 34130 barras); paridade
  provada (réplica canônica 253 = meta BACKTEST-R1 exato; −3 do merged =
  84 gap-fills MT5 = superset, sem corrupção). **FASE 2 EXPERIMENTO
  RODADO** — `VisionMap/python/exit_study.py` NOVO + `tests/test_exit_study.py`
  (8 testes): matriz 4 alvos × 3 stops + baseline hmin, first-touch 96
  SL-primeiro, spread 0,20; artefatos
  `VisionMap/output/exit_study_20261228_trades.csv` (19069 linhas) +
  `exit_study_20261228_tables.md` (todas as tabelas). Suite final
  VisionMap **428 passed** (82s). Detalhe completo + achados no
  `dica.txt` (entry STOP).
- **Achado principal (para o relatório):** NENHUMA variante passa no
  critério do PLANO §2 (netR+PF+DD, ≥2 janelas). Melhor netR completo =
  `min/linha` 273,98R vs baseline 257,38R (vence netR+PF nas 2 janelas
  mas DD pior nas 2); hipótese «outra diagonal» vence no subconjunto
  diagonal (87,13R vs 34,42R) e na janela 1 (131,86 vs 63,28) mas
  **falha na janela 2** (140,04 vs 194,10) = instável → recomendação:
  não promover; seguir Fase 3/4/5.
- **RELAÇÃO ESCRITA (retomada 2026-12-28, «minha vez»):**
  `Docs/status/ANALISE-SAIDA-PROXIMA-DIAGONAL-20261228.md` — entrega
  oficial da §Fase 2, todas as tabelas + critério × variante + achados
  (4.1–4.6) + veredito **NENHUMA variante promove** (D54 intacto) +
  recomendação Fase 3/4/5. sync OK up-to-date; anúncio STREAM A no dica.
- **FASE 3 INICIADA (STOP do usuário «pare!» 2026-12-28):**
  (1) análise §4.1 pré-código escrita em
  `Docs/status/ANALISE-MODELO-DIRECAO-FASE3-20261228.md` (dataset B =
  todos os candidatos elegíveis 1 por lado/barra; label target-before-stop
  com saída hmin/p50; allowlist/denylist sem vazamento; embargo 97;
  baselines regra/|angle|/v2; métricas pick + AUC; critério de aceite
  congelado); (2) `VisionMap/python/r1_entry_study.py` EDITADO (modo
  `--candidates`, `CANDIDATE_COLUMNS`, refactor `entry_rows` →
  `_row_from_signal`, `_v2_features`, `candidate_rows`, CLI) —
  **NÃO TESTADO: suite não re-rodada após o refactor**.
- **Proximo passo (retomada em outro chat):** sync + anúncio STREAM A →
  **rodar suite VisionMap primeiro** (verificar refactor) → testes do modo
  candidates (paridade `rule_pick ∧ eligible` ≡ `entry_rows`) → `TREINO:`
  `--candidates` → `direction_model.py` → Fase 4/5 do PLANO.
- **Bloqueios:** (1) commit so com pedido (stage: 2 ANALISE novas +
  r1_entry_study + já pendentes r1/exit/diag_leg/auto_zonemap + dica +
  README + handoff TOUCHES + untracked PLANO/BACKTEST-R1/outputs);
  (2) restart uvicorn :8000 (fix B+C do /touches) + probe job
  8cb7d21d06ff = **exige PEDIDO**.
- **Invariantes:** API :8000 viva (nao matar); sujo alheio intacto;
  DECISIONS D54 (nenhum veredito novo); sync antes de commitar.


## 2026-12-29 STOP — Mapas TV por pasta (magic/tv_mapas) → zonemap exato

- **STOP do usuário** («salve tudo detalhado e para! tudo(stop) vamos continuar depois em outro chat!!!» → «certo» / «vamos»). Estado salvo detalhadamente, **NADA commitado por esta sessão**.
- **Onde parou (exato):** fluxo decidido com o usuário = capturas feitas pelo script CDP por mapa indo para magic/tv_mapas/ (subpasta por mapa e/ou -Tag), sem editor de imagem e sem extrair linha por pixel.
  - **Editados (sintaxe OK via 
ode --check e Parser PowerShell, NÃO testados ao vivo; Chrome CDP 9222 estava fechado):** VisionMap/study/Tradingview/tv.ps1 (-OutDir, -PageMatch com exit 6, repasse ao 	v.js) e 	v.js (aba visível por default / PAGE_MATCH antes de navegar, dump ars + ar_time_source do model TV, 	ext em LineToolText, captured_page_url).
  - **Editado (docs):** VisionMap/study/Tradingview/README.md documentando flags novas e aviso «ainda não rodado ao vivo».
  - **NÃO criados ainda:** VisionMap/python/tv_drawings_to_zonemap.py, 	est_tv_drawings_to_zonemap.py, pasta magic/tv_mapas/, overlays. Suíte pytest não rodada nesta sessão (só houve mudança JS/PS1/MD).
- **Handoff completo (ler primeiro no próximo chat):** Docs/status/HANDOFF-TV-MAPAS-20261229.md — tem evidências arquivo:linha do ZoneMapSource/	ouch_audit, a matemática exata do mapeamento u_tv → pos_csv (linear em barras, exata em fim de semana e projeção futura 2027), o design fechado do conversor/overlays em páginas, testes positivo/negativo e a ordem de retomada em 7 passos.
- **Próximo passo concreto:** .\sync.ps1 → anunciar STREAM A em dica.txt → rodar .\VisionMap\study\Tradingview	v.ps1 -Tag teste_bigmap -OutDir magic	v_mapas	este_bigmap ao vivo (se exit 5 = login manual do usuário na janela) e validar ars/ar_time_source vs point.index → implementar conversor + testes → suíte VisionMap verde → lote real e conferência visual dos overlays pelo usuário.
- **Observações:**
  - Durante esta sessão outra sessão CEO commitou 6ca0d48 (Fases 1–5 + B+C + kit CDP; 490 passed VisionMap) e 8aa1a3 (README CEO). Blocos antigos acima sobre 
1_entry_study --candidates «não testado» foram superados por 6ca0d48. Meus edits em 	v.ps1/	v.js estão não commitados por cima de 6ca0d48.
  - CSV dataset/XAUUSD_M15.csv local vai só até **2026-12-20 23:00** (não cobre 21–29/dez) — para validar até hoje usar --mt5 (_fetch_mt5 de zone_walker.py:222) ou CSV mais novo.
  - Sessão não leu PNGs via tool 
ead («this model does not support image input»): conferência visual final do overlay com o usuário.
- **Invariantes:** commit só com pedido explícito (stage seletivo, .\sync.ps1 antes); API :8000 viva (não matar); sujo alheio intacto; DECISIONS.md intacto.
- 2026-12-29 (~21:00) (**STOP 2 «salve e para AGORA! tudo(stop) vamos continuar depois em outro chat!!!» — TV MAPAS §8.11: 3 CORREÇÕES APLICADAS, 5 PASSED / 1 FAILED, BUG REAL DE `verticals[].time` REVELADO, NADA COMMITADO**): pedido anterior «comita e continue» foi cumprido com `15ee1cb` pushado (`a8aa1a3..15ee1cb`): Fixes 1-6 no conversor + Fix 5 no `tv.js` + segurança `*_state.json` (`git rm --cached` dos 3 com `jwt_refresh` + `.gitignore`) + handoff/README/dica. Nesta janela editei **só** `VisionMap/python/tests/test_tv_drawings_to_zonemap.py` (untracked, não commitado): (1) `_count_color` `tol=20`->`3` (**diagnóstico da §8.10.2 item 1 corrigido**: `z_culled` NÃO era desenhado; `tol=20` capturava AA da diagonal `(3,2,1)`->`(26,25,24)`; sem mudança em produção); (2) `r['ts']`->`r['timestamp']`; (3) filtro V futuras `> '2026-12-18T23:59:59Z'` (`startswith('2027')` deu 2==3 porque +10 dias cai em 28/dez). **Resultado:** `5 passed, 1 failed` (12,18 s); único failing `test_future_extrapolation_calendar` em `len(set(times)) == 3` -> `{'2026-12-18T21:45:00Z'}` para as 3 V futuras, embora `time_utc` e `pixel_x` sejam distintos — **bug real**: `verticals[].time` clampado em `bars.index[-1]`, provável `_pos_to_iso` chamado sem `cal` (`:102-130`, loop de `verticals` ~`:725+`, `_build_cal_index` `:156-193`); corrigir e validar `6 passed`. Próximo («minha vez»): `sync.ps1` + STREAM A em `dica.txt` -> corrigir `verticals[].time` com `cal` -> `pytest VisionMap/python/tests/test_tv_drawings_to_zonemap.py -q` (6 passed) -> regressão + suíte completa (timeout >=300000 ms, esperado 503) -> regenerar lote real 1x `--mt5 --mt5-count 50000` -> conferência visual PT -> commit **só com pedido explícito** (stage seletivo, nunca `*_state.json`). Sujo alheio, `DECISIONS.md` D56, `d55_*`, `MQL5/**` pausada, API `:8000` intocados. `sync.ps1` não rodado no STOP. Detalhes: `Docs/status/HANDOFF-TV-MAPAS-20261229.md` §8.11.