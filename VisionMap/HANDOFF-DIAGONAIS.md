# HANDOFF — Diagonais / ZoneMap (continuar em outro chat)

> Salvo em 2026-12-17. Resolve `PENDENTE-DIAGONAIS.md` (marcado RESOLVIDO).
> Estado: **obrigações de aceite verdes**. Pendência do `mapa big view.png`
> **RESOLVIDA** (gate 19/19) — diagnóstico/medições em
> [`HANDOFF-REF-BIGVIEW.md`](HANDOFF-REF-BIGVIEW.md).
> **Confirmado**: `mapa_big_view.overlay.png` ficou **perfeito** (usuário, 17/12) —
> leque X completo, D=14, razões {0.5, 1, 2}.

## Resumo em 3 linhas

1. As 2 diagonais faltantes do mapa principal entraram; o falso positivo D13 e os
   12 wicks saíram via **gate de razão Gann**; Hough relaxado para `t40/l60/g20`.
2. `mapa big view.png` passou de **D=0 → D=14** corrigindo a **escala da razão**
   (eixos contaminados → prior vindo dos **nós das diagonais** + consenso).
3. Gate final: `pytest` **35 passed**; CLI principal
   `REF 24/26 rate=0.9231 passed=True H=25 V=22 D=14 Z=6 discarded=0`.

## Por que não "imprimi" o `output\overlays` da atualização

Os overlays são **PNG (binário)** — não dá para imprimi-los como texto no
terminal; o CLI apenas **grava o arquivo e imprime o caminho** no stderr:

```
overlay: ...\VisionMap\output\overlays\mapa_at__21_dez.overlay.png
overlay: ...\VisionMap\output\overlays\mapa_big_view.overlay.png
```

O que foi feito: li os 2 PNGs ao final da sessão e **exibi as imagens na
conversa** (mapa principal com A e B traçadas, D=14; big view com o leque X
completo, D=14). Se a imagem não apareceu para você, os arquivos estão em:

- `VisionMap\output\overlays\mapa_at__21_dez.overlay.png`
- `VisionMap\output\overlays\mapa_big_view.overlay.png`

Observação: em **uma** execução o overlay do big view falhou com
`overlay pulado: [Errno 22] Invalid argument` (travança/transiente do Windows);
a reexecução gravou normalmente — não é bug do código.

## O que foi alterado (arquivos)

| Arquivo | Mudança |
|---|---|
| `VisionMap/python/axis_calibration.py` | `ExtractConfig`: Hough `90/110/15` → **`40/60/20`** (`hough_threshold/min_len/max_gap`) |
| `VisionMap/python/zone_extractor.py` | ver detalhes abaixo |
| `VisionMap/python/debug_diagonals.py` | ver detalhes abaixo |
| `VisionMap/python/tests/test_zone_extractor.py` | +5 testes (35 no total) |
| `VisionMap/PENDENTE-DIAGONAIS.md` | marcado **RESOLVIDO** + seção "Resolução" com medições |
| `VisionMap/HANDOFF-DIAGONAIS.md` | este arquivo |

### `zone_extractor.py`

- **`line_quality()` (~linha 124)** — ridge-aware: amostra `min` na
  **perpendicular** `n` offsets `-1,0,+1` (antes era ao longo da direção `d`;
  linha central + duplicata). `drawn_frac` da Linha A: 0.43 → **0.81**.
- **`detect_diagonals()` (~linha 163)** — assinatura nova:
  `detect_diagonals(gray, roi, cfg, *, h_step_px=None, v_step_px=None)`.
  Coleta candidatos (gate de qualidade igual antes) e então:
  1. `prior = v_step/h_step` (eixos);
  2. `ep = endpoint_gann_scale(out)` — se `snap_count(ep) >= snap_count(prior)+2`
     → prior = ep;
  3. `scale = consensus_gann_scale(slopes, prior)`;
  4. filtra candidatos cujo `snap_gann_ratio(|slope| * scale)` retorna
     `estimated=True` (não casa com `{0.25,0.5,1,2,4}` ±20%);
  5. anexa `gann_scale` em cada dict retornado.
- **Funções novas**: `consensus_gann_scale(slopes, prior)`,
  `endpoint_gann_scale(candidates)`, `_node_step`, `_cluster`,
  `_gann_snap_count`.
- **`extract_zones()`** — passa `h_step_px/v_step_px` para `detect_diagonals`
  e calcula o `ratio` de saída com `d["gann_scale"]` (não mais com o scale bruto
  dos eixos).

### `debug_diagonals.py`

- Importa `consensus_gann_scale`, `endpoint_gann_scale`, `_gann_snap_count`.
- Calcula a escala **só sobre as linhas que passam qualidade**
  (`cov/open/drawn`) — as linhas "veneno" (ex.: as 2 flat do big view com
  `drawn=0.18`) não podem poluir os nós.
- Vereditos na **mesma ordem do produtor**: coverage → open → drawn →
  **gann_ratio** → KEEP; linhas novas: `REJECT:gann_ratio`.
- Imprime cabeçalho: `gann_scale=... prior=... axis=... endpoint=...`.
- Defaults do CLI continuam `t40/l60/g20` — agora **idênticos ao produtor**.

## Por que a escala precisou de 2 mecanismos novos

O `ratio = |slope| × v_step/h_step` depende do `median_step` dos eixos.

- **Big view**: linhas de preço densas na metade de baixo contaminam o passo
  (`h_step=17`, `v_step=43` → scale **2.53**; o certo é **1.69** — grid real
  V≈145.5 / H≈86). Resultado: todas as razões saíam 1.49/0.75/3.01 e o gate
  matava as 14 linhas reais (**D=0**).
- **Consenso** (`consensus_gann_scale`): escolhe a escala que maximiza os
  snaps, ancorada no prior; só troca com **margem ≥2** e `≥ max(2, (n+1)//2)`
  — sem a margem, o mapa principal viraria D=15 (uma escala 0.94 encaixava
  14 reais + 1 wick, +1 sobre o prior).
- **Consenso sozinho tem ambiguidade de "rung"**: 0.85/1.69/3.36 empatam no
  big view; o empate é resolvido pela distância log ao prior — e o prior dos
  eixos (2.53) está **mais perto do errado** (3.36). Por isso:
- **Prior dos nós** (`endpoint_gann_scale`): as pontas das diagonais caem nos
  nós do grid; passo em x e em y (lattice com passo modal regular, ≥50% dos
  gaps, inliers ≥0.8, passo ≥ 2.5×tol) → scale **1.6953** exato no big view.
  No mapa principal o lattice é irregular → `None` → fica o prior dos eixos
  (1.8166), como sempre.

## Resultados medidos (reprodução)

```powershell
.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests/
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.zone_extractor --out $env:TEMP\zm.json
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.zone_extractor "magic\mapa big view.png" --out $env:TEMP\zm_big.json
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.debug_diagonals
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.debug_diagonals "magic\mapa big view.png"
```

| | antes | depois |
|---|---|---|
| principal — total | D=14 (D13 falso dentro; A e B fora) | **D=14** (D13 fora, **Linha A dentro**; B é extensão da existente `(684,64)`→`(627,3)`) |
| principal — gate | — | 14 KEEP + 12 `REJECT:gann_ratio` (wicks) |
| principal — escala | — | `gann_scale=1.8166` (eixo), `endpoint=None` |
| big view — total | D=0 com o gate | **D=14** |
| big view — escala | 2.5294 (errada) | **1.6953** (endpoint), razões {0.5, 1, 2} |
| REF principal | 24/26 rate=0.9231 passed=True | **igual** ✓ |
| pytest | 24 | **35 passed** (+5: endpoint, consenso, gate) |

Linhas A e B (confirmadas no overlay):
- **A**: `(47.6,349.7) → (1241.1,671.6)`, ratio 0.5, `drawn=0.81`
- **B**: `(627.0,3.0) → (1243.7,675.2)`, ratio 2.0, `drawn=0.654`

## Pendência — RESOLVIDA (2026-12-17)

**`mapa big view.png` → gate VERDE: `REF 19/19 rate=1.0 passed=True
H=19 V=17 D=14 Z=0 discarded=1`** (limiar `ref_match_rate=0.7` inalterado).
Diagnóstico completo, medições e decisões em
[`HANDOFF-REF-BIGVIEW.md`](HANDOFF-REF-BIGVIEW.md).

Resumo (detalhes no handoff dedicado):

1. O fit antigo do big view estava **errado ~+100** (b=4401.8 vs real
   b≈4306.5) e com o eixo honesto o máximo com as `REF_LEVELS` do principal
   era **16/26 = 0.615 < 0.7** — o mapa não desenha 10 dos 26 níveis.
   **Impossível passar com o ref set antigo** (não era bug de fit).
2. Usuário decidiu **transcrever os rótulos do próprio big view** →
   `REF_LEVELS_BIG_VIEW` (19 caixas; resíduo máx |3.2| ok) + dispatch por
   mapa via `map_calibration(path)` (**D16**).
3. `time_anchors` por mapa: `TIME_ANCHORS_BIG_VIEW` medido (3 caixas do eixo
   de datas; ano **'26** confirmado nos 2 cantos — `Wed 23 Sep '26 17:30` →
   `Wed 30 Dec '26 19:30`; s/px≈10496, resíduos ≤0.9px).
4. Validação: pytest **36 passed** (+1 teste de dispatch); CLI principal
   **byte a byte inalterado** (24/26); CLI big view verde.

Fora isso, diagonais do big view estão **OK (D=14)**.

## Estado do git (na sessão)

- Último commit: `99759a4 feat(visionmap): fase 0 completa + fase 1 parcial...`
- Untracked relacionado: `VisionMap/PENDENTE-DIAGONAIS.md`,
  `VisionMap/HANDOFF-DIAGONAIS.md` (novo), `VisionMap/python/debug_diagonals.py`,
  `VisionMap/python/tests/test_features.py`, `test_zone_sources.py`
  (esses 2 últimos já existiam, criados madrugada de 17/12 por fora).
- **Nada foi commitado** (não foi pedido).
- Artefatos `VisionMap/output/*` são gitignored.

## Decisões que NÃO reverter

1. Gate de razão Gann remove D13 — **confirmado pelo usuário**.
2. Hough produtor = `t40/l60/g20` (mesmo do debug).
3. Troca de escala só com margem ≥2 snaps (protege o mapa principal).
4. Prior de endpoints só entra se for melhor que o eixo em ≥2 snaps.
5. `prototype_zone_extractor.py` **não foi tocado** (cópia morta, não importada
   pelos testes) — se algum dia for reativado, as 3 correções precisam ser
   replicadas lá.
