# PLANO — VisionMap: "fazer tudo" — 2026-12-19

> Decisões travadas com o usuário (2026-12-19):
> - **Commits:** todos na ordem abaixo, suíte verde antes de cada um, sem push
>   (sync.ps1 faz pull+push automático ao final, se pedido).
> - **Gate de score da R1:** zona do sinal R1 → entrada **D35**.
> - **Lookahead do tester:** manter **opção B** (resolve estrito `open < bar_time`
>   — já aplicada no working tree).

## Fase 0 — Base verde
1. `.\sync.ps1` (pull) + `git status` (não tocar no sujo alheio).
2. Suíte baseline: `pytest VisionMap/python/tests -q` + `pytest PythonAI/tests -q`
   (última medida: 261 + 203).

## Fase 1 — Commits na ordem (pedido dado)
Stage exato por grupo; suíte verde antes de **cada** commit; nunca `git add -A`:

| # | Commit | Arquivos |
|---|---|---|
| 1 | `[VISIONMAP] payoff Fase 5: bigmap 16 refs + 12 zonemaps auto + walker 16 fontes + backtest modo C PASS` | `VisionMap/python/ref_levels.py`, `VisionMap/python/tests/test_zone_extractor.py`, `VisionMap/python/zones/zonemap_bigmap.json`, `VisionMap/python/zones/zonemap_big_view.json`, `VisionMap/python/zones/auto/`, `VisionMap/PLANO-TREINO-DIAGONAIS-AULA.md`, `Docs/status/BACKTEST-COMPARE-20261219.{md,json}` |
| 2 | `[VISIONMAP] audits dos dry-runs/rodadas reais do retrain (v3 não promovido)` | `VisionMap/python/artifacts/retrain_audit.jsonl`, `VisionMap/python/artifacts/weekly_retrain_audit.jsonl`, `VisionMap/python/artifacts/weekly_retrain_audit_c2bal.jsonl` |
| 3 | `[VISIONMAP] fix lookahead: resolve open<bar_time + contrato bar_time` | `VisionMap/python/live_features.py`, `VisionMap/python/tests/test_live_features.py`, `VisionMap/architecture/data-contracts.md` |
| 4 | `[VISIONMAP] D33 diagonal ativável + D34 estudo de pernas` | `VisionMap/DECISIONS.md` (D33/D34), `VisionMap/python/diag_confluence.py`, `VisionMap/python/diag_leg_study.py`, `VisionMap/python/signal_r1.py`, `VisionMap/python/backtest_compare.py`, `VisionMap/python/tests/test_signal_r1.py`, `Docs/status/HANDOFF-PARIDADE-R1-20261219.md` |
| 5 | `[VISIONMAP][API] proveniência tester→CSV separado, escrita em lote, guard por predição crua` | `VisionMap/python/scoreboard.py`, `VisionMap/python/schemas.py`, `VisionMap/python/tests/test_scoreboard_contract.py`, `VisionMap/python/tests/test_ai_route.py`, `PythonAI/api/app.py`, `PythonAI/api/routes/ai.py`, `PythonAI/api/score_bridge.py`, `PythonAI/tests/test_score_bridge.py`, `VisionMap/python/artifacts/zone_decisions.csv`, `VisionMap/python/artifacts/zone_decisions_tester.csv` |
| 6 | `[VISIONMAP] docs: README do CEO + handoffs` (por último) | `Colaboradores/CEO/README.md`, `dica.txt` |

- **Risco:** `test_signal_r1.py` mistura lookahead + D33 → se a suíte ficar
  vermelha entre os commits 3 e 4, funde 3+4 num só.
- **Antes do commit 3:** atualizar `HANDOFF-PARIDADE-R1-20261219.md` §4
  ("não corrigido" → **corrigido por B**) e a linha em `dica.txt`.
- **Fora (não commitar):** `magic/**`, `Dashboard/**`, `MQL5/**`
  (sizing/stops — pedir à parte com build-ea verde), `_tmp_patch7.py`,
  `VisionMap/mapnew/`.

## Fase 2 — WinError 5 (rápido)
- Retry 3×/50ms no `os.replace`: `VisionMap/python/resolve_outcomes.py:114` +
  `VisionMap/python/scoreboard.py` (mesmo padrão) — fix proposto em
  `Docs/status/HANDOFF-LACO-APRENDIZADO-20261219.md` §2.1.
- Teste: monkeypatch `os.replace` falhando 2× → sucesso na 3ª; suíte verde;
  commit `[VISIONMAP]`.

## Fase 3 — Gate de score = zona do sinal R1 (D35)
1. Releer **fim** do `VisionMap/DECISIONS.md` na hora → anexar **D35**
   (D33/D34 já no HEAD após Fase 1).
2. Código em `PythonAI/api/routes/ai.py`: usar `_live_signal`/`r1_signal`
   (já existe, ~linha 323) para escolher **a zona do sinal** no `approve`
   (hoje `decisions[0]` = zona errada, pass 1,2%); fallback =
   `global_approve` quando não há sinal. EA não muda (`zones:[]` continua).
3. Threshold: `min_score` do EA (0.80 já está no worktree de
   `MQL5/Config/RobotConfig.mqh` — commit MQL5 é outro pedido).
4. Testes: positivo (sinal → approve da zona R1), negativo (sem sinal →
   fallback); suíte verde; commit `[API]`.
5. **Aceite:** gate deixa de ser no-off — comprovação offline (654 sinais,
   pass@0.5 = 100% na zona R1).

## Fase 4 — Sweep conjunto `ma_cross ∧ ltf` (fase 2 dos gates)
1. Estender `VisionMap/python/sweep_gates.py`: `--gate ma_cross,ltf`
   (split por vírgula, `if "ltf" in gates` p/ `--m5`, nome do relatório
   com `_`) — hoje é single-gate (linha 163).
2. Teste AND em `tests/test_heur_gates.py` (subconjunto dos 2 isolados +
   negativo).
3. Rodar `python -m VisionMap.python.sweep_gates --gate ma_cross,ltf --spread 0.20`
   → `Docs/status/SWEEP-GATES-ma_cross_ltf-<data>.md` (mesmo harness =
   baseline no mesmo run). Avisar `TREINO:` em `dica.txt` se >10 min.
4. Registro em `Docs/status/HEUR-GATES-20261217.md` §próxima ação.
   **Se KEEP** → **D36** no `DECISIONS.md` + wiring:
   - backtest: default `--heur-gate ma_cross,ltf`;
   - **caminho vivo:** portar gates p/ `signal_r1.py::heuristic_signal_at`
     + contextos incrementais + atualizar teste de paridade (senão vivo
     dessincroniza) → commit `[VISIONMAP]`.

## Fase 5 — Fechamentos menores
- **Fase D:** validar quality do bigmap (`line_quality`/`support_px` +
  conferência **visual** do overlay — usuário olha a imagem); marcar STATUS
  no `VisionMap/PLAN-LACO-APRENDIZADO.md` (time_range já OK:
  2022-09→2029-04; D1 já executado pela payoff).
- **Regressão v3:** investigar acc −2,14pp vs F1 +3,77pp (ruído de fold ×
  regressão real) → registro em `dica.txt`/handoff.
- Atualizar `Docs/status/HANDOFF-VALIDACAO-R1-20261218.md` §6/§7 (stale —
  os 4 testes e os 3 commits **já existem**).

## Marcos que dependem do usuário (fora do alcance da sessão)
1. **Run A/B pela GUI** (`$env:TEMP\opencode\runA_score0.ini` /
   `runB_boom.ini` prontos) — fazer **depois** da Fase 3 (gate muda o
   comportamento) e com ex5 novo conferindo lotes 1,5%/DD/zero
   `Invalid stops`.
2. **4.3 auditoria humana** (≥20 toques vs `touch_overlay.png`).
3. **REF big view** 18/26 (fit de preço/âncoras daquele mapa).
4. Fase 3 demo (1 semana) e Fase 4 web — lotes separados, não nesta leva.

---

**Ordem final:** Fase 0 → 1 (6 commits) → 2 (WinError) → 3 (D35) →
4 (sweep+D36+wiring) → 5. Runs de GUI e auditoria manual ficam com o usuário.
