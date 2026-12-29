# HANDOFF — Correção §6 do F2 (ancorar frame em `bar_time`) — **CONCLUÍDA 2026-12-24/25**

> **UPDATE 2026-12-25 (STOP do usuário «salvar tudo e parar»):** §2/§3
> implementados e conferidos, **suíte 380 passed**, API reiniciada (guard/
> score 200 + `[frame]`), **r4/r5 rodados, gate `features_hash` = PASS 100%**,
> **novo marco real XAUUSDm = +48.87**. Detalhes em **§8** (passos 1–7 ✓);
> nada commitado (commit só com pedido, §8.8).
>
> **Estado original (STOP de 2026-12-23):** design da correção §6.1–6.4
> fechado após leitura completa do código; NENHUMA linha de código alterada
> naquela sessão. Contexto: `HANDOFF-F2-DIAG-FRAME-20261223.md` (diagnóstico
> + plano §6) e `HANDOFF-DIAG-RUNA-REAL10-20261223.md` (F1.2/F1.4/F1.5 feitos).

---

## 0. Resumo executivo

Sessão de retomada «minha vez» com ordem do usuário: implementar §6.1–6.4 do
`HANDOFF-F2-DIAG-FRAME` (ancorar o frame do servidor em `bar_time`) → suíte
verde → reiniciar API → runs r4/r5 com gate de `features_hash` idêntico →
novo marco real XAUUSDm. A sessão percorreu **toda a análise de design**
(leitura de `live_features.py`, `test_live_features.py`, `feature_builder.py`,
`market_data.py`, usos do provider, estilo de log da API) e **fechou as
decisões abaixo**, mas o usuário mandou salvar e parar **antes da escrita do
código**. Este handoff contém tudo que a próxima sessão precisa para
implementar sem re-analisar.

## 1. O que foi verificado nesta sessão (base da análise)

1. `.\sync.ps1` OK (pull+push up-to-date); anúncio `STREAM A assumida` no
   `dica.txt`; `git status` conferido — sujo alheio **intocado**
   (`MQL5/**`, `Dashboard/**`, `Config/**`, `magic/**`, `mapnew/`, `a.txt`,
   `ai.txt`, `_tmp_patch7.py`, `VisionMap/python/{wyckoff*,test_run_png.py}`,
   artifacts, handoffs alheios).
2. **`VisionMap/python/live_features.py` (517 linhas) lido por inteiro** —
   estado atual:
   - `BarsProvider` Protocol com só `m15/h1/m5(symbol, count)` (cauda);
   - `Mt5BarsProvider._fetch` = `copy_rates_from_pos(sym, tf, 0, count)` +
     `drop_forming_bar` (cauda viva — a causa raiz do F2);
   - `_csv(path, count)` = `load_mt5_csv(path).tail(count)` (também cauda);
   - `_fetch_frames(symbol, bar_time, allow_cache)`: hit se
     TTL(300s) OK **e** `bar_time <= última do cache` — **é a regra de
     hit que envenena com cauda** (não olha o início do frame);
   - cache `self._frames[symbol] = (monotonic, m15, h1)` — **não guarda
     âncora**;
   - `_refresh` monta `cache_key = (m15.index[-1], h1.index[-1],
     zonemap_mtime)` — **não guarda âncora** (ver §6 decisão D8, colisão
     de fim de semana);
   - `prewarm()` = `_refresh(symbol, allow_cache=False)` com `bar_time=None`
     (cauda);
   - `_r1_gate_contexts(symbol)` busca `provider.m5(symbol,
     m15_count*3)` = 4500 barras M5 **cauda viva** (§6.2 do plano).
3. **`feature_builder.py` — CAUSALIDADE CONFIRMADA** (pré-requisito da
   direção escolhida): docstring linha 4-5 = *"25 features, todas causais
   (barra i usa apenas dados ≤ i). O label (i+1..i+N) é treino e NÃO é
   feature"*; achados: slices `lo:i+1` (linhas 71-73, 300), toques
   resolvidos retro-causais (`t + n_label < i`, linhas 319-325), labels
   fora de `FEATURE_COLUMNS`. H1 bias = `bias_direction(h1, fast=21,
   slow=210)` (SMA 210 ≤ ~400 barras H1 em 24d — ver D4).
4. **`market_data.load_mt5_csv`**: `pd.read_csv` por chamada (sem cache);
   formato date/time `%Y.%m.%d %H:%M` ou coluna datetime; rename vol→volume.
5. **Estilo de log da API = `print(f"[tag] ...")`** (não `logging`):
   `PythonAI/api/app.py` usa `[score-bridge]`, `[resolve]`, `[retrain]`;
   `routes/ai.py` tem `_live` singleton, `prewarm()` no startup, `score_rows`
   e `r1_signal` por request. Log de proveniência deve seguir `print(f"[frame] …")`.
6. **Usos do provider**: `resolve_outcomes.py:91` usa `Mt5BarsProvider.
   m15(symbol, DEFAULT_M15_COUNT)` (count — mantido); `test_signal_r1.py`
   usa `StaticBarsProvider` + conta `m5_calls` (linhas 572-574: 2×
   `r1_signal` mesma barra ⇒ `m5_calls==1`); `test_ai_route.py` usa fakes
   de serviço (não afeta).
7. **`test_live_features.py` (333 linhas) lido por inteiro** — 4 testes de
   cache (§7) + `_CountingProvider` que só repassa `m15/h1/m5` count.

## 2. Direção escolhida (§6.1) — DECISÕES DE DESIGN

> Objetivo do plano: `features = f(bar_time)` puro. Abaixo, cada decisão com
> racional e o ponto exato do §6.1 original que ela materializa.

### D1 — Janela do frame: `âncora = data(bar_time) − 24d`, `fim = data(bar_time) + 1d` (eod, corte exclusivo)

- **Fetch:** `copy_rates_range(symbol, tf, from=âncora, to=fim)` com
  `fim = normalize(bar_time) + 1 dia` (00:00 do dia seguinte), corte
  final `index < fim` (exclui a barra 00:00 do dia seguinte se o MT5 a
  devolver).
- **Por que eod e não `to=bar_time` literal (desvio interpretado do §6.1):**
  o plano diz `to=bar_time` **e** "≈18 extensões/run". Com `to=bar_time`
  o cache `last < bar_time` em toda barra nova → refetch **por barra**
  (~1288 fetches/run × contenção de copy_rates no tester) — contradiz os
  18. Com `fim = eod`: no tester (histórico completo) **1 fetch por dia
  da janela ≈ 18/run**; dentro do dia o hit vale (`last ≥ bar_time`).
  "Estender o fim conforme `bar_time` avança" = estender por dia.
- **Pureza garantida SEM depender de causalidade no tester:** os parâmetros
  da janela (âncora, fim) são função pura de `date(bar_time)` + histórico
  imutável ⇒ mesmo `bar_time` ⇒ mesmo frame ⇒ mesmas features. A
  causalidade (§1.3) é o que garante pureza **ao vivo** (fim do frame =
  agora, trunca em different points) e é **confirmada** — docstring +
  slices `≤ i` do builder. O teste novo T1 (§7) prova isso.
- **Constante única `FRAME_SPAN_DAYS = 24`** para M15/H1/M5 (plan: SPAN
  ≈ 22–24d; sonda F2: 1500 M15 ≈ 22d):
  - M15 ≈ 1630 barras (≥ 1500 atual ✓);
  - M5 ≈ 4900 (≥ 4500 atual ✓, alinhado ao M15 — mesmo âncora/fim ⇒
    mapeamento ltf íntegro);
  - **H1 ≈ 400 (vs 600 atual)** — aceito: warmup H1 = SMA slow **210** <
    400 ✓; features H1 causais a partir do início da janela; se aparecer
    efeito, aumentar só `FRAME_SPAN_DAYS_H1` (D4 alternativa: constante
    separada 35d ≈ 680 barras — não implementar sem necessidade).
- **Corte da barra em formação:** só `index < fim` — **NÃO** aplicar
  `drop_forming_bar(now=wall-clock)` no path ancorado (wall-clock no corte
  quebraria a pureza do frame). A barra parcial do vivo no fim do frame
  nunca é indexada: `resolve_closed_index` resolve sempre para barra
  fechada < `bar_time` (semântica já testada em
  `test_resolve_closed_index_prefers_previous…`). Path cauda
  (`bar_time=None`, prewarm) mantém `_fetch` atual com `drop_forming`.

### D2 — Novos métodos range no provider (Protocol + 2 implementações)

- `BarsProvider` ganha: `m15_range(symbol, date_from, date_to)`,
  `h1_range(...)`, `m5_range(...)` (além dos count, mantidos).
- **`Mt5BarsProvider`:** `_fetch_range(symbol, timeframe, date_from,
  date_to)` = `mt5.copy_rates_range(symbol, tf, date_from, date_to)`
  (mesma montagem de DataFrame de `_fetch`, **sem** `drop_forming`;
  corte `index < date_to` aplicado no método range). `m15_range/h1_range/
  m5_range` = try live → except → `_csv_range(path, from, to)` =
  `load_mt5_csv` + slice `[from, to)` (**mesmo corte do live = paridade
  exigida pelo teste T4**); M15 exige `len ≥ M15_MIN_BARS` senão re-raise
  (espelho do `m15` count). Minutes por TF p/ referência: M15=15, H1=60,
  M5=5.
- **`StaticBarsProvider`:** range = slice `df[(index ≥ from) & (index <
  to)].copy()` (+ `drop_forming_bar` se `self._drop`, now-based, como no
  count); **incrementar `m5_calls` também em `m5_range`** (testes de gate
  contam por ali).
- **Providers sem range** (ex.: `_Boom` do teste 181): `AttributeError`
  propaga → `score_rows`/`r1_signal` já capturam → `None` (caminho
  legado) — comportamento do teste preservado **sem mudar o teste**.

### D3 — Regra de hit do cache de frames (o fix do envenenamento)

Cache passa a guardar **âncora**: `self._frames[symbol] = (monotonic,
anchors, m15, h1, prov)` onde `anchors = None` (cauda) ou
`(anchor_m15, anchor_h1)` (âncoras derivadas do mesmo `FRAME_SPAN_DAYS`).

Hit **só** se **todos**:
1. `allow_cache` e TTL `now − cached < FRAMES_TTL_SEC` (mantido —
   reduz contenção; expiração refaz fetch de conteúdo idêntico, ~2–4/run,
   irrelevante; **é o que mantém verde o teste de TTL**);
2. `cached_anchors == anchors` atuais (**mesmos parâmetros de fetch ⇒
   mesmo primeiro elemento, dado imutável** — equivale ao "first ==
   primeira barra ≥ âncora" do plano na prática; entradas cauda têm
   `anchors=None` e **nunca** atendem query com `bar_time` — corrige r1);
3. sanity `len(cached_m15) > 0 and cached_m15.index[0] >= anchors[0]`;
4. `bar_time <= cached_m15.index[-1]` (**cobertura**, como antes).

`bar_time is None` (prewarm): hit só com `cached_anchors is None` +
TTL (cauda servida só a prewarm). `allow_cache=False` força fetch (como
hoje). Miss ⇒ fetch count (se `anchors is None`) ou range âncora→eod.
Frames copiados no hit (semântica de exclusividade do provider, já
documentada no docstring atual — reescrever o docstring refletindo a nova
regra).

### D4 — `_refresh`: `cache_key` ganha a âncora

`key = (anchors, m15.index[-1], h1.index[-1] or "", zonemap_mtime)`.
**Por quê:** colisão real de fim de semana — barra de sábado (sem barras
novas) e de sexta têm **mesmo** `m15.index[-1]` (23:45 sex) mas âncoras
diferentes 1 dia ⇒ primeiro elemento do frame diferente ⇒ features dos
pores iniciais diferentes. Sem a âncora na key, o builder da sexta seria
servido ao sábado.

### D5 — `_r1_gate_contexts(symbol, bar_time)` (§6.2)

- Assinatura ganha `bar_time` (chamador `r1_signal` já tem — linha 494).
- Fetch do M5 vira `provider.m5_range(symbol, anchor, fim)` — **mesma
  âncora/fim do M15** (janela alinhada; substitui `m5(symbol,
  m15_count*3)` cauda).
- Cache dos ctxs continua por `gate_key = (cache_key, symbol)` — com D4
  a key já muda por dia/âncora ⇒ rebuild 1×/dia no tester (antes 1×/
  janela; barato: `build_gate_contexts` roda 1× por key).
- Sem M5 → `DataFrame()` → gate fechado (D29) — inalterado.
- Teste `test_signal_r1` `m5_calls==1` preservado (2ª chamada hit de
  gate_key; `m5_range` incrementa o mesmo contador).

### D6 — Log de proveniência (§6.3)

- `Mt5BarsProvider` passa a expor `self.provenance: dict[str, str]`
  atualizado em cada range/count: `{"m15": "live"|"csv", "h1": …,
  "m5": …}` (o `try live → except csv` já sabe quem serviu).
- `_fetch_frames` loga **a cada chamada** (request) via
  `print(f"[frame] symbol=… provider=m15:live/h1:csv anchor=…
  first=… last=… bar_time=… hit=0|1")` — estilo repo (`[tag]`, não
  `logging`; ver §1.5). Na entrada do cache usa o `prov` guardado na
  entrada. Providers sem `provenance` (fakes/estáticos) → `prov={}` →
  loga `provider=?`.
- Objetivo declarado no F2 §5 (pergunta em aberto): confirmar live vs csv
  por request e auditar o modelo de frame.

### D7 — Onde o código NÃO muda

- `resolve_closed_index`, `drop_forming_bar` (path cauda), `score_rows`,
  `r1_signal` (exceto repassar `bar_time` ao gate), `prewarm`
  (continua cauda `allow_cache=False` — §6.1), `default_service`,
  API (`routes/ai.py`), `resolve_outcomes.py` (count),
  `DEFAULT_*`/constantes de TTL e `M15_MIN_BARS`.

### D8 — Alternativas REJEITADAS (registradas p/ não reabrir)

1. `to=bar_time` literal (§6.1 escrito): refetch por barra no tester
   (~1288/run), contradiz "≈18 extensões" — rejeitado (D1);
2. `to=now`/relógio de parede no fim: frame deixa de ser função de
   `bar_time` (mesmo que features sobrevivam pela causalidade) — rejeitado,
   e2puro e mesmo custo;
3. Remover TTL: ganha ~2–4 fetches/run, quebra teste de TTL existente sem
   necessidade — mantido;
4. Drop de barra formante por wall-clock no path ancorado: introduz
   relógio de parede no conteúdo do frame — rejeitado (D1);
5. SPAN por contagem (encontrar tempo da N-ésima barra): exige fetch
   extra p/ quantizar — rejeitado (plano manda quantizar por dia).

## 3. Mapa exato das edições (arquivo → trecho)

| Arquivo | O que mudar |
|---|---|
| `VisionMap/python/live_features.py` | constante `FRAME_SPAN_DAYS=24`; helper de janela (`_frame_anchors`/`_frame_window`); Protocol +3 range; `StaticBarsProvider` +3 range (+`m5_calls` em `m5_range`); `Mt5BarsProvider` `_fetch_range`/`_csv_range`/`+3 range`/`provenance`; `_frames` estrutura nova; `_fetch_frames` reescrito (D3 + D6 + docstring); `_refresh` key com âncora (D4); `_r1_gate_contexts(symbol, bar_time)` + `m5_range` (D5); `r1_signal` repassa `bar_time` |
| `VisionMap/python/tests/test_live_features.py` | `_CountingProvider` + repasse dos 3 range (contando em `m15_calls`); **+4 testes T1–T4 (§6.4)**; testes existentes de cache devem passar **sem mudança** (análise §7) |
| Docs | este handoff + `Colaboradores/CEO/README.md` + `dica.txt` (feitos no STOP) |

## 4. Pontos de atenção não-óbrios (armadilhas mapeadas)

1. **`copy_rates_range` no build do pacote `MetaTrader5 5.0.6231`:**
   existe e é o correto (F1.2 provou — `copy_rates_from` tem o bug de
   terminar em `date_from`); `date_to` futuro devolve até o disponível.
2. **Tester devolve histórico completo até o relógio de parede** (sonda do
   F2) — com `fim=eod` do dia simulado, o fetch pega o dia inteiro mesmo
   rodando cedo na simulação = desejado (é o que dá os ~18 fetches).
3. **CSV do dataset vs série do terminal** (offset rótulo ~1h, p50 Δ0.018
   — F2 §9): a paridade do teste T4 é **live×csv do MESMO provider**
   (mesmo corte), não dataset×terminal (questão em aberto do F2 §9,
   fora do escopo desta correção).
4. **`zone_decisions_tester.csv` (289 MB)** continua crescendo por
   request — não mexer.
5. **Sessão paralela Wyckoff (stream A)** pausada no handoff
   `HANDOFF-WYCKOFF-VISIONMAP-20261223.md` (charts §7 validados, espera
   conferência humana do usuário em `blocked_grid.png` +
   `trade_grid_P1.png`) — não conflitar; `wyckoff*.py` sujo não commitado.
6. **Sujo alheio não tocar** (§1 AGENTS): MQL5 WIP da B, Dashboard da C,
   `Config/dashboard_config.json(.bak_runab)`, magic/**, mapnew/, etc.
7. **H1 com ~400 barras** (vs 600): se algum teste de paridade viver
   estourar por warmup H1, subir para constante própria 35d (D4) —
   sinal: feature `h1_bias` NaN/`0` em barras iniciais da janela.

## 5. Estado do ambiente no STOP

- `.\sync.ps1` rodou no início (pull+push up-to-date,
  `feature/boom-strategy`); **NADA commitado** (commit só com pedido,
  §3.7).
- Working tree: sujo alheio intacto (lista §1.1); arquivos meus alterados
  nesta sessão: **nenhum** (só leitura) + este handoff + anexos
  `dica.txt`/README.
- API uvicorn **viva com código ANTIGO** desde 02:33 — reiniciar só
  depois da correção (§8 passo 3).
- `terminal64` viva desde 13:53:59 (pós-r3); nenhum teste rodando;
  nenhum processo pesado (sweeps Wyckoff terminaram ~12:25).
- ex5 publicado = `719C59A3` (23/12 12:24) — inalterado, não é alvo desta
  correção (é código Python do servidor).
- Relatórios r1/r2/r3 (`runF2_r*.htm`) + PNGs no diretório do Terminal.

## 6. Rascunho de código (referência — NÃO aplicado)

```python
# live_features.py — constantes
FRAME_SPAN_DAYS = 24          # âncora = data(bar_time) − 24d (M15/H1/M5)

def _frame_anchors(bar_time) -> tuple[pd.Timestamp, pd.Timestamp] | None:
    """(anchor, fim) da janela ancorada; None => cauda (prewarm)."""
    if bar_time is None:
        return None
    day = _naive(bar_time).normalize()
    anchor = day - pd.Timedelta(days=FRAME_SPAN_DAYS)
    end = day + pd.Timedelta(days=1)        # eod, corte exclusivo
    return anchor, end
```

```python
# _fetch_frames — esqueleto (D3)
anchors = _frame_anchors(bar_time)
hit = self._frames.get(symbol)              # (now, anchors, m15, h1, prov)
if allow_cache and hit is not None and now - hit[0] < FRAMES_TTL_SEC:
    c_anchors, c_m15 = hit[1], hit[2]
    if bar_time is None:
        if c_anchors is None:  ... serve cauda ...
    elif (c_anchors == anchors and len(c_m15) > 0
          and c_m15.index[0] >= anchors[0]
          and _naive(bar_time) <= _naive(c_m15.index[-1])):
        ... serve (hit=1) ...
# miss: anchors is None -> m15/h1 count; senao -> m15_range/h1_range(anchors)
# guarda (now, anchors, m15, h1, dict(prov)); log [frame] hit=0/1
```

## 7. Testes — análise dos existentes + T1–T4 novos

**Existentes (devem passar SEM mudança, após o `_CountingProvider` ganhar
os repasses de range):**

| Teste | Por que passa |
|---|---|
| `test_frame_cache_serves_historical_bars` (2 chamadas → 1 fetch) | mesmo `bar_time` ⇒ mesmas âncoras ⇒ hit (TTL OK) |
| `test_frame_cache_refetches_when_new_bar_closes` (→ 2) | dado sintético **termina** em `last`; `nxt = last+15min` ⇒ `last < nxt` ⇒ miss ✓ (no mundo real o eod do dia cobre, e é o desejo) |
| `test_frame_cache_hits_on_repeated_calls…` (3 → 1) | hit por âncora |
| `test_frame_cache_expires_by_ttl` (TTL=0 → 2) | TTL é condição 1 do hit |
| `test_prewarm_bypasses_frame_cache` (2 prewarm → 2) | `allow_cache=False`; cauda guarda `anchors=None` |
| `test_unavailable_provider_returns_none` (`_Boom` sem range) | `AttributeError` → `score_rows` → `None` |
| paridade/walker/zone_ids/… (StaticBarsProvider) | `*_range` do estático = slice; `bar_time` no meio da série ⇒ âncora antes do início ⇒ slice = série inteira (warmup ≥ antes) |
| `test_signal_r1` `m5_calls==1` | gate_key hit na 2ª chamada; contador em `m5_range` |

**Novos T1–T4 (§6.4 do plano):**

- **T1 — pureza:** mesmo `bar_time` em 2 serviços com "relógios" diferentes
  (provider A com dados até `eod` = tester; provider B truncado em
  `bar_time` = vivo na hora) → `score_rows` **bit-idênticas** (prova
  causalidade do builder p/ features). Variante: 1º `prewarm` (cauda
  ancorada com `anchors=None`) e depois query ⇒ refetch (não serve cauda).
- **T2 — reancoragem:** `bar_time` anterior ao `first` da cauda em cache
  (cauda cobre `last ≥ bar_time` mas `anchors=None` ≠ âncora) ⇒ **não**
  serve: `m15_range` chamado, features iguais a serviço sem prewarm.
- **T3 — estável no dia:** 2 `bar_time`s do mesmo dia (ex.: 10:00 e 14:00)
  ⇒ `anchors` iguais, **1 fetch** (hit), `first` do frame idêntico; dia
  seguinte ⇒ `anchors` diferentes ⇒ refetch.
- **T4 — paridade CSV:** `Mt5BarsProvider` com CSV em `tmp_path` e
  `_fetch_range` monkeypatchado p/ `ConnectionError` ⇒ `m15_range(from,to)`
  == slice `[(index ≥ from) & (index < to)]` do mesmo CSV (e ≥
  `M15_MIN_BARS` senão raise).

Comando da suíte (§3.5 AGENTS): `PythonAI\.venv\Scripts\python.exe -m
pytest VisionMap/python/tests -q` (+ `pytest PythonAI/tests` só se tocar
em `PythonAI/` — não toca).

## 8. Próximos passos exatos da retomada («minha vez») — CONCLUÍDOS 2026-12-24/25

1. ~~sync + anúncio~~ **FEITO** (sync de 23/12; sync de 24/12 falhou sem
   rede — `github.com` não resolve, branch up-to-date em `9c930ec`).
2. ~~Implementar §2/§3 deste handoff~~ **FEITO** — `live_features.py`
   (D1–D6) + T1–T4 + `_CountingProvider` conferidos contra o design por
   leitura integral; nada a corrigir.
3. ~~Suíte verde~~ **FEITO: 380 passed** (376 base + T1–T4).
4. ~~Reiniciar a API~~ **FEITO** (24/12 23:31): `/ai/guard` 200,
   `/ai/score` 200, log `[frame] anchor=2026-11-23 provider=live hit=1`.
5. ~~`TREINO:` r4 + r5~~ **FEITO**: `runF2_r{4,5}.ini` (espelho r3, só
   `Report=`) via `run_tester.ps1` — r4 = 11,7 min / r5 = 11,4 min,
   ambos exit 0.
6. ~~Gate rápido r4×r5~~ **PASS — 100%** (25/12): 11205/11205 pares
   `(bar_time, zone_id)` com `features_hash` idêntico; 0 inconsistências
   intra-run; 19 chaves só-em-r4 (2 barras de 11/12 08:15–08:30 que r5
   não registrou — camada bridge, não features). **Proveniência:** 6083
   `live` + 482 `csv` — **todas csv = dia 12-01 (1º dia da janela) nos
   DOIS runs** (transição do terminal no start: API perde o IPC do
   terminal morto pelo launcher → 1º dia cai no CSV do dataset; do dia
   12-02 em diante `live`; padrão idêntico nos 2 runs). Net informativo:
   r4 **+54.83** (101 trades, PF 1.21, WR 38%) / r5 **+42.90** (99,
   1.16, 35%); causa residual da Δ = bridge `WinError 5` ×916
   (F1.5 pré-existente) + 11 requests r4 >1000ms (timeout do EA).
7. ~~Novo marco real XAUUSDm~~ **REGISTRADO em `dica.txt`
   (`TREINO FIM`)**: **+48.87** = média (54.83+42.90)/2, conta 482078464
   @ Exness-MT5Real10, XAUUSDm, ex5 `719C59A3` — substitui o marco
   +156.53 (XAUUSDc/Real21, outra conta/símbolo). Sem `DECISIONS.md`
   (critério primário features_hash aprovado; net só informativo —
   §7.1 do F2-DIAG).
8. **Commit só com pedido explícito** (§3.7) — stage provável:
   `live_features.py`, `tests/test_live_features.py`, este handoff,
   `HANDOFF-F2-DIAG-FRAME` (§6/§7 marcados), README CEO, `dica.txt`.

## 9. Achados técnicos desta sessão (referência)

- `feature_builder` = 25 features causais; label (`i+1..i+N`) fora de
  `FEATURE_COLUMNS` (docstring linhas 4-5); toques resolvidos exigem
  `t + n_label < i` (retro-causal, linhas 319-325).
- H1 bias do builder = `bias_direction(h1, fast=21, slow=210)` (SMA —
  warmup 210 barras H1; `feature_builder.py:216`); H1 do serviço é
  "open t fecha t+1h" (índice deslocado +1h, ver `_h1_from` dos testes).
- API loga com `print(f"[tag] …")` — não `logging` (§1.5);
  `_live` singleton em `routes/ai.py`, `prewarm` no startup (linha 310).
- `load_mt5_csv` = `pd.read_csv` sem cache (cada fallback range relê o
  CSV — ~18/run no pior caso, aceitável; se virar gargalo, cachear).
- `resolve_outcomes.py:91` usa o path count do `Mt5BarsProvider` — não
  pode quebrar (mantido).
- Sonda F2 (§4 do F2): `copy_rates_from_pos(0,1500)` = cauda viva; com
  `copy_rates_range` ancorado isso some do path de score.
