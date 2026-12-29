# Tradingview — captura do grafico Exness para estudo

Acesso simples/frequente ao grafico desenhado (Exness webtrading, TradingView
embutido) via Chrome CDP. Tudo que este estudo gerar fica **nesta pasta**.

## Uso (1 linha)

```powershell
cd VisionMap\study\Tradingview
.\tv.ps1              # captura completa com timestamp
.\tv.ps1 -Tag aula1   # com etiqueta: tv_<data>_<hora>_aula1_*
```

Saida (mesma pasta, por run):

| Arquivo | Conteudo |
|---|---|
| `tv_*_full.png` | print da janela inteira |
| `tv_*_chart.png` | so a area do grafico (iframe TV) |
| `tv_*_page.txt` | texto da pagina (OHLC, symbolo, bid/ask) |
| `tv_*_drawings.json` | **coordenadas exatas de todos os desenhos** (points: index/price/time_utc, cor, estilo) |
| `tv_*_state.json` | storage state (cookies) p/ reuso headless |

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
- `drawings.json`: `index` = barra (2h no grafico atual), `price` = nivel,
  `time_utc` = epoch convertido. As 3 verticais do X (bars 199/997/1795) e
  os niveis 4700.61/4062.03/3427.50 sao a grade de referencia do estudo.
- Commit dos artefatos so com `PEDIDO:` (AGENTS.md 3); stage seletivo.
