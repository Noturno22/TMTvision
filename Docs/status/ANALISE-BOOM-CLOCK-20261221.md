# ANALISE-BOOM-CLOCK-20261221 — gate boom_clock: Fase 1 + extensões + estudo complementar

> **PROVENIÊNCIA (2026-12-21):** a Parte I deste arquivo (escrita pela
> sessão paralela CEO até 04:09) foi **sobrescrito sem querer** por esta
> sessão às 04:23 (Write do estudo da Parte II) e **nunca foi commitada**
> (untracked — o git não tem cópia). Reconstruída a partir dos resumos
> detalhados em `dica.txt` (entradas de 2026-12-21) e
> `Colaboradores/CEO/README.md`. **Números preservados; tabelas/wording
> originais perdidos.** Parte II = estudo novo desta sessão, íntegro.
> Scripts da Parte I: `%TEMP%\opencode\boom_clock_{study,refine}.py`,
> `boom_shift60.py`, `boom_micro.py`, `boom_zone2x2.py` (ainda no disco).

---

## Parte I — Estudo original (sessão paralela — RECONSTRUÍDO do dica.txt)

### I.1 Fase 1 — grades vs baseline (métrica range/ATR janela f30)

- **Pergunta:** os horários de `clockmagic.txt` (marks 29 + retorno 31 +
  regreço 1) e `CLOCK.md` (32) produzem movimento maior que a baseline?
- **Método:** range/ATR em janela f30 (30 barras M5) a partir de cada
  mark, razão grade/baseline; controles: por sessão, split H1/H2,
  cauda `P(range ≥ 4 ATR)`, direção (win_rate), **placebo de 200 grades
  aleatórias de 45 min** (stat combinado `cm_all`), fuso ±60 min.
- **Dados:** XAUUSD_M5 2025-07-18 → 2026-12-20 (~101k barras).
- **Resultados:** ratio **0,98–1,00 em TODAS as grades**; controlado por
  sessão 0,99–1,00; split H1/H2 estável; cauda P(≥4 ATR) 10,3–11,5% vs
  baseline 11,5% (**sem lift**); direção win_rate 0,498–0,513 vs 0,503
  (**zero info**); **placebo: P(placebo ≥ observado) = 1,000** (a grade
  fica ABAIXO da mediana dos aleatórios); fuso ±60 min não muda nada.
- **Veredito:** gate boom_clock **NÃO implementa** (protocolo §4.1 —
  análise antes do código; sem edge não se faz sweep). Consistente com
  `boom_clock_marks` REJECTED anterior.

### I.2 1b — correção −1h (clockmagic em horário de Angola)

Bateria completa `cm_main`/`ret`/`all`/`clockmd_-60`: ratio **0,99–1,00**,
controlado por sessão 0,999–1,002, **mesmos números do shift 0** →
veredito não muda.

### I.3 1c — microestrutura «fake depois vai pra direção»

- rev_rate dos marks **0,357 vs baseline 0,351** (igual);
- mark→mark = **0,847× da baseline** (menos energia, não mais).

### I.4 1d — condicional 2×2 mark × «chegou numa zona»

Zonas do bigmap (16 H + 14 D + 163 nós nos causais): célula
`mark + em_zona` **n1.116, range 2,481 vs baseline 2,623 = a célula mais
QUIETA**; win ≈ 0,50 em todas as células. **4 baterias independentes =
mesmo resultado.**

### I.5 Leitura do `boom_exemplo.png`

Verticais densas (45–90 min) criam a **ilusão** de que tudo «cai numa
zona»; as anotações azuis mostram **ESTRUTURA = domínio do VisionMap**
(a leitura visual pertence ao mapa, não ao relógio).

### I.6 Veredito da Parte I

**SEM EDGE em todas as baterias** (Fase 1, 1b, 1c, 1d) → gate
boom_clock não avança; nada foi swept. Próximos deixados para decisão
do usuário: (a) Fase 3 modo banca pequena, (b) condicional clock ×
verticals, (c) filtro negativo de janelas fracas (21:00/madrugada).

> **Follow-up posterior (mesmo dia, mesma sessão paralela):** itens
> (a) programa boom_vision e (b) sweep SMC aprovados e **concluídos** —
> boom_vision = candidato vivo (ver `ANALISE-BOOM-VISION-20261221.md`);
> SMC (`liq_sweep`) **não entra** (ver `SWEEP-GATES-liq_sweep-20261221.md`
> + combos). Não fazem parte deste doc.

---

## Parte II — Estudo complementar: baseline aleatória de quarter-hours (esta sessão)

**Pergunta da Fase 1 (TREINO original):** os horários mágicos produzem
movimentos **maiores que sorteqio aleatório de horários equivalentes**?
Método independente da Parte I (excursão futura normalizada por ATR vs
null de slots sorteados — não usa a métrica f30 nem placebo de grids).

### 1. Insumos e estrutura dos dados

- **marks (29):** grade `01:15 + 45min` (01:15 … 22:15).
- **retorno (31):** grade `00:00 + 45min` (00:00 … 22:30).
- **regreço (1):** `00:15`.
- **union (61):** união dos três.
- **CLOCK.md (32):** grade `00:30 + 45min` (00:30 … 23:45, ciclo fechado).
- Grades marks/clock = offsets 30 mod 45; retorno = offset 0 mod 45.
- **Dados:** `dataset/XAUUSD_M5.csv` (101.034 barras) e `M15` (33.691),
  445 dias (2025-07-18 → 2026-12-21), horários UTC **após o fix DST**
  de 2026-12-21 (essencial: o estudo é por hora do dia).
- **Sessão (pós-fix):** seg–qui 00:00–23:55 com pausa de 65 min
  (21:55→23:00 no inverno, 20:55→22:00 no verão UTC); sexta fecha
  antes da pausa (20:55/21:55); domingo abre 22:05/23:05; gaps de
  fim de semana 2d1h05 / 2d1h10. Mediana 276 barras/dia (23 h).
- **Slots sem observação válida** (janela futura cruza o gap da noite):
  M5 = 21:15, 21:30, 21:45; M15 = +21:00. Logo o universo baseline é
  de **93** quarter-hours (M5) / **92** (M15); slots da union nesses
  horários têm n=0 (M5: 21:30, 21:45; M15: 21:00, 21:30, 21:45).

### 2. Método

Por barra no horário-alvo (observação), com janela para frente **sem
cruzar gap** (span ≤ 60 min; sem gap a janela tem 45 min, com gap
≥ 105 min — separação limpa):

- `range_f` = excursão `close[t]` → extremos dos próximos N barras,
  dividida por ATR14 (N=10 em M5 ≈ 50 min; N=4 em M15 ≈ 60 min).
- `range_1` = barra seguinte imediata / ATR14 (o "imediatamente").
- `ret_f` = `(close[t+N] − close[t]) / ATR14`.
- `big75`/`big90` = `range_f ≥ q75/q90` do universo ok do próprio TF
  (M5: 3,99 / 5,42; M15: 2,50 / 3,44). Thresholds fixos 1,0/1,5/2,0
  **saturam** (q50 M5 = 2,92; 96% das barras passam em 1,5) — por isso
  os quantis.
- **Baseline aleatória:** B=1000 sorteios de |S| dentre os quarter-hours
  mensuráveis do dia (mesma estrutura de grade dos marks), mesma
  agregação → nul dist → **z e p unilateral** ("maior movimento").
  Seed 20261221 (reprodutível).
- **Diário:** contagem de `big75` por dia só na union, denominador =
  todos os dias ok (444), comparada ao null com |union| slots.
- **Aviso de múltiplas comparações:** ~15 testes correlacionados
  (5 sets × 3 métricas × 2 TFs). p é nominal, sem correção formal.

### 3. Resultados

#### 3.1 M5 (barras_ok = 97.325; dias = 444; global: mean_rf = 3,363 · p_b75 = 0,248 · p_b90 = 0,099 · mean_r1 = 1,002)

| set | n | mean_rf | z | p | p_b75 | z | p | p_b90 | z | p | mean\|ret\| | mean_r1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| marks | 9.879 | 3,235 | −0,99 | 0,833 | 0,220 | −1,03 | 0,842 | 0,085 | −0,96 | 0,815 | 1,565 | 0,981 |
| retorno | 10.370 | 3,337 | −0,22 | 0,590 | 0,243 | −0,23 | 0,589 | 0,096 | −0,19 | 0,578 | 1,601 | 0,978 |
| **regreco** | 367 | **4,714** | **+1,92** | **0,082** | **0,591** | **+2,24** | **0,025** | **0,278** | **+2,29** | **0,047** | 2,423 | 1,240 |
| union | 20.616 | 3,312 | −0,90 | 0,808 | 0,238 | −0,89 | 0,804 | 0,094 | −0,76 | 0,778 | 1,598 | 0,984 |
| clock | 10.972 | 3,352 | −0,07 | 0,530 | 0,246 | −0,07 | 0,527 | 0,098 | 0,00 | 0,496 | 1,626 | 0,994 |

- union big75/dia = **11,04** vs null 11,58 ± 0,65 → z = −0,84, p = 0,802.
- Média não-ponderada dos slots: marks 3,215 (28 slots) · retorno 3,299
  (30) · clock 3,331 (31) · regreco 4,714 (1).

#### 3.2 M15 (barras_ok = 32.199; dias = 444; global: mean_rf = 2,104 · p_b75 = 0,250 · p_b90 = 0,100 · mean_r1 = 1,020)

| set | n | mean_rf | z | p | p_b75 | z | p | p_b90 | z | p | mean\|ret\| | mean_r1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| marks | 9.633 | 2,032 | −0,84 | 0,800 | 0,223 | −0,93 | 0,820 | 0,086 | −0,94 | 0,819 | 0,977 | 0,986 |
| retorno | 10.248 | 2,118 | +0,17 | 0,435 | 0,257 | +0,25 | 0,394 | 0,104 | +0,27 | 0,382 | 1,028 | 1,053 |
| **regreco** | 367 | **3,012** | **+1,81** | **0,102** | **0,586** | **+2,02** | **0,067** | **0,289** | **+2,18** | **0,067** | 1,498 | 1,147 |
| union | 20.248 | 2,093 | −0,25 | 0,621 | 0,247 | −0,21 | 0,597 | 0,099 | −0,17 | 0,576 | 1,012 | 1,023 |
| clock | 10.733 | 2,095 | −0,14 | 0,566 | 0,246 | −0,20 | 0,586 | 0,097 | −0,24 | 0,603 | 1,012 | 1,002 |

- union big75/dia = **11,27** vs null 11,42 ± 0,73 → z = −0,21, p = 0,571.
- Média não-ponderada dos slots: marks 1,996 (28) · retorno 2,098 (29)
  · clock 2,059 (31) · regreco 3,012 (1).

### 4. Por hora — a curva de volatilidade intradiária (a descoberta real)

Tabelas completas por slot (union) — M5 (q75 = 3,99 / q90 = 5,42):

| slot | n | mean_rf | delta_vs_global | p_b75 | p_b90 |
|---|---:|---:|---:|---:|---:|
| 00:00 | 367 | 4,243 | +26,2% | 0,455 | 0,215 |
| 00:15 | 367 | 4,714 | +40,2% | 0,591 | 0,278 |
| 00:45 | 367 | 5,057 | +50,4% | 0,681 | 0,335 |
| 01:15 | 367 | 3,654 | +8,7% | 0,346 | 0,109 |
| 01:30 | 367 | 3,213 | −4,5% | 0,207 | 0,057 |
| 02:00 | 367 | 2,923 | −13,1% | 0,153 | 0,044 |
| 02:15 | 367 | 2,980 | −11,4% | 0,139 | 0,044 |
| 02:45 | 367 | 2,656 | −21,0% | 0,095 | 0,016 |
| 03:00 | 367 | 2,390 | −28,9% | 0,065 | 0,011 |
| 03:30 | 367 | 2,277 | −32,3% | 0,038 | 0,011 |
| 03:45 | 367 | 2,359 | −29,8% | 0,068 | 0,016 |
| 04:15 | 367 | 2,662 | −20,9% | 0,098 | 0,025 |
| 04:30 | 367 | 2,994 | −11,0% | 0,150 | 0,038 |
| 05:00 | 367 | 4,427 | +31,6% | 0,480 | 0,223 |
| 05:15 | 367 | 4,608 | +37,0% | 0,545 | 0,251 |
| 05:45 | 367 | 3,800 | +13,0% | 0,351 | 0,131 |
| 06:00 | 368 | 3,400 | +1,1% | 0,234 | 0,060 |
| 06:30 | 368 | 3,183 | −5,4% | 0,207 | 0,062 |
| 06:45 | 368 | 3,190 | −5,2% | 0,212 | 0,052 |
| 07:15 | 368 | 3,394 | +0,9% | 0,258 | 0,082 |
| 07:30 | 367 | 3,457 | +2,8% | 0,264 | 0,095 |
| 08:00 | 367 | 3,213 | −4,5% | 0,204 | 0,049 |
| 08:15 | 367 | 3,054 | −9,2% | 0,163 | 0,041 |
| 08:45 | 367 | 2,975 | −11,6% | 0,142 | 0,054 |
| 09:00 | 368 | 2,918 | −13,2% | 0,141 | 0,035 |
| 09:30 | 368 | 2,816 | −16,3% | 0,122 | 0,022 |
| 09:45 | 368 | 2,983 | −11,3% | 0,149 | 0,041 |
| 10:15 | 368 | 3,076 | −8,5% | 0,139 | 0,068 |
| 10:30 | 368 | 3,099 | −7,9% | 0,166 | 0,076 |
| 11:00 | 368 | 3,404 | +1,2% | 0,247 | 0,098 |
| 11:15 | 368 | 3,505 | +4,2% | 0,283 | 0,090 |
| 11:45 | 368 | 4,760 | +41,5% | 0,514 | 0,247 |
| 12:00 | 368 | 4,891 | +45,4% | 0,527 | 0,261 |
| 12:30 | 368 | 4,323 | +28,5% | 0,476 | 0,198 |
| 12:45 | 368 | 4,818 | +43,2% | 0,568 | 0,269 |
| 13:15 | 368 | 4,873 | +44,9% | 0,554 | 0,302 |
| 13:30 | 368 | 4,353 | +29,4% | 0,448 | 0,196 |
| 14:00 | 368 | 3,775 | +12,2% | 0,337 | 0,133 |
| 14:15 | 368 | 3,683 | +9,5% | 0,334 | 0,155 |
| 14:45 | 368 | 3,209 | −4,6% | 0,198 | 0,076 |
| 15:00 | 368 | 2,912 | −13,4% | 0,125 | 0,049 |
| 15:30 | 368 | 2,669 | −20,7% | 0,103 | 0,030 |
| 15:45 | 368 | 2,666 | −20,7% | 0,120 | 0,038 |
| 16:15 | 366 | 2,420 | −28,1% | 0,068 | 0,016 |
| 16:30 | 366 | 2,364 | −29,7% | 0,066 | 0,025 |
| 17:00 | 366 | 2,514 | −25,3% | 0,082 | 0,027 |
| 17:15 | 366 | 2,832 | −15,8% | 0,120 | 0,044 |
| 17:45 | 362 | 2,974 | −11,6% | 0,133 | 0,064 |
| 18:00 | 362 | 2,863 | −14,9% | 0,130 | 0,058 |
| 18:30 | 362 | 2,996 | −10,9% | 0,163 | 0,064 |
| 18:45 | 358 | 2,980 | −11,4% | 0,168 | 0,050 |
| 19:15 | 356 | 2,902 | −13,7% | 0,154 | 0,045 |
| 19:30 | 356 | 2,805 | −16,6% | 0,132 | 0,039 |
| 20:00 | 356 | 2,491 | −25,9% | 0,087 | 0,025 |
| 20:15 | 116 | 2,897 | −13,9% | 0,095 | 0,043 |
| 20:45 | 116 | 2,600 | −22,7% | 0,103 | 0,017 |
| 21:00 | 116 | 2,236 | −33,5% | 0,060 | 0,017 |
| 21:30 | 0 | — | — | — | — |
| 21:45 | 0 | — | — | — | — |
| 22:15 | 244 | 3,071 | −8,7% | 0,197 | 0,082 |
| 22:30 | 244 | 3,209 | −4,6% | 0,217 | 0,086 |

M15 (q75 = 2,50 / q90 = 3,44) — mesmíssimo desenho:

| slot | n | mean_rf | delta_vs_global | p_b75 | p_b90 |
|---|---:|---:|---:|---:|---:|
| 00:00 | 367 | 2,969 | +41,1% | 0,564 | 0,272 |
| 00:15 | 367 | 3,012 | +43,2% | 0,586 | 0,289 |
| 00:45 | 367 | 3,148 | +49,6% | 0,670 | 0,311 |
| 01:15 | 367 | 2,289 | +8,8% | 0,313 | 0,106 |
| 01:30 | 367 | 2,127 | +1,1% | 0,234 | 0,071 |
| 02:00 | 367 | 1,999 | −5,0% | 0,199 | 0,046 |
| 02:15 | 367 | 1,982 | −5,8% | 0,183 | 0,044 |
| 02:45 | 367 | 1,587 | −24,6% | 0,076 | 0,014 |
| 03:00 | 367 | 1,473 | −30,0% | 0,049 | 0,008 |
| 03:30 | 367 | 1,400 | −33,5% | 0,049 | 0,011 |
| 03:45 | 367 | 1,393 | −33,8% | 0,065 | 0,014 |
| 04:15 | 367 | 1,655 | −21,4% | 0,101 | 0,014 |
| 04:30 | 367 | 2,084 | −0,9% | 0,221 | 0,065 |
| 05:00 | 367 | 2,447 | +16,3% | 0,371 | 0,128 |
| 05:15 | 367 | 2,525 | +20,0% | 0,425 | 0,150 |
| 05:45 | 367 | 2,132 | +1,4% | 0,262 | 0,065 |
| 06:00 | 367 | 2,032 | −3,4% | 0,213 | 0,063 |
| 06:30 | 367 | 1,971 | −6,3% | 0,180 | 0,054 |
| 06:45 | 367 | 2,013 | −4,3% | 0,202 | 0,057 |
| 07:15 | 366 | 2,165 | +2,9% | 0,243 | 0,079 |
| 07:30 | 366 | 2,099 | −0,2% | 0,224 | 0,079 |
| 08:00 | 367 | 1,940 | −7,8% | 0,166 | 0,052 |
| 08:15 | 367 | 1,906 | −9,4% | 0,169 | 0,052 |
| 08:45 | 368 | 1,824 | −13,3% | 0,133 | 0,049 |
| 09:00 | 368 | 1,789 | −15,0% | 0,128 | 0,033 |
| 09:30 | 368 | 1,768 | −16,0% | 0,125 | 0,022 |
| 09:45 | 368 | 1,797 | −14,6% | 0,125 | 0,033 |
| 10:15 | 368 | 1,860 | −11,6% | 0,147 | 0,052 |
| 10:30 | 368 | 1,928 | −8,4% | 0,171 | 0,057 |
| 11:00 | 368 | 2,109 | +0,2% | 0,234 | 0,087 |
| 11:15 | 368 | 2,317 | +10,1% | 0,329 | 0,114 |
| 11:45 | 368 | 2,990 | +42,1% | 0,516 | 0,231 |
| 12:00 | 368 | 3,169 | +50,6% | 0,552 | 0,261 |
| 12:30 | 368 | 3,192 | +51,7% | 0,639 | 0,310 |
| 12:45 | 368 | 3,386 | +60,9% | 0,698 | 0,370 |
| 13:15 | 368 | 3,292 | +56,5% | 0,644 | 0,342 |
| 13:30 | 368 | 3,065 | +45,7% | 0,579 | 0,280 |
| 14:00 | 368 | 2,736 | +30,1% | 0,484 | 0,223 |
| 14:15 | 368 | 2,702 | +28,4% | 0,446 | 0,220 |
| 14:45 | 368 | 2,247 | +6,8% | 0,283 | 0,090 |
| 15:00 | 368 | 2,059 | −2,1% | 0,209 | 0,073 |
| 15:30 | 368 | 1,823 | −13,3% | 0,152 | 0,054 |
| 15:45 | 368 | 1,740 | −17,3% | 0,141 | 0,033 |
| 16:15 | 366 | 1,505 | −28,5% | 0,066 | 0,019 |
| 16:30 | 366 | 1,504 | −28,5% | 0,063 | 0,027 |
| 17:00 | 366 | 1,608 | −23,6% | 0,087 | 0,033 |
| 17:15 | 365 | 1,610 | −23,5% | 0,096 | 0,036 |
| 17:45 | 362 | 1,700 | −19,2% | 0,102 | 0,044 |
| 18:00 | 362 | 1,671 | −20,6% | 0,119 | 0,052 |
| 18:30 | 358 | 1,632 | −22,4% | 0,098 | 0,045 |
| 18:45 | 356 | 1,641 | −22,0% | 0,110 | 0,039 |
| 19:15 | 356 | 1,486 | −29,4% | 0,079 | 0,034 |
| 19:30 | 356 | 1,419 | −32,5% | 0,076 | 0,031 |
| 20:00 | 116 | 1,557 | −26,0% | 0,069 | 0,034 |
| 20:15 | 116 | 1,487 | −29,3% | 0,069 | 0,034 |
| 20:45 | 116 | 1,273 | −39,5% | 0,043 | 0,009 |
| 21:00 | 0 | — | — | — | — |
| 21:30 | 0 | — | — | — | — |
| 21:45 | 0 | — | — | — | — |
| 22:15 | 244 | 1,707 | −18,8% | 0,119 | 0,049 |
| 22:30 | 244 | 1,812 | −13,9% | 0,156 | 0,078 |

**Blocos (M5, Δ vs global; M15 espelha):**

- **Quentes:** 00:00–00:45 (+26…+50%, abertura asiática),
  05:00–05:15 (+32…+37%), **11:45–13:30 (+28…+46%, overlap
  Londres–NY = pico)**, 14:00–14:15 (+10…+12%).
- **Frios:** 02:45–04:30 (−21…−32%, madrugada asiática),
  15:30–17:15 (−20…−30%, tarde NY), 19:15–21:00 (−14…−34%).
- n baixo em 20:15/20:45/21:00 (116 = só inverno: a janela de 10
  barras não cruza a pausa de verão) e 22:15/22:30 (244 = só verão/
  domingo: no inverno a hora 22 é a pausa). 21:30/21:45: nunca.

### 5. Leitura e veredito da Parte II

1. **Nenhum set vence a baseline aleatória** — marks, retorno, union e
   clock ficam com z entre −1,0 e 0,0 e p unilateral 0,40–0,85 nos
   dois TFs; a contagem diária de `big75` também (z = −0,84 / −0,21).
   A hipótese "esses horários têm movimento MAIOR que o resto" **não
   é suportada pelos dados**. A grade "marks" (a principal, a das
   entradas) é a **pior** das três (z = −0,99 em M5).
2. **"Em cada horário acontece um grande movimento" é verdade
   trivial, não edge:** no universo todo, 24,8% das barras M5 têm
   excursão ≥ q75 em 50 min e 9,9% ≥ q90 — movimento acontece em
   qualquer horário. O que varia é o **tamanho** (§4), não a
   existência.
3. **regreço (00:15): único sinal nominal, mas não sustenta gate.**
   M5: mean_rf z = +1,92 (p = 0,082), p_b75 z = +2,24 (p = 0,025),
   p_b90 z = +2,29 (p = 0,047); M15: z = +1,81 / +2,02 / +2,18
   (p ≈ 0,07). Porém: n = 1 slot, 367 obs, ~15 comparações
   correlacionadas (p nominal não sobrevive a correção conservadora);
   e 00:15 está **dentro do bloco quente 00:00–00:45** — 00:45 é ainda
   mais quente (+50% vs +40%) e é só um horário "retorno" qualquer.
   A leitura mais parsimoniosa: efeito da **abertura asiática**, não
   propriedade mágica de 00:15 (winner's curse).
4. **Efeito real descoberto:** curva de volatilidade intradiária forte
   e estável entre TFs (±60% entre blocos quentes e frios; pico no
   overlap Londres–NY). Isso é material de **gate de sessão** — filtro
   de entradas por bloco de hora — que é um gate **diferente** do
   proposto e que exigiria sweep (`backtest_compare`) próprio.
5. **Veredito Parte II:** gate boom_clock (marks/union/clock como
   filtro de horário) **não avança para sweep na forma proposta**.

### 6. Opções para a Fase 2 (para coordenação)

- **(a) Encerrar a linha boom_clock** (leitura direta dos dados;
  recomendado se o foco permanecer nos 7 gates já avaliados).
- **(b) Gate de sessão** (bloco quente/frio da §4): filtrar entradas
  fora de 00:00–00:45 / 05:00–05:45 / 11:45–14:15 e/ou evitar
  02:45–04:30 / 15:30–17:15 / 19:15–21:00 → sweep com
  `backtest_compare` (novo TREINO; gate novo = stream A).
- **(c) Holdout de 00:15** (split temporal 2025 vs 2026) — só se o
  usuário insistir no regreço; fraco a priori.

### 7. Reprodutibilidade (Parte II)

- Script: `VisionMap/python/boom_clock_study.py` (seed 20261221,
  determinístico; roda com `.venv\Scripts\python.exe` a partir da raiz).
- Entradas lidas do repositório: `magic/magicboom/clockmagic.txt`,
  `CLOCK.md`, `dataset/XAUUSD_{M5,M15}.csv` (pós-fix DST).
- Tabelas por slot saem íntegras do script
  (`VisionMap/output/boom_clock_slots.md`).

---

## Veredito consolidado (2026-12-21)

**Duas baterias independentes, mesmo resultado: SEM EDGE — gate
boom_clock NÃO implementa.**

- Parte I (range/ATR f30, placebo 200 grids, shift −1h, microestrutura,
  condicional 2×2): ratio 0,98–1,00, P(placebo ≥ obs) = 1,000, célula
  mark×zona a mais quieta — nada acima da baseline em nenhuma
  variante.
- Parte II (excursão futura/ATR vs null de quarter-hours, B=1000):
  z de todos os sets ∈ [−1,0; 0]; diário z = −0,84/−0,21; 00:15 =
  sinal nominal não-corrigido, explicado pelo bloco 00:00–00:45.
- **Nada foi swept** (protocolo §4.1 — sem edge, sem sweep; nada em
  `DECISIONS.md` — veredito de gate só entra após sweep).
- **Achado útil único:** curva de volatilidade intradiária (Parte II
  §4) → candidata a **gate de sessão** (gate novo, decisão de produto
  pendente — D42 candidata).
- Próximos em aberto (decisão do usuário): Fase 3 banca pequena ·
  condicional clock × verticals · filtro negativo de janelas fracas ·
  gate de sessão (§6b) · boom_vision (candidato vivo —
  `ANALISE-BOOM-VISION-20261221.md`).
