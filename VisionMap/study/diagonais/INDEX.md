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
