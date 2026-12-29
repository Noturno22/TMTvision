# ANÁLISE PRÉ-CÓDIGO (§4.1 AGENTS.md) — Fase 4: tabela/modelo de saída condicional — 2026-12-28

> Stream A (CEO/opencode). Autorização: `Docs/status/PLANO-APRENDIZADO-DIRECAO-SAIDA-R1-20261228.md`
> §Fase 4 (linhas 114–124), §Fase 2 (linhas 90–94), §4 riscos e Fase 2
> `ANALISE-SAIDA-PROXIMA-DIAGONAL-20261228.md` §4.5/§6/§7.
> **Este documento congela método, chaves, shrinkage, guardas, harness OOS e
> critério de aceite ANTES de escrever código da Fase 4.** Nenhum default de
> produção muda aqui (`DEFAULT_EXIT_MODE="hmin"`, `DEFAULT_EXIT_VARIANT="p50"`,
> `DEFAULT_HEUR_GATES` intactos); `VisionMap/DECISIONS.md` permanece com D54
> como último veredito — veredito novo só via Fase 5 (protocolo D24). Nada é
> commitado sem PEDIDO explícito.

## 1. Problema e estado real herdado das Fases 2 e 3

1. **População errada da tabela D37:** `diag_exit.EXIT_TABLE` tem só 4 células
   `(direcao, banda conf)` de **620 episódios de TOQUE em diagonal** (horizonte
   40 barras, só `bigmap`/`big_view`), com `mfe_atr` = excursão **máxima**
   incondicional (inclui excursão DEPOIS de o trade já ter estopado) e
   `high` (conf≥3) excluído por `n=7`. Toques de diagonal ≠ entradas R1 reais
   (D37 §4, Fase 1.4).
2. **O que a Fase 2 provou (nas 1586 entradas R1 reais, first-touch 96, spread 0,20):**
   - «A saída ideal é outra diagonal» **não é regra fixa estável**: perde na
     janela 2 em netR (140,04 vs 194,10), PF (1,24 vs 1,36) e DD (50,37 vs 32,63),
     com n caindo 17–27%. → Não criar `exit_mode="diag"` nem promover alvo
     diagonal; `diag` entra apenas como **valor causal de chave** (`kind_alvo`).
   - **Nenhuma variante global vence `hmin/p50`** em netR+PF+DD sem queda de n
     em ≥2 janelas: quem ganha netR (`linha/linha`, `min/linha`) piora maxDD
     (79,30/78,28 vs 68,87) nas duas janelas; `hmin` é forte porque encurta TP
     (hold mediano 4b, baseline 257,38R / PF 1,22 / DD 68,87 independente).
   - **Heterogeneidade condicional existe:** `sell/low` melhora muito com alvo
     de linha (121,87 → 163,61R), enquanto `buy/low` piora (71,29 → 57,12R);
     `buy/high` (n=14) é ruim (−11,72R, PF 0,12). Eixo `direção × banda conf`
     é o mais acionável; `kind-do-alvo` e faixa de `|angle|` são os demais
     pedidos pelo PLANO §Fase 2.
3. **O que a Fase 3 provou:** modelo de DIREÇÃO ficou `INSUFICIENTE` (0 barras
   contestadas por construção de `_reaction`; AUC 0,5705 mas decis não
   monotônicos nas caudas e filtro `p>=0,5` negativo). Decisão registrada em §8
   de `ANALISE-MODELO-DIRECAO-FASE3-20261228.md`: **não integrar filtro/modelo de
   direção**. Logo a Fase 4 mantém a **mesma entrada da R1** (direção, linha,
   gates D36 `ma_cross ∧ ltf`, piso D51 `min_risk_usd=6,0`) e mexe **só na
   saída** — sem cortar `buy/high` no mesmo teste (evita misturar ganho de filtro
   de entrada com saída e reduzir `n`, ver §7 alternativa E).

## 2. Achados estruturais de engenharia (impedem armadilhas de implementação)

### 2.1 `EXIT_TABLE` D37 não pode ser sobrescrita no lugar (ela É a régua `hmin/p50`)

`backtest_compare.DEFAULT_EXIT_MODE="hmin"`, `DEFAULT_EXIT_VARIANT="p50"`.
`_dist_exit("p50", ...)` chama `exit_for(..., "p50")` que lê `EXIT_TABLE`.
Sobrescrever `EXIT_TABLE` (como o texto curto da §Fase 4 poderia sugerir)
**moveria a própria régua** que queremos bater e quebraria D37/D38 e
`tests/test_diag_exit.py` (que exige as 4 chaves e valores exatos 4,0397/1,2675).

**Decisão (congelada):** preservar 100% intactos `EXIT_TABLE`, `MIN_N`,
`VARIANT_SPEC`, `ExitSpec`, `band_of`, `exit_for` e `build_table(csv_paths)`
legado (e o modo legado `--check` do CLI). A tabela nova vive **separada** em
`diag_exit.py`:
- `EXIT_COND_TABLE` (embutida, treinada nas **1586 entradas reais**),
  `COND_VARIANTS = ("cond", "cond_line")`, `COND_K_PRIOR = 30`,
  `cond_band_of(conf_score)` (`low` ≤1, `mid` ==2, `high` ≥3 — sem excluir `high`
  na chave: célula `high` pequena cai por `MIN_N`/shrinkage naturalmente),
  `angle_band_of(angle_deg)` (`<30`, `30-45`, `45+`, `n/a` — mesma fórmula de
  `exit_study._angle_band`, sem importar `exit_study` para não criar ciclo),
  `kind_alvo_of(...)`, `CondExitSpec` (dataclass congelado),
  `cond_exit_for(...)`, `build_cond_table(df_labels)`;
- CLI `diag_exit` ganha modo aditivo `--check-cond --entries <csv> --m15 <csv>`
  que recalcula labels via `exit_table_model.attach_exit_labels`, chama
  `build_cond_table` e compara `rebuilt == EXIT_COND_TABLE` (retorna 0 se bate,
  1 com diff se diverge). `--check <csvs>` legado continua igual.

### 2.2 Paridade de `conf_score` entre CSV de entradas e `gen_mode_heuristic`

Em `r1_entry_study._row_from_signal` (linha 151), `conf_score` =
`confluence_score(builder, atr, i, direction)["conf_score"]` para **TODA** zona
(horizontal inclusa), com `direction` = lado do trade. Em `gen_mode_heuristic`,
`_cs` só existe para diagonais (`None` em horizontais). Portanto a consulta
condicional **não pode** reutilizar `_cs`: o helper comum de resolução de saída
(deve ser o MESMO chamado por `gen_mode_heuristic` e `signal_r1.heuristic_signal_at`)
calcula para variantes condicionais
`confluence_score(builder, atr, i, direction)["conf_score"]` — paridade exata
com a coluna usada no treino. (`angle_deg` vem de `getattr(zone, "angle_deg", None)`,
idêntico a `r1_entry_study` linha 155.)

### 2.3 Unidade de `max_open=1`: 5 zonemaps concatenados ≠ 1 mapa de produção

`r1_entries_20261228.csv` concatena sinais de **5 arquivos de zonemap**
independentes (ref 250, bigmap 548, big_view 351, minmap_m15big 47,
auto_20260515 390). Na produção/backtest (`backtest_compare` e
`LiveFeatureService`), cada execução roda **um zonemap** com `max_open=1`
(uma posição por vez naquele mapa). Simular as 1586 linhas direto num único
`simulate(max_open=1)` criaria uma fila única artificial entre mapas e
colidiria `zone_id` iguais de mapas diferentes.

**Decisão (congelada):**
- Treino da tabela (pooled): usa todas as entradas válidas de treino dos 5
  mapas (mesma filosofia de tabela global da D37, agora na população R1 real e
  com diversidade maior — 5 mapas).
- Inferência OOS de produção: `gen_mode_heuristic` rodado **por mapa** (com
  `source = build_source(zm_path, m15)`), e `simulate(..., max_open=1,
  spread=0.20)` executado **separadamente para cada mapa** sobre sua série OOS
  contínua (sem `eod` artificial em fronteira de mês — só `eod` real no fim do
  M15). Depois combinamos os trades realizados dos 5 mapas num portfólio de
  5 sub-contas 1R para métricas agregadas (ver §5.3 definição exata de PF/DD
  agregados e desempates determinísticos), e também reportamos cada mapa
  isoladamente.

## 3. Chave causal e hierarquia de backoff (sem `label`, sem futuro)

### 3.1 Componentes da chave (todos conhecidos no fechamento da barra `i`)

1. `direcao`: `"buy"` (`direction=+1`) ou `"sell"` (`-1`).
2. `conf_band`: `cond_band_of(conf_score)` → `low` (`conf<=1`), `mid` (`==2`),
   `high` (`>=3`).
3. `angle_band`: `angle_band_of(angle_deg)` → `<30` (`|angle|<30`),
   `30-45` (`30<=|angle|<45`), `45+` (`>=45`), `n/a` (`None`/NaN — horizontais).
4. `kind_alvo`: `kind` da **1ª linha de qualquer tipo além de
   `MIN_RR * stp_linha_atr * atr` a partir de `entry=close`** na direção do
   trade — i.e., mesma linha de `_tp_beyond` do sinal de linha — `"diagonal"` ou
   `"horizontal"`; se não houver linha além de `MIN_RR*risk`, `"sem_linha"`.
   - Treino: obtido de `lines_ahead` (snapshot causal `kind:id:dist_atr:price|...`
     gerado por `_lines_ahead` com `zones_at(i)`, truncado em 20 linhas à frente).
   - Inferência: obtido de `[(z.kind, z.price_at(i)) for z in zones_at(i)]` com o
     mesmo `risk_linha = |close - sl_linha|` de `_make_signal` (distância mínima
     `MIN_RR*risk` em preço, desempate pelo menor preço em buy / maior em sell —
     idêntico a `_beyond` de `exit_study`).
   - Nenhuma variável depende de `label` (REJECT/BREAK 40b), do desfecho futuro
     ou de pivô futuro.

Contagem de níveis (tamanhos de tupla distintos → **zero colisão** num único
`dict[tuple, dict]`):
- L3 (4 elementos): `(direcao, conf_band, angle_band, kind_alvo)`;
- L2 (3 elementos): `(direcao, conf_band, angle_band)`;
- L1 (2 elementos): `(direcao, conf_band)`;
- L0 (0 elementos): `()` (raiz pooled).

Contagens **apenas de features causais** (sem olhar netR/outcome por célula
para escolher chave) em `r1_entries_20261228.csv` (1586 linhas, 16 meses
`2025-09`..`2026-12`):
- L1: 6 células (`buy/low` 476, `sell/low` 809, `sell/mid` 170, `buy/mid` 98,
  `sell/high` 19, `buy/high` 14);
- L2: 17 células não vazias (11 com n≥30 no pooled completo);
- L3: **30 células** não vazias — só **10 têm n≥30 no pooled completo**
  (cobrem 1405 linhas); com `n≥20` sobem para 13 (1483 linhas).
- 1º fold OOS (`2026-03`) tem só `2025-09..2026-02` para treino (5+41+12+5+77+36
  = 176 entradas brutas, ~170 após embargo de 97 barras). Sem shrinkage +
  backoff para ancestrais, L3 seria quase toda vazia nos folds iniciais.

### 3.2 Regra exata de `MIN_N`, shrinkage e lookup (congelada)

- `MIN_N = 30` (constante já existente em `diag_exit`), `K_PRIOR = 30` (`COND_K_PRIOR`).
- **Filtro de labels válidas no fit:** entram no fit apenas linhas de treino com
  `censored == False` e `mfe_pre_stop_atr`/`mae_pre_tgt_atr` finitos ≥ 0. `n` da
  célula = contagem dessas linhas (um único `n` para alvo e stop — par da mesma
  janela pré-evento, §4).
- **Construção bottom-up (`build_cond_table(df_labels)`):**
  1. Raiz L0 `()`: se `n_root >= MIN_N`, guarda quantis pooled
     (`mfe_p50 = quantile(0.50)` de `mfe_pre_stop_atr`, `mae_p50 = quantile(0.50)`
     de `mae_pre_tgt_atr` — linear numpy/pandas). Caso contrário `build_cond_table`
     retorna `{}` (tabela vazia → tudo fallback linha).
  2. Níveis L1 → L2 → L3 (nessa ordem): para cada grupo com `n >= MIN_N` **no
     grupo bruto** (não soma de filhos — `n` de L1 conta todas as labels válidas
     daquele `(direcao, conf_band)`, etc.), acha o **ancestral mais próximo já
     presente na tabela** (L2 procura em L1 depois L0; L3 procura em L2 depois L1
     depois L0; L1 procura em L0) e aplica shrinkage com peso fixo:
     `mfe_p50_node = (n_node * q_node + K_PRIOR * mfe_p50_parent) / (n_node + K_PRIOR)`
     (idem `mae_p50_node`).
  3. Arredondamento: calcula toda a árvore em float64 sem arredondar intermediários
     (se `parent` guardado já estiver arredondado, usa o **valor float64 interno do
     pai antes de arredondar** na recursão — implementação guarda `raw_float`
     separado na montagem) e só grava no dict final `round(val, 4)` (mesma
     precisão de `build_table` legado). Grava `{"n": int(n_grupo), "mfe_p50": ..., "mae_p50": ...}`.
     Nós com `n < MIN_N` **não** entram no dict (economiza serialização e
     formaliza que célula sem amostra mínima não tem regra própria).
- **Lookup (`cond_exit_for`):** monta candidatos na ordem L3 → L2 → L1 → L0
  (`()`, que sempre casa quando `table` não-vazia). Pega o primeiro presente em
  `table` (se `table is None` usa `EXIT_COND_TABLE` — `table={}` explícito **nunca**
  cai na `EXIT_COND_TABLE`); se nenhum (tabela vazia ou `direcao` fora de
  `{"buy","sell"}` ou `conf_score` None/NaN ou `stp_linha_atr` inválido ≤0/não finito)
  → `None` (`variant` fora de `COND_VARIANTS` levanta `ValueError` fail-fast,
  padrão de `exit_for`). Se `target_atr <= 0` ou `stop_atr <= 0` → `None` (protege
  contra `mae_p50 == 0` quando >50% param na 1ª barra `i+1`: nunca SL no preço).
- **Variantes da tabela condicional (`COND_VARIANTS`):**
  - `"cond"`: `target_atr = row["mfe_p50"]`, `stop_atr = min(stp_linha_atr, row["mae_p50"])`
    (stop = `min(SL de linha, mae_p50)` do PLANO §Fase 2 / Fase 2 §6).
  - `"cond_line"`: `target_atr = row["mfe_p50"]`, `stop_atr = stp_linha_atr`
    (SL de linha de produção — isola efeito do alvo condicional e mantém
    `|entry-sl|` idêntico ao baseline, logo não perde sinais no piso D50=6).
  - Retorna `CondExitSpec(target_atr, stop_atr, n, variant, level, key_used)` com
    propriedade `.rr = target_atr / stop_atr` (`level` ∈ `{"L3","L2","L1","L0"}` =
    nível da chave casada; `key_used` = tupla casada). `COND_K_PRIOR = 30`,
    `VALID_EXIT_VARIANTS = frozenset(VARIANT_SPEC) | frozenset(COND_VARIANTS)`.
- **Guarda `MIN_RR` e fallback de linha:**
  - Alvo/stop da tabela só são usados se `target_atr > 0`, `stop_atr > 0` e
    **`RR = target_atr / stop_atr >= MIN_RR` (`MIN_RR=1.5`)**. Como o SL usado
    fica a `stop_atr * atr` do `entry=close`, `target_atr >= MIN_RR*stop_atr` é
    matematicamente equivalente a `|tp - entry| >= MIN_RR*risk` (verificado de
    novo explicitamente em `_make_signal` com tolerância numérica 0 — sem epsilon
    que deixe passar 1,4999). Se falhar → spec tratado como ausente → fallback.

## 4. Labels de treino: MFE/MAE condicionados num único walk first-touch 96

Para cada entrada de treino na barra `i` (features `level`, `entry`, `atr14`,
`direcao`, `tp` — todas da barra `i`; barras `> i` usadas **só como label de
treino**; confere `m15.index[i] == timestamp` para todas as linhas):
- `sl_ref` = SL de linha de produção (espelho literal de `_make_signal`):
  `sl_ref = level - SL_ATR_MULT*atr14` (buy) / `level + SL_ATR_MULT*atr14` (sell);
- `tp_ref = row["tp"]` (TP `hmin/p50` do sinal gerador da linha do CSV, conhecido
  em `i` — referência de alvo para medir quanto MAE ocorre antes de alcançar o
  alvo de referência); `atr14 > 0` e `risk_ref = |entry - sl_ref| > 0` e
  `i < n_m15 - 1` exigidos (senão `label_reason="censored"`, `censored=True`,
  labels `NaN` — fora do fit);
- Janela máxima `j1 = min(i + MAX_HOLD_BARS, n_m15 - 1)` com `MAX_HOLD_BARS=96`.
- Inicializa `fav_best = entry` e `adv_worst = entry` (garante MFE/MAE ≥ 0 e = 0,0
  quando o evento ocorre na 1ª barra `i+1`, sem barras pré-evento). Loop `j` de
  `i+1` a `j1` **inclusive** (mesmo range de `exit_study._walk`/`simulate`):
  1. Se `hit_sl(j)` (`low[j] <= sl_ref` buy / `high[j] >= sl_ref` sell):
     `label_reason = "sl_ref"`, `j_exit = j` e `break` **sem acumular barra `j`**
     (sem excursão pós-stop e sem viés intra-barra da barra do stop).
  2. Senão se `hit_tp_ref(j)` (`high[j] >= tp_ref` buy / `low[j] <= tp_ref` sell):
     `label_reason = "tp_ref"`, `j_exit = j` e `break` **sem acumular barra `j`**.
  3. Senão acumula extremos da barra `j` em `fav_best` (max high buy / min low
     sell) e `adv_worst` (min low buy / max high sell), e segue.
- Se completou o loop até `j1` sem evento: `j_exit = j1` (barras `i+1..j1` TODAS
  observadas sem tocar barreira → todas acumuladas), `censored = ((i+walk) > (n_m15-1))`
  e `label_reason = "censored" if censored else "horizon"`.
- Labels (fórmulas únicas para ambos os lados, sempre `≥ 0`):
  - `mfe_pre_stop_atr = max(0.0, direction * (fav_best - entry) / atr14)`
    (buy: `fav_best` = max high → `(fav_best-entry)/atr`; sell: `fav_best` = min low
    → `-(fav_best-entry)/atr = (entry-fav_best)/atr`);
  - `mae_pre_tgt_atr = max(0.0, direction * (entry - adv_worst) / atr14)`
    (buy: `adv_worst` = min low → `(entry-adv_worst)/atr`; sell: `adv_worst` = max high
    → `-(entry-adv_worst)/atr = (adv_worst-entry)/atr`).
  - `label_bars` = nº de barras efetivamente acumuladas = `j_exit - i - 1` para
    evento (`sl_ref`/`tp_ref`), `j_exit - i` para `horizon`/`censored`.
- **Validação cruzada exata nos testes (todas as linhas):** mapeando
  `sl_ref→"stop"`, `tp_ref→"target"`, `horizon|censored→"timeout"`:
  - `reason_map[label_reason] == _walk(...)[0]`;
  - `j_exit - i == _walk(...)[2]` (`bars` do `_walk`);
  - `censored == _walk(...)[3]`;
  - quando `label_reason != "censored"` (fora de invalid), labels finitos e ≥0.
  Isso prova que o walk tem exatamente o mesmo SL primeiro, mesmo `tp_ref` e
  mesmo corte de tempo/censura da Fase 2 e do `simulate`.

**Por que isso corrige o viés da D37:** o `mfe_atr` antigo olhava 40 barras de
excursão máxima mesmo depois de o preço já ter rompido o stop. Aqui, se o trade
estopa na barra `i+1`, o MFE pré-stop é `0` ATR — captura que naquela geometria
o alvo não foi visitado antes do stop, em vez de aprender com o movimento que
aconteceu quando a posição já teria sido liquidada.

## 5. Integração com código existente (opt-in, paridade preservada)

### 5.1 `_make_signal` e `EXIT_MODES`

- `EXIT_MODES` passa a `("linha", "dist", "hmin", "hdist", "scale", "cond")`
  (`DEFAULT_EXIT_MODE` continua `"hmin"`). Modos antigos têm ramos **inalterados**.
- `_make_signal` ganha parâmetros opcionais `cond_fallback: str = "linha"`
  (`"linha"` ou `"hmin"`; inválido → `ValueError`) e `fallback_atr: tuple[float, float] | None = None`.
- Regra de `"cond"` em `_make_signal`:
  1. Calcula primeiro `sl_linha`, `risk_linha`, `tp_linha = _tp_beyond(lines,
     close, risk_linha, direction)` (mesmo bloco do `linha`). Se `risk_linha <= 0`,
     `tp_linha is None` ou `tp_linha` do lado errado → `return None`. **Logo a
     população pré-piso do modo `cond` é IDÊNTICA à de `linha` e `hmin`** — a
     queda nunca é alterada pela tabela (contrato D38).
  2. Candidato condicional (`exit_atr = (target_atr, stop_atr)`):
     válido sse `exit_atr is not None`, `target_atr > 0`, `stop_atr > 0` e
     `target_atr >= MIN_RR * stop_atr`. Se válido:
     `sl_c = close - direction*stop_atr*atr_i`, `tp_c = close + direction*target_atr*atr_i`,
     `risk_c = stop_atr*atr_i`. Aceita candidato sse `sl_c` está do lado certo
     (`direction*(close - sl_c) > 0`) e `direction*(tp_c - close) >= MIN_RR*risk_c`
     (checagem explícita da distância também).
  3. Se candidato aceito → `Signal(sl=sl_c, tp=tp_c, tp2=0.0, rr=abs(tp_c-close)/risk_c)`.
  4. Se candidato ausente/reprovado na guarda → **fallback**:
     - `cond_fallback == "linha"`: `(sl_linha, tp_linha)` (literal PLANO §Fase 4);
     - `cond_fallback == "hmin"`: aplica a mesma fórmula de `hmin` usando
       `fallback_atr` (D37 `p50` legado): `tp_h = min(tp_linha, close+direction*fallback_target*atr_i)`
       (buy; `max` sell), troca `tp_linha` se `tp_h` passar na guarda `MIN_RR*risk_linha`,
       senão mantém `(sl_linha, tp_linha)` (se `fallback_atr is None` → `(sl_linha, tp_linha)`,
       que é exatamente `hmin` em horizontais).
  - Nota sobre custo de risco encurtado na variante `"cond"`: `sl_c` pode ser mais
    curto que `sl_linha` → `|entry-sl_c|` menor que 6 USD → `filter_min_risk(6.0)`
    (D51) corta mais sinais que o baseline nessa variante. Isso **não** será
    escondido: aparece no `n_trades` real do `simulate` e é punido pelo critério
    `n_trades >= baseline`.

### 5.2 `_dist_exit`, `gen_mode_heuristic`, `signal_r1` e CLI

- `diag_exit.py`: adicionar `COND_VARIANTS = ("cond", "cond_line")` e
  `VALID_EXIT_VARIANTS = frozenset(VARIANT_SPEC) | frozenset(COND_VARIANTS)`
  (sem mexer no conteúdo de `VARIANT_SPEC` para não alterar `test_diag_exit.py`
  que exige `set(VARIANT_SPEC) == {"p50","tgt75","p75"}`!).
- Novo helper em `backtest_compare.py` (importado também por `signal_r1.py`):
  `_resolve_exit_atr(exit_variant, i, direction, zone, zones, lines, close,
  level, atr_i, builder, atr, cond_table=None) -> tuple[float, float] | None`:
  - Se `exit_variant` em `VARIANT_SPEC` (legado) ou `None`: chama `_dist_exit`
    legado exatamente como hoje (com `_cs` = cscore de `zone` para diagonal —
    assinatura do helper recebe também `cscore_legacy` passado pelo chamador para
    não recalcular nem mudar nada no legado).
  - Se `exit_variant` em `COND_VARIANTS`:
    - Resolve tabela efetiva: `tbl = cond_table(i) if callable(cond_table) else
      (EXIT_COND_TABLE if cond_table is None else cond_table)`;
    - `risk_linha = (close - (level - SL_ATR_MULT*atr_i)) if direction > 0 else
      ((level + SL_ATR_MULT*atr_i) - close)`; se `risk_linha <= 0` ou `atr_i <= 0`
      → `None`;
     - `kind_alvo = kind_alvo_of([(str(getattr(z, "kind", "")), float(l)) for z, l in
      zip(zones, lines)], close, direction, risk_linha, min_rr=MIN_RR)`
       (`kind_alvo_of` em `diag_exit` recebe pares `(kind, price)` como
       `exit_study._parse_lines`, default `min_rr=1.5` e o chamador passa
       `MIN_RR` explicitamente — `diag_exit` não importa `backtest_compare`
       para evitar import circular);
    - `cs = int(confluence_score(builder, atr, i, direction)["conf_score"])`;
    - `spec = cond_exit_for("buy" if direction > 0 else "sell", cs,
      getattr(zone, "angle_deg", None), kind_alvo, exit_variant,
      stp_linha_atr=risk_linha / atr_i, table=tbl)`;
    - retorna `(spec.target_atr, spec.stop_atr)` se `spec is not None` e
      `spec.target_atr / spec.stop_atr >= MIN_RR`, senão `None`.
  - `_make_signal` também aplica a guarda (defesa em profundidade: testes
    unitários chamam `_make_signal` diretamente com tuplas arbitrárias).
- `gen_mode_heuristic` e `signal_r1.heuristic_signal_at`:
  - aceitam novos kwargs opcionais `cond_table=None`, `cond_fallback: str = "linha"`
    (e `exit_variant` agora validado contra `VALID_EXIT_VARIANTS`);
  - nos dois pontos onde hoje chamam `_make_signal(..., exit_atr=_dist_exit(...))`,
    chamam `_resolve_exit_atr(...)` e passam `cond_fallback=cond_fallback` e
    `fallback_atr=(_dist_exit(DEFAULT_EXIT_VARIANT, direction, z, _cs)
    if exit_mode == "cond" and cond_fallback == "hmin" else None)`;
  - paridade `heuristic_signal_at` barra a barra == `gen_mode_heuristic` mantida
    por usar a **mesma** função helper e os mesmos argumentos (novos testes de
    paridade para `exit_mode="cond"` × `cond`/`cond_line` × `cond_fallback`
    `linha`/`hmin` × puro/gated × tabela embutida e tabela customizada).
- CLI `backtest_compare`: `--exit` `choices=EXIT_MODES` já inclui `"cond"`
  automaticamente; `--exit-variant` `choices` passa de `sorted(VARIANT_SPEC)`
  para `sorted(VALID_EXIT_VARIANTS)`. Default `--exit hmin --exit-variant p50`
  inalterado. Seção de texto do relatório (`exit`/`exit_variant`) ganha descrição
  para `cond` (sem alterar textos existentes quando `exit != "cond"`).

### 5.3 Novo módulo de estudo `VisionMap/python/exit_table_model.py`

Separa aprendizado/walk-forward/relatório (estudo) da tabela embutida
(`diag_exit.py`) e da geometria de sinal (`backtest_compare.py`), espelhando a
arquitetura aprovada de `direction_model.py` na Fase 3:
- `attach_exit_labels(df, m15, walk=MAX_HOLD_BARS) -> pd.DataFrame`: cópia de
  `df` (não muta input), valida alinhamento `m15.index[int(bar_index)] ==
  pd.Timestamp(timestamp)` (levanta `ValueError` em desalinhamento — lição do
  teste de `load_mt5_csv`), adiciona `conf_band`, `angle_band`, `kind_alvo`,
  `mfe_pre_stop_atr`, `mae_pre_tgt_atr`, `label_reason`, `label_bars`, `censored`.
- `fit_walkforward_tables(df_labels, *, min_train_months=6, embargo_bars=97)
  -> list[dict]`: converte cópia de `df_labels` com `timestamp` em
  `datetime64[ns]` (exigido por `model.month_keys`), chama
  `direction_model.walkforward_direction_splits` (reuso testado: expanding
  mensal + **duplo embargo** — tempo `97*15min` de `m.walkforward_splits` E
  `min(bar_index_te) - max(bar_index_tr) >= 97` garantindo que nenhum walk de
  label de treino (`i+1..i+96`) toca qualquer barra do mês de teste!). Para
  cada fold devolve `{month, n_train_raw, n_train_valid, embargo_gap_bars,
  table (dict só do fold), tables...}` — sem vazamento.
- `resolver_from_folds(folds, m15_index) -> Callable[[int], dict]`:
  `month_str = str(pd.Timestamp(m15_index[i]).to_period("M"))` → devolve
  `fold_table[month_str]` para meses OOS (ou `{}` se ausente — nunca a tabela
  pooled inteira). Sinais pré-OOS são filtrados fora do `simulate`, logo
  nunca entram na simulação.
- `simulate_arms_oos(...)`, `portfolio_metrics(trades_por_mapa, ...)`,
  `window_metrics(...)`, `concentration_metrics(...)`, `format_markdown(...)`,
  `main(argv)` (CLI abaixo).

**Unidade OOS e agregação (congelada):**
- Janela OOS contínua: `first_oos_month` = primeiro mês retornado pelos folds
  (`2026-03`), `first_oos_bar` = primeiro índice `i` com
  `pd.Timestamp(m15.index[i]) >= pd.Timestamp(f"{first_oos_month}-01")`.
  Filtra-se sinais com `entry_bar >= first_oos_bar` (o `resolver` só tem tabelas
  desses meses; qualquer barra fora de mês de fold não passa porque o filtro de
  mês corta exatamente `>= YYYY-MM-01` e todos os meses até o fim têm fold —
  assert garante que cada `month_str` com sinais no range existe em `fold_table`
  ou recebe `{}` de forma explícita; para segurança usamos `dict.get(month_str, {})`
  com assert prévio de cobertura dos 10 meses).
- Para cada mapa `zm` (5 mapas oficiais listados abaixo) e cada braço `b`:
  1. `sigs_raw = gen_mode_heuristic(m15, source_zm, atr, builder, gates=DEFAULT_HEUR_GATES,
     gate_ctxs=gate_ctxs_zm, exit_mode=..., exit_variant=..., cond_table=resolver_ou_None,
     cond_fallback=...)`;
  2. filtra `s.entry_bar >= first_oos_bar` e aplica `filter_min_risk(sigs, 6.0)` (piso D51);
  3. `res = simulate(mode_label, sigs_filtrados, m15, spread=0.20, max_open=1)` (série
     contínua — posição aberta em fim de mês segue aberta e fecha por SL/TP/time/eod real).
- `gate_ctxs_zm` = `build_gate_contexts(m15, atr, gates, builder=builder, m5=m5_merged)`
  **1 vez** (compartilhado pelos 4 braços do mapa — mesmo objeto, idêntico a
  `r1_entry_study.main`), `m15`/`m5`/`h1` = **exatamente os mesmos arquivos merged**
  da Fase 1.4 (`XAUUSD_M15_merged_20261228.csv`, `XAUUSD_M5_merged.csv`,
  `XAUUSD_H1_merged.csv`), e os mesmos 5 caminhos de zonemap:
  `VisionMap/python/zones/zonemap_ref.json`, `zonemap_bigmap.json`,
  `zonemap_big_view.json`, `zonemap_minmap_m15big.json`,
  `auto/zonemap_auto_20260515.json`.

**Métricas agregadas (5 sub-contas independentes, determinísticas):**
- `netR` = soma de `r_net` de todos os trades dos 5 `simulate` (`total_r`).
- `n_trades` = soma de `n_trades` (e também reportamos `n_signals` pré-`simulate`).
- `PF` = `sum(r_net > 0) / abs(sum(r_net <= 0))` sobre todos os trades agregados
  (se denom=0 → `inf`), idêntico para baseline e candidato.
- `maxDD`: curva de `r_net` combinada ordenada por `(exit_bar, entry_bar, zonemap)`
  (desempate total determinístico; `exit_bar` vem de `Trade.exit_bar` real do
  `simulate`) → `max(peak - cum)`. Para janelas (metades OOS), filtra-se trades
  por `entry_time` na janela e ordena por `(exit_bar, entry_bar, zonemap)` — aplica
  exatamente a mesma função para baseline e candidato.
- `hold_med` (mediana de `exit_bar - entry_bar`), `hold_mean`, `% reason time/eod`
  (reportados — medem hold longo mesmo quando `n` não cai).
- `win_rate` sobre `r_net > 0`.

**Braços pré-registrados (4 runs — 1 régua + 3 candidatos):**

| Braço | `exit_mode` | `exit_variant` | `cond_fallback` | O que isola |
|---|---|---|---|---|
| `B0_hmin` (régua produção) | `hmin` | `p50` | — | produção D38 atual re-medida no mesmo OOS |
| `C1_cond` | `cond` | `cond` | `linha` | tabela completa: alvo MFE pré-stop p50 shrinkado + stop `min(linha, mae50)` + fallback **linha** (literal PLANO) |
| `C2_cond_line` | `cond` | `cond_line` | `linha` | alvo condicional p50 com SL de linha (isola alvo; SL e piso D50 iguais ao B0) |
| `C3_cond_hmin` | `cond` | `cond` | `hmin` | tabela `cond` com fallback **hmin/p50** legado (isola efeito líquido da tabela sem trocar fallback por linha) |

## 6. Critério de aceite congelado da Fase 4 (antes de qualquer run OOS)

1. `comparison = "same_dataset"`: todos os braços rodam no mesmo M15 merged, mesma
   janela OOS contínua, mesmos gates D36, mesmo piso D51 `6.0`, mesmo `spread=0.20`,
   mesmo `max_open=1` e mesmo `simulate` de produção.
2. `n_trades_B0 >= 50` e `n_trades_X >= 50` (sanidade D24 de conclusividade).
3. Para cada candidato `X ∈ {C1_cond, C2_cond_line, C3_cond_hmin}`:
   `apta_fase5(X)` é **True sse**:
   - **OOS completo** (`2026-03`..`2026-12`):
     `netR_X > netR_B0` **E** `PF_X >= PF_B0` **E** `maxDD_X <= maxDD_B0` **E**
     `n_trades_X >= n_trades_B0`;
   - **Janela OOS A** (trades com `entry_time` no período dos meses
     `fold_months[:len//2]` — `2026-03`..`2026-07`, 5 meses): **os mesmos 4
     critérios** contra `B0` filtrado na mesma janela;
   - **Janela OOS B** (trades com `entry_time` nos meses `fold_months[len//2:]` —
     `2026-08`..`2026-12`, 5 meses): **os mesmos 4 critérios** contra `B0`
     filtrado na mesma janela.
   - Comparação de `netR` estrita (`netR_X > netR_B0`, sem tolerância): empate
     exato (`==`) não passa, o que é conservador.
4. Veredito da Fase 4 (`phase4_verdict`):
   - `"candidato_para_fase5"` se **≥1** candidato tem `apta_fase5 == True`. Em caso
     de mais de um apto, candidato escolhido para Fase 5 = **maior `netR` no OOS
     completo**; desempate → maior `PF` OOS completo; desempate → ordem fixa
     `C2_cond_line`, `C3_cond_hmin`, `C1_cond` (ordem fixa declarada a priori).
   - `"nao_promover"` se **nenhum** passa.
5. **Consequência obrigatória independentemente do veredito da Fase 4:**
   - Nenhum `DEFAULT_*` muda na Fase 4; nada é escrito em `VisionMap/DECISIONS.md`
     na Fase 4 (D54 continua último).
   - Mesmo se `apta_fase5` for True, promoção real exige passar na **Fase 5
     (sweep/backtest D24 OOS)** com protocolo pré-registrado.
   - Se `phase4_verdict == "nao_promover"`, seguimos para a Fase 5 para a checagem
     D24 da **receita ativa re-medida** e registro honesto de que as receitas
     novas de direção (Fase 3), alvo diagonal fixo (Fase 2) e tabela condicional
     (Fase 4) não superaram a régua no OOS — sem afrouxar critérios para fabricar
     veredito positivo.

### Transparência anti-cherry-picking (sempre no relatório, passe ou não)

- Tabela completa dos **4 braços** no OOS completo, janela A, janela B, **por mês**
  (10 meses) e **por zonemap** (5 mapas) — nada escondido.
- Cobertura da tabela por nível (`L3/L2/L1/L0`/`fallback`), nº de entradas com SL
  ou TP alterado vs B0 (`pct_altered`), mediana de `target_atr` e `stop_atr` por braço.
- **Concentração do delta** (lição D38 — ganho inteiro vir de 1 trade): decomposição
  do `delta_netR` nos trades pareados por `(zonemap, entry_bar)` presentes nos dois
  braços (`delta_pareado`) + ganho/perda dos trades só no candidato e só no B0;
  maior contribuição individual (top-1 e top-5 trades positivos sobre o delta
  líquido) e % dos pares com TP alterado que melhoram vs pioram. Se o ganho total
  depender de 1 trade (ou `top1_gain >= 50%` de todo ganho bruto de pares
  melhorados com `netR` ganho pequeno), o relatório sinaliza **FRÁGIL (tipo D38)**
  explicitamente como ressalva para a Fase 5.

## 7. Alternativas consideradas e rejeitadas (antes do código)

- **A. Sobrescrever `EXIT_TABLE` D37 in-place:** rejeitada — muda a régua
  `hmin/p50` durante o teste, quebra contrato D37/D38 e `test_diag_exit.py`.
- **B. Só chave fina L3 com `MIN_N` rígido (sem shrinkage nem backoff):**
  rejeitada — só 10/30 células chegam a 30 no pooled inteiro; em folds iniciais
  (~170 entradas de treino) quase todas cairiam em fallback, transformando o
  teste num proxy de `linha` (que já sabemos ter DD maior), não da tabela.
- **C. Modelo ML (LightGBM quantílico) por entrada em vez de tabela hierárquica:**
  adiada — PLANO §Fase 4 pede tabela de quantis condicionais com `MIN_N`,
  shrinkage e `--check`; ML contínuo adicionaria hiperparâmetros e superfície de
  overfit logo após a Fase 3 não passar. A hierarquia com shrinkage é determinística,
  auditável e reconstruível byte a byte (`--check-cond`).
- **D. Criar/promover `exit_mode="diag"` («outra diagonal»):** rejeitada pela
  evidência — Fase 2 reprovou (`n` cai e janela 2 perde em netR, PF e DD). O
  PLANO só prevê `exit_mode="diag"` *se* a hipótese vencesse; não venceu.
- **E. Embutir corte de entrada `buy/high` (n=14, PF 0,12) dentro da Fase 4:**
  rejeitado — misturaria filtro de entrada com regra de saída e reduziria `n`
  de entradas, contaminando a cláusula «sem reduzir n». Fica anotado como
  hipótese separada para eventual `TREINO:`/gate com protocolo D24 próprio.
- **F. Varrer grade de quantis (`p40..p80`), `MIN_N`, `K_PRIOR` e pegar o maior
  netR OOS:** rejeitada — seleção sobre teste transforma OOS em in-sample (crítica
  explícita da própria D38). Quantil, `MIN_N`, `K_PRIOR` e os 3 braços foram
  congelados aqui antes de rodar; apenas 3 configurações de integração testadas.
- **G. Rodar `simulate` separadamente por mês e somar `netR`:** rejeitada — criaria
  `eod` artificial no último candle de cada mês e posições duplicadas na virada
  (posição aberta no fim do mês `m` fecharia `eod` e uma nova entraria no mês
  `m+1` com slot livre). Série contínua por mapa evita isso.

## 8. Riscos e mitigações

| Risco | Mitigação e teste obrigatório |
|---|---|
| Lookahead nos labels de MFE/MAE | Walk só para `build_cond_table` do treino; duplo embargo (tempo e `bar_index` ≥97 ⇒ `bar_tr_max + 96 < bar_te_min`); teste spike-futuro: alterar M15 após `min(bar_te)` não altera `attach_exit_labels`/`build_cond_table` do `tr` nem os sinais OOS daquela barra |
| `timestamp` string quebrando `month_keys` (`.dt`) | `fit_walkforward_tables` converte cópia com `pd.to_datetime`; teste com DF de timestamps string |
| Desalinhamento `bar_index` × `m15` (fuso/offset CSV) | `attach_exit_labels` exige `pd.Timestamp(m15.index[i]) == pd.Timestamp(row.timestamp)` em todas as linhas — `ValueError` explícito senão (testado positivo/negativo) |
| Diferença `conf_score`/`kind_alvo` treino × inferência | Mesma `confluence_score(..., direction)` e mesma lógica `kind_alvo_of`; teste verificando que chaves de sinais gerados por `gen_mode_heuristic` com tabela conhecida casam com as chaves de `attach_exit_labels` nas mesmas barras |
| Quebra de paridade `signal_r1 ↔ gen_mode_heuristic` | Ambos usam `_resolve_exit_atr` e `_make_signal` idênticos; testes de paridade parametrizados para `cond`/`cond_line` × fallback `linha`/`hmin` × puro/D36, com tabela customizada e embutida |
| Quebra de contratos antigos (`test_diag_exit`, `test_backtest_compare`, `test_signal_r1`) | `VARIANT_SPEC`/`EXIT_TABLE`/`exit_for`/`band_of`/`build_table` intactos; defaults intactos; suíte completa `VisionMap/python/tests` verde antes de qualquer run |
| Overfitting / múltiplas comparações | `MIN_N=30`, `K_PRIOR=30`, quantil `p50` congelados; 3 braços pré-registrados; janelas A e B obrigatórias; concentração de ganho medida e reportada |
| Hold longo ocupando slot ou SL curto cortado por `min_risk` | `simulate(max_open=1)` real + `filter_min_risk(6.0)` + cláusula `n_trades_X >= n_trades_B0` no completo e nas duas janelas + `hold_med`/`hold_mean` reportados |
| Censura nos últimos 95 bars | `censored=True` excluído do fit (contado por fold em `n_train_raw - n_train_valid`); avaliação OOS no `simulate` trata baseline e candidato igual (`eod` real) |
| Mutação acidental de estado global de tabela entre folds | Tabela passada por parâmetro (`cond_table` dict ou callable) em `_resolve_exit_atr`; zero monkeypatch de `EXIT_COND_TABLE`; teste verifica que `EXIT_COND_TABLE` não muda após OOF |

## 9. Arquivos previstos (sem commit sem PEDIDO)

- `VisionMap/python/diag_exit.py` — aditivo: `COND_VARIANTS`, `VALID_EXIT_VARIANTS`,
  `COND_K_PRIOR`, `EXIT_COND_TABLE` (preenchida após fit final nas 1586 linhas válidas),
  `cond_band_of`, `angle_band_of`, `kind_alvo_of`, `CondExitSpec`, `cond_exit_for`,
  `build_cond_table`, CLI `--check-cond` (mantém `--check` legado).
- `VisionMap/python/exit_table_model.py` — novo módulo do estudo OOF (labels,
  folds, resolver, braços, métricas, relatório, CLI).
- `VisionMap/python/backtest_compare.py` — `EXIT_MODES` + `"cond"`, `_make_signal`
  (`cond`, `cond_fallback`, `fallback_atr`), `_resolve_exit_atr`,
  `gen_mode_heuristic` (kwargs `cond_table`/`cond_fallback` + validação
  `VALID_EXIT_VARIANTS`), CLI `--exit-variant` choices e texto de relatório para
  `cond`. Defaults inalterados.
- `VisionMap/python/signal_r1.py` — mesmos kwargs opcionais e validação
  `VALID_EXIT_VARIANTS`, chamando `_resolve_exit_atr` (paridade garantida).
- `live_features.py` — verificar pass-through: ele repassa `exit_mode`/`exit_variant`
  validando ou delegando; se valida lista própria de `exit_mode`, atualizar só a
  lista permitida mantendo default `hmin` (checar antes de editar).
- Testes novos/estendidos:
  - `VisionMap/python/tests/test_exit_table_model.py` (novo: labels SL-primeiro,
    pré-evento sem contaminação da barra do stop, comparação com `_walk`, alinhamento
    timestamp, censura fora do fit, folds/embargo 97, spike futuro, `MIN_N`,
    shrinkage contra pai float64 e backoff, `RR`/guarda `MIN_RR`, variantes `cond`
    vs `cond_line`, lookup/fallback tabela vazia/direção inválida, determinismo e
    `EXIT_COND_TABLE` inalterada durante OOF, métricas janelas e `portfolio_metrics`
    com PF infinito/DD, critério `apta_fase5` positivo/negativo em cada um dos 4
    subcritérios e nas janelas A/B, escolha por maior netR/desempate, `main` CLI
    smoke em fixture sintético);
  - `VisionMap/python/tests/test_diag_exit.py` — manter 5 existentes intactos;
  - `VisionMap/python/tests/test_backtest_compare.py` e/ou
    `VisionMap/python/tests/test_signal_r1.py` — casos novos aditivos (não apagar
    asserts existentes): geometria `cond` (SL do `stop_atr`, TP do `target_atr`,
    guarda `MIN_RR`, queda igual à de linha quando `tp_linha` é `None`, fallback
    `linha` e `hmin`, variante desconhecida `ValueError`, `cond_fallback`
    desconhecido `ValueError`) + paridade `heuristic_signal_at ↔ gen_mode_heuristic`
    nos modos `cond` com tabela customizada e `cond_table` callable;
  - `test_live_service_r1_signal` pass-through se `live_features.py` tiver lista
    própria de modos.
- Relatório/status após o run:
  `VisionMap/output/exit_table_model_20261228_metrics.json`,
  `VisionMap/output/exit_table_model_20261228_trades.csv` (trades OOS por braço/mapa),
  `Docs/status/RELATORIO-TABELA-SAIDA-FASE4-20261228.md`, e **apêndice pós-run** neste
  mesmo arquivo `ANALISE-TABELA-SAIDA-CONDICIONAL-FASE4-20261228.md` (sem reescrever
  §§1–9 congeladas), `dica.txt` e `Colaboradores/CEO/README.md`.

## 10. Sequência de execução

1. Implementar itens de código acima com `EXIT_COND_TABLE = {}` inicial (ou provisória
   em testes) e rodar testes novos + suíte completa `pytest VisionMap/python/tests -q`.
2. Rodar `attach_exit_labels` + `build_cond_table` **nas 1586 linhas** de
   `VisionMap/output/r1_entries_20261228.csv` com o M15 merged, gravar tabela
   resultante em `EXIT_COND_TABLE`, validar `python -m VisionMap.python.diag_exit
   --check-cond --entries VisionMap/output/r1_entries_20261228.csv --m15 <M15 merged>`
   → exit 0 e `--check` legado nos 2 CSVs D37 → exit 0.
3. Re-rodar suíte completa (agora com tabela embutida não-vazia) → verde.
4. Anunciar `TREINO:` em `dica.txt` (ASCII) e rodar CLI de `exit_table_model` no OOS
   real com spread 0,20 (`--m15`, `--m5`, `--h1`, `--entries`, `--zonemaps` 5 caminhos).
5. Escrever relatório + apêndice pós-run com o veredito congelado, atualizar `dica.txt`
   e `README` do CEO. Nada commitado (só com PEDIDO); `DECISIONS.md` intacto.

---

## APÊNDICE PÓS-RUN (2026-12-29) — resultado real Fase 4 (§§1–10 acima congelados)

### A.1 Correção de integridade de dados antes do run (não altera método nem critério)

- `VisionMap/output/r1_entries_20261228.csv` (1586 linhas, preservado **intacto**) foi gerado
  em 28/12 com um M15 anterior que continha **81 barras extras** entre 2026-11-22 e
 2026-12-21 (4 barras/dia preenchendo um vão de 1h diário do feed antigo). O M15
  canonico merged atual (`XAUUSD_M15_merged_20261228.csv`, 34045 barras,
  `2025-07-18 04:45` → `2026-12-24 18:30`, regravado em 29/12 01:03 pelo rebuild
  D55) tem esse vão, logo `bar_index` do CSV original divergia em `+0..+81` barras
  do `m15.index` e `attach_exit_labels` falhava com `ValueError` (`--check-cond`
  exit 1 no primeiro teste de retomada).
- **Correção (alinhamento causal por timestamp, sem tocar no CSV original):**
  `bar_index` remapeado por casamento exato com `m15.index` →
  `VisionMap/output/r1_entries_20261228_mtidx.csv` (**1585 linhas**; 1 timestamp
  ausente no M15 canonico descartado: `2026-11-27 20:30`, `big_view`/`H9`).
  Labels reanexados no mesmo M15 canonico →
  `VisionMap/output/exit_labels_20261228_rebuilt.csv` (1584 labels válidos,
  1 `censored`, `sl_ref=1120 / tp_ref=429 / horizon=35 / censored=1`).
- `EXIT_COND_TABLE` full-sample embutida em `diag_exit.py` foi **refeita** a partir
  desses 1584 labels válidos (25 células: `L0=1 / L1=4 / L2=10 / L3=10`, mesmas
  chaves da análise pré-run) para que a garantia de reconstrução byte a byte
  (`--check-cond`) valha no mesmo dataset do OOS. Valores anteriores (1586 linhas,
  M15 antigo) diferem só por esse alinhamento; nenhum parâmetro congelado
  (`MIN_N=30`, `K_PRIOR=30`, `p50`, `MIN_RR=1,5`, 4 braços, critério §6) mudou.
- Checks após correção: `diag_exit --check` (2 CSVs D37) → exit 0 (`OK: 4 células`);
  `diag_exit --check-cond --entries r1_entries_20261228_mtidx.csv --m15 <M15 canonico>`
  → exit 0 (`OK: 25 células condicionais batem`); suíte completa
  `pytest VisionMap/python/tests -q` → **490 passed**.
- Bug de precedência em `exit_table_model.main` (`population_check`: `>=` sem
  parênteses antes de `&`, `TypeError` após a simulação na 1ª tentativa) corrigido
  e OOS re-rodado integralmente; nenhum resultado foi reaproveitado da rodada falha.

### A.2 Veredito literal e métricas OOS reais

Artefatos: `Docs/status/RELATORIO-TABELA-SAIDA-FASE4-20261228.md`,
`VisionMap/output/exit_table_model_20261228_{metrics.json,trades.csv}`,
`VisionMap/output/exit_labels_20261228_rebuilt.csv`.

**`verdict = "nao_promover"`, `chosen = None`, `aptas = {C1_cond: False, C2_cond_line: False, C3_cond_hmin: False}`, `promote_default = False`.**

| Recorte | Braço | n | netR | PF | maxDD |
|---|---|---:|---:|---:|---:|
| OOS completo | **B0_hmin** | 833 | **155,39** | **1,264** | **38,44** |
| OOS completo | C1_cond | 529 | 139,09 | 1,375 | 32,03 |
| OOS completo | C2_cond_line | 830 | 159,84 | 1,272 | 51,98 |
| OOS completo | C3_cond_hmin | 531 | 122,56 | 1,332 | 32,03 |
| Janela A (03→07) | B0_hmin | 352 | 28,73 | 1,110 | 38,44 |
| Janela A | C1_cond | 260 | 28,69 | 1,154 | 32,03 |
| Janela A | C2_cond_line | 353 | 20,86 | 1,080 | 51,98 |
| Janela A | C3_cond_hmin | 260 | 18,52 | 1,100 | 32,03 |
| Janela B (08→12) | B0_hmin | 481 | 126,66 | 1,384 | 28,81 |
| Janela B | C1_cond | 269 | 110,40 | 1,596 | 26,09 |
| Janela B | C2_cond_line | 477 | 138,98 | 1,425 | 27,10 |
| Janela B | C3_cond_hmin | 271 | 104,04 | 1,565 | 23,19 |

- **Por que nenhum passou:** `C1_cond` e `C3_cond_hmin` melhoram PF e DD mas
  **perdem ~36% do `n`** (529/531 vs 833; stop `min(linha, mae50)` encurta o SL e
  `filter_min_risk(6.0)` corta sinais — mesmo efeito previsto em §5.1) e perdem
  netR no completo; `C2_cond_line` mantém `n` e ganha +4,45R no completo, mas
  **piora maxDD em 13,54R** no completo e em 13,54R na Janela A (51,98 vs 38,44)
  e perde netR na Janela A (20,86 vs 28,73). Nenhum satisfaz os 4 critérios nos
  3 recortes simultaneamente.
- **Folds e treino:** 10 folds `2026-03`..`2026-12`, duplo embargo ≥97 barras
  (`gap mín. real = [137,117,135,101,517,417,265,183,100,98]`), `n_train_raw`
  de 176 → 1151; células por fold de 7 (`1/2/2/2`) → 20 (`1/4/8/7`).
- **Cobertura / fallback (transparência):** `C1_cond`/`C3_cond_hmin` = 12,9% L3,
  2,6% L2, 2,2% L1, 4,4% L0, **77,9% fallback**; `C2_cond_line` = 2,9% L3,
  1,0% L2, 0,6% L1, 0,1% L0, **95,4% fallback** (guarda `MIN_RR=1,5` sem epsilon
  freqüente porque `mfe_p50` de L3 fica ~0,67–0,97 ATR). `% sinais c/ SL ou TP ≠ B0`:
  32,7% / 17,1% / 22,1%. A tabela condicional, na prática, quase não altera a
  população OOS — o que explica a proximidade com B0 e a ausência de ganho robusto.
- **Concentração (lição D38):** todos os 3 candidatos sinalizados
  **`FRÁGIL 1-trade = SIM`** (`top1_share_gross_gain` 8,9% / 11,5% / 8,5%);
  `C2_cond_line` ganha +4,45R líquidos com `Δ pareado = -1,96R` (ganho vem de
  6,39R em trades só do candidato e concentração em poucos pares).
- **Por mês e por mapa:** tabelas completas (10 meses × 4 braços e 5 zonemaps ×
  4 braços) no relatório §7/§8. Destaques: `big_view` melhora em todos os
  candidatos (C2 74,65R vs B0 59,26R), mas `ref` cai forte (C1 15,42R vs B0
  40,74R) e `auto_20260515` cai a ~0R com `cond`; 2026-12 cai de 43,48R (B0)
  para 10,71R (C1) / 10,30R (C3). Nenhuma subpopulação Justifica promoção.
- **`population_check` (ressalva honesta):** `pct_csv_oos_executado_em_b0` ficou
  em 0,148–0,685 por mapa (esperado próximo de 100% no handoff) **porque o CSV
  original de entradas veio do feed M15 antigo com 81 barras extras**, logo nem
  toda entrada do CSV existe no M15 canonico e vice-versa. Isso **não** quebra o
  critério `same_dataset`: os 4 braços rodaram todos sobre o **mesmo** M15
  canonico, mesma janela OOS contínua, mesmos gates D36, mesmo piso D51 `6,0`,
  mesmo `spread=0,20` e mesmo `simulate(max_open=1)`. O número baixo é diagnóstico
  da troca de feed e deve ser lido como tal, não como falha de execução dos braços.

### A.3 Consequências (sem promoção, sem commit)

- `EXIT_COND_TABLE` embutida serve **somente** como referência full-sample e
  `--check-cond`; **não** é usada no OOS (cada barra resolve só a tabela do fold
  do seu mês via `resolver_from_folds`) e **não** foi promovida a default.
- `DEFAULT_EXIT_MODE="hmin"`, `DEFAULT_EXIT_VARIANT="p50"`, `EXIT_TABLE` (D37),
  `VARIANT_SPEC`, `exit_for`, `DEFAULT_HEUR_GATES` e `live_features.py` (não
  editado na Fase 4) permanecem intactos. `VisionMap/DECISIONS.md` intacto
  (**D54 é o último veredito**). Nada commitado (só com PEDIDO explícito).
- **Próximo:** Fase 5 (protocolo D24) conforme
  `Docs/status/PLANO-APRENDIZADO-DIRECAO-SAIDA-R1-20261228.md`: registrar
  honestamente que Fase 2 (alvo diagonal), Fase 3 (modelo de direção) e Fase 4
  (tabela condicional) não superaram a régua `hmin/p50` no OOS, e re-medir a
  receita ativa sob D24 — **sem afrouxar critério nem promover default**.
