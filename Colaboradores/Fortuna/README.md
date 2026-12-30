# Fortuna — Dev B (sessão gates · MQL5 pausada)

- **Papel:** Dev B (stream MQL5 **pausada** + gates/treino VisionMap, §1.1 do `AGENTS.md`)
- **Sessão:** opencode / chat do usuário (Fortuna)
- **Stream:** `MQL5/`, `i.md`, `i.txt`, `build*.ps1`, `magic/**` (pausados) + gates/treino VisionMap
- **Desde:** 2026-12-18
- **Status:** ativo nos gates/treino; **MT5 proibido por padrão** — não editar `MQL5/**`, não compilar com MetaEditor, não rodar tester (exceção pontual 2026-12-19: tester MT5 rodado a pedido do usuário e concluído)

## Última atividade
- 2026-12-30: **Frente paralela OBRIGATÓRIA designada pelo usuário** (AGENTS.md §1.1 + `TREINO:` em `dica.txt`): sessão B não fica ociosa esperando `TREINO:` pontual — obrigação contínua de **gates + treino VisionMap XAUUSD/EURUSD** em paralelo ao trabalho do usuário (hoje TV MAPAS / conversor `tv_drawings_to_zonemap.py`), **sem colidir**. Obrigatoriedade é de tema/responsabilidade, não posse exclusiva (A/B abertas a todos, §1). Frente 1 (gates): `rsi_div` @age=48 G2/G3 OOS + combo `ma_cross,ltf,rsi_div`, frescor K do `ma_cross`, revisão de `HEUR-GATES-20261217.md`/D24–D29/`SWEEP-GATES-*` e proposta de afinação (sem tocar `DECISIONS.md` D57 nem `DEFAULT_HEUR_GATES` sem gate). Frente 2 (treino): imagens de reações dentro do mapa em XAUUSD e EURUSD em `magic/fortuna/` (hoje só README; EURUSD sem imagem-aula), catalogação em `VisionMap/study/**`/`dataset/**`. Antes de editar: anunciar `STREAM B (Fortuna)` em `dica.txt`; sweeps >10 min avisar antes (§7.1); **não tocar** TV MAPAS/`d55_*`/`DECISIONS.md`/`*_state.json`/`MQL5/**` (pausada)/API :8000/`Dashboard/**`/`Config/**`; sem commit/push sem pedido.
- 2026-12-22: **Stops Guard validado no tester headless + MARCO baseline ouro**
  (`Docs/status/HANDOFF-STOPS-GUARD-20261222.md`): GUI PID 20776 fechada, API
  reerguida, Run A repetido floor=0 vs 7 (160 inputs espelho, XAUUSDc M15
  01–18/12, dep 1000 lev 1:1000). **floor=0 (default) = `invalid_stops=0`,
  152 trades, WR 44.7%, PF 1.39, +156.53 USD, maxDD 62.42, 10m17s** — marco a
  bater; floor=7 = 0 stops mas +100.70 (137 REJECT, net −36%) → **não
  promover**. Broker real: point=0.001, digits=3, spread=0.200,
  stops/freezes_level=0 → piso 7 USD = 7000 points. Build
  `DC5A94E8FF7BFCA5` 0 errors/0 warnings; PNGs `runA_floor{0,7}_20261222.png`.
  Próximo: afinar (grade fina do piso 1–6, `InpAIScoreMin`, saída) para chegar
  até **+200 no mesmo teste** mantendo `invalid_stops=0`, sem OOS ainda.
- 2026-12-20: **Passo 2 das diagonais CONCLUÍDO** (handoff `Docs/status/HANDOFF-VISIONMAP-DIAGONAIS-PASSO2-20261220.md`, §6 itens 1–9 marcados) — `ref_levels.py` gravado (REF_LEVELS/ROI/TIME_ANCHORS M5/M15/M30, needle M15 antes do M5), 3 testes novos + fix da janela de `test_render_overlay_label_offset`, suíte 305 passed, CLI 3/3 rate=1.0 passed=True, `test_fit.py` re-rodado OK, zonemaps `zonemap_diagonais_m{5,15,30}.json` + touch_audit (13/16/17 toques).
- 2026-12-20: **Parte 2** — `Docs/status/ANALISE-BANCA-100USD-20261219.md` (N0–N3 = marcos de patrimônio; sizing por saldo, gargalo de margem, regras propostas). Só análise.
- 2026-12-18: sync com `origin/TMTvision` (HEAD `86d1ea0`, upstream configurado); `build-ea.ps1` corrigido (aspas em `/compile:` e `/log:`); build com log novo: 0 errors, 0 warnings, `.ex5` publicado nos 2 destinos do terminal. **Trabalho MQL5 congelado** — decisão do usuário em 18/12 (AGENTS.md §1.1).
- 2026-12-18: Fase 4 do treino VisionMap entregue em `VisionMap/study/diagonais/`: `touch_audit_aula.py`, `touch_catalog.csv`, `touch_summary.json`, `audit_sample_20.csv`, `touch_overlay.svg`, `TOUCH-AUDIT-AULA.md`. 124 toques em diagonais; 91,1% de reação; 68,5% `wick_only`.
- 2026-12-18: retomada da sessão — README atualizado conforme `PEDIDO:` em `dica.txt` (linha 169): foco passa a ser estudo/afinamento dos 7 gates, não R1→R5.
- 2026-12-18: tarefa `TREINO:` (dica.txt linha 170) **entregue** — estudo dos 7 gates + proposta de afinação registrada em `dica.txt` (linha ~174). Ordem recomendada: (1) wiring `ma_cross ∧ ltf` (4 braços no mesmo run), (2) frescor K do `ma_cross`, (3) `rsi_div` com parâmetro L de pares recentes, (4) grade banda × perna do `ote`. Nenhum sweep rodado; nenhum código `VisionMap/python` editado.
- 2026-12-19: a pedido do usuário, **wiring 4-braços medido** (sem código novo): baseline R1 pura `177 / 1.08 / +9.44R / 21.49`, `ma_cross` `133 / 1.28 / +24.06 / 9.53`, `ltf` `173 / 1.09 / +10.46 / 20.47`, combo `ma_cross ∧ ltf` `129 / 1.35 / +28.47 / 7.47` — KEEP em todos os critérios D24. Suite VisionMap 258 passed. Registrado em `dica.txt` + banner do `HANDOFF-HEUR-GATES`; nada commitado, `DECISIONS.md` intocado.
- 2026-12-19: **tester MT5 do EA concluído** com designação pontual do usuário (sem ordens reais). Run 4 `XAUUSDc` M15 25nov–19dez, modo 7, score mín. 0, `InpAITimeoutMs=1000`: 253 trades, WR 50,59%, PF 1,58, lucro líquido +3 879,46 USD (+38,79%), maxDD equity 6,16%, Sharpe 14,02; 457 linhas `[AI]`, sem `file_timeout`. Relatório `quan5_fortuna_trades_r4.htm`. API subiu com patch **em memória** (append_decision no-op + drift off) para latência <1 s; nenhum arquivo de código alterado, `Config/dashboard_config.json` restaurado para Noturno, API desligada. Não é veredito de gate nem mudança de default.
- 2026-12-19 ~20:51: **RUN 5 do tester MT5** (pedido do usuário, mesma config do RUN 4): 255 trades, WR 49,41%, PF 1,52, lucro líquido +3 627,54 USD (+36,28%), maxDD equity 6,20%, Sharpe 13,04, Recovery 4,22; 1 622 linhas `[AI]` APPROVE, **0 `file_timeout`**. Relatório `quan5_fortuna_trades_r5.htm`. Variância normal vs RUN 4 (timing da ponte). Não é veredito de gate.
- 2026-12-20 ~00:56: **pull da Fase 4** (`b2516ab..cc64f77`) com stash + merge 3-way dos 5 arquivos que bloqueavam; rota **`POST /ai/decision`** implementada em `PythonAI/api/routes/ai.py` (wrapper de `api/ai_contract.make_decision`, fail-safe HOLD). Suítes: VisionMap **284** + PythonAI **342** PASSED. Commits `c31029d` [DASH] e `869e9f5` [API], push feito.
- 2026-12-20: retomada com sync (`d76d116..c622e19`) via stash/pull/pop; conflitos em `README.md`/`dica.txt` resolvidos preservando os dois lados (append-only no `dica.txt`).
- 2026-12-20: persistência do histórico em Supabase implementada (`PythonAI/db/history_store.py`, migração `0002_trade_history_supabase.sql`, rotas `/api/history` e `/api/performance` com fallback offline). 4 testes novos; suíte PythonAI 346 passed. Migração aplicada no projeto real via pooler `6543` + grant a `service_role`; smoke real de upsert/read/delete OK. Chaves usadas apenas em env do comando, nada gravado.
- 2026-12-20: `SUPABASE_URL`, `SUPABASE_KEY` e `SUPABASE_HISTORY_TABLE` definidos no escopo **User** do Windows (fora do repo; processos já abertos precisam reiniciar). Seletor de período do Histórico ganhou **Hoje** (`period=today`, desde 00:00 UTC; Supabase via `time>=gte`, MT5 busca 1 dia e filtra). 7 testes em `test_history_supabase.py`; PythonAI 349 passed, Dashboard `npm run build`/`npm run lint` OK. NADA commitado.

## Fazendo agora
- **OBRIGATÓRIO desde 2026-12-30 (decisão do usuário):** frente paralela contínua de **gates + treino VisionMap XAUUSD/EURUSD**, sem esperar `TREINO:` pontual e sem colidir com TV MAPAS — ver `TREINO:` de 2026-12-30 em `dica.txt` e §1.1 do `AGENTS.md`.
  - Frente 1 (gates): `rsi_div` @age=48 G2/G3 OOS + combo `ma_cross,ltf,rsi_div`, frescor K do `ma_cross`, revisão de `HEUR-GATES-20261217.md`/D24–D29/`SWEEP-GATES-*`; entrega = análise + números + proposta em `dica.txt` + resumo à stream A (sem `DECISIONS.md` D57 nem mudança de `DEFAULT_HEUR_GATES` sem gate).
  - Frente 2 (treino): imagens de reações dentro do mapa em XAUUSD/EURUSD em `magic/fortuna/` + catalogação em `VisionMap/study/**`/`dataset/**`; EURUSD ainda sem imagem-aula.
- Histórico Supabase pronto para uso diário; reiniciar API/Vite para herdar as env vars de User.
- Passo 2 + Parte 2 concluídos; docs e `dica.txt` atualizados.
- Aguardando OK do usuário nas regras N0–N3 + alavancagem/contrato da conta (já confirmados em `dica.txt` pela stream A: regras como propostas, 1:500, XAUUSD 100 oz).
- Auditoria visual das 20 amostras de `audit_sample_20.csv` contra `touch_overlay.svg` e o PNG da aula segue pendente (este modelo não lê imagens).

## Pendências / bloqueios
- Treino VisionMap XAUUSD/EURUSD via tarefas `TREINO:` do CEO (§1.1/§7.1 do `AGENTS.md`); EURUSD ainda sem imagem-aula em `magic/fortuna/`.
- Entregas de treino/teste em `dica.txt` + handoff da stream afetada (§7.1).
- Fase 5 (merge + retreino) depende do CEO; features novas em `VisionMap/python` só com `PEDIDO:`/teste no-lookahead.
- Sweeps pesados (>10 min) só após aviso em `dica.txt` (§7.1); nenhum sweep rodado na retomada atual.
- `i.md` checklist R1→R5 desatualizado e **parado** (P2/P3 já no código); não retomar sem designação expressa do usuário.

## Para a próxima sessão («minha vez» — exato de onde parou)
1. Rodar `.\sync.ps1` (§3.1); ler `AGENTS.md` (§1.1 frente paralela obrigatória, §2, §4, §7), este README, `Docs/status/HEUR-GATES-20261217.md` e os `TREINO:` de 2026-12-30 em `dica.txt`; `git status` antes de mexer.
2. Anunciar `STREAM B (Fortuna) assumida ...` em `dica.txt` (append-only) e **iniciar imediatamente a frente obrigatória** — não esperar `TREINO:` pontual: frente 1 (gates: `rsi_div` @age=48 G2/G3 OOS + combo `ma_cross,ltf,rsi_div`, frescor K do `ma_cross`, revisão de sweeps) e frente 2 (imagens-aula XAUUSD/EURUSD em `magic/fortuna/`, EURUSD pendente). Sweeps >10 min: avisar antes em `dica.txt` (§7.1); entregas em `dica.txt` + handoff.
3. **Não colidir** com a frente atual do usuário: `VisionMap/python/tv_drawings_to_zonemap.py` + teste, `magic/tv_mapas/**`, `HANDOFF-TV-MAPAS-*`, `d55_*`, `DECISIONS.md` (D56/D57), `*_state.json`, API :8000, `Dashboard/**`/`Config/**`; `dica.txt` só anexa no fim. **Não** editar `MQL5/**`, não compilar, não rodar tester (salvo nova designação expressa); código de `VisionMap/**` só via `PEDIDO:`/autorização explícita; sem commit/push sem pedido (§3).
4. Veredito de gate só entra em `DECISIONS.md` depois do sweep e pelo processo do gate (§2); `DEFAULT_HEUR_GATES` não muda sem isso.
