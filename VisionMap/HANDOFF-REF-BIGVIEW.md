# HANDOFF — REF do `mapa big view.png` (RESOLVIDO)

> Salvo em 2026-12-17. Continuação da pendência aberta em
> `HANDOFF-DIAGONAIS.md` ("REF do mapa big view").
> **IMPLEMENTADO em 2026-12-17 (mesmo dia):** transcrição fechada (resíduo
> ok), eixo de datas medido, dispatch por mapa no ar —
> **big view `REF 19/19 rate=1.0 passed=True`**, principal inalterado
> (24/26), pytest **36 passed**. Detalhes de diagnóstico abaixo continuam
> válidos como referência.

## Resumo em 3 linhas

1. O fit antigo do big view estava **errado ~+100 nos preços** (b=4401.8 vs
   real b≈4306.5) — o gate "18/26" só passava perto porque o fit ignorava os
   rótulos do próprio mapa.
2. Com o eixo honesto, o máximo com os `REF_LEVELS` antigos era **16/26 =
   0.615 < 0.7**: impossível passar com o ref set do principal (não era bug
   de fit) → usuário decidiu **transcrever os rótulos do próprio big view**.
3. **Estado atual:** `REF_LEVELS_BIG_VIEW` (19) + `TIME_ANCHORS_BIG_VIEW` (3)
   via `map_calibration(path)`; gate verde 19/19; ver "O que foi
   implementado" para os números finais.

## Decisão do usuário (não reverter)

Pergunta feita com 3 opções; escolhida: **"Transcrever rótulos do big view"**
— novo ref set por mapa, fit vira verdadeiro (b≈4306), gate honesto,
passed=True. Alternativas rejeitadas: gate por precisão (mantém fit errado);
aceitar passed=False.

## Por que o fit atual está errado (evidências)

Eixo verdadeiro do big view (verificado por 3 âncoras independentes):

| âncora | y | preço lido |
|---|---|---|
| caixa preta (linha do mapa) | 51 | ≈4228.6 |
| rótulo cinza MT5 (escala) | 85 | **4175.000** |
| rótulo cinza MT5 (escala) | 505 | **3525.000** |
| caixa preta | 362.5 | **3744.792** |

→ `a≈-1.5476`, `b≈4306.5`. Rótulos cinza do MT5 ficam em múltiplos de 25
(4175, 4150, …, 3525) — teste de consistência que os fits "gulosos" falham.

Fit atual do código (`fit_price_scale` maximiza matches de refs):
`a=-1.513074, b=4401.7896` → y=569 dá 3540.9, mas a caixa do mapa diz
**3427.251** (erro +113). O JSON de preço do big view está **contaminado**.

Busca exaustiva (todos os pares linha×ref): existem fits com **score=19**
(`a≈-1.5231,b=4404.44` e `a≈-1.5416,b=4411.91` sobrevivem ao refit lstsq) —
mas contradizem os rótulos: em y=85 dariam 4280.9/4274.9 (não-múltiplo-25,
impossível no scale do MT5). **NÃO usar** — passaria o gate com preços falsos.

Por que o mapa principal não tem esse problema: `a=-0.64578, b=3866.18`,
24/26 — os refs SÃO os rótulos dele (2 desenhados fora), fit ref-driven ≈
fit verdadeiro. Só mapas com refs esparsos são "golpeáveis".

## Os 10 refs do mapa principal que o big view NÃO desenha

`3854.275, 3839.676, 3800.340, 3782.555, 3768.453, 3712.269, 3676.381,
3597.699, 3547.943, 3534.595` (com eixo honesto: 16 ✓ / 10 ✗).
 borderline: 3676.381 (dist 9.9) e 3597.699 (dist 10.0) — perto de meia-step
 (8.6), mas mesmo com eles só dá 18 < 19.

## Transcrição dos rótulos do big view (PARCIAL — 19 caixas)

Linhas horizontais detectadas (20, y): 51, 72, 223.5, 257.5, 310.5, 362.5,
374.5, 396.5, 413.5, 427, 439.5, 451.5, 464.5, 481.5, 517, 529.5, 539.5,
557, 563, 569.

| y | valor lido | confiança | alternativa / nota |
|---|---|---|---|
| 51 | 4228.589 | média | já foi lido 4225.589 / 4.225.189 — reconfirmar |
| 72 | 4197.145 | alta | linha tracejada + ícone crosshair |
| 223.5 | 3962.441 | média-alta | fit prevê 3961.1 ✓ |
| 257.5 | 3909.175 | média | fit prevê 3908.6 ✓ |
| 310.5 | 3827.640 | média-alta | fit prevê 3826.8 ✓ |
| 362.5 | 3744.792 | alta | ×6; fit prevê 3745.6 ✓ |
| 374.5 | 3727.163 | média-alta | fit prevê 3727.0 ✓ |
| 396.5 | 3691.521 | média | alternativa 3661.521; fit prevê 3693.0 → 3691.5 ✓ |
| 413.5 | **3667.165** (caixa preta) | alta | + **3670.575** (caixa cinza ACIMA da linha) — ver anomalia |
| 427 | 3646.684 | média | fit prevê 3645.8 ✓ |
| 439.5 | 3626.645 | média | fit prevê 3626.2 ✓ |
| 451.5 | 3608.050 | média | fit prevê 3607.7 ✓ |
| 464.5 | 3588.118 | média-alta | fit prevê 3587.6 ✓ |
| 481.5 | 3562.043 | média-alta | fit prevê 3561.2 ✓ |
| 517 | 3507.173 | média | alternativa 3507.372; fit prevê 3506.3 ✓ |
| 529.5 | 3487.836 | média | alternativa 3487.676; fit prevê 3486.9 ✓ |
| 539.5 | 3472.469 | média | alternativa 3467.981; fit prevê 3471.5 ✓ |
| 557 | 3445.004 | média | alternativa 3448.286; fit prevê 3444.4 → 3445.0 ✓ |
| 563 | ??? | — | **sem rótulo legível** (coberto pelos botões "A L" do MT5) |
| 569 | ??? | — | **sem rótulo legível** (idem) |

**Verificação programática (FEITA 2026-12-17):** fit y→preço com os 19
pontos: `a=-1.549647, b=4308.1452`; **resíduo máx |3.2| (y=413), todos <
10** — y=51 = −0.5, y=396.5 = −2.2, y=557 = +0.01. Nenhuma leitura a
corrigir; os 3 suspeitos confirmados.

**Anomalia y=413 (DECIDIDO: incluir AMBOS):** UMA linha física (2px,
y=413-414; frac=1.0 nas 2 linhas, nenhuma linha em 409-412/415-424) com DUAS
caixas de rótulo empilhadas: cinza-escura `3,670,575` acima (y≈407-413) e
preta `3,667,165` abaixo (y≈415-424). Usuário confirmou (pergunta nesta
sessão): **os dois entram no ref set** (as duas casam com a linha; resíduos
+3.2/−0.2).

**Linhas 563/569:** sem rótulo legível → descartadas pelo gate como previsto:
com `price_step` do set novo (23.5105 → tol≈11.755px) a 563 **entra**
(9.9 < 11.755) e a 569 **sai** (19.2) → `discarded=1` medido.

## O que foi implementado (2026-12-17)

1. **`VisionMap/python/ref_levels.py`**:
   - `REF_LEVELS_BIG_VIEW` (19 valores da tabela);
   - `TIME_ANCHORS` (principal, movido de `zone_extractor.main`) e
     `TIME_ANCHORS_BIG_VIEW` (3 âncoras medidas — ver abaixo);
   - `_MAP_DISPATCH` (substring do stem lowercase: `"mapa big view"` → big
     view; default → principal) + `map_calibration(path) -> (refs, anchors)`.
2. **`VisionMap/python/zone_extractor.py` `main()`**: `load_ref_levels()`
   virou `load_map_calibration(args.image)` — `ref_levels` E `time_anchors`
   agora por mapa. `extract_zones()` intocado.
3. **`VisionMap/python/debug_ref.py`**: usa `map_calibration(path)` (senão os
   comandos de reprodução diagnosticavam com o ref set errado).
4. **Teste novo** `test_map_calibration_dispatch_por_imagem` em
   `test_zone_extractor.py` (36 no total; os 35 existentes intocados).
5. **`DECISIONS.md`**: registrado **D16** (ref set por mapa; fits "gulosos"
   proibidos quando refs esparsos).

### Eixo de datas do big view — MEDIDO

- Cantos (zoom): esquerda `Wed 23 Sep '26 17:30`, direita **`Wed 30 Dec '26
  19:30`** — **ano '26 confirmado nos dois** (o handoff anterior tinha lido
  "Tue 30 Dec"; era **Wed** — 2026-12-30 é Wednesday ✓; 2025 não serve pois
  23 Sep 2025 seria Tuesday).
- Caixas pretas do eixo (y=575..586, medidas em y=577): 37..105, 201..330,
  334..400, 407..576, 640..913. Âncoras usadas (centros de caixa):
  `x=71` (23 Sep 17:30, caixa isolada), `x=367` (29 Oct 11:00, caixa
  isolada), `x=879` (30 Dec 19:30, fim da barra 913 − pad − 60px de texto).
- Fit: **s/px ≈ 10496 (≈2.92 h/px)**, resíduos ≤0.9px. Checks independentes:
  rótulos cinza do MT5 `17`@x16 ✓, `Oct`@x131 ✓, `26`@x591 (~2px) ✓; tick de
  gridline @x762 ≈ label `Th 17 Dec` ✓.
- Resultado no JSON: `time_range` 2026-09-15 → 2027-01-17 (span do ROI com
  essa escala); `price_scale` **a=-1.549289, b=4308.0486, step=23.5105**
  (antes: a=-1.513074, b=4401.7896 — contaminado).

### Validação (medido)

| | antes | depois |
|---|---|---|
| pytest | 35 | **36 passed** (+1 dispatch) |
| CLI principal | `REF 24/26 rate=0.9231 passed=True H=25 V=22 D=14 Z=6 discarded=0` | **idêntico** (JSON byte a byte, exceto `created_at`) |
| CLI big view | `REF 18/26 rate=0.6923 passed=False H=15 V=17 D=14 Z=0 discarded=5` | **`REF 19/19 rate=1.0 passed=True H=19 V=17 D=14 Z=0 discarded=1`** |
| debug_ref big view | refs erradas (26 do principal) | `matched=19/19` com fit honesto |
| debug_ref principal | 24/26 | `matched=24/26`, a=-0.64578 b=3866.18 (igual) |

## Comandos de reprodução

```powershell
.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests/
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.zone_extractor --out $env:TEMP\zm.json
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.zone_extractor "magic\mapa big view.png" --out $env:TEMP\zm_big.json
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.debug_ref "magic\mapa big view.png"
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.debug_ref "magic\mapa até 21 dez.png"
```

Estado medido **pós-fix** (2026-12-17): principal
`REF 24/26 rate=0.9231 passed=True H=25 V=22 D=14 Z=6 discarded=0`
(**inalterado** vs baseline); big view
`REF 19/19 rate=1.0 passed=True H=19 V=17 D=14 Z=0 discarded=1`.
Baseline pré-fix (referência): big view
`REF 18/26 rate=0.6923 passed=False H=15 V=17 D=14 Z=0 discarded=5`.

## Artefatos da sessão (arquivos)

- **Novo (manter):** `VisionMap/python/debug_ref.py` — diagnóstico REF
  (imprime fit, matches/miss por ref, y_pred vs nearest_y, lista de h_lines;
  agora com dispatch por mapa). Não está no git (nada foi commitado).
- **Temp (recortes p/ leitura):** sessão 1: `%TEMP%\zoom*.png`, `labels*.png`,
  `lab0..3.png`, `ax_right.png`, `ax_bottom.png`, `zoom_chk7.png`;
  sessão 2 (eixo de datas): `%TEMP%\vmap_band/left/right/mid.png`,
  `vmap_seg0..2.png`, `vmap_bA/bB/bC.png` (recortes com régua) e
  `vmap_axis_check.py` — todos descartáveis.
- **Úteis p/ calibração alternativa:** lista dos y dos rótulos cinza do MT5
  (33 clusters detectados; passo ≈16.2px por 25 unidades) — serve para derivar
  o eixo verdadeiro SEM transcrever, se algum dia precisar (lattice de 25).

## Estado do git (na sessão)

- Nada commitado (não foi pedido). Untracked: `debug_ref.py`,
  `HANDOFF-REF-BIGVIEW.md`. Modificados (uncommitted): `ref_levels.py`,
  `zone_extractor.py`, `tests/test_zone_extractor.py`, `DECISIONS.md`,
  `HANDOFF-DIAGONAIS.md`.
- `VisionMap/output/*` gitignored. Antes: `99759a4 feat(visionmap): fase 0…`.

## Decisões que NÃO reverter

1. Usuário escolheu transcrição por mapa (pergunta registrada nesta sessão).
2. **NUNKA** adotar fits com b≈4404-4412 no big view (contradizem rótulos).
3. Principal intocado: ref set, anchors, fit — só dispatch por mapa.
4. `prototype_zone_extractor.py` não tocar (cópia morta, ver
   `HANDOFF-DIAGONAIS.md`).
5. Gate D2/D10 permanece: `match_rate ≥ 0.7` com meia-step — o que muda é o
   **ref set por mapa**, não o limiar.
6. y=413 entra com **AMBOS** os rótulos (3667.165 + 3670.575) — confirmado
   pelo usuário nesta sessão.
7. Eixo de datas do big view = âncoras **'26** (cantos: `Wed 23 Sep '26 17:30`
   → `Wed 30 Dec '26 19:30`, ambos Wednesday/Tuesday conferidos).
