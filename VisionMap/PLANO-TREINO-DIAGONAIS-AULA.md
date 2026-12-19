# PLANO-TREINO-DIAGONAIS-AULA — XUUSD H1

> **Status: 2026-12-19 — Fases 1, 2, 3, 4.1 e 5 CONCLUÍDAS (payoff Fase 5 executado: 12 mapas auto + walker 16 mapas + dry-run + backtest modo C PASSOU, PF 1.24, +40.50R; v2 mantida — candidato v3 não promovido). Próximas: 4.3 (auditoria humana).**
> Imagem: `magic/diagonais/1. XUUSD h1 - O melhor exemplo e aula para se treinar e mostar o quanto lucrativa is .png`
> Objetivo: a imagem vira material de treino — o bot aprende **como se comporta o toque**
> nas diagonais: cada reação, números de toque e manipulações.

## Decisões congeladas (usuário 2026-12-18)

| # | Decisão |
|---|---|
| 1 | Calibração **própria** desta imagem; **NÃO** alterar D16 / big view em `ref_levels.py` |
| 2 | Símbolo = **XAUUSD** (preços 3546–4040 = ouro; dataset `XAUUSD_M15.csv` cobre a janela) |
| 3 | Walker com zonemap da aula + M15 recortado na janela do gráfico |
| 4 | Treino **aprofundado**: identificar cada reação, números de toque, manipulações |
| 5 | Integrações **A + B** (gerar dataset da janela → merge + retreino). **C fora** (multi-zonemap no walker) |

**A** = dataset só desta janela (diagnóstico, não mexe no modelo ativo)
**B** = concat com dataset principal + retreino (`zone_model_v3` com gates; se reprovar, fica v2)
**C** = refatorar walker p/ vários mapas — **não será feito**

---

## Estado medido em 2026-12-18 (pré-execução)

### Diagnóstico da imagem (`debug_diagonals` t40/l60/g20)

- `gann_scale=4.5333`, `endpoint=None`, axis=4.5333
- **9 KEEP** (D0–D8): `drawn_frac=1.0`, `cov=1.0`, razões Gann {0.25, 0.5, 1}
- **7 REJECT por `drawn_frac`** (0.17–0.59) — linhas finas/antialiased
- **1 REJECT por `gann_ratio`** (r=0.3611)

### Extração (`zone_extractor` sem calibração própria)

```
REF 14/26 rate=0.5385 passed=False H=13 V=5 D=9 Z=0 discarded=0
```

| Campo | Valor atual | Problema |
|---|---|---|
| `validation.passed` | **False** (0.5385 < 0.7) | refs do mapa **principal** erradas p/ esta imagem |
| `time_range` | 2026-11-24 → 2026-12-12 | eixo real da imagem: **09 → 25 nov 2026** |
| `price_scale` | fit contra `REF_LEVELS` principal | rótulos visíveis **divergem** do principal e do big view em vários pontos |
| Walker | **0 linhas** | `ZoneMapSource.active()` exige `passed=true` + `time_range` cobrindo as barras |

### Rótulos de preço visíveis no eixo direito (transcrever no PNG na Fase 1)

Parcial (confirmar medição completa):
`3962.441, 3920.075, 3827.640, 3744.732, 3727.363, 3698.830, 3693.521, 3667.365, 3646.684, 3626.645, 3608.050, 3588.338, 3562.042, 3546.575, …`

⚠️ **Não reusar `REF_LEVELS_BIG_VIEW`**: vários valores divergem (ex. 3744.732 vs 3744.792; 3667.365 vs 3667.165; 3588.338 vs 3588.118).

### Âncoras de tempo (ROI x0=0 → x1=843)

- Esquerda ≈ label “Mon 09 Nov 26 00:00” → `2026-11-09T00:00+00:00`
- Direita ≈ label “25” → `2026-11-25T…`
- **Medir pixels das caixas de data no PNG antes de gravar**

### Dados

- `dataset/XAUUSD_M15.csv`: 2025-07-18 → 2026-12-15; janela 09–25 nov 2026 ≈ **1197 barras M15**
- `dataset/XAUUSD_H1.csv` disponível p/ warmup do bias SMA21/210

### Artefatos já gerados (diagnóstico)

- `VisionMap/output/diag/1. XUUSD h1 ....t40_l60_g20.diag.png|.json`
- `VisionMap/output/overlays/1._XUUSD_h1_....overlay.png`
- `%TEMP%\zm_xuusd.json` (ZoneMap sem calibração própria — **não usar p/ treino**)

---

## Estado da sessão 2026-12-18 — Fases 1 e 2 CONCLUÍDAS

> **Fase 1 feita:** `REF_LEVELS_XUUSD_AULA` (13) + `TIME_ANCHORS_XUUSD_AULA` (10)
> + dispatch `"xuusd h1"` + **`ROI_OVERRIDES`/`map_roi`** (decisão (c) do bug de ROI:
> override `(0,0,1137,552)` só na aula — `detect_chart_roi` intocado).
> **Fase 2 feita:** `zonemap_xuusd_aula.json` gerado — `REF 13/13 rate=1.0 passed=True
> H=12 V=6 D=11 Z=0`, `time_range 2026-11-08T00:21Z → 2026-11-25T01:21Z`,
> `ZoneMapSource.active()` = **1110/1196 barras (92.8%)** da janela 09–25 nov
> (86 inativas = 25 nov 01:30+ → **fora do gráfico**, correto).
> `pytest` = **183 passed**. Limitação conhecida (mesma do D16): fit de tempo linear
> em relógio de parede vs eixo x em tempo de pregão → resíduos até ±22h no meio da
> janela; pontas 09→25 corretas.

### Bugs resolvidos nesta sessão

- **ROI (decisão (c) do usuário):** override por mapa em `ref_levels.ROI_OVERRIDES`
  aplicado em `zone_extractor.extract_zones` via `load_map_roi`. x1: 843 → 1137;
  `time_range` deixou de truncar em 20 nov; D subiu 9 → 11. Opção (a) (corrigir
  `detect_chart_roi` global) ficou de fora — se voltar, exigir validação dos 3 mapas.

### Eixo de tempo — MEDIDO (modelo fechado)

- Estrutura de barras (via `XAUUSD_M15.csv`): **23 h/dia** (horas 0–21 + 23; break 22:00),
  **sex fecha 21:00** (22 barras), **dom só 23:00** (4 barras M15), **sáb 0**.
  Contagens M15 desde 2026-11-10 00:00: 17 nov=460, 18=552, 19=644, 24=920, 25=1012 (= barras H1 115/138/161/230/253).
- Escala: **x(10 nov 00:00) = 141.7**, **≈3.914 px/barra H1** (90 px/dia de pregão).
- Caixas pretas do rodape = rótulos de **linha vertical** do MT5, centradas na linha
  (validado: B3/B4 em ±0.2 px). Âncoras candidatas:

| x | timestamp (dígitos literais +00:00) | origem |
|---|---|---|
| 53.0 | 2026-11-09T00:00 | caixa B1 (0..106, centrada) |
| 141.7 | 2026-11-10T00:00 | label cinza "10" |
| 505.5 | 2026-11-16T01:00 | caixa B3 (451..560) |
| 592.5 | 2026-11-17T00:00 | label "17" |
| 681.5 | 2026-11-18T00:00 | label "18" |
| 772.0 | 2026-11-19T00:00 | label "19" |
| 846.5 | 2026-11-19T19:00 | caixa B4 (793..900) "Thu 19 Nov '26 19:00" |
| 948.0 | 2026-11-22T23:00 | label "22" (dom, única barra) |
| 1042.0 | 2026-11-24T00:00 | label "24" |
| 1132.0 | 2026-11-25T00:00 | label "25" |

- Rodapé completo lido: `Mon 09 Nov '26 00:00 | 10 | Tue 10 Nov 18:00 | Wed 11 Nov 18:00 |
  Thu 12 Nov 18:00 | Mon 16 Nov 01:00 | 17 | 18 | 19 | Thu 19 Nov 19:00 | 22 | 24 | 25`.

### ✅ BUG DE ROI — RESOLVIDO (opção (c), usuário 2026-12-18)

- `detect_chart_roi` devolve **x1=843** porque a **linha vertical do professor em x=844**
  (`col_den=0.934`) engana a borda direita. Gráfico real vai até **x=1137** (gap 0.01
  em 1138; eixo de preço 1139+). `y1=552` estável (detectado igual com x1=843/1137/1190).
- **Solução: (c)** — `ROI_OVERRIDES = {"xuusd h1": (0,0,1137,552)}` em `ref_levels.py`
  + `map_roi(path)` + aplicação em `extract_zones` (via `load_map_roi`). Detector intocado.
- Descartadas: (b) reprova aceite da Fase 2; (a) global — testada empiricamente (regra
  atual acha borda nos outros 2 mapas porque as bordas deles **são** densas; a da aula
  não é), fica registrada como tarefa futura se aparecer mapa com borda não-densa.
- Resultado: `time_range` 08 nov → **25 nov 01:21** ✓; D 9 → **11**.

### Eixo de preços — RESOLVIDO (montagem + fit arbitraram)

**Cadeia correta (13 refs)** — leituras "exatas" de D/E/F/H estavam **deslocadas 1 caixa**;
montagem + extrapolação do fit top (a=-1.158917, b=4131.5025, resíduos <0.6) confirmaram:

| y | valor | origem/confiança |
|---|---|---|
| 146 | **3962.441** | exato ✓ |
| 192 | **3909.175** | exato ✓ (plano dizia 3920.075 — ERRO do plano) |
| 262 | **3827.640** | exato ✓ |
| 332.5 | **3745.732** | montagem box4 (plano dizia 3744.732 — resolvido: 3745) |
| 348.5 | **3727.363** | exato ✓ |
| 373.5 | **3698.830** | G (caixa cinza 367-380) ↔ **linha TRACEJADA y≈373** (não detectada pelo detector — luz <200) |
| 378 | **3693.521** | A (caixa preta 381-396) ↔ **linha SÓLIDA y=377-379**; caixa deslocada p/ baixo p/ evitar overlap com G. **NÃO é órfã** |
| 401 | **3667.365** | exato B + montagem ✓ |
| 418.5 | **3646.684** | montagem C (exato C lia 3667.365 — errado) |
| 435.5 | **3626.645** | corrigido (exato D lia 3646.684 — deslocado) |
| 451.5 | **3608.050** | corrigido (exato E lia 3626.645 — deslocado) |
| 469 | **3588.338** | corrigido (exato F lia 3608.050 — deslocado) |
| 491 | **3562.042** | montagem H (exato H lia 3588.338 — deslocado) |
| — | 3546.575 | **BID (excluir)** |
| 539 | — | borda do plot (não é ref) |

- **Duas linhas na região G/A**: tracejada y≈373 (G) + sólida y=378 (A) — verificado
  por contagem de pixels (y377-379: 293 dark; y373: só ~2 dark <100, linha clara/tracejada).
- Fit full 12 pts (sem G): **max resíduo 4.96** (<10 ✓). Com G em373.5: resíduo ≈0.
- Caixas pretas do rodapé de tempo: centradas ✓ (validação anterior).
- Detector `detect_horizontal_lines` acha 13 candidatas (não acha a tracejada y373) →
  extração final: **match_rate 13/13 = 1.0** (fit casou todas as refs; H=12, discarded=1).

---

## Fases de execução

### Fase 1 — Calibração própria da aula

**Arquivos:**
- `VisionMap/python/ref_levels.py` — **só adicionar** entrada no `_MAP_DISPATCH` (não alterar big view)
- Alternativa isolamento total: `VisionMap/python/ref_levels_aula.py` + teste
- **Feito além do previsto (decisão (c)):** `ROI_OVERRIDES` + `map_roi()` no mesmo arquivo

**Conteúdo:**
1. `REF_LEVELS_XUUSD_AULA` — transcrição manual dos rótulos do eixo direito (medir no PNG)
2. `TIME_ANCHORS_XUUSD_AULA` — âncoras do eixo de datas (pixels medidos)
3. Dispatch chave tipo `"xuusd h1"` / `"1. xuusd"` → **não colide** com `"mapa big view"`

**Aceite:**
- [x] `map_calibration("magic/diagonais/1. XUUSD h1 ....png")` devolve refs/anchors próprios
- [x] Teste: big view e mapa principal **inalterados** (`pytest` verde — 183 passed;
      testes novos `test_map_calibration_dispatch_aula_xuusd` e `test_map_roi_override_somente_aula`)

### Fase 2 — ZoneMap da aula (válido)

```powershell
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.zone_extractor "magic\diagonais\1. XUUSD h1 - O melhor exemplo e aula para se treinar e mostar o quanto lucrativa is .png" --out VisionMap\python\zones\zonemap_xuusd_aula.json
```

**Aceite:**
- [x] `validation.passed = true` (match_rate = **1.0**, 13/13)
- [x] `time_range` cobre **2026-11-09 → 2026-11-25** (`08 nov 00:21Z → 25 nov 01:21Z`)
- [x] `price_scale` estável (a=-1.158512, b=4131.7604); **D = 11** ≥ 9 diagonais
- [x] `ZoneMapSource.active(i)` verdadeiro nas barras M15 da janela
      (**1110/1196 = 92.8%**; 86 inativas = 25 nov 01:30+ = fim do gráfico)

### Fase 3 — Dataset da janela (opção A) — CONCLUÍDA (2026-12-18)

```powershell
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.zone_walker `
  --zonemap VisionMap\python\zones\zonemap_xuusd_aula.json `
  --m15 dataset\XAUUSD_M15.csv --h1 dataset\XAUUSD_H1.csv `
  --since 2026-10-20 `
  --out VisionMap\python\datasets\aula_xuusd
```

**Resultado:** `zone_dataset_20261218.csv` — **4353 linhas**, período
**2026-11-08T23:00 → 2026-11-25T01:15** (janela inteira do gráfico),
labels REJECT 33,5% · BREAK 16,9% · NONE 49,6%, `source_counts =
{zonemap: 4353}`, **12 horizontais + 11 diagonais (D0–D10)**, sem NaN.

**Aceite:**
- [x] Linhas > 0; labels REJECT/BREAK/NONE em [5%, 80%]
- [x] `source_counts` = só zonemap da aula
- [x] Saída em **pasta separada** (não sobrescreve dataset principal)

**Desvio do comando do plano (`--since 2026-11-09` → `2026-10-20`), decidido
com o usuário:** `DEFAULT_WARMUP=850` (parâmetro congelado da Fase 1) pula as
primeiras 850 barras do M15 **recortado** — com `--since 11-09` as linhas só
começavam em **20 nov** (perdia 09→20 nov = 11 dos 16 dias do gráfico). O
recorte mais cedo só dá histórico pré-janela p/ aquecer as features (H1 cheio
cobre o `h1_bias`; máx. janela M15 = `touch_count_200` = 200 barras); as
linhas continuam gateadas pelo `time_range` do zonemap (08→25 nov) — nenhuma
linha fora da janela é emitida. Warmup 850 mantido intacto.

### 🐛 BUG corrigido nesta fase — diagonais do zonemap invisíveis

- **Sintoma:** dataset saía só com `zone_kind=horizontal` (0 linhas D0–D10);
  min. distância das diagonais ao preço = **3476 ATR** (preços tipo −322522).
- **Causa:** `zone_sources.py:_ts_ns = bar_times.astype("int64")` assumia
  índice em **ns**, mas pandas 3.1.2 (no venv desde 12/12) devolve
  `datetime64[us]` em toda construção (`to_datetime`, `date_range`,
  `DatetimeIndex`). `_t_left/_t_right` vêm de `Timestamp.value` (sempre ns) →
  mistura de unidades na reta `m*ts+b` da diagonal → preço lixo → filtro
  `max_dist_atr=6` descartava todas.
- **Por que a suíte estava verde:** nenhum teste construía diagonal real
  (`"diagonals": []` nos fixtures); o dataset principal de 17/12 não mostrou
  o bug porque **95,7% das linhas eram `grid_auto`** (fallback removido em
  92a59b1) — as diagonais de lá usam índice de barra, não timestamp. As
  8820 linhas `zonemap` do principal são **só horizontais** (mesmo bug, não
  notado). **Impacto em vivo:** `nearest_line_dist`/`diagonal_nearby`/
  `touch_d_200` do score estavam errados p/ diagonais — corrigido pelo fix.
- **Fix:** normalizar `bar_times` p/ `datetime64[ns]` antes de `astype("int64")`
  (`zone_sources.py`). **Regressão nova:** `test_diagonal_price_sane_for_us_and_ns_index`
  (preço exato da reta p/ índice us E ns). Suite: **195 passed**.

### Fase 4 — Treino aprofundado: reações, toques, manipulações

#### 4.1 Catálogo toque-a-toque (ferramenta nova) — ✅ 2026-12-18

`VisionMap/python/touch_audit.py`:

Para **cada toque** em diagonal na janela:

| Campo | Origem |
|---|---|
| `zone_id`, `barra`, `preço_zona`, `preço` | walker |
| `tipo_reação` | `labels.resolve_label` → REJECT / BREAK / NONE |
| `barra_evento`, `latência` (barras até reagir) | `label_event_bar` |
| `n_toque_na_zona` (1º, 2º, 3º…) | episódio incremental por zona |
| `força_reação` (ATR afastado) | medição pós-evento (`reaction_atr`) |
| `lado` (acima/abaixo na origem) | `_origin_side` |

Convenções: toque = **episódio** (barras consecutivas em contato = 1 toque,
`bars_in_touch` guarda o comprimento); só **diagonais**; gate
`warmup <= âncora <= n-1-n_label` (janela de label completa).

Saída: `VisionMap/output/aula/touch_catalog.csv` + `touch_overlay.png`
(marcadores REJECT verde / BREAK vermelho / NONE cinza + legenda).

**Resultado (2026-12-18):** 55 toques em 10 diagonais (D4=13, D6=11, D9=6,
D1=D10=5, D5=4, D2=D3=D7=3, D0=2) — REJECT 33 (60.0%), BREAK 15 (27.3%),
NONE 7 (12.7%); latência média 4.6 barras, mediana 2.
Regressão: `test_touch_audit.py` (7 testes) — suíte **212 passed**
(2 testes do WIP gates `ltf` deselecionados — ver `dica.txt`).

#### 4.2 Features de manipulação (gap atual)

Já existentes: `touch_count_200/50`, `bars_since_touch`, `touch_rejected_before`, `touch_broken_before`, `diagonal_nearby`, `angle_ratio`, `confluence_count`.

**Propostas novas** (só se auditoria mostrar que faltam — não congelar sem teste):

- `touch_streak` — toques consecutivos sem BREAK (acumulação “no beco”)
- `wick_reject_ratio` — fração de toques rejeitados só com pavio (manipulação)
- `false_break_count` — BREAK seguido de retorno rápido na janela
- `reaction_atr` — magnitude da última reação / ATR

**Regra:** feature nova só entra se (1) causais, (2) teste no-lookahead, (3) importance ≤ 40%.

**Análise do catálogo (2026-12-18, n=55) — decisão: ADIAR:**

- Sinal fraco de ordinal: toques 1–2 → 70% REJECT; toque 4 → 33% NONE;
  toque 5 → 40% BREAK (buckets pequenos, 5–14 cada).
- `bars_in_touch` mediana 2, máx 20 (episódios longos existem — candidata
  `touch_streak` é a mais plausível das 4).
- Latência mediana 2 barras (REJECT) / 3 (BREAK) — reação é rápida; já
  coberta por `bars_since_touch` no lado causal.
- **n=55 é pequeno** para congelar feature (regra importance ≤ 40% não
  testável com folga). Reavaliar após 4.3 (auditoria humana) e/ou na Fase 5
  (merge principal+aula amplia n).

#### 4.3 Auditoria humana da aula

- [ ] Amostra ≥ 20 toques nas diagonais conferida à mão vs imagem
- [ ] Conferir: preços reagem nas linhas como na aula (o “lucrativa” do filename)

### Fase 5 — Merge + retreino (opção B) — ✅ EXECUTADA (2026-12-19)

1. ~~Concat~~ → **costura no walker**: `zone_walker --zonemap` com 16 mapas
   (12 auto mensais + ref + aula + big_view + bigmap), coluna `source`
   preservada (contribuição por fonte no backtest)
2. `retrain --dry-run` → gates:
   - estatístico (margem ≥ 10pp, F1 estável, features)
   - econômico (netR > 0, PF ≥ 1.10)
3. Se **PASS** → `zone_model_v3` + `latest.json`; se **FAIL** → mantém v2
4. Auditoria em `retrain_audit.jsonl`

**Aceite:**
- [x] `pytest VisionMap/python/tests/` verde (231 passed, 2026-12-19)
- [x] `retrain --dry-run` — candidato v3 **não promovido** (acc −2.14pp
  além da tolerância → `promotion_check` bloqueou; F1(REJECT) +3.77pp OK;
  gate interno PASS com margem +16.6..+25.3pp) — **v2 segue ativa, nada salvo**
- [x] Decisão PASS/FAIL documentada (aqui + `dica.txt` + backtest report)

**Execução do payoff (2026-12-19, sessão CEO/opus):**

1. **`bigmap até 2030` extraído** (substitui "super big" — é o mapa-mãe):
   `REF 16/16 rate=1.0 passed=True H=16 V=8 D=13 Z=0`. Calibração nova
   em `ref_levels.py`: `REF_LEVELS_BIGMAP` (16 caixas pretas) +
   `TIME_ANCHORS_BIGMAP` (11 âncoras, fit 0.3853 px/dia ≈140.7 px/ano,
   resíduo máx 1.24px) + dispatch `"bigmap"` + teste.
   Saída: `VisionMap/python/zones/zonemap_bigmap.json`
   (time_range 2022-09-19 → 2029-04-13, cobre todo o dado).
2. **12 zonemap auto mensais** (`auto_zonemap.py`, janelas causais
   [start, end] contíguas 2025-12-15 → 2026-12-15, ~51s cada):
   `zones/auto/zonemap_auto_YYYYMMDD.json`, todos H=40 D=12,
   N=47..291, pivots 501..572.
3. **Walker multi 16 mapas**: `--since 2025-12-15` →
   `datasets/fase5/zone_dataset_20261219.csv` (**382.662 linhas**,
   16 fontes todas presentes: bigmap 23.256, autos 24.848..34.418,
   ref 12.152, aula 4.353, big_view 18.062) + `dataset_manifest.json`.
   Labels: REJECT 41.3% / BREAK 16.3% / NONE 42.4%.
4. **`retrain --dry-run`**: ver item 2 do aceite acima — promoção
   bloqueada com honestidade; `zone_model_v2` continua ativa.
5. **Backtest modo C** (`--spread 0.20`, zonemap ref, modelo ativo v2):
   **GATE ECONÔMICO PASSOU** — C-modelo 253 trades, win 34.0%,
   **PF 1.24 ≥ 1.10**, **+40.50R líquidos > 0**, expect 0.16R/trade.
   Referência: A=18.72R (PF 1.39), B_heur=9.44R (PF 1.08 — **< A
   nesta rodada**), B_teto=51.21R (oracle), C ≥ B_heur ✓.
   Curva de limiar: 0.80 → 228 trades, PF 1.38, +57.21R.
   Relatório: `Docs/status/BACKTEST-COMPARE-20261219.{md,json}`.

**Achados / próximos:**

- Candidato v3 perde acc para v2 → investigar se é ruído do fold
  (dez/26: n_test=22.863) ou regressão real do treino com 16 fontes;
  próximo `retrain` sem dry-run só vale se `promotion_check` passar.
- `B_heur < A` nesta rodada (criterio Fase 1 sec 7 parcial: `B_teto > A`
  ✓, `C ≥ B_heur` ✓) — vale auditar o threshold do modo B.
- 4.3 (auditoria humana da aula) segue pendente.

### Fase 6 — Persistência (contínuo)

- [x] Este plano salvo em `VisionMap/PLANO-TREINO-DIAGONAIS-AULA.md`
- [x] Atualizar checkboxes por fase durante a execução (Fases 1–2 marcadas 2026-12-18)
- [ ] Artefatos identificados: calibração, `zonemap_xuusd_aula.json`, `datasets/aula_xuusd/*`, `output/aula/*`, métricas

---

## Ordem de execução

```
Fase 1 calibração → Fase 2 ZoneMap passed → Fase 3 dataset A
  → Fase 4 touch_audit + features (se necessário)
  → Fase 5 merge + retrain gates → Fase 6 docs sempre
```

## Comandos-gate

```powershell
.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests/ -q
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.zone_extractor "magic\diagonais\1. XUUSD h1 - O melhor exemplo e aula para se treinar e mostar o quanto lucrativa is .png" --out VisionMap\python\zones\zonemap_xuusd_aula.json
# Fase 3 e 5 conforme acima
```

## Riscos e mitigações

| Risco | Mitigação |
|---|---|
| Transcrição de refs errada | Resíduo do fit; match_rate; conferência manual dos rótulos |
| Âncoras de tempo erradas | Medir pixels das caixas de data; validação vs barras reais M15 |
| Poucos dados (2 semanas M15) | Dataset **extra**, não substitui 12 meses; merge dilui |
| Features novas quebram contrato | Só com teste + atualizar `data-contracts.md` |
| Retreino reprovado | Fica v2; A (dataset/aula) continua útil sozinho |

## Fora de escopo

- Alterar big view / D16 existente
- Opção C (multi-zonemap no walker)
- Mudar `InpAIScoreMin` (congelado em P1.3)

## Referências

- `VisionMap/PENDENTE-DIAGONAIS.md` — gate de diagonais resolvido 2026-12-17
- `VisionMap/PLAN-MASTER.md` — Fases 0–3
- `VisionMap/PLAN-EVOLUCAO.md` — learning loop, gates, retrain
- `VisionMap/python/ref_levels.py` — D16 dispatch (intocar big view)
- `VisionMap/python/labels.py` — REJECT/BREAK/NONE, N=40
- `VisionMap/python/zone_sources.py:161-162` — `active() = passed ∧ in_range`
