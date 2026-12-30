# Fase A — score causal `p` + gatilho HFT condicional · STOP 2026-12-29

> Status: **código + testes escritos, NÃO executados, NÃO commitados**. Usuário pediu
> «salve tudo detalhado e para! tudo(stop) vamos continuar depois em outro chat!!!».
> Continuar com **«minha vez»** noutro chat. Nenhum default, `VisionMap/DECISIONS.md`
> (D56, próximo livre D57), `/score` ou `MQL5/**` alterado. API `:8000` não mexida.

## 1. Contexto e decisão do usuário

- Análise §4.1 pré-código já escrita: `Docs/status/ANALISE-D55-HFT-PROBABILIDADE-20261229.md`.
- Achado bloqueador: `signal.highProb` (`MQL5/Engines/HftScalpStrategyEngine.mqh:662`) é flag SWING «1 a cada `InpHftSwingEvery=3` sinais», **não probabilidade**; `CHftScalpStrategyEngine.mqh:471` é estratégia de entrada independente (modo 5, RSI+Stoch M5), não gestão da R1; `runHft`/`runVisionMap` exclusivos em `MQL5/Quan5.mq5:347-351`; `InpHftUseVisionBias=false` (`MQL5/Config/RobotConfig.mqh:172`, engine `:601-617`) só bloqueia HFT contra direção VisionMap. Portanto «ativar HFT em alta probabilidade» exige primeiro um **score causal calibrado OOS (Fase A)**.
- Usuário confirmou `", sim vamos"` e na pergunta «Qual caminho iniciar agora (conforme ANALISE-D55-HFT-PROBABILIDADE-20261229.md §7)?» escolheu **`Fase A primeiro (Recommended)`**.
- Início da janela: `.\sync.ps1` → `Already up to date.` / `Everything up-to-date.` (`origin` = `https://github.com/Noturno22/TMTvision`, branch `feature/boom-strategy`, HEAD `a8aa1a3`). `git status` com sujo preexistente intacto (não commitar, nunca `git add -A`).
- Anúncio STREAM A anexado ao fim de `dica.txt` (linha 900). **Sessão paralela CEO (TV MAPAS)** escreveu depois nas linhas 902–904 e no README — **não tocar no trabalho dela**; este handoff tem nome próprio para não colidir.

## 2. Critérios congelados §3 (implementados, não ainda validados)

- População = R1 canônica do harness: `gen_mode_heuristic` + `filter_min_risk 6.0` + `DEFAULT_HEUR_GATES` (`ma_cross,ltf`) + `hmin/p50`, `simulate(max_open=1, spread=0.20)`, `FeatureBuilder(m15, h1)` + `day_ids`, idêntico a `d55_causal_gate.py`.
- Rótulo `y=1` = TP antes de SL no walk de `MAX_HOLD_BARS = 96` barras SL-primeiro (`exit_study._walk`); `reason ∈ {target, stop, timeout}`, timeout → `y=NaN`. Sem `label`, MFE/MAE pós-entrada nem features `> i`.
- Allowlist fechada de 16 features em `d55_prob_score.ALLOWLIST`: `d55_quadrant`, `d55_breakout`, `d55_rsi_signed`, `d55_poc_dist_atr`, `angle_deg`, `lado`, `rr`, `risk_atr`, `dist_level_atr`, `atr14`, `h1_bias_aligned`, `ema9_21_aligned`, `bar_range_atr`, `touch_count_50`, `bars_since_touch`, `in_range`.
- `DENYLIST` explicita (`label`, `outcome_96`, `mfe_atr`, `mae_atr`, `ret_atr`, `v2_label`, `y`, `r_net`, `reason`, `timestamp`, `bar_index`, `zone_id`, `source`, `entry`, `sl`, `tp`, `level`, `direction`, `month`).
- 10 folds mensais `2026-03..2026-12` via `walkforward_splits` + embargo ≥ `EMBARGO_BARS = 97` em `bar_index` (atravessando fins de semana) + H1/H2 de D56; `LogisticRegression(C=1.0) + StandardScaler` + Platt (`fit_calibrator`) ajustado **só em `tr_val`** de cada fold.
- `TAU = 0.50` pré-registrado; `calibration_criteria`: AUC(model) > AUC(constante) em ≥ 8/10 folds, decis monotônicos, `n_high_p ≥ 50` → `CALIBRADO`, senão `INSUFICIENTE` (para o projeto antes de qualquer wiring HFT).
- Lucro D24 adaptado (`profit_criteria`): `netR ≥`, `PF ≥`, `n ≥ 50`, `maxDD ≤ 1,2×`, **sem queda de `n`** em `oof_full`, `oof_H1`, `oof_H2`.
- A4 = gestão condicional dentro do R1 (`_scale_variant_signals`, `exit_mode="scale"` quando `p ≥ τ` e o dist aproxima-se mais que a linha sob `MIN_RR`); A5 = scalp overlay no **mesmo lado** (`_scalp_overlay_r`, `HFT_SCALP_ATR=0.50`, `HFT_SCALP_BARS=8`, `HFT_SCALP_WEIGHT=0.5`, nunca troca lado), grade custo `spread ∈ {0.20,0.30,0.50}` × `commission_r ∈ {0.00,0.05,0.10}`, base `0.05`.
- Veredito final: `INSUFICIENTE_CALIBRACAO` | `KEEP` (calibração + A4 ou A5 `PASS` estrito nos 3 recortes) | `NAO_PROMOVER`; `promote=False`, `decisions_md_untouched=True`, `mql5_untouched=True`.

## 3. Arquivos criados nesta janela (ambos untracked)

### 3.1 `VisionMap/python/d55_prob_score.py` (811 linhas)

- Constantes: `MAX_OPEN=1`, `EMBARGO_BARS=MAX_HOLD_BARS+1=97`, `WALK_BARS=MAX_HOLD_BARS=96`, `MIN_TRAIN_MONTHS=6`, `TAU=0.50`, `MIN_DECILES_N=20`, `N_DECILES=10`, `MIN_CALIB_FOLDS=8`, `MIN_OOS_HIGH_P=50`, `HFT_*`, `DEFAULT_MAPS` (5 mapas: `ref`, `bigmap`, `big_view`, `minmap_m15big`, `auto_20260515`).
- Funções: `_clean_features`, `_impute_fit`, `_impute_apply`, `fit_fold`, `fold_splits`, `decile_table`, `calibration_criteria`, `_scalp_overlay_r`, `_metrics_from_r`, `profit_criteria`, `build_population`, `_scale_variant_signals`, `run`, `_fmt`, `format_markdown`, `main` (CLI).
- CLI padrão: `--m15 dataset/XAUUSD_M15.csv --m5 dataset/XAUUSD_M5.csv --h1 dataset/XAUUSD_H1.csv`, `--map name=path` (repetível, default `DEFAULT_MAPS`), `--spread`, `--min-risk-usd`, `--embargo-bars`, `--min-train-months`, `--report Docs/status/RELATORIO-FASE-A-PROB-SCORE-20261229.md`, `--json VisionMap/output/fase_a_prob_score_summary.json`, `--csv VisionMap/output/fase_a_prob_score_oof.csv`.

**Correções aplicadas durante a escrita (antes do STOP):**
1. `run()` ganhou parâmetro `gates: tuple[str, ...] = DEFAULT_HEUR_GATES` e `result["config"]["gates"] = list(gates)` — antes daria `NameError: gates` (não era parâmetro nem global).
2. Adicionado `from VisionMap.python.zone_sources import build_source` — `build_population` chamava `build_source` sem import.
3. `_scale_variant_signals` reescrita com chave `(bar_index, direction)` (dedup garante unicidade) em vez de tupla com `float(tp)`; assinatura agora `(signals, pop, atr, m15, high_mask)` (removido `builder` não usado); `risk = abs(entry - sl)` e guarda `atr_i > 0`.
4. Removida linha morta `oof_signals = [s for s, keep in zip(signals, np.zeros(...)) ...]` em `run()`.
5. Criado `_metrics_from_r(rs)` para A5 em vez de `metrics_from_trades([])` + atualização manual; `profit_criteria` usa `d24_criteria` + `checks["no_n_drop"]`.

**Ainda NÃO verificado (checar na retomada antes/ao rodar):**
- Atributos de `D55GateCtx` / retorno de `d55_decision`: `.poc_v`, `.quadrant`, `.breakout_filtered`, `.rsi_v`, `.lado`.
- `FeatureBuilder.bar_features(i)` chaves `atr14`, `h1_bias`, `ema9_21_state`, `bar_range_atr`, `in_range`; `touch_stats(i, z, tol)` chaves `touch_count_50`, `bars_since_touch`.
- `zone_lookup(src, i, z.zone_id)` atributos `z.kind`, `z.angle_deg`; `_dist_exit(DEFAULT_EXIT_VARIANT, d, z, cscore)` retorno com `.target_atr`.
- `fit_calibrator(y[tr_val], p_raw_val)` retorno com `.get("method")`/`.get("reason")`; `m._early_stop_slice(tr_res, pd.DataFrame({"timestamp": timestamps}))` com `timestamps` de comprimento total da população.
- `walkforward_splits(df, min_train_months=..., embargo_bars=...)` assinatura e número real de folds (pode ser 9 ou 10).
- `Signal.r_net` / `t.entry_bar`, `t.r_net` em `simulate(...).trades`.

### 3.2 `VisionMap/python/tests/test_d55_prob_score.py` (9 testes, NÃO RODADOS)

1. `test_allowlist_closed_and_denylist_enforced` — allowlist fechada, NaN, coluna ausente → `ValueError`.
2. `test_decile_table_monotonic_positive_and_negative` — sintético crescente/decrescente e `n<20`.
3. `test_calibration_criteria_frozen_thresholds` — 8/10, <8, `n<50`, não-monotônico.
4. `test_fit_fold_calibrates_only_on_train_val_and_is_causal` — perturbar `y[te]` não altera `p_cal[te]`; `info["n_val"] > 0`.
5. `test_fold_splits_embargo_97_bars` — gap ≥ 97 em `bar_index`.
6. `test_profit_criteria_requires_no_n_drop` — PASS/FAIL/INCONCLUSIVO.
7. `test_metrics_from_r_matches_exact_values` — valores exatos.
8. `test_scalp_overlay_same_side_cost_and_no_lookahead` — custo reduz R e barras futuras alteradas não mudam R.
9. `test_build_population_causal_labels_and_dedup` — zonemap JSON sintético em `tmp_path`, dedup `(bar_index, direction)`, `y` causal; usa `gates=()`.
10. `test_format_markdown_smoke` — renderiza sem KeyError.

> Atenção: `fold_splits` no teste 5 espera `len(splits) == 9` para `n=300` com `min_train_months=1` — ajustar ao resultado real de `walkforward_splits` na primeira execução. Teste 9 usa JSON mínimo (`validation.passed`, `horizontals`, `time_range`); se `ZoneMapSource` exigir mais campos, completar a fixture.

## 4. Estado de verificação / bloqueios

- **Nenhum comando de teste, compileall ou OOS foi executado** por ordem de STOP do usuário.
- Nenhum relatório/JSON/CSV de Fase A gerado (`Docs/status/RELATORIO-FASE-A-PROB-SCORE-20261229.md`, `VisionMap/output/fase_a_prob_score_summary.json`, `VisionMap/output/fase_a_prob_score_oof.csv` ainda não existem).
- Baseline da última suíte completa conhecida: **500 passed** (177,59 s) antes da janela D55 causal; **497 passed** (101,90 s) na janela D56; sessão paralela TV MAPAS pode ter mudado isso depois — sempre re-medir.
- Sujo alheio intacto; `sync.ps1` rodado só no início; nada commitado/pushado.

## 5. Próximo passo exato («minha vez» em outro chat)

1. `.\sync.ps1` + `git status --short` + anunciar `STREAM A ...` em `dica.txt` (**anexar no fim**, sem apagar linhas da sessão paralela TV MAPAS); ler este handoff + `Colaboradores/CEO/README.md` ( entrada do topo ) + `Docs/status/ANALISE-D55-HFT-PROBABILIDADE-20261229.md` §3.
2. Rodar `python -m compileall VisionMap/python/d55_prob_score.py` e `python -m pytest VisionMap/python/tests/test_d55_prob_score.py -q`; corrigir assinaturas/atributos listados em §3.1 e fixtures dos testes.
3. Rodar suíte `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q` (timeout ≥ 300000 ms) até verde.
4. Rodar OOS: `python -m VisionMap.python.d55_prob_score --m15 dataset/XAUUSD_M15.csv --m5 dataset/XAUUSD_M5.csv --h1 dataset/XAUUSD_H1.csv` (usa `DEFAULT_MAPS`); inspecionar `Docs/status/RELATORIO-FASE-A-PROB-SCORE-20261229.md`, `VisionMap/output/fase_a_prob_score_summary.json`, `VisionMap/output/fase_a_prob_score_oof.csv`.
5. Registrar veredito (`INSUFICIENTE_CALIBRACAO` / `NAO_PROMOVER` / `KEEP`) em `dica.txt` (resumo) + `Colaboradores/CEO/README.md` + este handoff. **Nunca** promover default, **nunca** escrever novo veredito em `VisionMap/DECISIONS.md` (D56, próximo livre D57) sem o processo do gate, **nunca** tocar `MQL5/**` pausada, **nunca** matar uvicorn `:8000`.
6. Se `INSUFICIENTE_CALIBRACAO`: **parar antes de qualquer wiring HFT** e reportar ao usuário. Commit/push **só com pedido explícito**, stage seletivo (nunca `git add -A`).

---

## 6. ATUALIZAÇÃO 2026-12-29 ~20:23 → STOP (2ª janela — RETOMADA e NOVO STOP; PREVALECE SOBRE §3.1/§3.2/§4/§5)

> Usuário retomou com «minha vez»/«sim vamos»/«certo»/«sim» e depois mandou
> **«salve tudo detalhado e para! tudo(stop) vamos continuar depois em outro chat!!!»**
> e perguntou a frase para continuar. Parar imediatamente. Para continuar noutro chat basta dizer **«minha vez»** (ou `minha vez — Fase A score causal, seguir HANDOFF-FASE-A-PROB-SCORE-20261229.md §6`).

### 6.1 O que foi feito e verificado nesta janela

- `.\sync.ps1` OK (`Already up to date.`, `Everything up-to-date`); anúncio `STREAM A assumida por CEO (opencode) em 2026-12-29 20:23` anexado em `dica.txt` via .NET `AppendAllText` UTF-8 sem BOM.
- `.\sync.ps1` na retomada do novo chat: opcional conforme §5/§3.1 do AGENTS.md (rodar `.\sync.ps1` + `git status --short` + anúncio `STREAM A ...` em `dica.txt`), **sem tocar no índice git**.
- **Sessão paralela TV MAPAS segue viva** (anúncio dela 20:05; também escreve no topo de `Colaboradores/CEO/README.md` e em `HANDOFF-TV-MAPAS-20261229.md` §8.8/§8.9). Ela é dona de `tv_drawings_to_zonemap.py`, `test_tv_drawings_to_zonemap.py`, `tv.js`, `tv.ps1`, `.gitignore` e das deleções **staged** (`D `) de `VisionMap/study/Tradingview/tv_*_state.json`. `VisionMap/DECISIONS.md` está ` M` (sujo de D56). **Nunca** `git add -A`, nunca commitar/stagiar/reverter arquivos dela. Commit/push **só** com pedido explícito do usuário.
- Arquivos da Fase A (`d55_prob_score.py`, `test_d55_prob_score.py`, este handoff) estão **untracked** — `git diff` não mostra nada deles; as edições já estão salvas no disco.
- API `:8000` não tocada; `DEFAULT_*` e `/score` intactos; `MQL5/**` não tocado por esta janela.

**Verificações feitas (resolvem todos os itens de §3.1):**
- `fit_calibrator(y, p)` / `apply_calibration(p, calib)` de `VisionMap/python/calibration.py`: compatíveis com `fit_fold` (`.get("method")` ∈ `none/platt/isotonic`, `.get("reason")`). Emite `FutureWarning` sklearn 1.10 (`'C' was deprecated` em `LogisticRegression`) — **não-bloqueante**, vem de `calibration.py`, não mexer agora.
- `m._early_stop_slice` e `walkforward_splits` (`model.py`): exigem `df["timestamp"]` **datetime** (`walkforward_splits` usa `.dt.to_period("M")`); `model.MIN_TRAIN_MONTHS = 6`. Corrigido em `build_population`: `"timestamp": pd.Timestamp(m15.index[i])` (`month` continua string `str(m15.index[i])[:7]`).
- `_dist_exit(DEFAULT_EXIT_VARIANT, d, z, cscore)` retorna **tupla `(target_atr, stop_atr) | None`**, NÃO objeto `.target_atr`. Corrigido: `"target_atr": (float(exit_atr[0]) if exit_atr is not None else float("nan"))`.
- `d55_decision` (`d55_causal_gate.py:155`) e `FeatureBuilder.bar_features`/`touch_stats`: OK (teste 4 de causalidade passou). `lado` em `d55_causal_gate.py` = `"acima"` se `direction > 0` senão `"abaixo"` → feature `lado` numérica (±1) espelha sinal de `direction`; causal, mantido por paridade D56.
- `DEFAULT_WARMUP = 850` (`zone_walker.py:54`) e `gen_mode_heuristic` só itera `i` em `range(850, len(m15))` (`backtest_compare.py:528`)! População real só tem sinais a partir de `bar_index >= 850` (fim out/2025), por isso com `MIN_TRAIN_MONTHS=6` os folds saem `2026-03..2026-12` (10 folds).

### 6.2 Edições já salvas em `VisionMap/python/d55_prob_score.py`

1. `build_population`:
   - cria `lines_by_key[(i, d)] = [float(zz.price_at(i)) for zz in src.zones_at(i)]` por sinal deduplicado e devolve `meta["lines_by_key"]`;
   - `"timestamp": pd.Timestamp(m15.index[i])` (datetime64) e `"target_atr": float(exit_atr[0])` (ou `nan`);
   - **Atenção (bug latente menor)**: linha final `df = pd.DataFrame(rows).sort_values(["bar_index", "direction"])` lança `KeyError: 'bar_index'` se `rows == []` (0 sinais). Sugestão: antes do sort, `if not rows: raise ValueError("build_population: 0 sinais R1 na populacao")` (ou montar DataFrame vazio com colunas). Não muda população não-vazia.
2. `_scale_variant_signals` — assinatura atual:
   `(signals, pop, atr, m15, high_mask, lines_by_key=None)`.
   - Constrói `high_targets = {(bar_index, direction): target_atr}` de `pop.loc[high_mask]`;
   - Para sinal `s` cuja chave `(s.entry_bar, s.direction)` está em `high_targets` com `tgt_atr` finito e `> 0`: `lines = lines_by_key.get(key) or [s.level]`; `atr_i = atr[i]`, `risk = abs(s.entry - s.sl)`, `near = s.entry + d*tgt_atr*atr_i`; exige `closer` (`near < s.tp` buy / `near > s.tp` sell) e `passes_min_rr` (`near` ≥/≤ `s.entry + d*MIN_RR*risk`); chama `alt = _make_signal(i, d, s.level, float(closes[i]), atr_i, lines, s.zone_id, exit_atr=(tgt_atr, risk/atr_i), exit_mode="scale")` e só usa `alt` se `alt is not None and alt.tp2 > 0.0` (preservando `alt.source = s.source`, `alt.score = s.score`); senão mantém `s` original.
   - Semântica confirmada de `_make_signal` (`backtest_compare.py:225-289`): para `scale` usa **SL de linha** `sl = level - SL_ATR_MULT*atr_i` (`SL_ATR_MULT=0.5`, `MIN_RR=1.5`), `risk = close - sl`, `tp` = `_tp_beyond(lines, close, risk, direction)` (linha além de `MIN_RR*risk`) e só faz split (`tp2=tp_linha`, `tp=tp_near`) se `tp_near` for mais perto que `tp` **E** passar na guarda `MIN_RR` interna com `risk` de linha. Como a guarda interna também roda e `tp2=0` força fallback para `s`, não há risco de trade inválido. (Obs.: em `gen_mode_heuristic` default `hmin`, `s.sl` já é SL de linha.)
3. `run()`:
   - chama `build_population(..., gates=gates)` e `_scale_variant_signals(signals, oof, meta["atr"], m15, p_oof >= TAU, lines_by_key=meta["lines_by_key"])` (conferir posição exata no arquivo se necessário — já passa `lines_by_key=meta["lines_by_key"]`);
   - `auc_b` do fold corrigido para `0.5 if np.unique(y[te_res]).size == 2 else None` (antes chamava `roc_auc_score` sobre vetor `p_base` constante → ValueError). **Nota**: `calibration_criteria` compara AUC do modelo contra AUC do baseline (`0.5`) em ≥8/10 folds — conferir se `calibration_criteria` trata `None` sem `TypeError` caso algum fold OOS tenha classe única (na prática improvável em meses cheios, mas checar leitura de `calibration_criteria` ao rodar).

### 6.3 Edições já salvas em `VisionMap/python/tests/test_d55_prob_score.py` (agora 11 testes)

- Importado `_scale_variant_signals` (junto de `MIN_RR`? **não** importado — se precisar usar `MIN_RR` no teste, importar de `VisionMap.python.backtest_compare`).
- `test_fold_splits_embargo_97_bars` reescrito e **PASSOU**: usa `pd.bdate_range("2026-01-01", "2026-06-30")` (6 meses — necessário porque `walkforward_splits`/`model` impõem mínimo de 6 meses ou `min_train_months` passado; a fixture atual usa 6 meses para não dar `SystemExit`), 8 timestamps/dia de 3h em 3h (09h..30h? ver corpo real no arquivo — `pd.date_range` com `freq="3h"` por dia útil gerado no teste), `bar_index` sequencial, confere `months == sorted(set(meses))[1:]` (ou conforme código salvo) e embargo `>= EMBARGO_BARS` em `bar_index`.
- Teste 9 (`test_build_population_causal_labels_and_dedup`) ganhou asserts: `pd.api.types.is_datetime64_any_dtype(pop["timestamp"])` e chaves `(bar_index, direction)` cobertas em `meta["lines_by_key"]`.
- Novo `test_scale_variant_only_changes_high_p_and_preserves_risk_and_lines` adicionado no fim do arquivo (testa sinal high-`p` alterado com `tp2` e sinal fora da máscara intacto por identidade `out[1] is far`).

### 6.4 1ª execução real feita (antes do STOP) — resultado exato

Comandos executados (PowerShell):
- `& .\PythonAI\.venv\Scripts\python.exe -m compileall -q VisionMap/python/d55_prob_score.py` → **OK**.
- `& .\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests/test_d55_prob_score.py -q` → **8 passed, 3 failed em 14,76 s** (apenas 2 warnings `FutureWarning` de `'C'` do sklearn).
- **Ainda NÃO rodados**: suíte completa `VisionMap/python/tests` nem OOS (`python -m VisionMap.python.d55_prob_score ...`). Nenhum relatório/JSON/CSV de Fase A gerado.

**As 3 falhas — causa raiz provada e fix exato planejado (fixtures/teste, NÃO afrouxar §3):**

1. `test_decile_table_monotonic_positive_and_negative` — falhou `assert mono_bad is False` (`mono_bad` veio `True`).
   - Causa: `decile_table` usa `pd.qcut` **nos valores de `p`** — bins por valor de `p`. A fixture `_pop_df(200, increasing=False)` só invertia a ordem de `p` antes de sortear `y ~ Bernoulli(p)`, o que apenas permuta as linhas e mantém a mesma distribuição de `y` dentro de cada bin de `p` → monotonicidade vira sorte (com seed 7 saiu monotônico).
   - Fix no teste: usar `p = np.linspace(0.05, 0.95, 200)` **ascendente** nos dois casos e rótulos determinísticos: positivo `y = (np.arange(200) >= 100).astype(float)` (bins 0–4 win_rate 0,0, bins 5–9 win_rate 1,0 → `mono is True`); negativo `y = (np.arange(200) < 100).astype(float)` com o mesmo `p` ascendente (bins 0–4 = 1,0 → `mono is False`).

2. `test_build_population_causal_labels_and_dedup` — falhou `KeyError: 'bar_index'` em `pd.DataFrame(rows).sort_values(...)` porque `signals` veio **vazio**.
   - Causa provada: `_m15(960)` tem `close = 100 + 3*sin(k/7) + 0.01*k`; como `gen_mode_heuristic` só varre `i >= DEFAULT_WARMUP = 850` (restam só `850..959` = 110 barras), em `k >= 850` `close` fica sempre `>= ~105,5` (`100 - 3 + 8,5`). As horizontais fixas `102.0` e `98.0` nunca ficam a `<= HEUR_MAX_DIST_ATR*ATR` (`1.0 * ~2,4`) do preço nesse trecho → 0 candidatos (além de exigir `recent_touch` e `_reaction`: buy `l <= lv + tol and c > lv and c >= o`, sell `h >= lv - tol and c < lv and c <= o` com `tol = TOL_ATR_MULT*atr_i` = 0).
   - Fix na fixture do teste 9 (manter `gates=()` e os asserts novos): usar preço sem drift e candles realistas de tendência para `c >= o` nas subidas e `c <= o` nas descidas, por exemplo construir `_m15` próprio no teste (960 barras DatetimeIndex M15 ou usar `_m15(960)` e sobrescrever colunas): `c = 100.0 + 3.0*np.sin(np.arange(960)/7.0)`, `o = pd.Series(c).shift(1).fillna(c[0]).to_numpy()`, `h = np.maximum(o, c) + 0.8`, `l = np.minimum(o, c) - 0.8`; horizontais em **`101.5` e `98.5`** (oscilação ±3 cruza as duas várias vezes em `i ∈ [850, 960)`; distância entre elas `3,0` vs `need ≈ 1,5*risk_linha` com `risk_linha ≈ 0,5*ATR + (c - lv)` → passa `MIN_RR` para buy em `98.5`→TP `101.5` e sell em `101.5`→TP `98.5`). Se ainda houver assimetria (poucos sells ou 0 sinais), conferir `gen_mode_heuristic` linhas 562–600 (como escolhe `d` e direção — buy exige `d > 0` e `_reaction` buy) e ajustar níveis/fase. Se houver dedup esperado, lembrar que `pooled` deduplica por `(entry_bar, direction)` antes de montar `rows`, então `len(pop) == len(signals)` e sem duplicatas `(bar_index, direction)` valem sempre.

3. `test_scale_variant_only_changes_high_p_and_preserves_risk_and_lines` — falhou `a.tp2 == 0.0` (esperava `s.tp`).
   - Causa: a fixture usou `target_atr = 1.0` (`near ≈ entry + 2,4`) que **não passou** na guarda `MIN_RR` (corretamente!): `level = entry - 1.0` e `SL_ATR_MULT=0.5` com `atr ≈ 2,4` dão `sl_linha ≈ entry - 2,2`, `risk_linha ≈ 2,2`, `need ≈ entry + 3,3 > near`. Como não dividiu, `_scale_variant_signals` manteve `s` (`tp2 = 0`).
   - **Armadilha extra na mesma asserção seguinte** (`assert a.sl == pytest.approx(s.sl)`): `_make_signal` recalcula `sl = level - 0.5*atr_i` e `tp` via `_tp_beyond(lines, ...)`. Na fixture antiga `s.sl = entry - 2.0` ≠ `sl_linha ≈ entry - 2.2` → passaria `tp2` mas falharia em `a.sl`!
   - Fix exato na fixture: `atr50 = float(atr[50])`; montar `s` com `entry = float(m15["close"].iloc[50])`, `level = entry - 1.0`, `sl = level - 0.5*atr50` (SL de linha real da R1), `tp = entry + 25.0` (ou calcular `s` via `_make_signal(50, +1, level, entry, atr50, [level, entry+25.0], "z")` para garantir `tp` idêntico!); `pop` com `target_atr = 2.5` (→ `near = entry + 2.5*atr50 ≈ entry + 6,0`, que está entre `need ≈ entry + 3,3` e `tp ≈ entry + 25`); `lines = {(50, 1): [level, float(s.tp)]}`. Asserções esperadas então válidas: `out[1] is far`, `a.entry == s.entry`, `a.sl == s.sl`, `a.tp2 == s.tp`, `a.tp ≈ entry + 2.5*atr50` (`< a.tp2`) e `a.tp >= entry + MIN_RR*(a.entry - a.sl) - 1e-9`.

### 6.5 Sequência exata na retomada («minha vez» em novo chat)

1. Ler `AGENTS.md`, rodar `.\sync.ps1` (ou `git pull origin feature/boom-strategy` — nunca forçar/limpar índice) + `git status --short`; anexar `STREAM A assumida por CEO ...` em `dica.txt` (append-only UTF-8 sem BOM). Ler **esta §6** (prevalece), `Colaboradores/CEO/README.md` (topo) e `ANALISE-D55-HFT-PROBABILIDADE-20261229.md` §3. Conferir `dica.txt` tail para ver se TV MAPAS está rodando teste pesado (>10 min → avisar `TREINO:` em `dica.txt`).
2. Aplicar os 3 fixes de fixture acima (+ guarda opcional `if not rows: raise ValueError(...)` em `build_population`) e rodar:
   `& .\PythonAI\.venv\Scripts\python.exe -m compileall -q VisionMap/python/d55_prob_score.py; & .\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests/test_d55_prob_score.py -q`
   (esperado: 11 passed).
3. Rodar suíte completa até verde (timeout ≥ 300000 ms; se testes de TV MAPAS estiverem em edição pela sessão paralela, identificar falhas exclusivamente de `test_tv_drawings_to_zonemap.py` e reportar separadamente sem mexer nelas):
   `& .\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q`
4. Rodar OOS (defaults já são estes; CLI em §3.1):
   `& .\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.d55_prob_score --m15 dataset/XAUUSD_M15.csv --m5 dataset/XAUUSD_M5.csv --h1 dataset/XAUUSD_H1.csv`
   Saídas: `Docs/status/RELATORIO-FASE-A-PROB-SCORE-20261229.md`, `VisionMap/output/fase_a_prob_score_summary.json`, `VisionMap/output/fase_a_prob_score_oof.csv` (garantir que o diretório `--json` seja criado pelo script — se `main()` não fizer `mkdir(parents=True, exist_ok=True)`, criar diretório ou corrigir `main()`). Os 5 `DEFAULT_MAPS` foram conferidos com `Test-Path` = True nesta janela, assim como os 3 CSVs.
5. Analisar `final_verdict` (`INSUFICIENTE_CALIBRACAO` | `KEEP` | `NAO_PROMOVER`), AUC/Brier/calibração por fold, decis, `n_high_p`, B0 vs A4/A5 e grid de custos A5 em `oof_full/H1/H2`. Se `INSUFICIENTE_CALIBRACAO`: **PARAR antes de qualquer wiring HFT**.
6. Registrar veredito e números em `dica.txt` (append UTF-8 sem BOM), nova entrada no topo de `## Última atividade` em `Colaboradores/CEO/README.md` (preservando entradas da TV MAPAS) e neste handoff. **Nunca** promover `DEFAULT_*`/`/score`, **nunca** mexer em `MQL5/**` pausada ou matar API `:8000`, **nunca** editar `VisionMap/DECISIONS.md` (D56; próximo livre D57 — arquivo ` M` por outra janela). Commit/push **só com PEDIDO explícito**, stage seletivo (nunca `git add -A`).
