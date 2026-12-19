# HANDOFF — Diagonais R1 (D33/D34) + overlay de toques/pernas — 2026-12-19

> Stream A (CEO/opencode, sessão `ses_f4ad1eb8effer7aqwdJ6S1RLSj`).
> Sessão salva em 2026-12-19 18:53 para continuar em outro chat («minha vez»).
> `.\sync.ps1` executado ao retomar: `Already up to date.` / `Everything up-to-date`.
> **NADA commitado nesta sessão.**

## 1. O que foi feito

### R1 / confluência de diagonais (D33)
- `VisionMap/python/signal_r1.py` e `VisionMap/python/backtest_compare.py`:
  - horizontal mantém toque recente obrigatório;
  - diagonal **não é descartada** por falta de toque recente — entra por proximidade (`<=HEUR_MAX_DIST_ATR`) + reação;
  - ranking passa a usar `conf` (`touch_count_200` + bônus de toque recente + `20*conf_score`);
  - paridade live/offline preservada.
- `VisionMap/DECISIONS.md`: D33 registrada (próximo número livre: **D35**).

### Confluências e estudo causal (D34)
- Novo `VisionMap/python/diag_confluence.py`: RSI14, FVD20 (proxy via tick volume), POC em 200 barras/30 bins (distância em ATR) e sweep de swing fractal 2-2; `confluence_score` 0..4.
- Novo `VisionMap/python/diag_leg_study.py`: MFE/MAE/retorno em ATR nas N barras após a âncora, separando REJECT/BREAK e segmentando por `conf_score`.
- Comando executado:
  `.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.diag_leg_study --zonemap "VisionMap/python/zones/zonemap_xuusd_aula.json" --m15 "dataset/XAUUSD_M15.csv" --since 2026-10-20 --out "C:/Users/Noturno/AppData/Local/Temp/opencode/diag_leg_study.csv"`
  → 38 linhas.
- Resultado (38 episódios, janela 40): REJECT sell conf>=1 MFE 5.16 ATR / ret +3.39 (conf=0 MFE 1.05 / +0.86); REJECT buy conf=2 MFE 3.54 / +0.99 (conf=0 ret -8.85); BREAK sell conf=1 MFE 9.30 / +8.69. Conclusão: manter confluência como prioridade, não gate duro, até amostra maior.

### Testes
- Novos em `VisionMap/python/tests/test_signal_r1.py`:
  - `test_diagonal_activates_without_recent_touch`
  - `test_horizontal_requires_recent_touch`
- Suíte: `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q` → **263 passed in 67.03s**.

## 2. Overlay PNG — diagnóstico em andamento (sem código alterado)

- O usuário pediu PNG com toques/pernas e apontou marcadores fantasmas em `VisionMap/output/aula/touch_overlay_error.png` (fora das velas).
- Este modelo **não consegue visualizar PNG** (`The current model does not support image input.`); análise foi numérica/código.
- Causa provável: `VisionMap/python/touch_audit.py::touch_xy` usa `time_scale.start/end` do zonemap, que é fit linear de relógio de parede (`fit_time_scale`, resíduo conhecido ±22h no meio da janela). O eixo real da imagem é aproximadamente linear em **índice de barra M15**, não em relógio.
- Diff x (âncora piecewise − fit linear) nos 38 toques: de **−35 px** (23/11) a **+58 px** (19–20/11, fim de semana/gap) — suficiente para cair onde não há vela.
- Fit usando `TIME_ANCHORS_XUUSD_AULA` + índice M15 (10 âncoras, resíduo máx 0.73 px):
  - global: `x = 0.977895712 * bar_index − 30216.5395`
  - com `--since 2026-10-20`: `x = 0.977895712 * bar_index − 1207.26324`
- Corrigir `touch_xy`/`render_touch_overlay` para aceitar `bar_index` (ou reconstruir o índice) e usar esse mapeamento; manter `y=(price−b)/a`. Validar que nenhum marcador cai fora da faixa de velas.
- Arquivos: base `magic\diagonais\1. XUUSD h1 - O melhor exemplo e aula para se treinar e mostar o quanto lucrativa is .png`; overlay antigo `VisionMap/output/aula/touch_overlay_error.png`; catálogo `VisionMap/output/aula/touch_catalog.csv` (38 linhas).

## 3. Próximos passos exatos

1. Rodar `.\sync.ps1` no início.
2. Implementar mapeamento x por `bar_index` no overlay, com teste positivo (marcador dentro da vela) e negativo (fora do range não desenha).
3. Gerar novo PNG (ex.: `VisionMap/output/aula/diag_leg_overlay.png`) e conferir contagens contra `touch_catalog.csv`.
4. Corrigir acentos/`?` corrompidos em `VisionMap/DECISIONS.md` D33/D34 antes de qualquer commit.
5. Só depois decidir promoção do D33/D34 para baseline (backtest_compare/sweep), com `DECISIONS.md` **reler o FIM** (D35+).
6. Commit só mediante pedido do usuário; suíte verde antes.

## 4. Git / sujeira alheia

- Arquivos desta sessão: `VisionMap/python/signal_r1.py`, `VisionMap/python/backtest_compare.py`, `VisionMap/python/diag_confluence.py` (novo), `VisionMap/python/diag_leg_study.py` (novo), `VisionMap/python/tests/test_signal_r1.py`, `VisionMap/DECISIONS.md`, `dica.txt`, este handoff, `Colaboradores/CEO/README.md`.
- Working tree tem mudanças de outras sessões/streams (`MQL5/**`, `Dashboard/**`, `PythonAI/api/**`, `scoreboard.py`, `magic/**`, `VisionMap/mapnew/**`, etc.) — **não mexer, não commitar, não reverter**.
- Nenhum commit/push feito por esta sessão.
