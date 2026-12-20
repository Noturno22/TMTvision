# HANDOFF — Overlay do histórico de entradas (PNG nas diagonais)

> Salvo em 2026-12-20 (sessão interrompida pelo usuário: "salve e pare").
> Continuar em outro chat. **NADA COMMITADO** (pedido pendente).

## Pedido do usuário

> "os testes de resultado devem mostrar o histórico de entrada em toque e
> rejeições em diagonais em PNG, para podermos saber se realmente está
> acertando nas entradas em diagonais"

## O que já está FEITO (código pronto, suíte verde)

1. **Módulo novo `VisionMap/python/trade_overlay.py`** (não commitado):
   - `render_trades_overlay(zm, img, trades, fit=, kinds=, title=)` — copia
     da imagem do mapa marcando cada ENTRADA do backtest:
     - **triângulo** na entrada (p/cima = BUY, p/baixo = SELL);
     - **cor** = resultado líquido: verde `r_net>0`, vermelho `<0`, cinza 0;
     - **preenchido = diagonal**, vazado = horizontal;
     - **linha fina** da entrada até a saída (mesma cor);
     - rótulo `<zona>` só quando ≤ 40 trades (`LABEL_MAX_TRADES`);
     - legenda 2 linhas: `entradas/win/loss/netR` + **win-rate por tipo de
       zona** (`diagonal=N win=X% ... | horizontal=...`) — é o número que
       responde "está acertando nas entradas em diagonais?".
   - `write_trades_overlay(...)` — grava o PNG (mesmo tratamento de arquivo
     travado do `touch_audit.write_overlay` → `<stem>_NOVO.png` no Windows).
   - `legend_lines()` / `kind_stats()` / `trade_color()` — funções puras
     (testáveis sem cv2).
   - Espaçamento reaproveitado do `touch_audit`: `touch_point` (x por
     `fit_x_by_bar`/índice de barra, y por `price_scale`; fallback de
     relógio só com `timestamp` preenchido).

2. **`VisionMap/python/backtest_compare.py`** (editado, não commitado):
   - `Trade` ganhou `entry_time` / `exit_time` (ISO da barra, preenchidos
     no `simulate._close`) — suporte ao fallback de relógio do overlay.
   - Função `write_entry_overlays(zm, results, m15_index, out_dir, stem=,
     kinds=)` — 1 PNG por modo com trades; fit via `map_calibration` +
     `fit_x_by_bar`; `kinds = {zone_id: kind}` de `source.line_groups()`.
   - `main()`: flag **`--no-overlay`** (default = grava); gera os PNGs em
     **`VisionMap/output/overlays/<report_stem>__<modo>.png`** antes do
     relatório, joga os caminhos em `meta["overlays"]` e imprime
     `overlay: <path>` no stderr. Overlay **nunca derruba o backtest**
     (try/except → `overlay pulado:`).
   - `render_report()`: seção nova **"## Historico de entradas (PNG)"** com
     a lista dos PNGs gerados.

3. **Suíte VisionMap: 345 passed** (130s) — rodada COM as alterações,
   verde. Nenhum teste novo escrito ainda para `trade_overlay`.

## O que NÃO foi feito (próximos passos exatos)

1. **Gerar os PNGs de verdade** (TREINO já anunciado no dica.txt, backtest
   NÃO chegou a rodar — nenhum teste pesado em andamento):
   ```powershell
   cd <Quan5>
   .\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.backtest_compare `
     --since 2025-12-15 --spread 0.20 --report VisionMap\output\escala\bt_overlay.md
   ```
   (defaults atuais D36/D38: gates `ma_cross,ltf`, exit `hmin/p50`.)
   Esperado: `VisionMap/output/overlays/bt_overlay__B_heuristica.png` (+A,
   +B_teto_oracle, +C se ligado). **Conferir a imagem** (critério do
   usuário: triângulos em cima das diagonais + win-rate da legenda).
2. **Testes novos** (§4.4 do AGENTS — behavior novo exige teste):
   `VisionMap/python/tests/test_trade_overlay.py` — positivo: marcador na
   posição do `fit` com cor win; negativo: fit fora do ROI → só legenda;
   cheio vs vazado por `kinds`; `legend_lines` com contagens;
   `Trade.entry_time/exit_time` preenchidos pelo `simulate`.
3. **Re-rodar a suíte** (verde) e **commit só com pedido do usuário**
   (stage exato: `VisionMap/python/trade_overlay.py`,
   `VisionMap/python/backtest_compare.py`, teste novo, este handoff,
   dica.txt, README CEO).

## Estado do git (ao salvar)

- sync pull/push OK no início da sessão (up to date).
- **Sujo meu, NÃO commitado:** `VisionMap/python/trade_overlay.py` (novo),
  `VisionMap/python/backtest_compare.py`, este handoff, dica.txt,
  `Colaboradores/CEO/README.md`, `Docs/status/ANALISE-INCLINACAO-PERNAS-20261220.md`
  (untracked, sessão anterior), `VisionMap/mapnew/` (untracked, alheio? —
  não tocar).
- **Sujo alheio intacto:** `MQL5/**`, `Dashboard/**`, `magic/**`,
  `_tmp_patch7.py`, `Docs/status/HANDOFF-TESTES-AFINACOES-*`,
  `HANDOFF-FASE2-CALIBRACAO-*`, `HANDOFF-SCALEOUT-D38-*`.
- Último commit remoto: `817b52e [VISIONMAP] D40: scale-out 50/50...`.

## Decisões de design (para não reescrever)

1. Overlay é **por modo** (A/B-oracle/B-heur/C), não um só — cada modo
   tem população de trades diferente.
2. Destino = `VisionMap/output/overlays/` (gitignored) com nome
   `<stem do relatório>__<modo>.png` — não polui `Docs/status/`.
3. Cor = **resultado** (não direção): o usuário quer saber se "acerta",
   então win/loss é a leitura principal; direção está na forma do
   triângulo.
4. `kinds` vem de `source.line_groups()` (fonte do backtest), não do
   zonemap cru — respeita multi-zonemap com ids prefixados.
5. Overlay com `try/except` global: falha visual jamais invalida um
   backtest (padrão do repo: `overlay pulado:`).

## Progresso 2026-12-20 (sessão overlay retomada — "minha vez")

1. **Backtest rodou** (TREINO anunciado): 3 PNGs gerados em
   `VisionMap/output/overlays/` (`bt_overlay__{B_teto_oracle,
   B_heuristica,C_modelo}.png`) + relatório `output/escala/bt_overlay.md`.
   B-heuristica = 133 trades, WR 39.85%, net +41.50R.
2. **BUG encontrado na 1ª geração:** o aviso
   `fit x por bar_index INDISPONIVEL -> fallback de relogio` apareceu —
   a 2ª âncora `(1245, 2026-12-21)` de `TIME_ANCHORS` fica FORA do
   índice M15 (dataset fecha 2026-12-15 04:45) → `fit_x_by_bar` descartava
   e o marcador usava relógio wall-clock, deslocado até **~127px** no fim
   da janela (relógio previa fim dos dados em x=967; velas terminam em
   x=840).
3. **Medição (casamento envelope das velas da imagem × OHLC do dataset,
   janela 2026-11-25 → 2026-12-15 04:45):** eixo real `x = 0.653*bar − 2`
   (score **10.9px** vs **1.3px** do relógio; região estável
   a∈[0.652,0.655], b∈[−3,−1]; última coluna com vela = 840, fim dos
   dados previsto 839). Faixas rosa/futuro do mapa não afetam o fit
   (constrito pelas velas). Crops visuais (nov25/dez07/dez11/ult)
   confirmam marcador em cima da vela.
4. **Correção:** `VisionMap/python/ref_levels.py` — `TIME_ANCHORS`
   (default = mapa principal) = `[(-2.0, 2026-11-25T00:00), (839.0,
   2026-12-15T04:45)]` com a medição documentada no comentário. Blast
   radius: só mapas sem dispatch (principal + `<auto:*>`); âncoras antigas
   já eram desta janela e estavam erradas. `zonemap_ref.json` (time_scale
   velho) intocado — vira só fallback.
5. **PNGs regenerados** com fit de bar_index (sem aviso) e conferidos
   visualmente nos pontos extremos (nov25, dez07, dez11, ult).
6. **Teste novo `VisionMap/python/tests/test_trade_overlay.py`** (10):
   cores, kind_stats, legenda, marcador buy/sell cheio/vazado, fora do
   ROI, fallback de relógio + pula sem timestamp, gravação do PNG,
   **regressão das âncoras no índice M15 real**.
7. **Suíte VisionMap: 355 passed** (345 + 10). NADA COMMITADO —
   próximo: usuário confere os 3 PNGs → pede commit (stage:
   `VisionMap/python/{trade_overlay,backtest_compare,ref_levels}.py`,
   `tests/test_trade_overlay.py`, este handoff, dica.txt).
