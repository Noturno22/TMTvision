# PENDENTE — 2 diagonais do mapa não entram no ZoneMap

> **RESOLVIDO em 2026-12-17.** Ver "Resolução" no final. Aberto em 2026-12-17.
> A Fase 0 está fechada (ver `PLAN-MASTER.md`); isto é um
> ajuste de qualidade do gate de diagonais, não bloqueia a Fase 1.
> Relato: *"duas linhas diagonais vermelhas: uma não terminou, a outra não foi traçada"*.

## Reprodução

```powershell
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.zone_extractor --out $env:TEMP\zm.json
# abre VisionMap\output\overlays\mapa até 21 dez.overlay.png  → 2 diagonais faltando

.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.debug_diagonals
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.debug_diagonals --hough-threshold 90 --min-len 110 --max-gap 15
.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests/
```

Saídas do diagnóstico: `VisionMap/output/diag/<imagem>.<t>_l<_>_g<_>.diag.png|.json`
(verde = entra no ZoneMap, magenta = candidato rejeitado + motivo).

## As 2 linhas (medido em 2026-12-17)

| | **Linha A** ("não terminou") | **Linha B** ("não foi traçada") |
|---|---|---|
| endpoints | `(47,351) → (1244,672)` | `(627,3) → (1244,675)` |
| `pixel_slope` | 0.268 | 1.090 |
| `ratio = slope × v_step/h_step` | **0.4867 → snap 0.5** (1,9% fora) | **1.9799 → snap 2.0** (1,0% fora) |
| comprimento | 1239 px | 912 px |
| `cov` (suporte/esperado) | 1.00 | 1.00 |
| `drawn_frac` | 0.429 (Hough prod) / 0.569 (sensível) | 0.519 (sensível) |
| `open_frac` | 0.93 / 0.97 | 0.87 |
| gate que mata | `min_drawn_frac = 0.6` | no Hough prod **nem vira candidato**; no sensível morre em `min_drawn_frac` |

**Fato decisivo:** ambas caem **exatamente** nas razões Gann `{0.5, 2.0}` —
muito provavelmente são linhas reais desenhadas no mapa, não artefato do Hough.

## Por que `drawn_frac` fica baixo (perfil perpendicular medido)

- **A:** trecho inicial `x 48–190` sem traço (amostras 251/255/255/223); no meio a
  crista do traço fica em 73–140 (linha fina/antialiased, 1 px); dentro da banda
  rosa o fundo cai para ~228.
- **B:** crista 98–162 ao longo de quase todo o traço; a partir de `x≈1100` some
  (173–193) e o fundo também é ~228.
- `line_quality()` amostra `min(pixel, ±1 ao longo da direção) < 150` — para linha
  fina/antialiada o pixel central redondado costuma cair **fora** da crista →
  perde amostra e derruba `drawn_frac`.

## Por que não basta baixar o threshold do Hough

Com `t40 / l60 / g20` entram **12 candidatos curtos** com `slope` 4–30
(`ratio` 7–55) — wicks/candles, não diagonais do fan. E o output atual já contém
**D13 (`slope=5.97`, `ratio=10.85`)**, que está fora das razões Gann (o status
antigo dizia "rejeitada pelo gate", mas ela **entra** — não existe esse gate hoje).

→ Hough mais sensível **só** acompanhado do gate de razão Gann.

## Correções candidatas (ordem sugerida)

1. **Gate de razão Gann**: descartar candidatos cujo `ratio` não snapa em
   `{0.25, 0.5, 1, 2, 4}` com tolerância 20% (usar o `ratio_estimated` já
   calculado). Remove D13 e todos os wicks; mantém A e B (snap exato).
2. **`line_quality()` ridge-aware**: amostrar `min` na perpendicular `−1..+1`
   (hoje só ao longo da direção) → `drawn_frac` sobe em linha fina.
3. **Só então** relaxar o Hough (`t40/l60/g20`) para a Linha B virar candidato.
4. Alternativa a 2: medir `drawn_frac` apenas nos trechos com suporte do Hough
   (intervalo do grupo fundido), para não penalizar início/fim não desenhados.

## Riscos / regressão esperada

- Passo 1 **remove D13** (r=10.85) do output — confirmar com o usuário antes.
- Esperado após o fix: `D=14 → D=16` (A e B entram). REF continua 24/26.
- Gate de obrigação: `pytest VisionMap/python/tests/` verde e
  `REF 24/26 rate=0.9231 passed=True` no CLI.

## Arquivos

- `VisionMap/python/debug_diagonals.py` — diagnóstico (candidatos + gate + overlay)
- `VisionMap/output/diag/` e `VisionMap/output/overlays/` — artefatos (gitignored)
- `VisionMap/python/zone_extractor.py` — `line_quality()`, `detect_diagonals()`,
  `snap_gann_ratio()`, `ExtractConfig.min_drawn_frac=0.6`

## Resolução (2026-12-17)

Implementado na ordem sugerida, com dois acréscimos descobertos em execução:

1. **Gate de razão Gann** em `detect_diagonals()` (`zone_extractor.py`):
   candidatos cuja razão não snapa em `{0.25,0.5,1,2,4}` ±20% são descartados.
   Remove D13 (r=10.85) e os 12 wicks; A e B mantêm snap exato.
2. **`line_quality()` ridge-aware**: amostra `min` na perpendicular `-1..+1`
   (antes era ao longo da direção) → `drawn_frac` da Linha A subiu 0.43→0.81.
3. **Hough relaxado** para `t40/l60/g20` (era `t90/l110/g15`) → Linha B vira
   candidato (`drawn=0.654`); segura pelo gate do passo 1.
4. **Escala da razão por consenso** (`consensus_gann_scale`): o `median_step`
   dos eixos é contaminado por linhas de preço em mapas com grid irregular
   (big view: 2.53 em vez de 1.69). A escala é escolhida para maximizar os
   snaps, ancorada no prior dos eixos e só trocada com margem ≥2.
5. **Prior dos nós das diagonais** (`endpoint_gann_scale`): as pontas das
   diagonais caem nos nós do grid; a razão entre o passo em x e y recupera a
   escala correta mesmo com eixos contaminados (big view → 1.6953 exato).

### Resultado medido

| | antes | depois |
|---|---|---|
| mapa principal | D=14 (inclui D13 falso; A e B fora) | **D=14** (D13 fora, Linha A dentro; B é extensão da existente) |
| `mapa big view.png` | D=0 com o gate (escala errada) | **D=14**, razões {0.5, 1, 2} |
| REF | 24/26 passed=True | **24/26 rate=0.9231 passed=True** |
| pytest | 24 passed | **35 passed** (5 novos testes do gate/escala) |

### Pendências conhecidas (fora do escopo deste doc)

- `mapa big view.png`: `REF 18/26 rate=0.6923 passed=False` (limiar 0.7) —
  o fit de preço daquele mapa é outro; `time_anchors` do CLI também são
  fixos do mapa principal. Diagonais: OK (D=14).
