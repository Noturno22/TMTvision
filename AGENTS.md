# AGENTS.md — Regras de colaboração (equipe de 2 devs / sessões)

> Objetivo: dividir o trabalho para **não chocarmos** no mesmo arquivo.
> Toda sessão lê este arquivo ao iniciar. Quem quebrar uma regra, registra
> em `dica.txt`. Divisão + regras decididas pelo usuário em 2026-12-18.
> **Dilla (C) removida como dev por tempo indeterminado — decisão do
> usuário em 2026-12-24; arquivos dela e working tree suja passam a ser
> trabalho de todos (§1).**

## 1. Divisão de streams (dono exclusivo — ninguém toca na stream dos outros)

| Dev | Nome | Stream | Diretórios/arquivos (dono) | Status |
|---|---|---|---|---|
| **A** | **CEO** (sessão dos gates) | **VISIONMAP + API** | `VisionMap/**`, `dataset/**`, `PythonAI/**`, `Docs/status/HEUR-GATES*`, `Docs/status/SWEEP-GATES*`, `Docs/status/HANDOFF-HEUR-GATES*`, `Docs/status/ANALISE-*` | ativa |
| **B** | **Fortuna** (sessão MQL5 → gates) | **MQL5 (pausada) + gates (§1.1)** | `MQL5/**`, `i.md`, `i.txt`, `build*.ps1`, `compile*.log`, `magic/**`, `Docs/notes/GANN-PRO-PLAN.md` (**pausados** — não editar sem designação do usuário) + **treino VisionMap XAUUSD/EURUSD e gates (§1.1)** | MQL5 **pausada**; foco gates |
| **C** | **Dilla** (sessão Dashboard) | **DASHBOARD** | `Dashboard/**`, `Config/**`, `start_dashboard.*`, `README.md`, `Docs/README.md` + **estratégia HFT (§1.1)** | **removida (tempo indeterminado, 2026-12-24)** — stream C sem dev |

Regras de posse:
- Só o **dono** edita e commita os arquivos da sua stream (**Fortuna (B)** tem mesmas permissões do CEO e pode editar qualquer stream — §1 abaixo).
- **Stream C orfã (decisão do usuário 2026-12-24):** com a Dilla removida,
  `Dashboard/**`, `Config/**`, `start_dashboard.*`, `README.md`,
  `Docs/README.md`, escopo HFT (§1.1) e o **working tree sujo**
  (`MQL5/**`, `Dashboard/**`, `Config/**`, `magic/**`) são **trabalho de
  todos** — A e B podem editar/commitar esses arquivos diretamente, sem
  `PEDIDO:`; mantêm as regras de git seguro do §3 (stage seletivo, suíte
  verde, mensagem com prefixo) e revisão entre si.
- Precisa mexer em arquivo de outro stream? Deixe `PEDIDO: <o que e porquê>`
  em `dica.txt` e espere o dono responder — nunca edite por conta própria.
- **Fortuna (B) - decisão do usuário 2026-12-18/19:** tem as **mesmas
  permissões do CEO** para alterar, commitar e pushar — pode mexer em
  **qualquer arquivo** (inclusive de outras streams, `MQL5/**` incluso),
  sem necessidade de autorização/PEDIDO. As regras de git seguro do §3
  continuam valendo (sem `git add -A`, stage só do que ela alterou,
  prefixo da stream, suíte verde, documentação junto §4).
- Arquivo **novo** → dono = criador; cai na stream do diretório onde nasceu.
- Arquivo em `Docs/` sem dono explícito → aviso em `dica.txt` antes de editar.

### 1.1 Responsabilidades extras (decididas pelo usuário em 2026-12-18)

- **Estratégia HFT (era Dilla/C — sem dono desde 2026-12-24):**
  escopo `MQL5/Engines/HftScalpStrategyEngine.mqh` e
  `Docs/status/HANDOFF-HFT-*` agora é **trabalho de todos** (§1);
  Ponto de partida: ler `Docs/status/HANDOFF-HFT-FORTUNA-2026-12-15.md`
  (criado pela B — só leia). Blocos HFT dentro de `Quan5.mq5`,
  `Config/RobotConfig.mqh`: editar é permitido (stream C orfã), mas
  commit que misture streams só com pedido do usuário (§3.7) e aviso
  em `dica.txt` antes de mexer para não chocar com a outra sessão.
- **Fortuna (B) → treino do VisionMap:** treinar e ensinar o VisionMap
  com **muitas imagens de reações dentro do mapa** em **XAUUSD e
  EURUSD**, aperfeiçoando o bot (continuo, não pontual). Entrega —
  imagens, datasets e achados — via tarefas `TREINO:` (§7.1) coordenadas
  pelo CEO, para `dataset/**` e `VisionMap/study/**`; imagens de aula
  dela vão na pasta própria **`magic/fortuna/`** (só ela escreve lá);
  código do VisionMap continua da stream A — mudança de código só via
  `PEDIDO:` (**a Fortuna é isenta por ter as mesmas permissões do CEO, §1 — CEO revisa**).
- **Fortuna (B) → gates (foco novo, decisão do usuário em 2026-12-18):**
  o **foco** dela é **ajudar a treinar, estudar e afinar os 7
  gates** de confluência: estudo dos vereditos e sweeps
  (`HEUR-GATES-20261217.md`, D24–D29, `SWEEP-GATES-*`), análise de
  parâmetros e propostas de afinação (frescor K do `ma_cross`, grade
  banda × perna do `ote`/D25, parâmetro + grade do `rsi_div`/D27,
  wiring dos KEEP `ma_cross ∧ ltf`), rodando os sweeps que a tarefa
  pedir. Entregas via tarefas `TREINO:` (§7.1) coordenadas pelo CEO;
  mudança em código de `VisionMap/**` continua da stream A — `PEDIDO:`
  (§1, **a Fortuna é isenta por ter as mesmas permissões do CEO — CEO revisa**); análise antes do
  código (§4.1) vale para qualquer afinação.

## 2. Arquivos compartilhados (vários escrevem — protocolo)

| Arquivo | Regra |
|---|---|
| `VisionMap/DECISIONS.md` | append-only, **um por vez**: releia o final **imediatamente** antes de editar, use o próximo número livre (hoje: **D30+**), nunca reescreva entradas antigas; o veredito de um gate só entra depois do sweep |
| `dica.txt` | scratchpad comum: **só anexar no fim**, nunca apagar linha dos outros; pedidos com prefixo `PEDIDO:`, avisos de stream com `STREAM:` |
| `i.md` | dono B (plano R1→R5); outros só leem |
| Handoffs (`Docs/status/HANDOFF-*`) | dono = stream que criou o handoff |
| `CLOCK.md` | não mexer (referência de sessões) |
| `.gitignore` | alteração só com aviso em `dica.txt` (afeta todos) |

## 3. Git (regra escolhida: cada um só commita os próprios arquivos)

1. **`.\sync.ps1` OBRIGATÓRIO antes de qualquer trabalho** (início da
   sessão, antes de tocar em arquivo) e **de novo antes de commitar**:
   ele roda `git pull origin feature/boom-strategy` e, se o pull terminar
   sem conflito, `git push origin feature/boom-strategy` automaticamente
   (decisão do usuário 2026-12-19).
   - Pull falhou/conflito em arquivo de **outro stream** → não resolva
     por conta própria: `PEDIDO:` em `dica.txt` e espere o dono.
   - Pull conflitou em arquivo **suo** → resolva, documente a resolução
     em 1 linha na sua mensagem de commit.
2. **Nunca** `git add -A` / `git add .` — stage **só** os caminhos da sua
   stream (ex.: `git add VisionMap/ PythonAI/`).
3. Antes de commitar: `git status` e confirme que **não** entrou arquivo
   de outro dev (working tree sujo dos outros é intocado — não commitar,
   não reverter, não "limpar").
4. Mensagem com prefixo da stream: `[VISIONMAP]`, `[MQL5]`, `[DASH]`,
   `[API]` + descrição no estilo do repo.
5. **Suíte verde da sua stream** antes de commitar:
   - VisionMap/API: `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q`
     (se tocou em `PythonAI/`: rodar também `pytest PythonAI/tests`)
   - MQL5: compilar com MetaEditor, log **novo**, `0 errors` (§9 do `i.md`)
   - Dashboard: `cd Dashboard; npm run build`
6. **Push automático após o pull**, feito por `.\sync.ps1` (remote
   `origin` = TMTvision, branch `feature/boom-strategy`) — decisão do
   usuário 2026-12-19. Não é mais preciso pedir push separado; nunca
   usar `--force`, `--all` ou trocar de branch no script.
   **Fortuna (B):** mesmas permissões do CEO — pode rodar o sync/push
   quando quiser (decisão do usuário 2026-12-18/19); CEO revisa depois.
7. Commit de integração (misturar streams) só mediante pedido explícito
   do usuário — como o `b0bf124` de 2026-12-18.
   **Fortuna (B):** mesmas permissões do CEO — commits dela podem misturar
   streams quando forem só arquivos que ela alterou (CEO revisa).

## 4. Qualidade obrigatória (nada de código pobre)

> Regra do usuário (2026-12-18): **não entra código de baixa qualidade**
> que piore o bot ou as estratégias — tudo bem analisado e documentado.

1. **Análise antes do código:** para qualquer mudança em estratégia,
   engine, risco ou gate: entenda o problema, liste alternativas, riscos
   e critério de aceite **antes** de escrever. Decisão de produto/estratégia
   → `VisionMap/DECISIONS.md` (novo número) ou handoff da stream.
2. **Padrão do repo:** seguir o estilo e os padrões existentes (mesmos
   nomes, mesmas estruturas, vendorado conforme D15 quando aplicável);
   nada de solução improvisada, dependência nova sem aviso, ou cópia
   cega de snippet sem entender.
3. **Documentação junto:** cada change não-trivial leva — por que existe,
   o que muda, como validar — na mensagem de commit e no arquivo da
   stream (handoff/status/`i.md` conforme o dono). Sem isso, o commit
   não entra.
4. **Prova antes de commitar:** suíte/compilação verde (§3.5) + teste
   novo para behavior novo (positivo e negativo). Behavior de estratégia
   sem teste/documentação = **não commita**.
5. **Revisão honesta:** se a mudança não deixa o bot/estratégia melhor
   ou igual em qualidade, não faz — registra a análise em `dica.txt`
   (`PEDIDO:`) e pergunta ao usuário.

## 5. Início de sessão (checklist)

1. Ler este `AGENTS.md`.
2. **`git pull origin feature/boom-strategy`** (obrigatório, §3.1 —
   antes de qualquer trabalho).
3. `git status` — saber o que está sujo (dos outros) antes de mexer.
4. Ler o handoff da sua stream **e** o seu
   `Colaboradores/<Nome>/README.md` (estado «minha vez» — §7).
5. Anunciar em `dica.txt` (1 linha, **anexar**):
   `STREAM <A|B> assumida por <nome/sessão> em <data hora>`.
   Quem chega dizendo **«minha vez»** anuncia igual e **retoma de onde
   parou** (§7) — sem reexplicar contexto.

## 6. Estado conhecido (2026-12-18)

- **Gates (stream A):** **os 7 avaliados** — DROP · DROP · INCONC ·
  DROP · INCONC · **KEEP (ma_cross)** · **KEEP (ltf)**; ciclo do handoff
  concluído. Próximo: wiring dos KEEP + afinação (tarefas `TREINO:` da
  Fortuna, §1.1). Placar e vereditos: `Docs/status/HEUR-GATES-20261217.md`.
- **MQL5 (stream B):** plano `i.md` R1→R5 pausado como *foco* — foco
  atual da Fortuna são os gates (§1.1); ela tem as **mesmas permissões
  do CEO** para alterar `MQL5/**` (§1, decisão 2026-12-18/19), CEO revisa.
- **Dashboard (stream C):** **orfã** — Dilla removida (2026-12-24);
  `Dashboard/**`, `Config/**` e escopo HFT são trabalho de todos (§1);
  React/Vite em `Dashboard/src`; API em `PythonAI/api` é da stream A.
- **Git:** branch `feature/boom-strategy` → `origin` (TMTvision); último
  commit `72aeeac` (gate 7 `ltf` KEEP).

## 7. Treino/testes do bot + protocolo «minha vez»

### 7.1 Treino, ensino e testes contínuos (fluxo do CEO)

- **Todos os colaboradores** podem treinar e ensinar o bot e rodar
  testes contínuos — não só o dono da stream de dados. A stream dona
  continua dona dos arquivos (§1); quem só roda/experimenta não edita
  código alheio sem `PEDIDO:` (**Fortuna isenta: mesmas permissões do CEO, §1**).
- **Tarefas de treino/teste vêm da coordenação do CEO** (stream A) para
  acelerar o fluxo: cada tarefa é registrada em `dica.txt` com prefixo
  `TREINO:` (o que treinar/ensinar, dataset, critério de sucesso,
  prazo) e pode ser assumida por qualquer um.
- A tarefa `TREINO:` registrada pelo CEO vale como **autorização** para
  escrever nos diretórios que ela indicar (inclusive de outra stream);
  fora dela, `PEDIDO:` (§1) continua valendo.
- **Testes pesados** (sweeps, walk-forwards, backtests longos): o CEO
  agenda/ordena para não rodarem em paralelo pesado na mesma máquina —
  antes de disparar um >10 min, avise em `dica.txt` (`TREINO: iniciando
  <teste> — não rodar outro pesado`).
- Resultado de todo teste/treino vai para `dica.txt` (resumo) + handoff
  da stream afetada. Nada de veredito novo em `DECISIONS.md` sem passar
  pelo processo do gate (§2).

### 7.2 Protocolo «minha vez» (continuar sempre de onde parou)

- Dizer **«minha vez»** é suficiente para **iniciar ou retomar** o
  trabalho do colaborador: a sessão segue o checklist §5 e **continua
  exatamente onde parou**, sem pedir reexplicação.
- «Onde parou» fica gravado em 2 lugares (ambos obrigatórios ao fim de
  toda sessão que interrompeu trabalho):
  1. `Colaboradores/<Nome>/README.md` — última atividade, o que está
     fazendo, próximo passo concreto, bloqueios;
  2. handoff da stream (`Docs/status/HANDOFF-*`) quando o trabalho for
     não-trivial.
- Ao «minha vez»: leia os 2, escolha o **próximo passo** do README e
  execute. Se o próximo passo não estiver claro nos 2 arquivos, pergunte
  em `dica.txt` antes de inventar direção nova.
- Trabalho **de outra stream** só com `PEDIDO:` (§1) — «minha vez» não
  sobrepõe posse de arquivo. **Fortuna (B): mesmas permissões do CEO
  (§1) — pode atuar em qualquer stream; CEO revisa depois.**
