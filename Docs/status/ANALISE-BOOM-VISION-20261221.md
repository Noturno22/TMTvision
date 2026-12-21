# ANALISE — BOOM VISION: o padrão acumulação → fake → expansão

> Data: 2026-12-21 | Stream A (CEO) | Pedido do usuário: itens (a) "treinar
> boom_vision nas imagens de `magic/magicboom/new/`" + (b) "sweep de
> confluência SMC (`liq_sweep`)" — ambos aprovados em 2026-12-21.
> **Status: ANÁLISE — nenhum gate implementado, nada commitado.**
> Relacionado: `ANALISE-BOOM-CLOCK-20261221.md` (relógio = sem edge).

## 0. Fontes visuais

| Arquivo | O que é |
|---|---|
| `magic/magicboom/boom_exemplo.png` | XAUUSD M5 16/12/2026 anotado à mão: verticais vermelhas, 2 squiggles de **acumulação** (02:30–04:00 e 10:00–11:30), pontos de reação |
| `magic/magicboom/new/boom.png` | o mesmo dia, limpo (sem anotações) |
| `magic/magicboom/new/boom_vision_2026{15,16,17,18}.png` | **gerados por este estudo**: M5 + clockmain(−1h) tracejado + retorno pontilhado + regreço sólido + horizontais/ diagonais do bigmap (zoom no range do dia) |

Leitura visual dos 4 dias gerados: **15/12** alta (3660→3725) com queda
rápida 14:00–14:30; **16/16** baixa contínua (3700→3615) — dia do
exemplo, acumulações anotadas antes das rupturas; **17/12** alta
(3660→3715); **18/12** baixa (3705→3630). Em todos, as verticais cobrem
o dia inteiro (union main+retorno = a cada 15 min) — **a grade é densa o
suficiente para qualquer movimento "cair entre verticais"** (ilusão de
confirmação registrada na ANALISE-BOOM-CLOCK §leitura da imagem).

## 1. Método — detector causal de acumulação → fake → expansão

Em M5 (`boom_vision_pattern.py`, temp):

- **SQUEEZE** (acumulação): range das últimas 12 barras (60 min) apertada
  — 5 definições testadas (≤1,5/2,0/2,5 ATR; ≤0,5×range48; combinadas),
  janelas não-sobrepostas (sem pseudo-replicação).
- **SWEEP** (o "fake"): em até 24 barras após o squeeze, barra ultrapassa
  a borda da range; **FAKE** = fecha de volta para dentro.
- **EXPANSÃO**: move dos 24 barras (2 h) seguintes ao sweep, medido do
  close da barra do sweep, na direção **oposta** ao sweep ("a real") —
  direção da tese do usuário.
- Controles: (i) sweeps **sem** squeeze (mesma detecção de borda);
  (ii) baseline de barras aleatórias; (iii) split H1/H2.

## 2. Resultados (spread ainda NÃO descontado; custo = 0,037 ATR)

| Config (squeeze) | n | win inv. (cheio) | H1 | H2 | move real (ATR) |
|---|---:|---:|---:|---:|---:|
| W12 ≤1,5 ATR | 14 | 0,500 | — | — | +1,23 (ruído, n minúsculo) |
| **W12 ≤2,0 ATR** | **691** | **0,537** | 0,519 | **0,553** | **+0,110** (+0,102/+0,118) |
| W12 ≤0,6×R48 ∧ ≤2 ATR | 684 | 0,538 | 0,523 | 0,553 | +0,118 (+0,114/+0,122) |
| W12 ≤2,5 ATR | 2.969 | 0,520 | — | — | +0,056 |
| W18 ≤2,5 ATR | 433 | 0,506 | — | — | −0,107 |
| W12 ≤0,5×R48 | 5.307 | 0,517 | — | — | +0,031 |
| **controle** (sweep sem squeeze) | 2.912 | 0,507 | — | — | −0,046 |
| baseline (24 barras aleatórias) | 19.614 | 0,497 | — | — | \|move\| 2,71 |

Leitura honesta:
- **Sinal fraco e consistente**: após acumulação apertada + sweep, a
  direção oposta ao fake vence **52–55%** nas duas metades do período e
  nas duas configs melhores, com move médio **+0,10–0,12 ATR / 2 h**.
  O controle (sweep sem squeeze) fica em 0,507/−0,046 — **o contexto de
  acumulação é o que faz a diferença**, não o sweep sozinho.
- **Ainda é borderline**: n=691, 53,7% → p≈0,05; o move médio é pequeno
  vs o ruído (std de move 24 barras ≈ 2,7 ATR → t≈1,1). As duas configs
  melhores compartilham eventos (não são confirmações independentes).
- Gross = +0,11 ATR vs spread 0,037 ATR → **margem positiva por cima do
  custo**, mas sem modelar SL, slippage nem seleção de entrada (entra no
  close da barra do sweep = melhor caso).
- fake_rate ≈ 0,5 em todos: o sweep aleatório "finge" metade das vezes —
  a taxa de fake por si não discrimina; quem discrimina é o squeeze.

## 3. Veredito

> **Candidato vivo, NÃO é gate ainda.** O padrão acumulação→fake→expansão
> tem efeito real pequeno e estável (H1+H2 positivas, controle morto),
> mas é borderline estatisticamente e nunca passou por backtest com custos
> nem walk-forward. Protocolo: nada de `DECISIONS`/código antes de um
> backtest honesto do setup.

## 4. Item (b) — confluência SMC (`liq_sweep`) — FEITO, não entra

Rodado no dataset corrente (spread 0,20, 33.691 barras M15):

| Run | n | PF | netR | Veredito |
|---|---:|---:|---:|---|
| `ma_cross,ltf` (par atual) | 168 | 1,24 | 26,47 | **KEEP** (replica D36 no dado novo) |
| `liq_sweep` sozinho | 44 | 0,97 | −1,07 | INCONC (tendência DROP) |
| `ma_cross,ltf,liq_sweep` | 16 | 1,80 | 7,39 | INCONC |
| calibragem combo (grade 2–6 × sep 0,5/0,25) | 12–24 | 1,12–1,80 | 2,0–7,4 | **todas INCONC (n<50)** |

Relatórios: `SWEEP-GATES-{ma_cross_ltf,liq_sweep,ma_cross_ltf_liq_sweep}
-20261221.md` + `...-CALIB-20261221.md`. `sweep_gates.py` ganhou
`--calibrate` liberado para qualquer AND com `liq_sweep` (mudança de 1
linha). **Veredito: SMC como confirmação NÃO entra** (nunca atingiu
n≥50; qualidade do combo é alta mas amostra pequena demais — reavaliar
quando houver mais dados).

## 5. Próximo passo (decisão do usuário)

1. **Backtest honesto do padrão boom_vision** (entrada confirmada pós-
   sweep, SL no outro lado da range, custos, walk-forward) — só depois
   disso virar gate/modelo (`DECISIONS` novo);
2. Gerar mais dias de gráficos para você anotar (o detector de squeezes
   pode marcar candidatos no gráfico para acelerar suas anotações);
3. Retomar **Fase 3** (modo banca pequena) ou o handoff de treino
   short-term/trend (outro chat).
