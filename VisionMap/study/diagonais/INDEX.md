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
| `touch_catalog_estudo_reacao.csv` | 20 toques em 8 diagonais (D0=2 D1=7 D3=2 D4=3 D5=2 D6=2 D8=1 D9=1): REJECT 14 (70%) / BREAK 6 (30%), BUY 11 / SELL 9, latência média 4.8 barras (mediana 2), `reaction_atr` (REJECT mediana 3.49 ATR). |
| `overlays/touch_overlay_estudo_reacao.png` | Mesma imagem com marcadores: cheio=REJECT, X=BREAK, vazado=NONE; cor=direção; fit x por bar_index **resid 0.31px (6 âncoras)**; 20/20 dentro do ROI. |
| `legs_estudo_reacao.csv` | Pernas de 40 barras após o toque (MFE/MAE/ret em ATR + first-touch `outcome_96`): target 9 × stop 11; REJECT 7/14 target, BREAK 2/6 target; `ret_atr` médio +3.81 nos target, −1.93 nos stop. |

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
| `touch_catalog_minmap_m15big.csv` | **145 toques em 22 diagonais**: REJECT 73 (50.3%) / BREAK 62 (42.8%) / NONE 10 (6.9%), BUY 50 / SELL 85, latência média 5.7 barras (mediana 4); fit x por bar_index resid **0.27px (6 âncoras)**. |
| `overlays/touch_overlay_minmap_m15big.png` | Mesma imagem com marcadores (cheio=REJECT, X=BREAK, vazado=NONE; cor=direção); **145/145 dentro do ROI**, conferido sobre as velas. |
| `legs_minmap_m15big.csv` | Pernas pós-toque (`outcome_96` first-touch 96 barras): **target 64 × stop 69** (+1 timeout); REJECT 45 stop/26 target, BREAK 24 stop/38 target; `ret_atr` médio +1.00 (mfe 3.95, mae 2.45). |

Sanidade vs estudo 23–24/12 (sec 6): **19/20 toques casam no mesmo
timestamp com |Δpreço| p50 0.54$**, labels iguais em 84.2% — mesmas
reações físicas; 26 vs 20 toques = mapa grande tem 24 diagonais (estudo 10).

Fonte: `python -m VisionMap.python.touch_audit` / `diag_leg_study` sobre
`zones/zonemap_minmap_m15big.json` + `XAUUSD_M15_window.csv` (2268 barras
20/11 → 24/12 19:30 exportadas do MT5 — dataset canônico termina 20/12).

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
