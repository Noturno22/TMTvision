# ANALISE — D vs H (`kinds_dh`): direção, força e veredito (2026-12-31)

> Stream A (CEO/opencode). Execução do plano D vs H do mapa M15 da aula de
> diagonais — `HANDOFF-DH-ANGLE-REEXTRACT-20261231.md` §5–§7 (decisão **B2**).
> Saídas em `VisionMap/output/diagonais_m15/kinds_dh/` (catálogo antigo de
> 16 toques em `diagonais_m15/` intacto).

## 1. Contexto: por que re-extrair (causa do `angle_deg` None)

O mapa `zones/zonemap_diagonais_m15.json` tinha **D=14 com `angle_deg=None`
em 0/14** — as 14 linhas existiam, faltava o atributo. Causa raiz
(`zone_extractor.py` `detect_diagonals`): o bloco de escala Gann exigia
`h_step_px AND v_step_px`; o mapa tem **1 vertical** (`median_step` <2 →
`None`) → `gann_scale=None` → `ratio/angle=None` → `touch_audit` emitia
`price_rising=""` → no `evaluate`, `bool("")=False` fazia **todo toque de
baixo virar `quadrant="sell"`** (bug confirmado §1 do handoff).

**Decisão B2 (usuário, 2026-12-31):** popular `angle_deg` **sem filtrar**
linhas não-Gann (B1 descartaria D6/D7/D8/D12 = 31 dos 55 toques D, incl.
as 2 diagonais longas de ponta a ponta). Implementado como
`detect_diagonals(gann_filter=True)` (default = legado byte a byte) +
`gann_filter=False` = modo B2 (CLI `--no-gann-filter`).

**Re-extração validada:** REF **5/5 passed**, H=5 V=1 **D=14**,
`angle_deg` **14/14**, `ratio_estimated` = **D6/D7/D8/D12** (−1,38 / 0,70 /
9,21 / 37,13°), `price_scale`/`time_range`/H/V/`from-to` idênticos ao
commitado `95a5058`, `source` corrigido (`magic\diagonais+\…`).
Guard de kind adicionado **só** em `d55_direction_test.evaluate`
(`d55_causal_gate.d55_decision` intacto — decisão do usuário).

## 2. Runs (janela `--since 2026-10-20 --warmup 850`, dataset 4022 barras)

### 2.1 Catálogo — 89 toques = **46 D + 43 H** (`touch_catalog.csv`)

| | total | REJECT | BREAK | NONE | latência med. |
|---|---|---|---|---|---|
| diagonal | 46 | 22 (47.8%) | 18 (39.1%) | 6 (13.0%) | 2.5 b |
| horizontal | 43 | 26 (60.5%) | 13 (30.2%) | 4 (9.3%) | 4.0 b |
| **total** | **89** | 48 (53.9%) | 31 (34.8%) | 10 (11.2%) | 3 b |

`price_rising` preenchido em **46/46 D** e vazio em **43/43 H** (esperado:
horizontais não têm ângulo). `angle_deg` do catálogo preenchido em 46/46 D.

**⚠️ Divergência 89 vs 98 do probe (§6 do handoff esperava 98 = 55 D +
43 H).** Causa diagnosticada e provada: a re-extração passou a gravar
`time_anchors`/`time_anchors_bar_shift` (chaves novas — o JSON antigo não
tinha) → `ZoneMapSource` entra no **modo espaço-X** (preço da diagonal
linear no **índice de barra**, não no relógio de parede). O JSON antigo
(`git show HEAD`, modo wall-clock) reproduz **98 toques** com os mesmos
parâmetros. A diferença é Δ de preço nas linhas p/ fim de semana (máx
**0,54 USD** medido na D6) com `TOL_ATR_MULT=0` (cruza a linha = toque) →
**9 toques D de borda** mudam de lado (D0 −1, D3 −2, D4 −2, D5 −1, D8 −1,
D9 −2, D12 −1, D13 +1); **H idêntico 43/43**. O modo índice é o
geometricamente correto (mesmo motivo do §8.8/§8.10 do handoff
TOUCH-AUDIT-GRANDE-M15: o fit wall-clock atravessa o fim de semana e erra
horas) — **89 prevalece**; 98 era fantasma de borda do relógio.

### 2.2 Pernas (`legs_dh.csv`, `outcome_96` first-touch 96 barras)

| kind | n | mfe_med | mae_med | ret_med | ret_mean | target | stop |
|---|---|---|---|---|---|---|---|
| diagonal | 46 | **4.84** | **1.24** | **+2.73** | **+1.87** | **26 (66.7%)** | 13 (33.3%) |
| horizontal | 43 | 3.00 | 2.66 | **−0.79** | −0.02 | 13 (33.3%) | **26 (66.7%)** |

D37 p50 (spread 0,20) via `d55_direction_test` (§2.3). `mfe/mae/ret` em ATR.

### 2.3 Direção (`direction_dh.md` / `.csv` — 87 toques avaliados)

89 − 2 = 87: o `evaluate` descarta âncoras com `i+96 ≥ n` (guard
`i<200 or i+WALK>=len` — 2 toques no fim da série). Split por kind:

| rule | entries | dir_acc 2ATR | dir_acc 3ATR | netR | meanR | WR | PF |
|---|---|---|---|---|---|---|---|
| naive (baseline) | 86 | 59.8% | 56.3% | **+17.46** | 0.20 | 38.4% | 1.32 |
| quadrant (LTA/LTB) | 25 | **64.0%** | **68.0%** | +9.29 | 0.37 | 44.0% | **1.65** |
| breakout_filtered | 21 | 57.1% | 42.9% | −2.14 | −0.10 | 23.8% | 0.87 |
| combined (D55) | 46 | 60.9% | 56.5% | +7.15 | 0.16 | 34.8% | 1.23 |

**By kind (combined):**

| zone_kind | touches | entries | dir_acc 2ATR | netR | PF |
|---|---|---|---|---|---|
| diagonal | 46 | 29 | 62.1% | **+7.69** | **1.45** |
| horizontal | 41 | 17 | 58.8% | **−0.54** | **0.96** |

**By kind (quadrant):** diagonal 25 entries (64.0%, +9.29R, PF 1.65);
**horizontal 0 entries** — o guard de kind funciona: nenhuma horizontal
recebe `quadrant` (antes virava `sell` indevido).

Janela = 1 mês só (2026-12) → split H1/H2 degenerado (H1 vazio); sem
walk-forward utilizável nesta rodada.

## 3. Veredito — hipótese «horizontais se comportam tipo D55»

**REJEITADA.** As horizontais são sistematicamente piores que as
diagonais nas duas dimensões medidas:

1. **Força:** `ret_med` −0.79 vs +2.73 ATR; alvo 33.3% vs 66.7%;
   `mae_med` 2.66 vs 1.24 — a perna média da horizontal é quase 2× o
   adversário e termina negativa.
2. **Direção (combined):** −0.54R / PF 0.96 vs +7.69R / PF 1.45 — a
   horizontal **degrada** o combined (46 entradas → 7.15R; só D → 7.69R
   com menos entradas).
3. O `quadrant` (só diagonal, agora com guard) tem o **melhor PF (1.65)**
   e melhor acerto (64.0%/68.0%), mas n=25 é pequeno.

**D55 vs baseline:** `combined` (+7.15R) **não vence** `naive` (+17.46R)
em netR neste mapa/janela → conforme o critério do próprio relatório,
**D55 segue como estudo, sem promoção** (mesma leitura do D56/`ANALISE-D55-CAUSAL-D24`).
`breakout_filtered` é negativo (−2.14R) — o filtro RSI+POC não sustenta
fora do quadrante aqui.

## 4. Artefatos

| Arquivo | Conteúdo |
|---|---|
| `kinds_dh/touch_catalog.csv` | 89 toques (46 D + 43 H) com `zone_kind`, `angle_deg`, `price_rising` |
| `kinds_dh/touch_overlay.png` | overlay 89/89 no ROI |
| `kinds_dh/legs_dh.csv` | 89 pernas: mfe/mae/ret/outcome_96 por kind |
| `kinds_dh/direction_dh.md` | relatório de direção (Overall/By month/By half/By kind) |
| `kinds_dh/direction_dh.csv` | 87 registros com `zone_kind`, quadrant/naive/breakout/combined |

Comandos: §6 do `HANDOFF-DH-ANGLE-REEXTRACT-20261231.md`.

## 5. Código entregue (uncommitted, commit só com PEDIDO)

- `zone_extractor.py`: `gann_filter` (B2) + CLI `--no-gann-filter`;
  `touch_audit.py`: `parse_kinds` + CLI `--kinds`;
  `diag_leg_study.py`: `study_rows(kinds=, warmup=)` + CLI;
  `d55_direction_test.py`: `evaluate(kinds=, warmup=)` + **guard de kind**
  + `zone_kind` no rec + seções By kind + CLI `--kinds/--since/--warmup`.
- Testes: `test_zone_extractor` 47, `test_touch_audit` 27,
  `test_diag_leg_study` 10, **`test_d55_direction_test` novo 5**
  (fixture 400 barras, 5 toques programados: H0 abaixo→`""`, D0
  rising+acima→buy, espelhos/cruzados, `zone_kind` no rec, default sem H0).
- **Suíte completa: 543 passed / 0 failed** (baseline 529).
