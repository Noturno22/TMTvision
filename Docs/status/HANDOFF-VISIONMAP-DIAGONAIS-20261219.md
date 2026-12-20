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

## 2. Overlay PNG — x por `bar_index` CORRIGIDO (2026-12-19, sessão «minha vez»)

- Causa confirmada: `touch_xy` usava o fit linear de **relógio de parede** do
  `time_scale` do zonemap. Contra as 10 âncoras de data medidas à mão
  (`TIME_ANCHORS_XUUSD_AULA`), o fit de relógio erra até **60,8 px** (rms
  31,1 px ≈ 15 velas H1) — o eixo da imagem é **linear em índice de barra**
  (fds vira barra, não horas vazias).
- Correção em `VisionMap/python/touch_audit.py`:
  - `fit_x_by_bar(anchors, m15_index)` → `XFit(slope, intercept, max_resid,
    n_anchors)`: cada âncora vira posição **fracionária** no índice M15
    (`_bar_position` — busca no índice, nunca `Δt/15min`, p/ não mentir no
    fim de semana; tz normalizado sem converter, convenção `_naive_ts`);
  - `touch_xy(bar_index, price, zm, fit)` = `x = slope*i + intercept`,
    `y = (price−b)/a` **inalterado**; `touch_xy_time` fica só como fallback
    (aviso em `main` quando o fit não existe);
  - `touch_point(r, zm, fit, w, h)` centraliza o cálculo e **não desenha
    fora do ROI** do zonemap (margens de preço/tempo); legenda passa a
    `toques=<desenhados>/<total>`; `main` imprime `N/M marcadores dentro do
    ROI` e os coeficientes do fit.
- Fit real (`--since 2026-10-20`,10 âncoras): **`x = 0.977895712 * bar_index
  − 1207.26324`, resíduo máx 0,73 px** (idêntico ao diagnóstico anterior).
- PNG novo gerado: `VisionMap/output/aula/touch_overlay.png` (1191×576,
  38/38 no ROI); o antigo ficou em `$env:TEMP\opencode\touch_overlay_old.png`
  (cópia de `touch_overlay_error.png`).
- **Validação numérica** (scripts em `C:\Users\Noturno\AppData\Local\Temp\opencode\`):
  1. resíduo vs10 âncoras: **novo ≤0,73 px** vs **antigo ≤60,8 px**;
  2.38/38 marcadores dentro do ROI (x novo −32..+85 px do antigo, med
     +28 px ≈ 7 velas H1);
  3. y do marcador dentro da banda high/low da barra: **38/38**;
  4. pixels de vela sob o marcador (x±1, y±1): **38/38**;
  5. vela desenhada cobre a banda high/low da barra (x±2, +5 px): **37/38
     vs 20/38 do antigo** — a única falha é divergência imagem×CSV no `high`
     da barra 1416 (11-10 09:00, alto4113 vs vela desenhada ~4098); o
     marcador (y=37,2) está coberto pela vela;
  6. contagens: catálogo **BUY17 / SELL14 / NONE7 = 38** linhas (legenda do
     PNG sai das mesmas linhas).
- Modelo segue **sem visão de imagem** — confirmação visual do PNG é com o
  usuário (auditoria 4.3).

## 3. Próximos passos exatos

1. ~~Rodar `.\sync.ps1` no início~~ **feito** (pull `Already up to date`;
   push devolveu `HTTP 408` uma vez — repetir no próximo sync).
2. ~~Implementar mapeamento x por `bar_index` no overlay, com teste pos/neg~~
   **feito**: `fit_x_by_bar`/`touch_xy`/`touch_point` + 6 testes novos em
   `test_touch_audit.py` (fit exato, âncora fora do índice, x por bar_index,
   ROI, marcador desenhado na posição, fit fora da imagem não desenha).
3. ~~Gerar novo PNG e conferir contra `touch_catalog.csv`~~ **feito**
   (`VisionMap/output/aula/touch_overlay.png`, validação §2 — 38/38).
4. ~~Conferência visual do PNG pelo usuário~~ **OK («png ficou perfeito»,
   2026-12-19)** — direção nova registrada em
   `Docs/status/ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md` (toques em
   qualquer gráfico, inclusive TradingView; aprender "até onde vai" p/
   entrada; próximo passo = escala de episódios n=38 → milhares).
5. Corrigir acentos/`?` corrompidos em `VisionMap/DECISIONS.md` D33/D34
   antes de qualquer commit (usar Edit/UTF8 — `Set-Content` do PS5.1 já
   corrompeu o arquivo, ver `dica.txt`).
6. Só depois decidir promoção do D33/D34 para baseline
   (backtest_compare/sweep), com `DECISIONS.md` **reler o FIM** — D35 já
   foi usado (gate de score), próximo número **D36+**.
7. Commit só mediante pedido do usuário; suíte verde antes.

## 4. Git / sujeira alheia

- Arquivos desta sessão (overlay): `VisionMap/python/touch_audit.py`,
  `VisionMap/python/tests/test_touch_audit.py`,
  `VisionMap/output/aula/touch_overlay.png` (+ `touch_catalog.csv`
  regenerado, idêntico), `VisionMap/output/aula/touch_overlay_error.png`
  (intocado), este handoff, `dica.txt`, `Colaboradores/CEO/README.md`.
- Sessão anterior (D33/D34, ainda não commitada): `signal_r1.py`,
  `backtest_compare.py`, `diag_confluence.py`, `diag_leg_study.py`,
  `DECISIONS.md`, testes de `test_signal_r1.py`.
- Working tree tem mudanças de outras sessões/streams (`MQL5/**`,
  `Dashboard/**`, `PythonAI/api/**`, `sweep_gates.py`,
  `test_heur_gates.py`, `test_ai_route.py`, `scoreboard.py`, `magic/**`,
  `VisionMap/mapnew/**`, `_tmp_patch7.py`, etc.) — **não mexer, não
  commitar, não reverter**.
- Suíte VisionMap na sessão do overlay: **275 passed + 1 failed**
  (`test_apply_gates_combined_and_is_intersection` — WIP alheio em
  `sweep_gates.py`/`test_heur_gates.py`, não relacionado ao overlay);
  `test_touch_audit.py` **13 passed**.
- Nenhum commit/push feito por esta sessão.
