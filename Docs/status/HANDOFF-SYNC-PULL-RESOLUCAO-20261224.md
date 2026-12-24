# HANDOFF — Resolução do pull/sync travado (conflito stash × remoto) — 2026-12-24

> **Stream A (CEO).** O `sync.ps1`/`git pull` do início de sessão 2026-12-24
> **falhou** (`error: Your local changes ... would be overwritten by merge`).
> Este doc registra o diagnóstico, a resolução completa (passo a passo), as
> verificações feitas e o estado final. **NADA COMMITADO** (commit só com
> pedido do usuário — §3 do AGENTS).

## 1. Diagnóstico

- Remoto avançou `b44b857 → 9c930ec` (2 commits):
  - `84123a8` [API]+[VISIONMAP]+[MQL5] backlog C3/R6/M1-T4/SR + touch audit
    (muitos arquivos `PythonAI/**`, `Docs/**`, `build-ea.ps1`, `i.md`);
  - `9c930ec` [VISIONMAP] D51: piso causal `min_risk=6` no harness/sinal vivo.
- `git pull` abortou: changes locais bloqueariam merge em **5 arquivos**:
  `VisionMap/DECISIONS.md`, `dica.txt`, `VisionMap/python/backtest_compare.py`,
  `VisionMap/python/artifacts/zone_decisions.csv`,
  `VisionMap/python/artifacts/zone_decisions_tester.csv`.
- Os demais arquivos sujos (MQL5/**, Dashboard/**, Config/**, heur_gates.py,
  sweep_gates.py, README, HEUR-GATES, etc.) **não** são tocados pelo remoto →
  merge poderia prosseguir com eles intactos.

## 2. Procedimento executado

1. `git stash push -m local-conflict-5files-before-pull -- <os 5 arquivos>`
   (só os conflitantes; sujo alheio intocado).
2. `git pull origin feature/boom-strategy` → **fast-forward** `b44b857..9c930ec`
   (58 arquivos, +7256/−1833) — demais sujos preservados.
3. `git stash pop` → auto-merge OK em `backtest_compare.py`; **CONFLITO**
   (both modified) em `DECISIONS.md`, `dica.txt`, `zone_decisions.csv`,
   `zone_decisions_tester.csv` (stash mantido como backup, `stash@{0}`).
4. Resolução manual de cada conflito (script
   `%TEMP%\opencode\resolve2.py`, binary-safe — `dica.txt` tem encoding
   misto UTF-8/CP1252, byte `0xb1`, por isso leitura em bytes).

## 3. Resolução por arquivo (regra: append-only / não apagar linha dos outros)

### 3.1 `dica.txt`
- Conflito só de posição: bloco local (37 linhas, 22–23/12, **nunca pushado**)
  vs 2 linhas novas do remoto (24/12, D51 piso + PEDIDO à B).
- **Resolução:** marcadores removidos, **ambos os blocos mantidos** (nenhuma
  linha apagada). Ordem ficou: …MARCO(22/12) → 2 linhas do remoto (24/12) →
  bloco local (22–23/12). Fora de ordem cronológica estrita, mas conteúdo
  íntegro — `dica.txt` é scratchpad, histórico não se reescreve.
- Refs históricas "D51" (= wyckoff) dentro do `dica.txt` **não** foram
  reescritas (log). O número novo correto é **D52** (§3.2).

### 3.2 `VisionMap/DECISIONS.md` — colisão de número D51
- Remoto `9c930ec` já tinha escrito **D51 = piso causal `min_risk` 6 USD**
  (2026-12-24, pushado). Local tinha escrito **D51 = veredito wyckoff_accum**
  (2026-12-23, não pushado). Dois D51.
- **Resolução:** mantidos **os dois** vereditos; o wyckoff local foi
  **renumerado D51 → D52** com nota de renumeração logo após o cabeçalho
  ("numero D51 já ocupado no remoto pelo piso causal min_risk").
  Próximo número livre a partir de agora: **D53+** (reler o FIM antes, §2).
- Cross-refs "D51" (= wyckoff) atualizados para **D52** nos 2 docs locais
  não-commitados: `Docs/status/HEUR-GATES-20261217.md` (5 ocorrências) e
  `Docs/status/HANDOFF-WYCKOFF-VISIONMAP-20261223.md` (8 ocorrências).
  Verificado: 0 ocorrências restantes de D51 nesses arquivos.

### 3.3 `VisionMap/python/artifacts/zone_decisions.csv`
- Remoto: **normalizou** as 1807 linhas finais do tail — `source` `tester` →
  `""` (1807 out / 1807 in; linhas idênticas exceto o campo source).
- Local: manteve o tail original + **acrescentou 26 linhas novas**
  (runs de 2026-12-23, ts 11:29→13:09, fontes `live`/`signal`).
- **Resolução:** `head` (15739 linhas comuns) + bloco do **remoto** (1807
  normalizadas) + **26 linhas novas do local** (`lo[1807:]`). Nada local
  perdido (as 1807 do local eram cópia do base, já obsoletas).
- Trailing newline restaurado (ambos HEAD e local terminavam com `\n`;
  a resolução inicial ficou sem — corrigido).

### 3.4 `VisionMap/python/artifacts/zone_decisions_tester.csv`
- Remoto: **+24 linhas** (append puro: runs 20–21/12).
- Local: **+332515 linhas** (append massivo de run de 21–23/12).
- Sem sobreposição (bloco local começa 2026-12-21T18:37; bloco do remoto é
  20–21/12T14:38) → **resolução = remoto (24) + local (332515)**, união.
- Trailing newline restaurado.

### 3.5 `VisionMap/python/backtest_compare.py`
- Auto-merge do git (sem conflito): remoto trouxe `MIN_RISK_USD_BY_SYMBOL` /
  `min_risk_usd_for_symbol()` (D51 piso) + testes novos; local tinha +3 linhas.
  Conteúdo combinado validado pela suíte (§4).

## 4. Verificações (todas passaram)

- **Nenhum marcador** `<<<<<<<`/`=======`/`>>>>>>>` nos 4 arquivos.
- **`git diff stash@{0}`**: todas as linhas do estado local pré-stash
  presentes nos arquivos resolvidos — única linha "ausente" =
  `## D51 - Veredito wyckoff…` que virou `## D52 -…` (intencional).
  Numstats locais preservados: DECISIONS +68, dica +37, zone_decisions +26,
  tester +332515 (todos acima do base).
- Line endings: arquivos resolvidos em CRLF (autocrlf=true do worktree);
  `git add` normaliza para LF no commit — comportamento padrão do repo.
- **Suíte VisionMap: `376 passed` (133s)** — combinação do código local
  (wyckoff, 374) + testes novos do remoto (2). Verde.
- Estado final: `git status` **sem UU**; tudo como modificação comum (não
  staged). Branch `feature/boom-strategy` == `origin` (`9c930ec`).

## 5. Estado git / o que NÃO foi feito

- **NADA COMMITADO** (pedido do usuário: salvar e parar). Working tree sujo
  (intencional, esperado):
  - Stream A (minhas, p/ commit futuro): `VisionMap/DECISIONS.md`,
    `dica.txt`, `backtest_compare.py`, `heur_gates.py`, `sweep_gates.py`,
    `zone_decisions*.csv`, `weekly_retrain_audit.jsonl`, `HEUR-GATES`,
    `HANDOFF-BOOM-AULA…`, `README CEO` + untracked (handoffs/SWEEP 23/12,
    wyckoff*.py, test_wyckoff_gate.py, wyckoff_charts.py, etc.).
  - **Sujo alheio intacto** (não commitar/não reverter): `MQL5/**`,
    `Dashboard/**`, `Config/**`, `magic/**`, `mapnew/`, `a.txt`, `ai.txt`,
    `_tmp_patch7.py`, `dataset/*.bak*`, `Config/*.bak_runab`.
- **`stash@{0}` mantido como backup** da resolução (pós-pull). Depois do
  commit destes arquivos: `git stash drop` — **NÃO fazer `stash pop`**
  (recriaria os conflitos; resolução já está no worktree).

## 6. Próximo passo (retomada)

1. `sync.ps1` no início da próxima sessão (deve dar up-to-date agora).
2. **Implementar §2/§3 do `HANDOFF-F2-CORRECAO-FRAME-20261223.md`**
   (ancorar frame em `bar_time`: D1–D6 → `live_features.py` +
   `_r1_gate_contexts` + log `[frame]` + testes T1–T4) → suíte verde →
   reiniciar API → `TREINO:` r4/r5 com gate `features_hash` idêntico →
   novo marco real XAUUSDm. (Este era o "onde paramos" antes do aviso.)
3. **Commit só com pedido** — stage sugerido (só stream A): os 5 arquivos
  resolvidos + docs/code wyckoff + handoffs/SWEEP 23/12 + README/dica;
  mensagem `[VISIONMAP]` com nota da resolução do conflito (§4.3 AGENTS).
   Antes: `git stash drop` (backup) + suíte verde (já está 376).
4. Pendências antigas: conferência humana dos charts Wyckoff
   (`blocked_grid.png` + `trade_grid_P1.png`); PEDIDO à B (grade piso 1..6
   vs marco +156.53) segue no `dica.txt`.

## 7. Lições

- `git stash push -- <paths>` (parcial) + pull + `stash pop` resolve conflito
  de pull **sem commitar nada** e sem tocar no sujo alheio.
- `dica.txt` tem encoding misto → manipular em **bytes**, nunca
  `ReadAllText` UTF-8 puro (bug já conhecido: `0xb1`).
- **Colisão de número de decisão (D51) entre sessões paralelas:** sempre
  reler o FIM do `DECISIONS.md` **após o pull** antes de escrever — o remoto
  pode ter consumido o número que você acabou de usar localmente.
