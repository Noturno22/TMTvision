# Tradingview — captura do grafico Exness para estudo

Acesso simples/frequente ao grafico desenhado (Exness webtrading, TradingView
embutido) via Chrome CDP. Tudo que este estudo gerar fica **nesta pasta**.

## Uso (1 linha)

```powershell
cd VisionMap\study\Tradingview
.\tv.ps1              # captura completa com timestamp (na aba visivel)
.\tv.ps1 -Tag aula1   # com etiqueta: tv_<data>_<hora>_aula1_*

# Para magic/tv_mapas (1 subpasta por mapa — fluxo decidido com usuario 2026-12-29):
# clique na aba do mapa no Chrome CDP e rode (da raiz do repo):
.\VisionMap\study\Tradingview\tv.ps1 -Tag bigmap -OutDir magic\tv_mapas\bigmap
# ou sem subpasta (o conversor tambem agrupa por -Tag):
.\VisionMap\study\Tradingview\tv.ps1 -Tag bigmap -OutDir magic\tv_mapas
```

Parametros novos (2026-12-29 — **editados e com sintaxe validada (`node --check` / Parser PS), AINDA NAO rodados ao vivo**):

- `-OutDir <pasta>`: pasta de destino dos 5 arquivos (relativa ao cwd ou absoluta; criada se nao existir). Default = pasta do script (compativel).
- `-PageMatch <trecho>`: captura somente aba aberta cuja URL contenha o trecho (Exness/TradingView). Se nao achar, **nao abre/navega aba nenhuma** e sai com **exit 6**. Sem `-PageMatch`, escolhe a aba Exness/TradingView **visivel** (focada pelo usuario); se nenhuma visivel, a 1a.

Saida (em `-OutDir`, por run):

| Arquivo | Conteudo |
|---|---|
| `tv_*_full.png` | print da janela inteira |
| `tv_*_chart.png` | so a area do grafico (iframe TV; limitado ao viewport) |
| `tv_*_page.txt` | texto da pagina (OHLC, symbolo, bid/ask) |
| `tv_*_drawings.json` | **coordenadas exatas de todos os desenhos** (`points`: `index`/`price`/`time_utc`, `color`, `linewidth`, `linestyle`, `visible`, `tool`, `id`; `LineToolText` tambem traz `text`) + **`bars` (`[{index, time_utc}]` = indice do model TV -> abertura da barra)** + `bar_time_source` (de qual API interna saiu) + **`series_style`** (`style` + `upColor`/`downColor`/`border*`/`wick*`/`draw*` do `candleStyle` ativo — o conversor pinta as velas iguais ao TV; capturas antigas sem o campo caem no fallback verde/vermelho) + `captured_page_url` |
| `tv_*_state.json` | storage state (cookies) p/ reuso headless |

## Proxima etapa planejada (handoff STOP 2026-12-29)

Conversor `VisionMap/python/tv_drawings_to_zonemap.py` (a criar) lendo `magic/tv_mapas/`
e gerando, por mapa: zonemap `visionmap.zonemap.v1` (linear em indice de barra, sem
OCR/`ref_levels.py`), `touch_catalog.csv` (`iter_touches`), **1 PNG por zona
em `zones/zone_<id>.png` (1366x641, sem `overview.png`/`pages/` — decisão
D57)** + `meta.json`. **Velas do render agregadas ao `interval` do TV**
(120min = 8 M15 por vela; `meta.candle_interval`/`candle_factor`, §17 do
handoff) — mesma contagem de velas do grafico ao vivo; toques/linhas
continuam no espaco M15.
Especificacao completa, estado exato e proximos passos:
`Docs/status/HANDOFF-TV-MAPAS-20261229.md`.

## Como funciona

1. `tv.ps1` checa a porta **9222** (CDP). Se fechada, abre um Chrome com
   perfil proprio em `%LOCALAPPDATA%\Quan5TV\cdp_profile` (no 1o uso migra o
   perfil logado do `%TEMP%\opencode\cdp_profile` — login persistente).
2. Conecta com Playwright `connectOverCDP` **sem reload** (nao perde o
   grafico aberto), espera o frame `blob:` do TradingView (canvas + texto).
3. `tv.js` grava os 5 arquivos acima e desconecta (nao fecha o Chrome).

## Regras / notas

- Chrome 136+ **bloqueia** `--remote-debugging-port` no perfil padrao — por
  isso o perfil proprio (por isso o perfil proprio (nao anexar no navegador normal).
- Login so 1x (depois persiste). Se pedir login: faca na janela e rode
  `.\tv.ps1` de novo.
- Playwright global: `npm i -g playwright` (ja instalado nesta maquina).
- `drawings.json`: `points[].index` = indice da barra no model TV (muda se
  carregar mais historico: 199/997/1795 num run vs 1259/2057/2855 em outro,
  espacamento 798 mantido), `price` = nivel, `time_utc` = epoch convertido
  (pode vir arredondado quando `point.interval` != `interval` do grafico, ex.
  `"1D"` -> 00:00Z em vez da barra 2h das 01:00Z). Por isso o consumidor deve
  mapear `point.index` via `bars` (indice -> `time_utc` da serie principal) e
  alinhar os horarios ao CSV (offset de fuso por casamento de timestamps).
  As 3 verticais do X e os niveis 4700.61/4062.03/3427.50 sao a grade do estudo.
- Commit dos artefatos so com `PEDIDO:` (AGENTS.md 3); stage seletivo.
