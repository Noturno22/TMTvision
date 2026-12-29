# HANDOFF — Fase 4 (Tabela de saída condicional) PAUSADA pelo usuário (2026-12-28)

> **Motivo da pausa:** usuário pediu literalmente: *"salve tudo detalhado e para!
> tudo(stop) vamos continuar depois em outro chat!!!"*.
> **Como retomar:** dizer «minha vez» (ler este handoff + `Colaboradores/CEO/README.md`
> + `AGENTS.md` §5: pull obrigatório `.\sync.ps1` / `git pull origin feature/boom-strategy`,
> `git status`, anunciar `STREAM A assumida por CEO (retomada Fase 4 pausada) em <data hora>`
> em `dica.txt` via append ASCII binário).
> **Nada foi commitado. `VisionMap/DECISIONS.md` intacto (último = D54).**

---

## 1. Restrições permanentes (valem na retomada)

- **Commit SOMENTE com PEDIDO explícito do usuário** (hoje há trabalho acumulado de várias
  fases sem commit — não commitar nada por conta própria).
- **API `:8000` viva — NÃO matar** uvicorn PIDs **3600** e **1016**.
- **`VisionMap/DECISIONS.md`:** intocado na Fase 4 (**D54 é o último**). Só a **Fase 5
  (protocolo D24)** pode gerar decisão nova, append-only, **relendo o FIM imediatamente
  antes de editar**.
- **`sujo alheio` intacto — não reverter/limpar/commitar:**
  `MQL5/**`, `Config/**`, `Dashboard/src/screens/StrategyScreen.tsx`, `magic/**`,
  `Docs/status/HANDOFF-F2-*`, `HANDOFF-ITEM5-*`, `HANDOFF-TOUCHES-*`,
  `PythonAI/api/routes/zonemap.py` + `test_zonemap_routes.py`,
  `VisionMap/python/auto_zonemap.py`, `diag_leg_study.py`, `test_diag_leg_study.py`,
  `artifacts/**` (`zone_model_v2.*`, jsonl, csv — nunca sobrescrever),
  deletions em `magic/diagonais/`, etc.
  - **`VisionMap/python/live_features.py` e `test_live_features.py` aparecem `M` no
    `git status`, mas são sujeira ANTERIOR a esta etapa da Fase 4 (já estavam modificados
    por trabalho anterior de live_features/Fase 1b). NÓS NÃO EDITAMOS `live_features.py`
    na Fase 4** — decisão consciente: `r1_signal` já delega a `signal_r1.heuristic_signal_at`
    e captura `ValueError` → `None`. Não "limpar" nem reverter.
- **Nunca sobrescrever** `VisionMap/output/r1_entries_20261228.csv` (1586 linhas).
- **Append em `dica.txt`:** sempre via Python binário **ASCII puro**
  (`.\PythonAI\.venv\Scripts\python.exe -c "open('dica.txt','ab').write((linha+'\n').encode('ascii'))"`),
  NUNCA `>>` do PowerShell.
- Ferramenta `read` trunca em ~4KB → usar `limit` entre 15 e 30.
- Workdir: `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5`.
  Python: `.\PythonAI\.venv\Scripts\python.exe` (rodar pytest/módulos da raiz `Quan5`).

---

## 2. O que JÁ ESTÁ PRONTO na Fase 4 (não refazer)

### 2.1 Análise §4.1 congelada (antes do código e antes de qualquer run)
- Arquivo: `Docs/status/ANALISE-TABELA-SAIDA-CONDICIONAL-FASE4-20261228.md` (untracked).
- §§1–10 contêm: problema/alternativas/riscos, chave causal L0–L3
  `(direcao, conf_band, angle_band, kind_alvo)`, backoff L3→L2→L1→L0, shrinkage com prior do
  pai em float64 não arredondado (`K_PRIOR=30`, `COND_K_PRIOR=30`), `MIN_N=30` em **todo**
  nível **e na raiz** (raiz `()` ausente → tabela `{}`), labels pré-stop com SL primeiro,
  braços, OOF com duplo embargo, métricas, critério congelado de aptidão e desempates.
- Ajustes finais pré-run JÁ incorporados no doc:
  - `CondExitSpec.level` é **`str`** `"L3"|"L2"|"L1"|"L0"` e `key_used` é a tupla casada;
  - `target_atr <= 0` ou `stop_atr <= 0` (ex. `mae_p50 == 0` no `cond`) → `None`;
  - `table={}` explícito **nunca** cai na `EXIT_COND_TABLE`; `table=None` usa a global;
  - fórmulas exatas de `label_bars` e `label_exit_bar`, cross-check 100% com `_walk`;
  - `kind_alvo_of` recebe `[(kind, price), ...]` com `min_rr` (`MIN_RR` nos chamadores);
  - Janela A = `fold_months[:len//2]` (`2026-03`..`2026-07`), B = `fold_months[len//2:]`
    (`2026-08`..`2026-12`), filtradas por `entry_time` inclusivo após `simulate` contínuo;
  - `slice_improvement` exige `netR_X > netR_B0` **estrito** (sem epsilon), `PF_X >= PF_B0`,
    `maxDD_X <= maxDD_B0`, `n_X >= n_B0`.

### 2.2 Código implementado e testado
1. **`VisionMap/python/diag_exit.py`** (modificado):
   - `COND_VARIANTS = ("cond", "cond_line")`,
     `VALID_EXIT_VARIANTS = frozenset(VARIANT_SPEC) | frozenset(COND_VARIANTS)`,
     `COND_K_PRIOR = 30`.
   - Marcadores `# BEGIN EXIT_COND_TABLE` e `# END EXIT_COND_TABLE` envolvendo
     **`EXIT_COND_TABLE: dict[tuple, dict[str, float | int]] = {}` (AINDA VAZIA `{}` — NÃO EMBUTIDA AINDA)**.
   - `CondExitSpec` (frozen dataclass + `.rr`), `cond_band_of` (`low`<=1, `mid`==2, `high`>=3,
     None/NaN→None), `angle_band_of` (`<30`, `30-45`, `45+`, `n/a` — paridade com
     `exit_study._angle_band`), `parse_lines_ahead`, `kind_alvo_of`, `cond_exit_for`,
     `build_cond_table`, `format_cond_table_literal`.
   - `_as_bool_mask` e `build_cond_table` usam `.to_numpy(dtype=bool, copy=True)` (bug de
     array read-only do pandas/CoW **já corrigido**).
   - CLI `_main`: `--check` legado intacto (quando passado, mesma saída e códigos), novo
     `--check-cond --entries <csv> --m15 <csv>` (reconstrói via `attach_exit_labels` +
     `build_cond_table` e compara com `EXIT_COND_TABLE`; retorna 0/1).
   - `EXIT_TABLE`/`VARIANT_SPEC`/`ExitSpec`/`exit_for`/`build_table` legados **intocados**.
2. **`VisionMap/python/backtest_compare.py`** (modificado):
   - `EXIT_MODES = ("linha", "dist", "hmin", "hdist", "scale", "cond")`.
   - `_make_signal(..., exit_mode="linha", *, cond_fallback="linha", fallback_atr=None)`:
     ramo `cond` após passar pelo drop da linha (`sl`, `risk`, `tp` line) → guarda
     `target_atr >= MIN_RR * stop_atr` **sem epsilon** → `sl_c`/`tp_c` em ATR com `tp2=0.0`;
     senão fallback `linha` (mantém SL/TP linha) ou `hmin` (usa `fallback_atr` com guarda `MIN_RR`).
     Valida `exit_mode in EXIT_MODES` e `cond_fallback in ("linha","hmin")` (`ValueError`).
   - `_resolve_exit_atr(..., cscore=None, cond_table=None)` — pass-through para legado;
     para cond resolve `table` (dict/callable/`_diag_exit.EXIT_COND_TABLE`), `kind_alvo` com
     `MIN_RR`, `cs = confluence_score(...)` inclusive em horizontais, `stp_linha_atr`, retorna
     `None` se `spec` None ou `spec.target_atr < MIN_RR*spec.stop_atr`.
   - `gen_mode_heuristic(..., cond_table=None, cond_fallback="linha")` validado e chamando
     `_resolve_exit_atr`/`fallback_atr` (legado preservado).
   - `render_report` com ramos `cond` (sem alterar textos legados); CLI `--exit-variant` com
     `sorted(VALID_EXIT_VARIANTS)` e `--cond-fallback`.
3. **`VisionMap/python/signal_r1.py`** (modificado):
   - `heuristic_signal_at(..., cond_table=None, cond_fallback="linha")` **espelhando 1:1**
     `gen_mode_heuristic` (inclusive `cscore=_cs`/`fallback_atr` com `_cs` None em horizontais).
     Defaults inalterados (`DEFAULT_EXIT_MODE="hmin"`, `DEFAULT_EXIT_VARIANT="p50"`).
4. **`VisionMap/python/exit_table_model.py`** (novo, untracked, limpo e testado):
   - Constantes: `ARMS` (`B0_hmin`, `C1_cond`, `C2_cond_line`, `C3_cond_hmin`),
     `TIE_BREAK_ORDER = ("C2_cond_line", "C3_cond_hmin", "C1_cond")`, `MIN_TRADES_GLOBAL=50`,
     `DEFAULT_SPREAD=0.20`, `PISO_RISK_USD=6.0`, `DEFAULT_ZONEMAP_PATHS` (5 JSONs confirmados
     em disco; labels batem 100% com `zonemap` do CSV: `auto_20260515`, `big_view`, `bigmap`,
     `minmap_m15big`, `ref`).
   - `attach_exit_labels` (SL primeiro em `sl_ref = level ∓ SL_ATR_MULT*atr14`, `tp_ref = tp`,
     barra do evento NÃO acumula MFE/MAE, `censored` só em timeout com `i+walk > n-1` ou
     entrada inválida; `label_exit_bar` inicializado a `i` nas inválidas; valida `bar_index`
     e `timestamp == m15.index[bar_index]` lançando `ValueError`; deriva `conf_band`,
     `angle_band`, `kind_alvo` de `lines_ahead`).
   - `fit_walkforward_tables` (`walkforward_direction_splits` com `embargo_bars=97`, ordena
     por `bar_index`, `SystemExit`→`ValueError`), `resolver_from_folds` (retorna `{}` em mês
     fora de fold — NUNCA cai na `EXIT_COND_TABLE`).
   - `portfolio_metrics` (ordena `(exit_bar, entry_bar, zonemap)` e curva com 0 inicial;
     vazio → `profit_factor: 0.0`), `filter_window`, `window_bounds`, `slice_improvement`,
     `apta_fase5`, `phase4_verdict` (`promote_default` **sempre False**),
     `concentration_report` (com `reconciliacao_erro` e `fragil_1trade`),
     `cond_signal_diagnostics` (imports no topo — limpo), `run_oos_backtests`,
     `format_markdown` (9 seções), `compute_full_sample_table`, `main` CLI.

### 2.3 Testes novos e suíte COMPLETA verde
- Novos arquivos (todos untracked):
  - `VisionMap/python/tests/test_diag_exit_cond.py`
  - `VisionMap/python/tests/test_exit_table_model.py`
  - `VisionMap/python/tests/test_cond_signal_parity.py`
- **Última rodada completa (com `EXIT_COND_TABLE` AINDA `{}`):**
  `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q`
  → **490 passed in 154.54s** (baseline anterior era 444; +46 testes novos, nenhum assert
  antigo removido).

---

## 3. Verificações em dados reais JÁ FEITAS (não precisam repetir, só usar)

- Arquivos TREINO merged (usar **sempre** estes paths explícitos nos CLI — os defaults de
  `--m15/--m5/--h1` apontam para `dataset/` que não é o merged TREINO):
  - `--m15 C:\Users\Noturno\AppData\Local\Temp\opencode\XAUUSD_M15_merged_20261228.csv`
    (34.130 barras, `2025-07-18 04:45` → `2026-12-24 19:30`)
  - `--m5 C:\Users\Noturno\AppData\Local\Temp\opencode\XAUUSD_M5_merged.csv`
  - `--h1 C:\Users\Noturno\AppData\Local\Temp\opencode\XAUUSD_H1_merged.csv`
  (Se a pasta Temp tiver sido limpa entre chats, verificar com `Test-Path` antes — são
  arquivos em `C:\Users\Noturno\AppData\Local\Temp\opencode\`.)
- Checagens já medidas com sucesso:
  - `kind_alvo` de `lines_ahead` (5 casas decimais) vs `zones_at(i)` ao vivo nos 5 mapas:
    **1586/1586 (100,00%) iguais**.
  - `sl_ref` == `sl` do CSV: **1586/1586**.
  - Labels vs `exit_study._walk`: **0 mismatches em 1586** (`label_reason`→`reason`,
    `label_exit_bar - i == bars`, `censored == censored`).
  - `compute_full_sample_table` no CSV real:
    - `n_valid_labels = 1586`, `n_censored_excluded = 0`
    - `label_reason_counts = {'sl_ref': 1126, 'tp_ref': 424, 'horizon': 36}`
    - **`n_cells_full = 25` → `{L0: 1, L1: 4, L2: 10, L3: 10}`**.
  - `fit_walkforward_tables` (default `min_train_months=6, embargo_bars=97`):
    - **10 folds `2026-03`..`2026-12`**;
    - `embargo_gap_bars = [137, 117, 135, 101, 517, 417, 265, 183, 100, 100]` (todos >= 97);
    - `n_train_raw == n_train_valid`:
      `[(176,176), (255,255), (308,308), (586,586), (784,784), (802,802), (835,835), (889,889), (931,931), (1154,1154)]`;
    - `n_cells` por fold: `[7, 9, 11, 15, 15, 15, 16, 16, 16, 20]`.
  - `kind_alvo` esperado nos sinais: muitos `mfe_p50` de L3 ficam ~0,67–0,97 ATR — braços
    `cond`/`cond_line` cairão em fallback com frequência quando `target_atr < MIN_RR*stop_atr`
    (guarda congelada; **reportar `% fallback` honestamente**, não maquiar).
- Performance: 1 pass `gen_mode_heuristic` com `DEFAULT_HEUR_GATES` = **~16,6s** nos 34k bars;
  **20 passes (5 mapas × 4 braços) ≈ 5,5–6,5 min** (<10 min). Mesmo assim anunciar `TREINO:`
  em `dica.txt` antes de rodar.

---

## 4. EXATO PASSO A PASSO QUE FALTA (retomar no passo 1)

### Passo 1 — Embutir `EXIT_COND_TABLE` full-sample e validar
1. Gerar literal e labels de auditoria (leve, ~5s):
   ```
   .\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.exit_table_model --only-table ^
     --entries VisionMap/output/r1_entries_20261228.csv ^
     --m15 C:\Users\Noturno\AppData\Local\Temp\opencode\XAUUSD_M15_merged_20261228.csv ^
     --table-out C:\Users\Noturno\AppData\Local\Temp\opencode\exit_cond_table_literal.py ^
     --labels-out VisionMap/output/exit_labels_20261228.csv
   ```
   (no PowerShell usar linha única ou crase `` ` `` no lugar de `^`).
2. Splice do literal em `diag_exit.py` **somente entre** as linhas
   `# BEGIN EXIT_COND_TABLE` e `# END EXIT_COND_TABLE` (preservar os dois comentários de
   marcador). Script python curto:
   ler `diag_exit.py`, achar `start = text.index("# BEGIN EXIT_COND_TABLE") + len("# BEGIN EXIT_COND_TABLE\n")`,
   `end = text.index("# END EXIT_COND_TABLE")`, substituir `text[start:end]` pelo conteúdo de
   `exit_cond_table_literal.py`, gravar `utf-8`. Resultado esperado: 25 células.
3. Rodar os três checks:
   - `.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.diag_exit --check VisionMap/output/escala/bigmap/diag_leg_study.csv VisionMap/output/escala/big_view/diag_leg_study.csv` → exit 0 (`OK:`)
   - `.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.diag_exit --check-cond --entries VisionMap/output/r1_entries_20261228.csv --m15 C:\Users\Noturno\AppData\Local\Temp\opencode\XAUUSD_M15_merged_20261228.csv` → exit 0 (`OK: 25 células condicionais batem...`)
   - `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q` → deve continuar
     **490 passed** com `EXIT_COND_TABLE` preenchida (os testes de `table=None` usam monkeypatch
     ou tabelas próprias — se algum assumir `EXIT_COND_TABLE == {}`, ajustar SÓ o teste novo
     para monkeypatchar, nunca enfraquecer o assert de comportamento).
4. (Opcional recomendado) Teste rápido extra: com a `EXIT_COND_TABLE` real embutida, chamar
   `_resolve_exit_atr("cond", ...)` e `heuristic_signal_at` com `cond_table=None` em dados
   reais e verificar que `table=None` usa a embutida sem erro.

### Passo 2 — Anunciar `TREINO:` e rodar OOS real Fase 4 (~6 min)
1. Anunciar em `dica.txt` (ASCII binário):
   `TREINO: CEO iniciando OOS Fase 4 (tabela condicional de saida) — 10 folds 2026-03..2026-12, embargo 97 barras, 5 zonemaps x 4 bracos (~6 min), spread 0.20, min_risk 6.0. Nao rodar outro pesado.`
2. Rodar (timeout >= 900000 ms):
   ```
   .\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.exit_table_model --entries VisionMap/output/r1_entries_20261228.csv --m15 C:\Users\Noturno\AppData\Local\Temp\opencode\XAUUSD_M15_merged_20261228.csv --m5 C:\Users\Noturno\AppData\Local\Temp\opencode\XAUUSD_M5_merged.csv --h1 C:\Users\Noturno\AppData\Local\Temp\opencode\XAUUSD_H1_merged.csv --zonemaps VisionMap/python/zones/zonemap_ref.json VisionMap/python/zones/zonemap_bigmap.json VisionMap/python/zones/zonemap_big_view.json VisionMap/python/zones/zonemap_minmap_m15big.json VisionMap/python/zones/auto/zonemap_auto_20260515.json --spread 0.20 --min-risk-usd 6.0 --max-open 1 --min-train-months 6 --embargo-bars 97 --metrics-out VisionMap/output/exit_table_model_20261228_metrics.json --trades-out VisionMap/output/exit_table_model_20261228_trades.csv --labels-out VisionMap/output/exit_labels_20261228.csv --report Docs/status/RELATORIO-TABELA-SAIDA-FASE4-20261228.md
   ```
3. Conferir no JSON/MD gerado:
   - `verdict.verdict` (`candidato_para_fase5` ou `nao_promover`), `verdict.chosen`,
     `verdict.promote_default == False`;
   - `population_check` (`pct_csv_oos_executado_em_b0` por mapa — esperado próximo de 100%,
     divergência só por `simulate` max_open=1 cruzando fronteira de mês/primeiras barras OOS);
   - cobertura L3/L2/L1/L0/fallback e `% sinais c/ SL ou TP != B0`;
   - concentração (`fragil_1trade`, `top1_share_gross_gain`), Janelas A e B, meses e mapas.

### Passo 3 — Fechar Fase 4 na documentação e scratchpads (SEM promover default)
1. **Apêndice pós-run** ao final de
   `Docs/status/ANALISE-TABELA-SAIDA-CONDICIONAL-FASE4-20261228.md`
   (**NÃO reescrever §§1–10** — congelados pré-run): números reais (OOS full/A/B tabela),
   veredito literal e justificativa, folds e `n` treino, cobertura/fallback, concentração e
   fragilidade, breakdown por mês e por mapa, limitações honestas, nota de que
   `EXIT_COND_TABLE` full-sample foi embutida apenas para referência/`--check-cond` e **não**
   é usada no OOS nem promovida a default, `live_features.py` não editado na Fase 4,
   `EXIT_TABLE`/`hmin`/`p50` intactos.
2. Append ASCII em `dica.txt` com resumo do resultado Fase 4 (veredito, netR/PF/DD/n dos
   braços nos 3 recortes, chosen se houver, caminhos dos arquivos) + `promote_default=False`.
3. Atualizar `Colaboradores/CEO/README.md` (`## Última atividade`) substituindo o status de
   "PAUSADA" pela conclusão da Fase 4 e apontando Fase 5 D24 como próximo passo.
4. **NÃO** escrever em `DECISIONS.md` na Fase 4. Não commitar (só com PEDIDO explícito).

### Passo 4 — Fase 5 (protocolo D24) conforme PLANO
- Referências a ler na hora:
  - `Docs/status/PLANO-APRENDIZADO-DIRECAO-SAIDA-R1-20261228.md` (Fase 5 ≈ linhas 126–134);
  - `VisionMap/DECISIONS.md` D24 (~linhas 326–370) e D38/D54;
  - docstring/CLI de `VisionMap/python/sweep_gates.py`.
- Protocolo D24: `sweep_gates` + `backtest_compare` spread `0.20` contra **baseline re-medida**
  na mesma dataset/janela (`same_dataset`), OOS por ano/mês, checagens no-lookahead;
  `n_trades >= 50` (senão `INCONCLUSIVO`); KEEP exige ganho marginal claro em `netR` + `PF` +
  `DD` **sem queda de `n`** (conforme D24). Se Fase 4 deu candidato, testar o braço candidato
  (e sua config congelada, sem retunar em cima do OOS); se `nao_promover`, registrar honestamente
  e checar a receita ativa re-medida conforme PLANO — **sem afrouxar critério**.
- Veredito de gate/sweep só entra em `VisionMap/DECISIONS.md` se passar pelo processo D24
  (append-only, próximo número livre após D54 — reler o FIM do arquivo imediatamente antes de
  editar — e conferir `AGENTS.md` §2: veredito de gate só entra depois do sweep).
- Promoção de `DEFAULT_*` / wiring só se o protocolo D24 mandar. `ai_drift` (D54) continua
  bloqueado salvo regra explícita do PLANO. Anunciar `TREINO:` antes de sweeps/backtests pesados.

---

## 5. Estado do git / arquivos desta etapa (para não confundir com sujo alheio)

Arquivos **nossos da Fase 4 / plano** (não commitados):
- `M VisionMap/python/diag_exit.py` (adições Fase 4 + correção `copy=True`; `EXIT_COND_TABLE` ainda `{}`)
- `M VisionMap/python/backtest_compare.py`
- `M VisionMap/python/signal_r1.py`
- `?? VisionMap/python/exit_table_model.py`
- `?? VisionMap/python/tests/test_diag_exit_cond.py`
- `?? VisionMap/python/tests/test_exit_table_model.py`
- `?? VisionMap/python/tests/test_cond_signal_parity.py`
- `?? Docs/status/ANALISE-TABELA-SAIDA-CONDICIONAL-FASE4-20261228.md`
- `?? Docs/status/HANDOFF-FASE4-TABELA-SAIDA-PAUSA-20261228.md` (este arquivo)
- `M Colaboradores/CEO/README.md`, `M dica.txt` (atualizados com a pausa)

Arquivos de etapas anteriores do plano (também não commitados, nossos):
- `?? VisionMap/python/direction_model.py`, `?? VisionMap/python/exit_study.py`,
  `?? VisionMap/python/r1_entry_study.py`, `?? VisionMap/python/tests/test_direction_model.py`,
  `?? VisionMap/python/tests/test_exit_study.py`, `?? VisionMap/python/tests/test_r1_entry_study.py`
- `?? Docs/status/ANALISE-MODELO-DIRECAO-FASE3-20261228.md`,
  `?? Docs/status/ANALISE-SAIDA-PROXIMA-DIAGONAL-20261228.md`,
  `?? Docs/status/PLANO-APRENDIZADO-DIRECAO-SAIDA-R1-20261228.md`,
  `?? Docs/status/RELATORIO-DIRECAO-FASE3-20261228.md`

Todo list na pausa:
1. [concluído] Limpar `exit_table_model.py` e verificar paths.
2. [concluído] Escrever testes novos + suíte completa verde (**490 passed**).
3. [pendente — próximo passo] Embutir `EXIT_COND_TABLE` full-sample + `--check`/`--check-cond` + suíte verde.
4. [pendente] Anunciar `TREINO:` e rodar OOS real Fase 4 (relatório MD/JSON/trades/labels).
5. [pendente] Apêndice pós-run no doc Fase 4 + `dica.txt` + `Colaboradores/CEO/README.md`.
6. [pendente] Fase 5 (protocolo D24) conforme PLANO.
