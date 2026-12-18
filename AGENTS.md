# AGENTS.md — Regras de colaboração (equipe de 3 devs / sessões)

> Objetivo: dividir o trabalho para **não chocarmos** no mesmo arquivo.
> Toda sessão lê este arquivo ao iniciar. Quem quebrar uma regra, registra
> em `dica.txt`. Divisão + regras decididas pelo usuário em 2026-12-18.

## 1. Divisão de streams (dono exclusivo — ninguém toca na stream dos outros)

| Dev | Nome | Stream | Diretórios/arquivos (dono) | Status |
|---|---|---|---|---|
| **A** | **CEO** (sessão dos gates) | **VISIONMAP + API** | `VisionMap/**`, `dataset/**`, `PythonAI/**`, `Docs/status/HEUR-GATES*`, `Docs/status/SWEEP-GATES*`, `Docs/status/HANDOFF-HEUR-GATES*`, `Docs/status/ANALISE-*` | ativa |
| **B** | **Fortuna** (sessão MQL5) | **MQL5** | `MQL5/**`, `i.md`, `i.txt`, `build*.ps1`, `compile*.log`, `magic/**`, `Docs/notes/GANN-PRO-PLAN.md` | ativa |
| **C** | **Dilla** (sessão Dashboard) | **DASHBOARD** | `Dashboard/**`, `Config/**`, `start_dashboard.*`, `README.md`, `Docs/README.md` | a iniciar |

Regras de posse:
- Só o **dono** edita e commita os arquivos da sua stream.
- Precisa mexer em arquivo de outro stream? Deixe `PEDIDO: <o que e porquê>`
  em `dica.txt` e espere o dono responder — nunca edite por conta própria.
- Arquivo **novo** → dono = criador; cai na stream do diretório onde nasceu.
- Arquivo em `Docs/` sem dono explícito → aviso em `dica.txt` antes de editar.

## 2. Arquivos compartilhados (vários escrevem — protocolo)

| Arquivo | Regra |
|---|---|
| `VisionMap/DECISIONS.md` | append-only, **um por vez**: releia o final **imediatamente** antes de editar, use o próximo número livre (hoje: **D29+**), nunca reescreva entradas antigas; o veredito de um gate só entra depois do sweep |
| `dica.txt` | scratchpad comum: **só anexar no fim**, nunca apagar linha dos outros; pedidos com prefixo `PEDIDO:`, avisos de stream com `STREAM:` |
| `i.md` | dono B (plano R1→R5); outros só leem |
| Handoffs (`Docs/status/HANDOFF-*`) | dono = stream que criou o handoff |
| `CLOCK.md` | não mexer (referência de sessões) |
| `.gitignore` | alteração só com aviso em `dica.txt` (afeta todos) |

## 3. Git (regra escolhida: cada um só commita os próprios arquivos)

1. **`git pull` OBRIGATÓRIO antes de qualquer trabalho** (início da
   sessão, antes de tocar em arquivo) e **de novo antes de commitar**:
   `git pull origin feature/boom-strategy`.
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
6. **Push só quando o usuário pedir** (remote `origin` = TMTvision,
   branch `feature/boom-strategy`). Quem pedir o push, empurra os próprios
   commits: `git push origin feature/boom-strategy`.
7. Commit de integração (misturar streams) só mediante pedido explícito
   do usuário — como o `b0bf124` de 2026-12-18.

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
4. Ler o handoff da sua stream.
5. Anunciar em `dica.txt` (1 linha, **anexar**):
   `STREAM <A|B|C> assumida por <nome/sessão> em <data hora>`.

## 6. Estado conhecido (2026-12-18)

- **Gates (stream A):** 1–6 fechados — DROP · DROP · INCONC · DROP ·
  INCONC · **KEEP (ma_cross)**; pendente **gate 7 `ltf`** (D29 antes do
  código). Placar e vereditos: `Docs/status/HEUR-GATES-20261217.md`.
- **MQL5 (stream B):** plano `i.md` R1→R5 (L1 condicional, confluência
  = score, mean reversion + wiring, structure gate, risk XAU).
- **Dashboard (stream C, Dilla):** a iniciar — React/Vite em
  `Dashboard/src`; API em `PythonAI/api` é da stream A.
- **Git:** branch `feature/boom-strategy` → `origin` (TMTvision); último
  commit `b0bf124`.
