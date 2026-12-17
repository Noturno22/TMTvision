# VisionMap — Visão + ML para o Mapa de Zonas

> **O grande diferencial do Quan5.** Em vez de apenas *desenhar* linhas Gann no gráfico,
> este módulo usa **visão computacional** para extrair as zonas de mapas desenhados e
> **machine learning** para aprender com as reações passadas do preço nas zonas —
> percorrendo o gráfico, vendo todas as zonas, aprendendo com o passado e executando no futuro.

## Problema atual

- `MQL5/Indicators/GannMap.mqh` desenha 25 horizontais + 10 diagonais + verticais de forma **estática**
- A reação nas linhas é um teste fixo (`map.py::reaction()` — "piercing + close back")
- Os mapas **desenhados à mão** em `magic/*.png` contêm o conhecimento humano (ângulos, zonas rosadas,
  níveis rotulados) que hoje só é usado via transcrição manual (`test_gann_map.py` REF_LEVELS)
- Não há aprendizado: o sistema nunca aprende com o que aconteceu no passado nas zonas

## O que este módulo faz

```
mapa desenhado (PNG / screenshot TradingView / MT5)
        │
        ▼  Fase 0 — Visão clássica (Hough/LSD, SEM alucinação)
   ZoneMap JSON {horizontais, diagonais, verticais, zonas}
        │
        ▼  Fase 1 — Walker barra-a-barra (no-look-ahead)
   features por zona×barra + labels REJECT/BREAK/NONE → dataset
        │
        ▼  Fase 2 — Modelo LightGBM (walk-forward)
   P(reação) por zona → scoreboard → re-treino periódico
        │
        ▼  Fase 3 — Ao vivo (MT5)
   POST /ai/score → IAIDecisionLayer → risk → ExecuteLeg
        │
        ▼  Fase 4 — Leitura ao vivo da web (opcional)
   Playwright screenshot TradingView/Exness → Fase 0 → score
```

## Decisões arquiteturais (detalhes em `DECISIONS.md`)

1. **Visão clássica determinística** (OpenCV Hough/LSD), nunca modelo generativo — **zero alucinação**
2. **Gate anti-alucinação**: linhas precisam bater nos `REF_LEVELS` (26 níveis ground truth)
3. **Ver na web / agir no MT5**: Playwright só lê; ordens saem pelo EA Quan5 com risk management
4. **Walker + features = 1º entregável**: validar pipeline antes de treinar modelo ou ir ao vivo

## Índice de documentos

| Documento | Conteúdo |
|---|---|
| [`PLAN-MASTER.md`](PLAN-MASTER.md) | Roadmap Fase 0→4, marcos, critérios de "pronto" |
| [`DECISIONS.md`](DECISIONS.md) | Log de decisões e racional |
| [`INSTALLS.md`](INSTALLS.md) | Instalações por fase |
| [`fase0-zone-extractor.md`](fase0-zone-extractor.md) | Extração de zonas por visão |
| [`fase1-walker-features.md`](fase1-walker-features.md) | Walker + features + dataset |
| [`fase2-model.md`](fase2-model.md) | Modelo + walk-forward + scoreboard |
| [`fase3-live-mt5.md`](fase3-live-mt5.md) | Integração ao vivo MT5 |
| [`fase4-web-vision.md`](fase4-web-vision.md) | Leitura ao vivo TradingView/Exness |
| [`architecture/integration-points.md`](architecture/integration-points.md) | Pontos de integração reais (file:line) |
| [`architecture/data-contracts.md`](architecture/data-contracts.md) | Contratos: ZoneMap, features, API |

## Relação com o código existente

- **Não substitui** o `GannMap.mqh` — o grid automático passa a ser *candidato* que o mapa humano corrige
- **Substitui** o `reaction()` estático e o `confluence` por P(reação) treinada
- **Pluga-se** no `IAIDecisionLayer` que já existe como stub (`AIDecisionStub.mqh`)
- **Convenção obrigatória**: Python = fonte de verdade testável, MQL5 = port formula-a-formula
  (padrão já estabelecido em todo o repo — ver `MT5_Robot_Architecture.md`)

## Estado atual

- [x] Ideia definida e decisões tomadas (ver `DECISIONS.md`)
- [x] Fase 0 — extrator de zonas
- [x] Fase 1 — walker + features
- [x] Fase 2 — modelo (gate v2 PASS + scoreboard + re-treino)
- [ ] Fase 3 — ao vivo MT5 (código pronto; faltam validação em demo e
  compilação MetaEditor)
- [ ] Fase 4 — leitura web

**Fases 0-2 concluídas e Fase 3 implementada.** Os critérios ainda pendentes
estão marcados em `PLAN-MASTER.md`; suíte `VisionMap/python/tests/`: 60 passed.
