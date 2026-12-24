# Touch audit — aula XUUSD H1 (Fase 4)

Data: 2026-12-18 · Stream B (Fortuna) · Entrega em `VisionMap/study/diagonais/`.

## Escopo

Catálogo toque-a-toque nas diagonais do zonemap da aula, sem alterar código
de `VisionMap/python` (stream A) e sem mexer em `dica.txt`.

- Imagem: `1. XUUSD h1 - O melhor exemplo e aula para se treinar e mostar o quanto lucrativa is .png`
- Zonemap: `VisionMap/python/zones/zonemap_xuusd_aula.json` (13/13 refs, passed)
- Dataset: `VisionMap/python/datasets/aula_xuusd/zone_dataset_20261218.csv` (4353 linhas, 08–25 nov)
- M15/H1: `dataset/XAUUSD_M15.csv`, `dataset/XAUUSD_H1.csv`
- Ferramenta: `touch_audit_aula.py` (somente leitura dos módulos VisionMap)

## Como reproduzir

```powershell
& 'PythonAI\.venv\Scripts\python.exe' -m VisionMap.python.zone_walker `
  --zonemap 'VisionMap\python\zones\zonemap_xuusd_aula.json' `
  --m15 'dataset\XAUUSD_M15.csv' --h1 'dataset\XAUUSD_H1.csv' `
  --since 2026-10-20 --out 'VisionMap\python\datasets\aula_xuusd'

& 'PythonAI\.venv\Scripts\python.exe' `
  'VisionMap\study\diagonais\touch_audit_aula.py'
```

## Resultado medido

| Métrica | Valor |
|---|---|
| Eventos de toque (todas as linhas) | 301 |
| Toques em diagonais | 124 |
| Toques em horizontais | 177 |
| Diagonais REJECT / BREAK / NONE | 83 / 30 / 11 |
| Taxa de reação (REJECT+BREAK) | 91,1% |
| Toques só com pavio (`wick_only`) | 68,5% |
| Latência mediana REJECT / BREAK | 2 / 3 barras M15 |
| Afastamento mediano REJECT / BREAK | 4,56 / 5,23 ATR |
| D4 / D6 / D1 (mais tocadas) | 37 / 23 / 13 |
| REJECT no 1.º toque vs repetido | 70,0% vs 66,7% |

Leitura: a diagonal da aula **reage** na maioria dos toques e a reação é
rápida (2–3 barras). A dominância de `wick_only` (68,5%) é a assinatura da
**manipulação por pavio** que a imagem mostra: o preço visita a linha, não
fecha nela e volta. A diferença 1.º vs repetido (70% vs 66,7%) é pequena —
**não** justifica concluir "exaustão de toques" sem mais amostras.

## Artefatos

- `touch_catalog.csv` — 301 eventos, um por toque (edge de subida, dedup de barras consecutivas)
- `touch_summary.json` — métricas acima
- `audit_sample_20.csv` — 20 toques em diagonais com coordenadas x/y na imagem
- `touch_overlay.svg` — círculos verdes (REJECT), vermelhos (BREAK), amarelos (NONE)

## Limitações / bloqueios

- Overlay usa o fit de tempo da Fase 2 (resíduo até ±22h no meio da janela);
  pontas 09 e 25 nov são confiáveis, meio da janela é aproximado.
- Auditoria visual (≥20 toques conferidos à mão) **pendente**: este modelo não
  lê imagens. Abrir `touch_overlay.svg` + `audit_sample_20.csv` na frente do PNG
  e marcar cada amostra como confere / não confere.
- EURUSD ainda sem aula própria — próxima entrega de imagens em `magic/fortuna/`
  com o padrão `<aaaammdd>_<símbolo>_<o que mostra>.png`.
- Features novas (`touch_streak`, `wick_reject_ratio`, `false_break_count`)
  continuam **propostas**: só entram com teste no-lookahead e mudança de contrato
  pela stream A.

## Próximo passo

1. Fortuna conferir visualmente as 20 amostras e devolver o veredito.
2. Com a auditoria fechada, coordenar com o CEO a Fase 5 (merge + retreino);
   gates estatístico/econômico e `DECISIONS.md` são da stream A.
