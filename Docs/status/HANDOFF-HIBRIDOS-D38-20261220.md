# HANDOFF — Híbridos D38 (hmin/hdist na saida da R1) — 2026-12-20

> **RETOMADA 2026-12-20 («minha vez») — PASSO 5 CONCLUÍDO:** veredito
> **D38 = PROMOVER hmin/p50** (decisão do usuário) escrito no
> `DECISIONS.md`; wiring dos 4 defaults (`DEFAULT_EXIT_MODE="hmin"` /
> `DEFAULT_EXIT_VARIANT="p50"` em CLI `--exit`, `gen_mode_heuristic`,
> `heuristic_signal_at`, `r1_signal`) + 2 testes novos (default promovido
> nos 2 lados, assinatura do serviço vivo) + baselines de paridade
> explícitos `exit_mode="linha"`; `ANALISE-…-20261219.md` §7.5 com a
> tabela/critério/fragilidade. Suítes: **VisionMap 319 passed +
> PythonAI 212 passed + 1 skipped**. **Pendente: commit (pedido do
> usuário)** — stage: `VisionMap/python/{backtest_compare,signal_r1,
> live_features}.py` + `tests/{test_backtest_compare,test_signal_r1}.py`
> + `VisionMap/DECISIONS.md` + `Docs/status/ANALISE-DIAGONAIS-…` +
> `HANDOFF-HIBRIDOS-D38-…` + `dica.txt` + `Colaboradores/CEO/README.md`.
> Fase 2 (calibração magic/diagonais → M5/H1) continua depois.
>
> Abaixo, o estado ORIGINAL da sessão interrompida (histórico).

> Stream A (CEO/VisionMap). Sessão **interrompida pelo usuário** («salve
> tudo em md e pare») DEPOIS de código + testes + 4 backtests, ANTES do
> veredito D38. `AGENTS.md` vale (§3 git, §4 qualidade, §7.2 «minha vez»).
> Continuar exatamente do checklist §5 + §2 abaixo, sem reexplicar contexto.

## 0. Estado num relance

- **Fase 0 (commits do D37): CONCLUÍDA e pushada** — 3 commits:
  `9f2a7e4` (fix overlay x por bar_index), `2342af5` (D37 saida
  condicionada), `698bba2` (docs D37/Fase5).
- **Fase 1 (híbridos): código + testes + backtests CONCLUÍDOS; veredito
  D38 NÃO escrito** (passo 5 do plano — pendente, ver §2).
- Suítes no fim da sessão: VisionMap **317 passed** (verde, sem
  deselect), PythonAI **212 passed + 1 skipped**.
- Nada desta Fase 1 commitado (pedido pendente — §3.7/§4.3: commit com
  mensagem documentada junto, suíte verde, só os arquivos da stream).

## 1. O que foi feito (Fase 1 — híbridos atacando as 3 causas do D37)

### 1.1 Código

- `VisionMap/python/backtest_compare.py`:
  - `EXIT_MODES = ("linha", "dist", "hmin", "hdist")`;
  - `_make_signal(..., exit_mode="linha")`:
    - `"dist"`: inalterado (SL/TP do `exit_atr`); sem spec = fallback linha;
    - `"hmin"`: **SL de linha** + **TP = o mais próximo entre linha e
      dist** (conserta «TP ignora a próxima linha» e «alvo longo trava»);
    - `"hdist"`: **SL de linha** (stop curto 0,5–1,5 ATR) + **TP de dist**
      (conserta stop 1,27/2,20 ATR da tabela);
    - **guarda MIN_RR**: TP híbrido só aplica se ≥ `entry + MIN_RR*risk`
      no sentido do trade; senão mantém TP de linha;
    - **população = linha por construção**: o drop é sempre o da regra de
      linha (nenhuma entrada nova/solta nos híbridos);
    - fail-fast `ValueError` para modo desconhecido.
  - `gen_mode_heuristic(..., exit_mode=)` + fail-fast antes do loop;
  - CLI `--exit {linha,dist,hmin,hdist}`; `--exit-variant` vale para
    todo modo ≠ linha; `meta.exit_variant` espelha; `render_report`
    ganhou textos de cabeçalho/Notas para hmin/hdist.
- `VisionMap/python/signal_r1.py`: `heuristic_signal_at(..., exit_mode=)`
  (fail-fast + pass-through nos 2 `_make_signal`).
- `VisionMap/python/live_features.py`: `r1_signal(..., exit_mode=)`
  pass-through (modo inválido → ValueError → `None`, mesmo tratamento de
  «gate indisponível»).

### 1.2 Testes

- `test_backtest_compare.py`: geometria hmin (nearer/espelhado), guarda
  MIN_RR (falha + fronteira exata == need), fallback sem spec +
  população (drop idêntico ao de linha), fail-fast de modo inválido;
  teste D37 `exit_atr` atualizado para `exit_mode="dist"` explícito.
- `test_signal_r1.py`: paridade híbrida **2 modos × p50/p75 × puro/gated
  = 8 combos** (população == linha barra a barra, SL sempre de linha,
  ≥1 TP híbrido diferente); pass-through vivo `exit_mode` (válido +
  inválido → None); paridade D37 dist atualizada com `exit_mode="dist"`.
- Suíte: VisionMap **317 passed**; PythonAI **212 passed + 1 skipped**.

### 1.3 Backtests (4 runs, harness idêntico ao D37)

Comando (cada um ~40 s), rodados de `Quan5/`:

```
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.backtest_compare `
  --no-model --spread 0.20 --exit <modo> --exit-variant <var> `
  --report VisionMap/output/escala/bt_exit_<modo>_<var>.md
```

Harness: gates D36 `ma_cross,ltf` (default), zonemap_ref (default),
33.346 barras M15 2025-07-18 → 2026-12-15, sem modelo/sweep, B-heuristica.

| Saída | n | WR | PF | netR | expect | maxDD | hold |
|---|---:|---:|---:|---:|---:|---:|---:|
| **linha (baseline)** | **133** | **39,1%** | **1,45** | **+37,29** | 0,28 | 8,95 | 5,8 |
| **hmin p50** | **133** | **39,8%** | **1,51** | **+41,50** | 0,31 | **7,07** | 5,8 |
| hmin p75 | 133 | 39,1% | 1,45 | +37,29 | 0,28 | 8,95 | 5,8 |
| hdist p50 | 119 | 36,1% | 1,53 | +40,95 | 0,34 | 10,69 | 6,9 |
| hdist p75 | 98 | 32,7% | 1,40 | +27,23 | 0,28 | 10,69 | 9,2 |

Relatórios (gitignored): `VisionMap/output/escala/bt_exit_{hmin_p50,
hmin_p75,hdist_p50,hdist_p75}.{md,json}`.

### 1.4 Critério (espelho D24: netR > +37,29 · PF ≥ 1,45 · n ≥ 120 ·
maxDD ≤ 10,7) e análise honesta

- **hmin/p50: PASSA os 4** (+41,50 · 1,505 · 133 · 7,07) e é dominante
  sobre a linha em TODAS as métricas com **as mesmas entradas e mesmo
  SL** (133 trades idênticos, 32 em diagonais = 8 zonas).
- **hmin/p75: no-op** — 0 trades com TP diferente (alvo p75 = 4,92 ATR
  nunca fica mais perto que a próxima linha) → idêntico à linha; falha
  o critério por igualdade estrita (netR não é > +37,29).
- **hdist/p50: falha n** (119 < 120; maxDD 10,69 colado no teto 10,7;
  hold sobe 5,8→6,9 e o `max_open=1` corta entradas — a causa do D37
  persiste no TP dist).
- **hdist/p75: falha PF/netR/n** (1,40 / +27,23 / 98).
- **⚠ Fragilidade (obrigatório registrar no D38):** o ganho inteiro do
  hmin/p50 vem de **EXATAMENTE 1 trade dos 133** com TP diferente — flip
  de −1R (atingiria o SL) para +3,21R (saiu no alvo p50 antes) ≈ +4,21R;
  nos outros 31 trades de diagonal a próxima linha era mais perto que o
  alvo p50 (guarda/min não alteram nada). Seleção in-sample de 4
  variantes = viés de múltipla comparação. melhora real? 1 trade.

## 2. PRÓXIMO PASSO EXATO (Fase 1 passo 5 — pendente)

1. **Re­ler o FIM de `VisionMap/DECISIONS.md`** (protocolo §2; último
   hoje = D37, linha 1009) e escrever **D38** com veredito. Ponto de
   decisão do §4.5 (a análise honesta do §1.4 acima está fechada):
   - (a) **PROMOVER hmin/p50** — critério pré-registrado passou nos 4,
     dominância total sobre a linha;
   - (b) **NÃO PROMOVER / INCONC** — melhora = 1 trade (frágil, in-sample);
   - (c) levar as duas opções ao usuário decidir.
   O plano mandava o veredito sair nesta sessão; o usuário parou antes →
   **perguntar/decidir na retomada** (não inventar direção nova §7.2).
2. Se (a): **wiring do default** (passo extra NÃO previsto no plano —
   pedir confirmação): `--exit` default do CLI + `exit_mode`/`exit_variant`
   default em `heuristic_signal_at`/`r1_signal` + paridade.
3. `ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md` **§7.5** com a
   tabela do §1.3 + critério/fragilidade do §1.4.
4. `dica.txt` (resumo) + `Colaboradores/CEO/README.md` (esta entrada) —
   fecham o passo; commit com mensagem documentada (§4.3) só quando o
   usuário pedir.
5. **Fase 2 (calibração magic/diagonais → M5/H1)** = depois; o Passo 2
   está **em andamento em outra sessão** (Fortuna, dica 09:28): arquivos
   `ref_levels.py`, `zone_extractor.py`, `test_zone_extractor.py`,
   `zones/zonemap_bigmap.json` sujos e alheios — não tocar.

## 3. Avisos / bloqueios

- `test_zone_extractor::test_render_overlay_label_offset` falhava nos
  testes in-flight da Passo 2 (09:41–09:47); foi corrigido pela sessão
  dona às 09:50 e a suíte está **317 passed** sem deselect.
- Commits da Fase 0 rodaram com `--deselect` desse teste (na época);
  estado final verde acima.
- Working tree alheio intacto e NÃO commitado: `MQL5/**`, `Dashboard/**`,
  `magic/**`, `VisionMap/mapnew/`, `_tmp_patch7.py`, Passo 2
  (`ref_levels`/`zone_extractor`/`test_zone_extractor`/`zonemap_bigmap`),
  `HANDOFF-LINHA-D13-BIGMAP-20261220.md` e
  `HANDOFF-VISIONMAP-DIAGONAIS-PASSO2-20261220.md` (não eram da Fase 0).
- Aviso `TREINO:` dos backtests híbridos está no `dica.txt` — fechar com
  «fim dos testes» na retomada.
