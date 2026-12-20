# HANDOFF — Calibragem de relógio do overlay: `magic/mapa até 21 dez.png`

- **Data:** 2026-12-20 (sessão CEO/ stream A, interrompida pelo usuário: "salve tudo em md e pare")
- **Status FINAL (re-verificação 2026-12-20, após retomada): CONCLUÍDO E VERIFICADO.**
  O fix já tinha sido commitado pela sessão overlay em **`7f55940`**
  (`[VISIONMAP] overlay de entradas: trade_overlay + fix TIME_ANCHORS + 10 testes`,
  16:11): `TIME_ANCHORS` default virou `(-2.0, 2026-11-25T00:00)` +
  `(839.0, 2026-12-15T04:45)` (fit `x = 0.653·bar − 20933.6`, medido por
  envelope-das-velas × OHLC, score 10.9px). Esta sessão confirmou por **2 vias
  independentes**:
  1. **Rodapé do mapa (4 labels data+hora, §4.1):** residuais do fit commitado
     nos pontos medidos = **+0.38 / −0.51 / +0.21 / +1.99 px** (máx ~2px) →
     as duas medições (envelope × rótulos do TV) concordam.
  2. **End-to-end:** `backtest_compare --since 2025-12-15 --spread 0.20`
     re-rodado **sem o aviso** `fit x por bar_index INDISPONIVEL` e com os PNGs
     regenerados com marcadores assentados nas velas (`net=+41.5R` idêntico;
     arquivos `*_NOVO.png` porque os originais de 15:40 estavam travados em
     outro programa — os `bt_overlay__*.png` antigos são PRE-fix, ignorar).
  - **Decisão:** NÃO criar `TIME_ANCHORS_MAPA21DEZ`/dispatch — o default já
     resolve e o dispatch duplicaria a mesma reta; a validação do rodapé fica
     documentada aqui (§4) como prova independente. Teste de regressão já existe:
     `test_trade_overlay.py::test_time_anchors_principal_resolvem_no_indice_m15`.
  - Restam só os itens §4.2/§4.3 (date-only e strays) como **curiosidade de
     medição, não bloqueante** — hipótese provável: o TV desloca rótulos para
     evitar colisão (os date-only que não fitam têm o vizinho `20:30`/label
     anterior colidindo na posição predita).
- **Objetivo original:** eliminar o aviso `fit x por bar_index INDISPONIVEL -> fallback de relogio`
  no `backtest_compare`/overlay, calibrando `TIME_ANCHORS` do mapa principal.
  **Feito (por `7f55940`, verificado aqui).**
- **Nesta sessão nenhum arquivo do repo foi modificado além deste handoff**
  (scripts/imagens só em `C:\Users\Noturno\AppData\Local\Temp\opencode\`).
- **Motivação (por que vale o trabalho):** o fallback de calendário
  (`(1, 2026-11-25) → (1245, 2026-12-21)`, 47,85 px/dia) erra **até ~140 px** no fim do mapa
  (ex.: `2026-12-14 09:45`: calendário manda x≈930, real ≈790). O eixo do mapa é **linear em
  índice de barras** (fim de semana e break diário comprimidos), não em calendário.

---

## 1. Causa-raiz do fallback (confirmada, do trabalho anterior)

- `fit_x_by_bar` (`touch_audit.py`) descarta âncoras fora do índice via `_bar_position`.
- Âncora default `2026-12-21` > fim do dataset (`2026-12-15 04:45`) → sobra 1 âncora →
  `len(pos) < 2` → `None` → `write_entry_overlays` (`backtest_compare.py` ~linha 864) cai no
  fallback de calendário e imprime o aviso.
- Correção escolhida: **calibrar `mapa até 21 dez` em `ref_levels.py`** (needle único no
  `_MAP_DISPATCH`, case-insensitive) com âncoras NOVAS dentro do dataset. **Não** mexer em
  `touch_audit.py` (sujo, sessão outra).

## 2. Geometria do rodapé (medido, reproduzível)

- Imagem: `magic/mapa até 21 dez.png` 1322×699; `zonemap_ref.json` → ROI `(1,1,1245,678)`,
  `time_range` 2026-11-25 → 2026-12-20.
- Rodapé = **barra preta y679–697 com texto branco** (inverter antes de OCR).
- Linhas de glifos: **y687–693** (descendentes até 695). Strip de análise:
  `gray = cvtColor(img[687:694, 1:1246])`, `present = (gray > 120).sum(axis=0) > 0`.
- Detecção de caixas com **gap>5** → **29 caixas** (gap>8 mescla demais; a banda preta
  invertida polui se usar a faixa inteira — usar só linhas de texto).
- `cv2.imread` falha no path com `até` → usar **`imread_u`** (`axis_calibration`).
- OCR: `Temp\opencode\ocr2.ps1` devolve `palavra|cx`. Funciona no rodapé inteiro (×4) mas
  **falha em recortes pequenos** mesmo com ×16. Leitura visual (recortes ×6–×16) foi o
  método efetivo.

### 2.1 As 29 caixas (x 1-based, centrôide) e leitura

| # | x-range | cx | leitura | anotação |
|---|---|---|---|---|
| 1 | 1–19 | 10 | `qua, 25` | `qu` cortado na borda esquerda |
| 2 | 30–58 | 44 | `qui, 26` | |
| 3 | 67–130 | 98.5 | `sex, 27 Nov '26` | parte DATA de label mergeado (#3+#4) |
| 4 | 140–162 | 151 | `01:15` | hora do label mergeado #3 |
| 5 | 172–188 | 180 | `1:15` | **não identificado com segurança** (ver §4) |
| 6 | 197–206 | 201.5 | `'26` | fragmento |
| 7 | 216–238 | 227 | `09:30` | |
| 8 | 247–253 | 250 | `'6` | fragmento |
| 9 | 263–286 | 274.5 | `05:15` | |
| 10 | 295–355 | 325 | `qua, 02 Dez '26` | DATA do mergeado #10+#11 |
| 11 | 365–385 | 375 | `20:30` | hora do mergeado |
| 12 | 393–455 | 424 | `sex, 04 Dez '26` | date-only |
| 13 | 472–534 | 503 | `seg, 07 Dez '26` | DATA do mergeado #13+#14 |
| 14 | 544–567 | 555.5 | `20:30` | hora do mergeado |
| 15 | 576–585 | 580.5 | ? (w10) | fragmento não identificado |
| 16 | 593–657 | 625 | `qua, 09 Dez '26` | date-only |
| 17 | 671–733 | 702 | `sex, 11 Dez '26` | date-only |
| 18 | 744–806 | 775 | `seg, 14 Dez '26` | DATA do mergeado #18+#19 |
| 19 | 816–836 | 826 | `09:45` | hora do mergeado |
| 20 | 844–908 | 876 | `qua, 16 Dez '26` | **fora do dataset** (não serve de âncora) |
| 21 | 918–940 | 929 | `01:15` | fora do dataset |
| 22 | 949–949 | 949 | ? (w1) | pixel isolado |
| 23 | 958–1019 | 988.5 | `sex, 17 Dez '26` | fora do dataset |
| 24 | 1030–1052 | 1041 | `20:15` | fora do dataset |
| 25 | 1062–1087 | 1074.5 | `sáb, 19`-ish | fora do dataset |
| 26 | 1095–1112 | 1103.5 | `dom` | fora do dataset |
| 27 | 1120–1148 | 1134 | `dom, 2`-ish | fora do dataset |
| 28 | 1156–1218 | 1187 | `seg, 21 Dez '26` | fora do dataset |
| 29 | 1228–1244 | 1236 | `00:15` | fora do dataset |

Semântica de formato do TV: label **`data + hora`** quando a hora ≠ 00:00; **só data** quando
00:00 (hipótese — ver §4, está sob questionamento); hora sozinha quando o date não muda.

## 3. Dataset (fatos medidos com `_load_ohlcv`)

- `dataset/XAUUSD_M15.csv`: 33346 barras, `2025-07-18 05:45` → **`2026-12-15 04:45`**.
- Janela nov25+: barras/dia — nov24-25: 92, nov26: 82, nov27: 79, nov29(dom): 4,
  nov30–dez3: 92, dez4: 88, dez6(dom): 4, dez7-10: 92, dez11: 88, dez13(dom): 4,
  dez14: 92, dez15: 20 (até 04:45).
- **`pos(2026-11-25 00:00) = 32057`** (= barra 0 da janela). Barras relativas:

| timestamp | bar | timestamp | bar |
|---|---|---|---|
| nov26 00:00 | 92 | dez7 00:00 | 717 |
| nov27 00:00 | 174 | dez7 20:30 | 799 |
| nov27 01:15 | 179 | dez8 00:00 | 809 |
| nov27 09:30 | 212 | dez9 00:00 | 901 |
| nov30 00:00 | 257 | dez10 00:00 | 993 |
| dez1 00:00 | 349 | dez11 00:00 | 1085 |
| dez2 00:00 | 441 | dez14 00:00 | 1177 |
| dez2 20:30 | 523 | dez14 09:45 | 1216 |
| dez3 00:00 | 533 | dez15 00:00 | 1269 |
| dez4 00:00 | 625 | **dez15 04:45 (última)** | **1288** |

Datas de semana conferem com os labels (`sex`=sexta, `qua`=quarta, `seg`=segunda,
`qui`=quinta, `dom`=domingo, `sáb`=sábado).

## 4. RESULTADO CENTRAL: fit do eixo (e o mistério em aberto)

### 4.1 Labels mergeados (data+hora) — fit EXCELENTE

Cada label `data + hora` = caixa data + caixa hora (gap 9–10 px), centrôide do conjunto:

| label | span x | cx | timestamp | bar |
|---|---|---|---|---|
| `sex, 27 Nov '26 01:15` | 67–162 | **114.5** | 2026-11-27 01:15 | 179 |
| `qua, 02 Dez '26 20:30` | 295–385 | **340** | 2026-12-02 20:30 | 523 |
| `seg, 07 Dez '26 20:30` | 472–567 | **519.5** | 2026-12-07 20:30 | 799 |
| `seg, 14 Dez '26 09:45` | 744–836 | **790** | 2026-12-14 09:45 | 1216 |

**lstsq: `x = 0.6512 · bar − 0.3`, residuais ±0,8 px nas 4 pontos** (2 graus de liberdade).
Coerências extras:
- `x(bar 0) ≈ 0` → borda esquerda do gráfico = primeira barra (nov25 00:00) ✓;
- `x(1288) = 838` → fim do dataset; imagem mostra candles até x≈965 → bar≈1482 ≈ dez17 ✓
  (a imagem tem dados além do dataset — ok, é screenshot do TV);
- **Eixo = índice de barras / tempo de sessão** (fim de semana e break diário comprimidos),
  não calendário. (Calendário daria ~140 px de erro no fim — § Motivação.)

### 4.2 Date-only NÃO fitam à meia-noite (mistério em aberto)

Hipótese "date-only = 00:00" sob a reta acima:

| label | cx | bar 00:00 | pred | obs | Δ |
|---|---|---|---|---|---|
| `qui, 26` | 44 | 92 | 59.6 | 44 | **−15.6** |
| `sex, 04 Dez` | 424 | 625 | 406.7 | 424 | **+17.3** |
| `qua, 09 Dez` | 625 | 901 | 586.4 | 625 | **+38.6** |
| `sex, 11 Dez` | 702 | 1085 | 706.2 | 702 | −4.2 ✓ |
| `qua, 25` | 10 | 0 | −0.3 | 10 | +10 (label cortado, pouco confiável) |

Pior: os date-only **não são lineares entre si** — inclinação dez4→dez9 = 0,728 px/bar vs
dez9→dez11 = **0,418**. Para qualquer eixo linear essas duas têm de ser iguais. Logo:
**pelo menos um date-only não está na meia-noite** (ou uma caixa/timestamp está errado).
Hipóteses testadas e REJEITADadas: calendário (residuais grandes); alinhamento pela
esquerda/direita da caixa (pior); offset de fuso ±1/2/3 h (não resolve dez4/dez9/dez11
mutuamente). **Em aberto.**

### 4.3 Strays não explicados (caixas #5–#9, x172–286)

`1:15`, `'26`, `09:30`, `'6`, `05:15` entre `sex, 27 Nov '26` e `qua, 02 Dez '26`
(região nov28–dez1). Sob a reta do fit caem em barras ~265–422 (nov30 02:00 → dez1 18:45),
o que **não bate** com as leituras `01:15/09:30/05:15`. Não identificados.
Nota: `box709:30` cx227 → bar predita 349 = **dez1 00:00 exato** — coincidência sugestiva
mas o texto é hora, não data. Também em aberto.

## 5. Candidatos de âncora (se §4.1 for aceito)

```python
# ref_levels.py — formato (x, timestamp) igual TIME_ANCHORS default
TIME_ANCHORS_MAPA21DEZ = [
    (114.5, "2026-11-27 01:15"),
    (340.0, "2026-12-02 20:30"),
    (519.5, "2026-12-07 20:30"),
    (790.0, "2026-12-14 09:45"),
]
# + entrada no _MAP_DISPATCH: "21 dez" -> (REF_LEVELS, TIME_ANCHORS_MAPA21DEZ)
# (refs = default REF_LEVELS, sem mudança de comportamento nas horizontais)
```

Critério de aceite: `fit_x_by_bar` com essas âncoras → residuais ≤ ~3 px e
`len(pos) >= 2` para todo timestamp do dataset; aviso do overlay some.

**Status: SUPERADO pela decisão do STATUS FINAL** — o fix default de `7f55940`
(`0.653·bar − 2`) é a mesma reta (diferença ≤2px nos pontos acima) e já passou
no critério de aceite; não criar dispatch. Estes 4 pares ficam como prova
independente do rodapé.

## 6. Próximos passos — ESTADO

1. ~~Decidir: seguir com os 4 mergeados OU resolver §4.2/§4.3~~ → **decidido:
   nenhum dispatch novo; fix default de `7f55940` basta** (ver STATUS FINAL).
2. ~~Escrever `TIME_ANCHORS_MAPA21DEZ`~~ → **cancelado** (duplicaria a reta
   `0.653·bar − 2`; §4.1 do rodapé vira prova independente, ≤2px).
3. ~~Teste novo~~ → já existe em `7f55940`
   (`test_time_anchors_principal_resolvem_no_indice_m15`, âncoras dentro do
   dataset + slope 0.60–0.70 + last_x 800–870).
4. ~~Suíte verde~~ → rodada na sessão overlay no commit; re-verificar só se
   mexer em código (não mexi).
5. ~~Re-rodar overlay~~ → **feito nesta retomada**: sem aviso, PNGs
   `*_NOVO.png` conferidos (marcadores na vela, `net=+41.5R`).
6. ~~Bloco no `dica.txt`~~ → feito na retomada.
7. **Commit:** só deste handoff + `dica.txt`, **se e quando o usuário pedir**
   (mensagem `[VISIONMAP] handoff calib mapa21dez: verificacao fit rodape <=2px`).

## 7. Arquivos

- **Alvo (não modificado por esta sessão):** `VisionMap/python/ref_levels.py` —
  já corrigido por `7f55940` (outra sessão); `tests/test_zone_extractor.py`
  intocado (o teste de regressão ficou em `test_trade_overlay.py`).
- **Não tocar (sujo/alheio):** `touch_audit.py`, `backtest_compare.py`, `trade_overlay.py`,
  `magic/**` (exceto leitura), `MQL5/**`, `Dashboard/**`.
- **Sessão overlay (outra):** `Docs/status/HANDOFF-OVERLAY-ENTRADAS-20261220.md` — gerou os
  3 PNGs em `VisionMap/output/overlays/`; próximo passo dela é `test_trade_overlay.py`.
- **Temp desta sessão** (`C:\Users\Noturno\AppData\Local\Temp\opencode\`):
  scripts `m21_anchors.py`, `m21_rows.py`, `m21_dataset.py`; imagens `m21_footer*.png`,
  `m21_seg0..4[_x6].png`, `m21_za/zb.png`, `m21_head/mid/left/amb.png`, `m21_boxes.png`,
  `m21_words.png`, `m21_w00..w12.png`. Descartáveis.

## 8. Ferramentas/atalhos desta investigação

- Path com `até`: `cv2.imread` falha → `from VisionMap.python.axis_calibration import imread_u`.
- OCR: `powershell -File Temp\opencode\ocr2.ps1 -Path <png> -Scale 4` → `palavra|cx`
  (inverter texto branco→preto antes; recortes <30 px falham).
- `rg` não existe no box → `Select-String`.
- Contagem de barras/dia e `searchsorted`: script `m21_dataset.py` (Temp).
