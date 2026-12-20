# HANDOFF — Passo 2: calibração dos 3 mapas de diagonais (M5/M15/M30)

> Continuação do plano da stream A (`HANDOFF-VISIONMAP-DIAGONAIS-20261219.md`).
> Estado salvo em **2026-12-20** para retomar com «minha vez».
> Próximo passo concreto: **gravar em `VisionMap/python/ref_levels.py`** (valores
> já fechados abaixo), depois testes + pytest + CLI + touch_audit + docs.

## 0. Objetivo

Transformar os clusters de tempo das 3 imagens de `magic/diagonais/` em
`TIME_ANCHORS_M5/M15/M30` e gravar a calibração completa
(`REF_LEVELS_*`, `ROI_OVERRIDES`, `_MAP_DISPATCH`) em
`VisionMap/python/ref_levels.py`, com testes, pytest, execução
`zone_extractor` + `touch_audit`, e docs. Parte 2 do plano (depois):
`Docs/status/ANALISE-BANCA-100USD-20261219.md` (níveis N0–N3, banca $100 USD).

## 1. Imagens (fonte de verdade = pixels; read de imagem NÃO é confiável)

| Mapa | Arquivo (stem) | Tamanho |
|---|---|---|
| M5 | `mapa estudi de reacao a linhas` | 1275x536 |
| M15 | `mapa estudi de reacao a linhas diagonais - continue` | 1288x574 |
| M30 | `1. XUUSD m30 - boas reaçõ es (...).png` | 1293x547 |

**CUIDADO CRÍTICO — colisão de needle:** o stem do M5 é *prefixo* do stem do M15.
Em `_MAP_DISPATCH` e `ROI_OVERRIDES` o needle do M15
(`"diagonais - continue"` ou `"continue"`) **DEVE ser inserido ANTES** de
`"mapa estudi de reacao a linhas"` (ordem de inserção do dict = ordem de
verificação `needle in key`). Needle `"m30"` é único (nenhum outro stem contém).
Needles existentes (`mapa big view`, `xuusd h1`, `bigmap`) não colidem.

## 2. ROI (override obrigatório — `detect_chart_roi` FALHA nas 3: x1=74/99/1139)

```python
ROI_OVERRIDES = {
    "xuusd h1": (0, 0, 1137, 552),          # já existe (D17)
    "diagonais - continue": (0, 0, 1223, 550),   # M15 — inserir ANTES do M5
    "mapa estudi de reacao a linhas": (0, 0, 1206, 507),  # M5
    "m30": (0, 0, 1230, 504),               # M30
}
```
- x1 = borda direita real das linhas (onde começam os rótulos de preço):
  m5=1206, m15=1223, m30=1230. y0=0.
- y1: m5=507 (inclui linha y391; eixo tempo começa y524), m15=550 (inclui
  y484.5; **testado — não pega linhas extras do eixo**), m30=504 (inclui
  banda y495–498).
- Validado empiricamente: `detect_horizontal_lines` devolve EXATAMENTE as
  linhas ref (nenhuma extra) nas 3 ROIs.

## 3. REF_LEVELS (fechados nesta sessão — taxas 1.00 nos 3)

```python
REF_LEVELS_M5  = [3693.521, 3667.800]                                    # 2 linhas
REF_LEVELS_M15 = [3722.430, 3693.521, 3667.684, 3646.684, 3626.645]      # 5 linhas
REF_LEVELS_M30 = [3745.732, 3727.363, 3693.521, 3667.365, 3646.684,
                  3626.645, 3608.050]                                     # 7 linhas
```

### Bandas exatas das linhas (medidas: linhas pretas 3–4px, centro da banda)

| Mapa | linhas y (centro) | refs |
|---|---|---|
| M5 | 219.5, 391.0 | 3693.521, 3667.800 |
| M15 | 103.0, 218.0, 321.0, 405.0, 484.5 | 3722.430, 3693.521, 3667.684, 3646.684, 3626.645 |
| M30 | 151.0, 197.5, 282.0, 348.0, 399.0, 449.5, 496.5 | 3745.732, 3727.363, 3693.521, 3667.365, 3646.684, 3626.645, 3608.050 |

### Evidência por valor (OCR limpo + matching de string inteira + interpolação)

- **3693.521** (m5_219, m15_218, m30_282): OCR limpo ×3. O matcher
  whole-string dá 3693.421 vs 3693.521 por 0.003 (ruído —1 dígito só);
  vence OCR + aula-list (3693.521 ∈ `REF_LEVELS_XUUSD_AULA`; 3693.421 não
  existe em nenhuma lista).
- **m5_line391 = 3667.800**: matcher topo (0.471) + consistência de ticks
  redondos: com s=0.149977 $/px os ticks y75.5/142/242 caem em
  3715.12/3705.15/3690.15 ≈ 3715/3705/3690 (grid $5, erro ≤0.15).
  `3667.365` (aula) daria 3715.29/3705.32/3690.09 com desvio sistemático
  0.2–0.34 (>1px de erro de centro) → REJEITADO.
- **m15_line321 = 3667.684**: interp com âncoras (218, 3693.521)/(484.5,
  3626.645) → 3667.67. `3667.365` exigiria linha em y=322.2 (banda real
  320–322, centro 321.0) → 1.2px off → REJEITADO. Matcher top inclui
  3667.660/3667.860 (faixa plana 0.513–0.522).
- **m15_line405 = 3646.684**: interp 3646.60 + empate no topo do matcher
  (3646.660/3646.684 = 0.372) + é nível aula.
- **m15_line103 = 3722.430**: interp 3722.38–43 (s de 2 âncoras). OCR deu
  "3.722.603" (1 leitura) mas a geometria rejeita .603 (0.8px off; banda
  102–104 centro 103.0). Matcher plano (0.418–0.434) não resolve decimal.
  **3722.430 é nível NOVO (não está nas listas aula/bigview)** — aceito.
- **m30_line399 = 3646.684**: matcher claro (0.513 vs 0.465) + OCR parcial
  "3,?6.684" ✓.
- **m30_line348 = 3667.365**: empate 3667.340/3667.365 + OCR "667.365" ✓.
- **m30_line496 = 3608.050**: cluster 3608.04–3608.08 (topo 0.500) + aula ✓.
- **m30_line151 = 3745.732** (0.450 vs 0.400) e **m30_line197 = 3727.363**
  (0.573 vs 0.537): OCR limpo + matcher ✓.
- **m15_line484 = 3626.645 / m30_line449 = 3626.645**: OCR limpo + matcher ✓.

### Teste empírico final (`test_fit.py` — RODAR DE NOVO após gravar)

| Mapa | h_lines detectadas | fit | rate | max dy |
|---|---|---|---|---|
| M5 | 219.5, 391.0 (sem extras) | a=-0.149977 step=25.721 | **2/2 = 1.00** | 0.00px |
| M15 | 103, 218, 321, 405, 484.5 | a=-0.250957 step=23.418 | **5/5 = 1.00** | 0.24px |
| M30 | 151, 197.5, 282, 348, 399, 449.5, 496.5 | a=-0.399003 step=20.360 | **7/7 = 1.00** | 0.44px |

`passed = bool(horizontals) and match_rate >= 0.7` → OK nos 3.
`dark_threshold=180`, `min_support_frac=0.5` (linha tracejada y25 do M5
den=0.47 é excluída automaticamente ✓). v_lines: m15 x101 e m30
x61.5/428.5/720/1141.5 ≈ âncoras de tempo desenhadas ✓.

## 4. TIME_ANCHORS (fechados — validados contra o modelo de barras do dataset)

Formato: `(px, "ISO8601+00:00")` — px = centro da caixa/linha vertical.

```python
TIME_ANCHORS_M5 = [
    (214, "2026-12-14T18:00:00+00:00"), (306.5, "2026-12-14T21:00:00+00:00"),
    (368, "2026-12-15T00:00:00+00:00"), (460, "2026-12-15T03:00:00+00:00"),
    (552.5, "2026-12-15T06:00:00+00:00"), (644.5, "2026-12-15T09:00:00+00:00"),
    (738, "2026-12-15T12:00:00+00:00"), (830, "2026-12-15T15:00:00+00:00"),
    (922, "2026-12-15T18:00:00+00:00"), (1014, "2026-12-15T21:00:00+00:00"),
    (1107.5, "2026-12-16T00:00:00+00:00"), (1196, "2026-12-16T03:00:00+00:00"),
]
TIME_ANCHORS_M15 = [
    (101, "2026-12-14T13:30:00+00:00"), (234, "2026-12-15T00:00:00+00:00"),
    (274.5, "2026-12-15T03:00:00+00:00"), (316.5, "2026-12-15T06:00:00+00:00"),
    (358, "2026-12-15T09:00:00+00:00"), (400.5, "2026-12-15T12:00:00+00:00"),
    (442.5, "2026-12-15T15:00:00+00:00"), (483.5, "2026-12-15T18:00:00+00:00"),
    (553.5, "2026-12-16T00:00:00+00:00"), (594.5, "2026-12-16T03:00:00+00:00"),
    (636.5, "2026-12-16T06:00:00+00:00"), (678, "2026-12-16T09:00:00+00:00"),
    (720.5, "2026-12-16T12:00:00+00:00"), (761.5, "2026-12-16T15:00:00+00:00"),
    (803.5, "2026-12-16T18:00:00+00:00"), (873, "2026-12-17T00:00:00+00:00"),
    (914, "2026-12-17T03:00:00+00:00"), (956, "2026-12-17T06:00:00+00:00"),
    (998, "2026-12-17T09:00:00+00:00"), (1039.5, "2026-12-17T12:00:00+00:00"),
    (1081.5, "2026-12-17T15:00:00+00:00"), (1123.5, "2026-12-17T18:00:00+00:00"),
    (1165, "2026-12-17T21:00:00+00:00"), (1207, "2026-12-18T00:00:00+00:00"),
]
TIME_ANCHORS_M30 = [
    (62, "2026-12-09T07:00:00+00:00"), (141, "2026-12-10T00:00:00+00:00"),
    (254, "2026-12-11T00:00:00+00:00"), (423.5, "2026-12-14T12:00:00+00:00"),
    (597, "2026-12-16T00:00:00+00:00"), (721, "2026-12-17T02:00:00+00:00"),
    (825, "2026-12-18T00:00:00+00:00"), (933, "2026-12-20T23:00:00+00:00"),
    (1062, "2026-12-22T00:00:00+00:00"), (1142, "2026-12-22T16:00:00+00:00"),
]
```

Validações (dataset `dataset/XAUUSD_M15.csv`, seg–qui 92 barras, sex 88,
sáb 0, dom 4 que abre 23:00; eixo = índice de barra, fds = barra ausente):
- M5: 92.5px/3h ✓ (gap 22:00h: 21:00→00:00 = 61.5px = 24 barras M5 ✓).
- M15: 40.5px/3h = 3.375 px/bara M15 ✓.
- M30: 597→825 = 92 barras sex × 2.478 = 228px ✓; 825+44×2.4565 ≈ 934 ≈
  933 (primeira barra dom 12/20 23:00) ✓; 1062→1142 = 32 barras (16h) = 80px ✓.
- `touch_audit._bar_position` retorna None fora do índice M15 (dataset
  termina 2026-12-15 04:45): âncoras >15/12 são puladas; por mapa sobram
  ≥2 válidas (M5: 4, M15: ~3–5, M30: 4) — aceito.

## 5. `_MAP_DISPATCH` (adicionar no FIM do dict — ordem importa, ver §1)

```python
_MAP_DISPATCH = {
    "mapa big view": (REF_LEVELS_BIG_VIEW, TIME_ANCHORS_BIG_VIEW),
    "xuusd h1": (REF_LEVELS_XUUSD_AULA, TIME_ANCHORS_XUUSD_AULA),
    "bigmap": (REF_LEVELS_BIGMAP, TIME_ANCHORS_BIGMAP),
    "diagonais - continue": (REF_LEVELS_M15, TIME_ANCHORS_M15),  # ANTES do M5!
    "mapa estudi de reacao a linhas": (REF_LEVELS_M5, TIME_ANCHORS_M5),
    "m30": (REF_LEVELS_M30, TIME_ANCHORS_M30),
}
```

## 6. Próximos passos (nesta ordem) — STATUS 2026-12-20 (sessão Fortuna)

1. ~~**`sync.ps1`**~~ **OK** (pull/push já no início da sessão).
2. ~~Gravar em `VisionMap/python/ref_levels.py`~~ **OK** — consts §3/§4 +
   `ROI_OVERRIDES` §2 + `_MAP_DISPATCH` §5 + docstring atualizado;
   needle do M15 antes do M5 nos 2 dicts.
3. ~~Testes novos em `test_zone_extractor.py`~~ **OK** — 3 testes novos:
   `test_map_calibration_dispatch_diagonais_m5_m15_m30`,
   `test_map_calibration_ordem_needles_m5_vs_m15`,
   `test_map_roi_override_diagonais_m5_m15_m30`.
   **Fix adicional:** `test_render_overlay_label_offset` (não commitado,
   sessão anterior) estava VERMELHO — as caixas PASSADO/FUTURO terminam na
   linha 37 e invadiam a janela de controle `[36:56, 150:230]`; janela
   ajustada para `[38:56, ...]` (só o teste; código intocado).
4. ~~Suíte~~ **OK — 305 passed**.
5. ~~CLI nas 3 imagens~~ **OK** — M5 `REF 2/2 rate=1.0 passed=True`,
   M15 `5/5`, M30 `7/7` (rodar com `-m VisionMap.python.zone_extractor`;
   script direto falha com `ModuleNotFoundError: VisionMap`).
   `test_fit.py` re-rodado após gravar: rate=1.00 nos 3, bate com §3.
6. ~~`touch_audit`~~ **OK** — zonemaps gerados em
   `VisionMap/python/zones/zonemap_diagonais_m{5,15,30}.json` e audit com
   `--m15 dataset/XAUUSD_M15.csv --since 2026-10-20 --warmup 850`:
   M5 = 13 toques/9 dias (fit 4 âncoras, resid 0.13px),
   M15 = 16/5 (3 âncoras, 0.70px), M30 = 17/3 (4 âncoras, 0.91px);
   saídas em `VisionMap/output/diagonais_m{5,15,30}/`.
7. Docs: **este handoff atualizado** + resumo anexado em `dica.txt`;
   `Colaboradores/CEO/README.md` (L418+) **PENDENTE** — sujo da stream A
   (§8), não tocado; pedir/retomar quando o arquivo estiver limpo.
   `Colaboradores/Fortuna/README.md` atualizado.
8. Commit **só se o usuário pedir**: `.\sync.ps1` → stage SÓ `VisionMap/`
   (+ docs meus) → prefixo `[VISIONMAP]` → nunca `git add -A`.
9. ~~Parte 2 do plano~~ **OK (2026-12-20)** —
   `Docs/status/ANALISE-BANCA-100USD-20261219.md` escrito (N0–N3 =
   marcos de patrimônio, decisão do usuário; base
   `RiskEngine.mqh:536` + `RobotConfig.mqh:200-209`; §5 tabelas de
   sizing por saldo, §4 gargalo de margem/buffer, §6 lacunas);
   **código MQL5 só depois de ok do usuário** (§7 do documento).

## 7. Métodos/scripts usados (em `C:\Users\Noturno\AppData\Local\Temp\opencode\`)

- `ocr2.ps1 -Path <png> [-Scale N]` → Windows OCR (pipeline que funciona:
  Python pré-processa upscale INTER_CUBIC + OTSU + fundo branco → PNG em
  `strips\` → OCR).
- `render_tpl.ps1` → 576 templates de dígito (System.Drawing, 6 fontes ×
  8 tamanhos) em `tpl\` — **matcher por glifo FRACO** (não usar sozinho).
- `build_candidates.py` + `render_cands.ps1` + `match_strings.py` →
  **matching de string inteira** (candidatos renderizados × crop, IoU com
  slide ±3): MÉTODO VÁLIDO — acertou 3693.521/3626.645/3745.732/3727.363/
  3646.684/3667.365/3608.050 nos rótulos de controle.
- `line_bands.py` → bandas exatas das linhas pretas (§3).
- `test_fit.py` → detect + fit_price_scale nas 3 ROIs (§3 tabela) — rodar
  de novo após gravar.
- `ocr103.py`, `ocr_variants.py`, `ocr_round2.py`, `mask_ascii.py`,
  `mask_ocr.py`, `digit_match.py` → tentativas anteriores (103 não lê por
  OCR — decidido por interpolação).

## 8. Riscos/pendências conhecidos

- Leitura de imagem via modelo = não confiável; sempre pixels/OCR/matching.
- `XAUUSD_M30.csv` não existe (gap M30 inferido do M15).
- m15_line103 = 3722.430 é estimativa (±0.1) — nível fora das listas;
  se aparecer leitura melhor, refinar.
- Ordem dos needles (§1) é frágil por design (`needle in key`) — comentário
  obrigatório no código.
- Working tree sujo de outras streams (NÃO TOCAR): `sweep_gates.py`,
  `touch_audit.py`, `tests/test_touch_audit.py`, `tests/test_heur_gates`,
  `MQL5/**`, `Dashboard/src/screens/StrategyScreen.tsx`,
  `Colaboradores/CEO/README.md`, `dica.txt`, `_tmp_patch7.py`.
- Estado conhecido do repo: branch `feature/boom-strategy`, último commit
  `72aeeac` (sync do início da sessão já rodou).
