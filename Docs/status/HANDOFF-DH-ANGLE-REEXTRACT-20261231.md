# HANDOFF — Análise D vs H (`kinds_dh`) + re-extração p/ popular `angle_deg`

> Stream A (CEO/opencode). Estado salvo em **2026-12-31** no STOP
> «pare tudo vamos continuar depois!!!» e **CONCLUÍDO na retomada do
> mesmo dia (§11)** — código+testes+runs+docs prontos; **nada commitado**
> (commit só com PEDIDO). `sync.ps1` rodou no início da retomada.

## 0. Contexto

O usuário colou um plano de análise **D vs H** para o mapa M15 da aula de
diagonais e contestou a premissa dele: *«isso não é possível — este mapa não
tem angle_deg (0/14 diagonais…) → no evaluate, todas as imagens têm
diagonais!»*. A contestação foi resolvida por prova (§1): as duas afirmações
coexistem — **as 14 diagonais existem como linhas; falta o atributo
`angle_deg` nelas**.

Decisões obtidas do usuário (question tool) antes do STOP:

1. **Re-extrair o mapa para popular `angle_deg`** (em vez de aceitar só o
   fallback de slope no `evaluate`);
2. **Guard de horizontal só em `d55_direction_test.evaluate`** — não mexer
   em `d55_causal_gate.d55_decision`.

## 1. Premissa provada (sondas read-only desta janela)

| Fato | Evidência |
|---|---|
| Mapa = `VisionMap/python/zones/zonemap_diagonais_m15.json` | source = `…mapa estudi de reacao a linhas diagonais - continue.png`; H=5, V=1, **D=14**, Z=0, nodes=33, `zones[]` vazio, REF 5/5 |
| **0/14 diagonais com `angle_deg`** | todas `angle_deg: None`, `ratio: None`, `ratio_estimated: true` |
| Probe de toques | `iter_touches(--since 2026-10-20, warmup=850, kinds=("diagonal","horizontal"))` sobre `dataset/XAUUSD_M15.csv` (4022 barras) → **98 toques = 55 D + 43 H**; `price_rising` vazio **98/98**; `angle_deg` vazio **98/98**; lado acima 52 / abaixo 46 |
| Catálogo antigo | `VisionMap/output/diagonais_m15/touch_catalog.csv` = **16 toques** (12/20, colunas sem `angle_deg`/`price_rising`) — **não sobrescrever** (saída nova vai em `kinds_dh/`) |
| Coluna vazia | `touch_audit.py:330-331`: `price_rising = "" if ang is None else bool(ang < 0)` |
| Bug no evaluate | `d55_direction_test.py:138-144`: `rising = bool(t.get("price_rising"))` → `bool("")=False` → **todo toque de baixo vira `quadrant="sell"`** (diagonal sem ângulo **e** horizontal) |
| Outros mapas têm ângulo | aula 11/11, minmap_m15big 24/24, estudo_reação 10/10, **m30 14/14** |

## 2. Causa raiz (por que só este mapa — e o m5 — não têm ângulo)

`zone_extractor.py:223-235` (`detect_diagonals`):

```python
scale = None
if h_step_px and v_step_px and out:      # <-- exige os DOIS steps
    prior = v_step_px / h_step_px
    ep = endpoint_gann_scale(out)
    ...
    scale = consensus_gann_scale(slopes, prior)
    if scale:
        out = [d for d in out if not snap_gann_ratio(abs(d["pixel_slope"])*scale)[1]]
for d in out:
    d["gann_scale"] = scale
```

- `median_step(values)` devolve `None` se `len < 2` → com **1 vertical**
  (`v_step_px=None`) o bloco inteiro é pulado → `gann_scale=None`.
- Em `extract_zones` (`:529-535`): `ratio=None` → `angle=None`.
- Prova cruzada: **m5 V=1 → 0/32 com angle; m15 V=1 → 0/14; m30 V=4 → 14/14**.

## 3. Sondas da re-extração (NÃO executadas — apenas simulação read-only)

Comandos usados (repetir na retomada se preciso): `detect_diagonals` sobre a
imagem real `magic\diagonais+\mapa estudi de reacao a linhas diagonais -
continue.png` (574×1288), `ROI(0,0,1223,550)` (override needle
`"diagonais - continue"`), `h_step_px=93.5` (median das 5 linhas H),
`v_step_px=None`.

- `endpoint_gann_scale(out)` = **None** (pontas das diagonais não formam
  lattice regular em x e y — desenho à mão).
- `consensus_gann_scale(slopes, prior)`:
  - prior None → scale **0,09346** (fit vindo só dos slopes);
  - prior físico dos `TIME_ANCHORS_M15` (42 px/3h ÷ 93,5 = **0,449**) →
    scale **0,1869**;
  - nos dois casos: **snap 10/14** → filtro manteria 10 e **descartaria
    D6, D7, D8, D12** (não-Gann; slopes −0,2577 / 0,131 / 1,7347 / 8,1).
- **Impacto nos toques (sonda):** `D6=11, D7=11, D8=7, D12=2` → **31 dos 55
  toques D** estariam nas linhas removidas. D6/D7 são as diagonais **longas
  de ponta a ponta** (x1→685 e x2→1223) — linhas principais do desenho.
- IDs conferidos contra o JSON commitado (ordem = sort por `pixel_slope`,
  idêntica à do probe).

### Decisão B1 vs B2 — RESOLVIDA: **B2** (2026-12-31, question tool)

> **RESOLVIDO (2026-12-31): usuário escolheu B2 — popular angle sem
> filtrar.** Registrado em `dica.txt`; execução parcial em §10.

| | **B1 — paridade total** | **B2 — popular angle sem filtrar** |
|---|---|---|
| O que | habilitar o bloco de escala com prior (ep ou time_anchors) e aceitar o filtro como os outros mapas | usar a escala só p/ `ratio`/`angle`, **sem** descartar linhas |
| Resultado | **D 14 → 10** (some D6/D7/D8/D12), 10 com angle Gann exato | **D 14 mantidas**; 10 com ratio Gann + 4 com `ratio_estimated=true` (ângulos ~1,4° / 0,7° / 9,2° / 37,1°) |
| Prós | método idêntico aos mapas aula/minmap/m30 | não perde 31 toques nem as diagonais principais |
| Contras | perde 31/55 toques D e linhas principais → muda a análise inteira | desvia do caminho compartilhado do extractor (cuidado: o filtro é automático quando `scale` existe — B2 exige uma escolha explícita, ex. flag/comentário) |
| Risco | catálogo `kinds_dh` deixa de ser 55 D | escala 0,0935/0,1869 é fit de slopes, não eixo físico — ângulos dos 4 «estimados» são frágeis |

Alternativa rejeitada pelo usuário: só o fallback de slope no `evaluate`
(sem re-extrair).

## 4. Bug de design confirmado (fica como está — escopo decidido)

- `d55_direction_test.evaluate` (`:138-144`): `quadrant` sem guarda de kind
  → horizontal (slope constante, `price_rising=False`) **vira sell** quando
  `lado=="abaixo"`; idem diagonal sem ângulo.
- **Decisão do usuário:** guard **só** no `evaluate`.
  `d55_causal_gate.d55_decision` (`:156-161`) fica intacto (hoje só recebe
  toques de diagonal: `iter_touches` default; D55 não está em
  `DEFAULT_HEUR_GATES`).
- Observação: `d55_causal_gate.price_rising_at` (`:97-105`) **já** tem o
  fallback de slope (`price_at(i) > price_at(i-1)`) e será reutilizado no
  `evaluate` p/ diagonal (usa `angle_deg` se existir, senão slope).

## 5. Plano congelado — código

Ordem exata; cada passo com teste antes de seguir (§4 do AGENTS).

1. **Decidir B1 vs B2 com o usuário** (§3) — bloqueia o passo 2.
2. **`zone_extractor.py`** (se B1 ou B2, com testes novos em
   `tests/test_zone_extractor.py`):
   - B1: relaxar o gate `if h_step_px and v_step_px and out:` para usar
     `prior = v_step/h_step` quando existir, senão `endpoint_gann_scale`,
     senão `None` (e só então `consensus_gann_scale`); manter o filtro como
     está. Negativo: sem candidato/sem lattice → `scale=None` (comportamento
     antigo). Regressão: ≥2 verticais inalterado (testes `test_endpoint_*`
     / `test_consensus_*` existentes continuam verdes).
   - B2: mesma obtenção de `scale`, mas **não filtrar** (documentar por quê
     no comentário + teste: 14 candidatos → 14 saem, 4 com
     `ratio_estimated=true`).
3. **Re-extrair** (1×, leva segundos):
   ```powershell
   .\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.zone_extractor `
     "magic\diagonais+\mapa estudi de reacao a linhas diagonais - continue.png" `
     --out VisionMap/python/zones/zonemap_diagonais_m15.json
   ```
   - calibração automática por needle: `REF_LEVELS_M15` 5/5 +
     `TIME_ANCHORS_M15` + ROI `(0,0,1223,550)` (já gravados em `ref_levels.py`);
   - **validar:** `REF 5/5 passed=True`, H=5, V=1, D conforme B1/B2,
     `price_scale`/`time_range` iguais aos do JSON commitado (`95a5058`),
     `angle_deg` populado nas diagonais, `source` com o path real
     `magic\diagonais+\…` (hoje está quebrado);
   - `git diff` do JSON fica pronto p/ revisão (commit só com PEDIDO).
4. **`touch_audit.py`:** nova `parse_kinds(spec: str | None) -> tuple[str, ...]`
   — `None`/vazio → `("diagonal",)`; split por vírgula; valida contra
   `TOUCH_KINDS` com as **mesmas mensagens** de `iter_touches`
   (`"kinds invalido: …"` / `"kinds vazio …"`); CLI `--kinds` →
   `iter_touches(..., kinds=parse_kinds(args.kinds))`.
5. **`diag_leg_study.py`:** `study_rows(m15, zonemap, horizon=40, *,
   kinds=("diagonal",), warmup=0)` repassando a `iter_touches`; CLI
   `--kinds` + `--warmup` (para a janela idêntica do handoff passo 2).
6. **`d55_direction_test.py`:**
   - `evaluate(m15, zonemap, source_name, *, kinds=("diagonal",), warmup=0)`
     → `iter_touches(..., n_label=40, kinds=kinds, warmup=warmup)`;
   - guard: `zone_kind = t.get("zone_kind", "diagonal")`;
     - `zone_kind == "diagonal"` → `zone = zone_lookup(source, i, t["zone_id"])`
       (ou achar em `source.zones_at(i)`; fallback `bool(t.get("price_rising"))`
       se `zone is None`) → `rising = price_rising_at(zone, i)` → regra
       LTA/LTB atual;
     - `zone_kind == "horizontal"` → **`quadrant = None`** (nunca «vira
       sell»); `naive`/`breakout`/`breakout_filtered`/`combined` inalterados
       (horizontais continuam entrando nelas);
   - `rec` ganha `"zone_kind"`; relatório md ganha seção **By kind**
     (`agg(rows, rule, "zone_kind")` — pelo menos p/ `combined`);
   - CLI: `--kinds` (parse_kinds), `--since` (crop igual `touch_audit`:
     `m15[m15.index >= Timestamp(since)]` + guard ≥1000 barras),
     `--warmup`.
7. **Testes novos (positivo + negativo):**
   - `test_touch_audit.py`: `parse_kinds` — default (`None` →
     `("diagonal",)`), csv `"diagonal,horizontal"` → 2-tuple, kind inválido
     e string vazia → `ValueError`;
   - `test_diag_leg_study.py`: `study_rows(kinds=("diagonal","horizontal"))`
     em zonemap sintético **H+D** (JSON em `tmp_path`, fixture estilo
     `_zonemap` de `test_touch_audit.py:69`) devolve linhas
     `zone_kind="horizontal"`; default devolve só `diagonal`;
   - **`test_d55_direction_test.py` (novo):** fixture com âncora `i>=200`
     (guard `:132`) e diagonal **realmente inclinada** (validar
     `price_at` crescente no teste):
     a) horizontal **nunca** recebe `quadrant` (lado `abaixo` → `""`, hoje
        daria `"sell"`);
     b) diagonal **sem** `angle_deg` + slope crescente + `acima` →
        `quadrant == "buy"` (e espelho: descendo+`abaixo` → `"sell"`;
        cruzado → `""`);
     c) `zone_kind` presente no `rec` (`"horizontal"`/`"diagonal"`);
     d) default `kinds` não retorna toques de `H0`.
8. **Suíte:** `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q`
   — baseline **529 passed** (não pode cair).

## 6. Runs (leves — probe levou <1 min; sem aviso `TREINO:` pesado)

Saída **nova** em `VisionMap/output/diagonais_m15/kinds_dh/`
(catálogo antigo de 16 toques em `diagonais_m15/` fica intacto):

```powershell
$p = ".\PythonAI\.venv\Scripts\python.exe"
$zm = "VisionMap/python/zones/zonemap_diagonais_m15.json"
# 1) catálogo + overlay (legenda | D=n H=m já existe em touch_legend)
& $p -m VisionMap.python.touch_audit --zonemap $zm --m15 dataset/XAUUSD_M15.csv `
  --since 2026-10-20 --warmup 850 --kinds diagonal,horizontal `
  --out VisionMap/output/diagonais_m15/kinds_dh
# 2) pernas (força)
& $p -m VisionMap.python.diag_leg_study --zonemap $zm --m15 dataset/XAUUSD_M15.csv `
  --since 2026-10-20 --warmup 850 --kinds diagonal,horizontal `
  --out VisionMap/output/diagonais_m15/kinds_dh/legs_dh.csv
# 3) direção (regras D55)
& $p -m VisionMap.python.d55_direction_test --m15 dataset/XAUUSD_M15.csv `
  --zonemaps "diag_m15=$zm" --since 2026-10-20 --warmup 850 `
  --kinds diagonal,horizontal `
  --out VisionMap/output/diagonais_m15/kinds_dh/direction_dh.md `
  --csv  VisionMap/output/diagonais_m15/kinds_dh/direction_dh.csv
```

Esperado (se B2, i.e. D=14): **98 toques = 55 D + 43 H**; com B1 os números
mudam (re-provar e reportar). `price_rising` passa a preencher as diagonais
(ângulo) e continua vazio nas horizontais.

## 7. Relatório + docs + encerramento

1. `Docs/status/ANALISE-DH-DIRECAO-FORCA-20261231.md`: D vs H — toques,
   acerto direcional por regra (2/3 ATR + netR D37, split por kind), força
   (`mfe_atr`/`mae_atr`/`ret_atr`/`reaction_atr`, `outcome_96`), veredito da
   hipótese **«horizontais se comportam tipo D55»**; incluir a causa do
   `angle_deg` None (§2) e a escolha B1/B2.
2. Append em `dica.txt` (resumo) + **linha nova** em
   `VisionMap/study/diagonais/INDEX.md`.
3. Suíte completa (baseline 529) antes de encerrar.

## 8. Segurança (vale para toda a execução)

- **Nada de commit** (só com PEDIDO explícito; stage seletivo; nunca
  `git add -A`; nunca `*_state.json`).
- Intactos: `DEFAULT_*`, `VisionMap/DECISIONS.md` (próximo livre **D60**),
  `MQL5/**` (pausada), API `:8000`, `*_state.json`.
- Sujo alheio intocado: `heur_gates.py`/`sweep_gates.py`/`ref_levels.py`/
  `test_heur_gates.py`/`test_no_lookahead.py` + handoff HEUR-GATES + docs
  SWEEP/BACKTEST (gates/Cort 1) e `magic/tv_mapas/**` + `zonemap_cort1.json`
  (TV MAPAS / Cort 1).
- Só testes/runs leves (<10 min); se algum passo passar disso, aviso
  `TREINO: iniciando …` em `dica.txt` antes.

## 9. Retomada exata («minha vez»)

1. `.\sync.ps1` → `git status` → anexar
   `STREAM A assumida por CEO (opencode) em <data>` em `dica.txt`.
2. Ler este handoff §3 → ~~perguntar B1 vs B2~~ **já resolvido: B2
   (§10)**.
3. Executar §5 (código+testes) → §6 (runs) → §7 (docs+suíte 529).
4. Commit só com PEDIDO.

## 10. Progresso da execução — STOP «pare tudo vamos continuar depois!!!» (2026-12-31)

> Estado do meio da execução. **Nada commitado**, `sync.ps1` não rodou
> nesta janela. Sujo alheio (gates, `magic/tv_mapas/**`, `zonemap_cort1`)
> intacto.

### Feito

1. **B2 decidido** (question tool) e registrado em `dica.txt`.
2. **`zone_extractor.py` (§5 passo 2, variante B2):** `detect_diagonals`
   ganhou `gann_filter: bool = True`.
   - **default `True` = legado byte a byte** (gate `h_step AND v_step` +
     filtro como antes — `test_gann_gate_rejects_non_gann_diagonal`
     intacto);
   - **`gann_filter=False` = modo B2:** prior `v_step/h_step` se os dois
     existirem → senão `endpoint_gann_scale` → senão `None` →
     `consensus_gann_scale`; **sem** descartar linhas não-Gann (entram
     com `ratio_estimated=true`);
   - `extract_zones(..., gann_filter=True)` + CLI **`--no-gann-filter`**.
   - **Testes:** 3 novos em `test_zone_extractor.py`
     (`test_gann_filter_off_keeps_non_gann_with_steps`,
     `test_gann_filter_off_computes_scale_without_v_step`,
     `test_extract_zones_no_gann_filter_passthrough`) → arquivo
     **47 passed**.
3. **Re-extração executada e validada** (`--no-gann-filter`):
   `REF 5/5 passed=True H=5 V=1 D=14 Z=0`; `angle_deg` **14/14**;
   `ratio_estimated` = **D6/D7/D8/D12** (ângulos −1,38 / 0,70 / 9,21 /
   37,13° — batem com a §3); `price_scale`/`time_range`/H prices/
   V times/`from-to` das D **idênticos** ao commitado `95a5058`;
   `source` corrigido para `magic\diagonais+\…`; chaves novas
   `time_anchors`/`time_anchors_bar_shift` (JSON anterior não tinha —
   diff recuperável, commit só com PEDIDO).
4. **`touch_audit.py` (§5 passo 4):** `parse_kinds(spec)` —
   `None`/branco → `("diagonal",)`; csv por vírgula; entrada vazia no
   meio (ex. `"diagonal,"`) e kind desconhecido → `ValueError` com as
   mesmas mensagens de `iter_touches`; CLI `--kinds` →
   `iter_touches(..., kinds=parse_kinds(...))`; stderr emite
   `linhas` em vez de `diagonais`.
   - **Testes:** `test_parse_kinds_default_e_csv` +
     `test_parse_kinds_erros` → `test_touch_audit.py` **27 passed**.
5. **`diag_leg_study.py` (§5 passo 5):** `study_rows(m15, zonemap,
   horizon=40, *, kinds=("diagonal",), warmup=0)` repassando a
   `iter_touches`; CLI `--kinds` + `--warmup` (`--since` já existia).
   - **Testes escritos (NÃO rodados):** `test_study_rows_default_so_diagonal`
     + `test_study_rows_kinds_inclui_horizontal` (fixture H0+D0 sintética
     em `tmp_path`, `_bars_hd` local).
6. **`d55_direction_test.py` (§5 passo 6):**
   - `evaluate(m15, zonemap, source_name, *, kinds=("diagonal",),
     warmup=0)` → `iter_touches(..., n_label=40, kinds=, warmup=)`;
   - **guard de kind:** `zone_kind = t.get("zone_kind", "diagonal")`;
     `horizontal` → `quadrant = None` **sempre** (bug `bool("")=False`
     morto); `diagonal` → `_zone_by_id(source, i, zone_id)` +
     `price_rising_at` (importado de `d55_causal_gate` — **`d55_decision`
     intacto**, decisão do usuário), fallback
     `bool(t.get("price_rising"))` se `zone is None`;
   - `rec` ganhou `"zone_kind"`; relatório ganhou **By kind (quadrant)**
     e **By kind (combined)**; Notes documenta o guard;
   - CLI `--kinds` (parse_kinds), `--since` (crop
     `m15[m15.index >= cut]` + guard `>=1000` barras, igual ao
     `touch_audit`), `--warmup`;
   - `py_compile` OK nos 4 arquivos (`zone_extractor`, `touch_audit`,
     `diag_leg_study`, `d55_direction_test`).

### NÃO feito → **CONCLUÍDO na retomada 2026-12-31 (§11)**

1. ~~Rodar `test_diag_leg_study.py`~~ → **10 passed** (2 novos verdes).
2. ~~Criar `test_d55_direction_test.py`~~ → **criado, 5 passed** (fixture
   400 barras / 5 toques programados: H0 abaixo→`""` regressão sell; D0
   rising+acima→buy; espelhos falling+abaixo→sell e cruzados→`""`;
   `zone_kind` no rec; default kinds sem H0).
3. ~~Suíte completa~~ → **543 passed / 0 failed** (baseline 529).
4. ~~3 runs em `kinds_dh/`~~ → **89 toques (46 D + 43 H)**, legs 89,
   direction 87 avaliados. **Divergência 89 vs 98 diagnosticada** (§11):
   `time_anchors` novo → modo espaço-X; JSON antigo reproduz 98; modo
   índice prevalece (H idêntico 43/43).
5. ~~Docs §7~~ → `Docs/status/ANALISE-DH-DIRECAO-FORCA-20261231.md`,
   `VisionMap/study/diagonais/INDEX.md` §7.1, resumo em `dica.txt`,
   handoff §5–§7/§10/§11 e `Colaboradores/CEO/README.md` atualizados.
6. **Commit só com PEDIDO** (stage seletivo: os arquivos da §10.3 do
   README + os desta §11; nunca `*_state.json`; o JSON do zonemap vai
   junto revisado por `git diff`).

### Arquivos sujos desta janela (uncommitted, meus)

`VisionMap/python/zone_extractor.py`, `VisionMap/python/touch_audit.py`,
`VisionMap/python/diag_leg_study.py`,
`VisionMap/python/d55_direction_test.py`,
`VisionMap/python/tests/test_zone_extractor.py`,
`VisionMap/python/tests/test_touch_audit.py`,
`VisionMap/python/tests/test_diag_leg_study.py`,
`VisionMap/python/tests/test_d55_direction_test.py` (novo),
`VisionMap/python/zones/zonemap_diagonais_m15.json`,
`VisionMap/output/diagonais_m15/kinds_dh/` (novo),
`Docs/status/ANALISE-DH-DIRECAO-FORCA-20261231.md` (novo),
`VisionMap/study/diagonais/INDEX.md`, `dica.txt`,
`Colaboradores/CEO/README.md`, este handoff.

## 11. Retomada concluída (2026-12-31, «minha vez» → §10)

Execução completa de §5 passos 7–8, §6 e §7. `sync.ps1` OK up-to-date no
início; anúncio STREAM A em `dica.txt`.

1. **Testes:** `test_diag_leg_study` **10 passed** (2 novos);
   **`test_d55_direction_test.py` criado** (5 testes — fixture 400 barras,
   5 toques programados com banda ±1.5 intersectando só a linha alvo:
   H0@250 abaixo→`quadrant=""` regressão `sell`; D0@260 rising+acima→`buy`;
   D0@270 cruzado→`""`; D1@280 falling+abaixo→`sell`; D1@290 cruzado→`""`;
   `zone_kind` em todo rec; default kinds sem H0) → **5 passed**;
   **suíte completa 543 passed / 0 failed** (baseline 529).
2. **3 runs** em `VisionMap/output/diagonais_m15/kinds_dh/`:
   - `touch_catalog.csv` + `touch_overlay.png`: **89 toques = 46 D + 43 H**
     (REJECT 48 / BREAK 31 / NONE 10); `price_rising` 46/46 D preenchido,
     43/43 H vazio; `angle_deg` 46/46 D;
   - `legs_dh.csv` (89): D `ret_med` **+2.73 ATR** / target **66.7%**;
     H `ret_med` **−0.79** / target **33.3%**;
   - `direction_dh.{md,csv}` (87 avaliados — 2 caem no guard `i+96<n`):
     naive +17.46R/PF1.32 · quadrant (só D) 64.0%/PF **1.65** ·
     combined +7.15R/PF1.23 · **By kind:** D +7.69R/PF1.45 vs
     H −0.54R/PF0.96; quadrant H = **0 entries** (guard provado).
3. **Divergência 89 vs 98 (esperado §6):** causa = `time_anchors` novo na
   re-extração → `ZoneMapSource` em modo espaço-X (preço da diagonal no
   índice de barra); JSON antigo (`git show HEAD`) reproduz **98** com os
   mesmos parâmetros; Δmáx 0,54 USD na D6 p/ fim de semana ×
   `TOL_ATR_MULT=0` → **9 toques D de borda** mudam (H idêntico 43/43).
   Modo índice = correto (§8.8/§8.10 TOUCH-AUDIT-GRANDE-M15) → **89
   prevalece**, documentado na §2.1 da ANALISE.
4. **Veredito hipótese «horizontais se comportam tipo D55»: REJEITADA**
   (força e direção piores nas 2 medidas); combined não vence naive em
   netR → **D55 segue estudo, sem promoção**.
5. **Docs:** `Docs/status/ANALISE-DH-DIRECAO-FORCA-20261231.md`;
   `VisionMap/study/diagonais/INDEX.md` §7.1; resumo em `dica.txt`;
   handoff §5–§7/§10/§11; `Colaboradores/CEO/README.md`.
6. **Pendente: commit só com PEDIDO** — stage seletivo: §10.3 do README
   + §10 acima (código, 4 arquivos de teste, JSON do zonemap revisado por
   `git diff`, `kinds_dh/`, ANALISE, INDEX, handoff, README, `dica.txt`);
   nunca `*_state.json`, nunca `git add -A`.
