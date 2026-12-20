# HANDOFF — Fase 2: calibração magic/diagonais → M5/H1 (stream A/CEO)

> Sessão 2026-12-20 — **INTERROMPIDA pelo usuário «salve tudo em md e pare»**.
> Escopo confirmado pelo usuário (3 itens): (1) estudos touch_audit +
> diag_leg_study nos datasets XAUUSD_M5/H1; (2) backtest R1 em M5/H1;
> (3) calibrar a imagem nova `magic/diagonais/new estudo.png` (4h).
> **Itens 1, 2 e 3 CONCLUÍDOS (item 3 = passos 1–8 da §3.3; §7.6 da
> análise virou §7.7 — §7.6 foi tomado pelo D40 em sessão paralela).
> FALTA só o passo 9: commit quando o usuário pedir. Nada commitado.**

## 0. Estado git / sujo

- Sync OK no início da sessão; último commit visto: `150851d`/merge (D39
  `c1274b9` depois commitado pela sessão paralela — ver `dica.txt`).
- **Nada desta Fase 2 commitado** (estudos = saídas gitignored; backtests =
  gitignored; calibração = código não escrito ainda).
- **Sujo alheio — NÃO tocar:** `MQL5/**`, `Dashboard/**`, `magic/**`
  (leitura de `new estudo.png` é OK), `VisionMap/mapnew/`, `_tmp_patch7.py`,
  `Docs/status/HANDOFF-TESTES-AFINACOES-METRICA-GATE-20261220.md`,
  `VisionMap/python/model.py` (D39/opção b — sessão paralela).
- Ferramentas: Python `.\PythonAI\.venv\Scripts\python.exe` (cv2+numpy, SEM
  PIL); OCR Windows via `C:\Users\Noturno\AppData\Local\Temp\opencode\ocr2.ps1`
  (params `-Path -Scale -X0 -Y0 -X1 -Y1`).

## 1. Item 1 — estudos touch_audit + diag_leg_study (CONCLUÍDO)

### 1.1 Índice M5 (`zonemap_diagonais_m5.json`)

```
touch_audit --m15 dataset/XAUUSD_M5.csv --zonemap zonemap_diagonais_m5.json
  --since 2026-10-20 --warmup 2550 --out VisionMap/output/fase2_m5
```
- 22 toques / 13 diagonais; fit_price_scale resid **0.13 px** (4 âncoras);
  22/22 dentro do ROI.
- `diag_leg_study` → 22 linhas; **válidas 20/22** (janela 2026-12-14):
  sell low0-1 ret **+2.69** (n≈?), buy low0-1 ret **−1.88**.

### 1.2 Índice H1 (`zonemap_xuusd_aula.json`)

```
touch_audit --m15 dataset/XAUUSD_H1.csv --zonemap zonemap_xuusd_aula.json
  --since 2026-10-01 --warmup 213 --out VisionMap/output/fase2_h1
```
- `--since 2026-10-20` FALHOU no guard (921 < 1000 barras) → usar
  `--since 2026-10-01`.
- 21 toques / 8 diagonais; fit **3.91158 px/bar** (bate com ~3.914 do plano).
- leg_study 21 linhas; **válidas 17/21**: sell low0-1 ret **+6.77**,
  buy low0-1 ret **−3.41**.

### 1.3 Escala bigmap (M5 e H1) — n grande p/ distribuição

| run | zonemap | toques/diag | leg linhas | válidas | janela | buy low0-1 | sell low0-1 | BREAK vs REJECT |
|---|---|---|---|---|---|---|---|---|
| `fase2_m5_bigmap` | bigmap | 583 / 5 | 593 | 544 | 2025-07-28→2026-11-10 | **+0.97** (n249) | **+1.44** (n203) | +1.84 > +0.77; sell total +1.51 vs buy +0.90 |
| `fase2_h1_bigmap` | bigmap | 177 / 5 | 180 | 170 | — | **+0.08** | **+0.11** | mid2 +1.42/+1.26; BREAK +0.78 > REJECT −0.13 |

- Nota: leg_study NÃO tem warmup → 593 ≠ 583 (diferença = warmup do touch_audit).

### 1.4 Comandos exatos (reprodutir)

```powershell
$py = '.\PythonAI\.venv\Scripts\python.exe'
& $py VisionMap\python\touch_audit.py --m15 dataset/XAUUSD_M5.csv `
  --zonemap <zmap> --since <data> --warmup <n> --out VisionMap/output/<out>
& $py VisionMap\python\diag_leg_study.py --catalog VisionMap/output/<out>\touch_catalog.csv
```

## 2. Item 2 — backtest R1 em M5/H1 (CONCLUÍDO)

Harness agnóstico de TF (`backtest_compare.py`): `--m15` = barras main
(aceita M5/H1), `--h1` = feature, `--m5` = gate ltf. Rodado com
`--no-model --spread 0.20 --report ...`, gates `ma_cross,ltf`,
exit `hmin/p50` (D38), full range.

| run | barras | B-heur n | WR | PF | Total R | expect | maxDD |
|---|---|---|---|---|---|---|---|
| **M5** `bt_tf_m5.md` | 100.001 (2025-07-18→2026-12-15) | **206** | 34.0% | **1.43** | **+60.52** | 0.29 | 15.80R |
| **H1** `bt_tf_h1.md` | 8.343 | 32 | 37.5% | 1.13 | +2.65 | 0.08 | 4.03R |
| baseline M15 (D38) | 33.346 | 133 | 39.8% | 1.51 | +41.50 | — | 7.07R |

- Relatórios: `VisionMap/output/escala/bt_tf_{m5,h1}.{md,json}` (gitignored).
- **H1 = amostra pequena (n=32), não conclusivo.**

### 2.1 Ressalvas IMPORTANTES (registradas em dica.txt)

- **ltf degenerado no run M5** (m5 == main TF → gate sem efeito real).
- `n_label` 60 barras = **5h em M5 / 60h em H1** (vs 15h no M15).
- time-stop 96 barras = **8h M5 / 96h H1** (vs 24h M15).
- warmup 850 barras = **7d M5 / 35d H1**.
- Leitura: M5 dobra o R total vs M15 mas com DD 2×; H1 precisa de mais dados.

## 3. Item 3 — calibração `new estudo.png` (4h) — CONCLUÍDO (passos 1–8)

Imagem: `magic/diagonais/new estudo.png`, **1285×543**, TradingView 4h
OANDA (família similar ao big_view).

### 3.1 Medições FEITAS

- `detect_chart_roi` → **(0, 0, 1171, 520)**.
- h-lines detectadas na ROI (0,54,1171,520) — centros y:

| y linha | suporte | preço (OCR/visual) | confirmação |
|---|---|---|---|
| **50–53** (fora do ROI y0=54!) | 0.89 (full width) | **4.228,589** | OCR deu "4278" (2↔7 ambíguo); consistência linear prova **4228** (4278 quebra o fit) — ver 3.3 |
| **118.0** (dashed, ⊕) | 622/1171 | **4.167,409** | visual (OCR do box vazio — re-OCR pendente) |
| **335.5** | full | **3.962,441** | visual (OCR vazio — pendente) |
| **393.0** | full | **3.909,175** | visual (OCR vazio — pendente) |
| **479.5** | 1171 full | **3.827,640** | **OCR confirmou** "3,827-64" ✓ |

- Rótulos **cinza = grid automático do TV (NÃO são linhas, excluir):**
  4.200 / 4.150 / 4.125 / 4.100 / 4.075 / 4.050 / 4.025 / 4.000 / 3.975 /
  3.950 / 3.925 / 3.900 / 3.875 / 3.850.
- **Badge 3.865,700 = preço atual (gray badge)** — NÃO é linha desenhada,
  não entra em REF_LEVELS.
- Faixa escura y50-53: ou é a linha 4228.589 (provável — label box
  y48-60 grudado nela) ou borda do header (ne_topleft mostra faixa preta
  ~y40-45 + badge SELL/BUY em y46-75). **Decisão: y0=46 para incluir a
  linha, validar pelo rate do zone_extractor.**
- Rodapé de tempo (ne_bottom.png): labels **pretos** (caixas) — leitura
  visual: `Wed 07 Oct '26 21:00`, `Wed 14 Oct '26 01:00`,
  `Wed 21 Oct '26 01:00`, `Thu 29 Oct '26 09:00`, `Fri 06 Nov '26 18:00`
  + 2 últimos ilegíveis (candidatos 10/13 Nov). **OCR + centros x
  PENDENTES.**

### 3.2 Tolerância do fit (lido em `axis_calibration.fit_price_scale`)

- `price_step = median(|diff(refs)|)`; `tol_px = 0.5 * price_step / |slope|`.
- Para estes 5 refs: diffs = 61.18 / 204.97 / 53.27 / 81.54 →
  price_step ≈ **71.36**; slope ≈ −0.937 → **tol_px ≈ 38 px** (muito
  folgado — ref errada ainda "passa"). **Validação real = resíduo manual.**
- Resíduo manual com os 5 pontos (fit por extremos): máx ≈ **1.2 $ ≈ 1.3 px**
  (4228.589 coerente; 4278 daria desvio de ~50$ → recusado).

### 3.3 Passos do item 3 — TODOS CONCLUÍDOS (2026-12-20)

1. ✅ Re-OCR: 5 refs confirmadas — **4228.589** (não 4278), 4167.409,
   3962.441, 3909.175, 3827.640; grid cinza + badge 3865.700 excluídos.
2. ✅ Rodapé: 8 caixas pretas, centros x = 146,5 / 304,5 / 494,5 / 736,5 /
   977,0 / 1055,0 / 1131,0 / 1173,5; 3 ocultas resolvidas por fit
   (b6=2026-11-10 18:00, b7=2026-11-12 18:00, b8=2026-11-13 22:00 —
   weekdays conferidos).
3. ✅ `ref_levels.py`: `REF_LEVELS_NEW_ESTUDO` (5),
   `TIME_ANCHORS_NEW_ESTUDO` (8, fit 1,65298 px/barras H1, resid máx
   1,353 px), `ROI_OVERRIDES["new estudo"] = (0, 46, 1171, 518)`,
   `_MAP_DISPATCH["new estudo"]`, docstring.
4. ✅ Testes novos em `test_zone_extractor.py` (dispatch + roi +
   monotonicidade das âncoras) — **32 passed**.
5. ✅ `zone_extractor` → **rate 1,0 passed** (H=5 V=8 D=11 Z=0) →
   `zones/zonemap_new_estudo.json` + overlay.
6. ✅ `test_fit.py` (Temp) adaptado — 5/5 matched, price_err máx 0,67 $.
7. ✅ `touch_audit` H1: **74 toques / 8 diagonais**, 74/74 no ROI, fit
   resid 1,35 px; `diag_leg_study` → 88 linhas / 80 válidas (sell REJECT
   +2,91 n20, sell BREAK +1,85 n21, buy REJECT −0,63 n24, buy BREAK +0,27
   n15) — saídas em `VisionMap/output/fase2_h1_newestudo/`.
8. ✅ Docs: `ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md` **§7.7**
   (§7.6 tomado pelo D40) com tabelas itens 1–3; handoff (este) + README +
   dica.txt.
9. ⏳ Commit **só quando o usuário pedir** (stage: `ref_levels.py`,
   `test_zone_extractor.py`, docs — NÃO magic/** nem sujo alheio).

### 3.4 Arquivos de apoio (Temp\opencode)

`ocr2.ps1`, `test_fit.py`, `line_bands.py`, `roi_price.py`,
`match_strings.py` + recortes `ne_axis.png`, `ne_bottom.png`,
`ne_topleft.png`, `ne_full_roi.png`.

## 4. Próximo passo na retomada («minha vez»)

1. `.\sync.ps1` + `git status` + anunciar no `dica.txt`.
2. **Só falta o §3.3 passo 9:** commit quando o usuário pedir
   (`ref_levels.py`, `tests/test_zone_extractor.py`, handoff + análise +
   README + dica.txt — NÃO `magic/**` nem sujo alheio).
3. Depois: novos `TREINO:`/sweeps que o CEO agendar sobre o zonemap
   `new estudo` (74 toques H1) e/ou estudos M5/H1 da Fase 2.

> Regra do usuário: análise antes do código (§4.1 AGENTS.md); n_label/time
> stop/warmup do M5/H1 documentados antes de qualquer veredito novo;
> nenhum teste >10 min sem aviso `TREINO:` no dica.txt.
