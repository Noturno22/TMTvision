# Índice — `study/diagonais/` (Fase 2b)

Recortes de reações em diagonais + estudo de "becos", com índice.
Cópias versionadas de fontes que ficam fora do git:

- originais: `magic/diagonais/` (worktree, untracked)
- overlays: `VisionMap/output/overlays/` (gitignored)

Contexto: `VisionMap/PLANO-TREINO-DIAGONAIS-AULA.md` (decisões de 18/12),
`VisionMap/HANDOFF-DIAGONAIS.md`, `VisionMap/HANDOFF-REF-BIGVIEW.md`.

## 1. Reações em diagonais (raiz)

| Arquivo | TF · janela | Conteúdo |
|---|---|---|
| `1. XUUSD h1 - O melhor exemplo e aula para se treinar e mostar o quanto lucrativa is .png` (1191×576) | H1 · 09–25 nov 2026 | Aula principal (XAUUSD): leque de diagonais da origem à esquerda + horizontais rotulados (3546–4040); queda atravessando o leque. Material de treino congelado no PLANO-TREINO-DIAGONAIS-AULA (decisões 1–5). |
| `mapa estudi de reacao a linhas.png` (1275×536) | M5 · 14 dez 13:30 → 16 dez 03:00 | Leque saindo do nó 3693.521 (horizontais 3696.320 / 3693.521 / 3667.808): queda até ~3655, recuperação até ~3713 e lateralização. **Ponto vermelho** marca o toque na diagonal superior antes da reação. |
| `mapa estudi de reacao a linhas diagonais - continue.png` (1288×574) | M15 · 14 dez 13:30 → 18 dez 00:00 | Continuação da mesma sequência: queda para 3626.645, retestes e recuperação até 3693.521 (níveis 3722.603 / 3646.004 / 3626.645). |
| `estudo de reaçao em diagonais (vermelho) e resistencia e suporte.png` (1319×703) | M15 · 23 dez 02:45 → 24 dez 14:00+ | Estudo de **reações**: círculos **vermelhos** = toque/reação em **diagonais**, círculos **azuis** = toque/reação em **resistências/suportes horizontais**. Calibração própria em `ref_levels.py` (`REF_LEVELS_ESTUDO_REACAO` 11 refs, `TIME_ANCHORS_ESTUDO_REACAO` 6 caixas do rodapé, parada diária ~1h, ROI `(0,0,1264,675)`, needle `resistencia e suporte`); extract **REF 11/11 rate=1.0 passed=True**, H=9 V=6 D=10 Z=0 → `zones/zonemap_estudo_reacao.json` (25/12). |

## 2. Becos (`becos/`)

"Beco" = acumulação do preço preso no leque antes da reação.

| Arquivo | TF · janela | Conteúdo |
|---|---|---|
| `1.acumulação no beco para a queda sell.png` (657×519) | s/ cabeçalho · 14 dez 13:30 → 18 dez 00:00 | Acumulação entre as diagonais (3667.808 / 3693.521) → queda para 3626.645; setup de venda. Recorte sem barra de símbolo — TF não determinável na imagem. |
| `2. View completa já com a queda e suas reacoes e tempo precorrifo.png` (753×576) | M30 · 14 dez 13:30 → 17 dez 02:00 | Visão completa com a queda já consumada + reações e tempo percorrido. **Círculo verde** marca o toque no topo (~3720) que antecedeu a queda. |
| `3. reações diferenciadas.png` (497×509) | s/ cabeçalho · 09 dez 07:00 → 14 dez 13:30 | Nó de origem do leque: reações diferenciadas em cada diagonal de saída. |

## 3. Overlays (`overlays/`) — saída do `zone_extractor`

| Arquivo | Origem | Status |
|---|---|---|
| `1._XUUSD_h1_-_...is_.overlay.png` (1191×576) | aula (item 1) | Banner `H=13 V=5 D=9 Z=0 REF 14/26 passed=False` — precisa de calibração própria (Fase 1 do PLANO-TREINO). |
| `mapa_at__21_dez.overlay.png` (1322×699) | mapa principal | D=14 (linhas A e B dentro) — `HANDOFF-DIAGONAIS.md`. |
| `mapa_big_view.overlay.png` (1174×588) | big view | D=14, leque X completo — confirmado perfeito pelo usuário (17/12). |
| `estudo_de_rea_ao_em_diagonais__vermelho__e_resistencia_e_suporte.overlay.png` (1319×703) | estudo reações 23–24/12 (item acima) | Banner `H=9 V=6 D=10 Z=0 REF 11/11 passed=True` (25/12). Legenda: verde=H, laranja=V, vermelho=D (com rótulo `Dn r=`), magenta=nós/cruzamentos, ciano=centro PASSADO/FUTURO, retângulo cinza=ROI. |

Não copiado: `VisionMap/output/overlays/mapa até 21 dez.overlay.png` —
execução anterior duplicada do mapa principal; o canônico é
`mapa_at__21_dez.overlay.png`.

## 4. Uso nas fases seguintes

- **Fase 3** (dataset rico só-zonemap + retrain v3): referência visual para o
  catálogo de toques (`touch_audit`, PLANO-TREINO §4.1) — conferir
  reação/latência à mão vs imagem.
- Features novas só sob a regra do PLANO §4.2: causais + teste no-lookahead +
  importance ≤ 40%.
- Aula XUUSD segue `PLANO-TREINO-DIAGONAIS-AULA.md` (Fases 1–5).

## 5. Fase 4 — touch audit da aula XUUSD (18/12)

| Arquivo | Conteúdo |
|---|---|
| `touch_audit_aula.py` | Ferramenta de leitura do zonemap/dataset; gera catálogo, resumo, amostra e SVG. |
| `touch_catalog.csv` | 301 toques, 124 em diagonais, com rótulo, latência, reação em ATR e `wick_only`. |
| `touch_summary.json` | 91,1% de reação; 68,5% `wick_only`; REJECT 83 / BREAK 30 / NONE 11 nas diagonais. |
| `audit_sample_20.csv` | 20 toques diagonais com coordenadas x/y para conferência visual. |
| `touch_overlay.svg` | Círculos verdes/vermelhos/amarelos sobre a imagem-aula (fit de tempo com resíduo até ±22h). |
| `TOUCH-AUDIT-AULA.md` | Metodologia, números, limitações e próximo passo (auditoria visual pendente). |

## 6. Touch audit + pernas do estudo reações 23–24/12 (25/12)

Medição do desenho em distribuição de entrada (mesmo fluxo da Fase 4):

| Arquivo | Conteúdo |
|---|---|
| `touch_catalog_estudo_reacao.csv` | 26 toques em 8 diagonais (D0=3 D1=8 D3=4 D4=3 D5=2 D6=2 D8=2 D9=2): REJECT 15 (57.7%) / BREAK 10 (38.5%) / NONE 1, BUY 16 / SELL 9, latência média 8.4 barras (mediana 5), `reaction_atr` (REJECT mediana 3.94 ATR). |
| `overlays/touch_overlay_estudo_reacao.png` | Mesma imagem com marcadores **na ponta do wick** (§3.4 do handoff: `bar_shift=4`, relógio da imagem 1h atrás do broker): cheio=REJECT, X=BREAK, vazado=NONE; cor=direção; fit x por bar_index **resid 0.31px (6 âncoras)**; 26/26 dentro do ROI. |
| `legs_estudo_reacao.csv` | Pernas de 40 barras após o toque (MFE/MAE/ret em ATR + first-touch `outcome_96`): target 17 × stop 8; REJECT 13 target/2 stop, BREAK 4 target/6 stop; `ret_atr` médio +2.77 nos target, −0.45 nos stop. |
| `overlays/trades_trace_estudo_reacao.png` | Traçado da direção antiga (`direcao` mecânica com `label`, **sem** LTA/LTB): 25 trades, entrada `close[i]` → saída 96b (D37 p50). |
| `overlays/trades_trace_estudo_reacao_LTA_LTB.png` | Traçado só do quadrante LTA/LTB (14 entradas: LTA+`acima` BUY / LTB+`abaixo` SELL). |
| `overlays/trades_trace_estudo_reacao_COMBINADO.png` | Traçado da **regra causal combinada** D55 (quadrante LTA/LTB + rompimento filtrado por RSI+POC fora dele): **19 entradas**, linha entrada→saída (p50 D37, `+10.14R` net no estudo). |

**Aprendizado de direção + padrão PNG (usuário, 2026-12-28 — D55 em
`DECISIONS.md`):**
1. **Todo PNG de teste passa a ter traçado da trade** (entrada → linha até a
   saída, verde win / vermelho loss — `trade_overlay.write_trades_overlay`).
2. **`direcao` antiga usa `label` (lookahead)** e ignora LTA/LTB: não é
   direção causal de entrada. Comparar sempre contra baseline causal e
   medir direção com barreiras **simétricas** (alvo=stop em ATR), pois
   `exit_for` usa alvo/stop diferentes p/ buy e sell.
3. **Regra LTA/LTB + RSI/POC (causal, testada em 26 + 143 = 169 toques):**
   - Quadrante preferencial (`LTA+lado=acima` BUY / `LTB+lado=abaixo` SELL,
     fora skip): **65.7% (65/99)** de acerto direcional a 2 ATR vs **56.2%**
     da aproximação pura (minmap sozinho: **63.5% vs 51.7%**).
   - Rompimento com **RSI momentum a favor (`>=50` buy / `<=50` sell) + POC
     atrás do preço** (POC abaixo p/ buy, acima p/ sell): **71.6% (n=74)** vs
     **56.2% (n=169)** sem filtro (3 ATR: **77.0% vs 58.9%**); minmap
     **69.2% vs 51.7%** (2 ATR) e **76.9% vs 56.6%** (3 ATR) — segurou nos 2 mapas.
   - **Combinada** (quadrante direto; fora só rompimento com RSI+POC): direção
     **78.9%** (19/26 entradas, 2 ATR) no estudo e **62.6%** (99/143 entradas)
     no minmap; D37 p50 **+77.69R** (99 trades) vs **+65.88R** (141 trades)
     da aproximação pura (mean **+0.80R vs +0.47R**).

Fonte: `python -m VisionMap.python.touch_audit` / `diag_leg_study` sobre
`zones/zonemap_estudo_reacao.json` + CSV M15 da janela (dataset canônico
termina em 20/12 — barras 23–24/12 exportadas do MT5 para a rodada).

## 7. Touch audit do mapa maior M15 (17–25/12) — 26/12

Mapa grande `XAUUSD_M15 17.12 TO 25.12.2026 .png` (extract REF 16/16,
H=14 V=13 D=24) com o **fix do tempo em índice de barra** (D2/D do
handoff TOUCH-AUDIT-GRANDE-M15 §8.10/§8.11: `time_anchors` persistido no
JSON + `ZoneMapSource` em espaço-X — o fit wall-clock atravessava o fim
de semana e errava +21.5h no início):

| Arquivo | Conteúdo |
|---|---|
| `touch_catalog_minmap_m15big.csv` | **143 toques em 23 diagonais**: REJECT 77 (53.8%) / BREAK 54 (37.8%) / NONE 12 (8.4%), BUY 48 / SELL 83, latência média 5.4 barras (mediana 3); fit x por bar_index resid **0.27px (6 âncoras)** com `bar_shift=4` (§3.4). |
| `overlays/touch_overlay_minmap_m15big.png` | Mesma imagem com marcadores **na ponta do wick** (cheio=REJECT, X=BREAK, vazado=NONE; cor=direção); **143/143 dentro do ROI**, conferido sobre as velas. |
| `legs_minmap_m15big.csv` | Pernas pós-toque (`outcome_96` first-touch 96 barras): **target 78 × stop 52** (+13 sem outcome); REJECT 43 target/33 stop, BREAK 35 target/19 stop; `ret_atr` médio +1.54 (mfe 4.23, mae 2.06). |

Sanidade vs estudo 23–24/12 (sec 6): **21/26 toques casam no mesmo
timestamp com |Δpreço| p50 0.17$ / p90 0.40$**, labels iguais em 90.5% —
mesmas reações físicas; 30 vs 26 toques na janela = mapa grande tem 24
diagonais (estudo 10). Números de 26/12 pós-`bar_shift` (§3.4): os
anteriores (145/20, sanidade 19/20) eram do fit com o relógio da imagem
1h atrasado — ver handoff TOUCH-AUDIT-GRANDE-M15 §3.4.

Fonte: `python -m VisionMap.python.touch_audit` / `diag_leg_study` sobre
`zones/zonemap_minmap_m15big.json` + `XAUUSD_M15_window.csv` (2268 barras
20/11 → 24/12 19:30 exportadas do MT5 — dataset canônico termina 20/12).

## 7.1 D vs H (`kinds_dh/`) — 31/12

Re-extração do mapa `continue` com **B2** (`--no-gann-filter`: `angle_deg`
14/14, `ratio_estimated` em D6/D7/D8/D12, REF 5/5, H=5 V=1) + guard de
kind no `d55_direction_test.evaluate` (horizontal nunca vira `quadrant`).
Catálogo `output/diagonais_m15/kinds_dh/touch_catalog.csv`: **89 toques =
46 D + 43 H** (≠98 do probe: `time_anchors` novo → preço da diagonal no
índice de barra, 9 toques D de borda mudam — detalhe na §2.1 da
`Docs/status/ANALISE-DH-DIRECAO-FORCA-20261231.md`). Veredito: hipótese
«horizontais se comportam tipo D55» **REJEITADA** (ret_med −0.79 vs +2.73
ATR; combined H −0.54R/PF0.96 vs D +7.69R/PF1.45); D55 não vence naive
em netR → segue estudo. Saídas: `kinds_dh/{touch_catalog.csv,
touch_overlay.png, legs_dh.csv, direction_dh.md, direction_dh.csv}`.

## Origem das cópias

```powershell
Copy-Item magic\diagonais\*.png VisionMap\study\diagonais\ -Force
Copy-Item magic\diagonais\becos\*.png VisionMap\study\diagonais\becos\ -Force
Copy-Item VisionMap\output\overlays\1._XUUSD*.overlay.png,
          VisionMap\output\overlays\mapa_at__21_dez.overlay.png,
          VisionMap\output\overlays\mapa_big_view.overlay.png `
          VisionMap\study\diagonais\overlays\ -Force
```

Fatos de TF/janela/annotações conferidos pixel a pixel nas origens
(18/12): sem círculo/annotação em `continue`, `becos/1` e `becos/3`;
ponto vermelho só em `mapa estudi` (M5); círculo verde só em `becos/2`.
