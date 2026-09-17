# WD-GANN — Arquitetura de Sistema Multi-Agente (v2)

> "Nenhum operador domina todos os conhecimentos ao mesmo tempo. Cada mestre possui uma especialidade, mas todos trabalham para o mesmo objetivo: descobrir a próxima vibração do mercado."

Esta é a mesma filosofia da v1, com a engenharia por baixo reconstruída em quatro pontos.

---

## 0. O que mudou, e porquê

1. **Ferramenta vs. agente.** Metade dos "Masters" da v1 (Geometry, Square of Nine, Time Cycle, Data Scientist, Backtesting) têm skills que são funções matemáticas puras — sem ambiguidade, sem necessidade de julgamento. Torná-los agentes LLM separados custa tokens, adiciona latência, e introduz risco de alucinação onde deveria haver zero. Só ganham por serem agentes os papéis que exigem interpretação real.
2. **Validação empírica.** A v1 assume que a metodologia de Gann funciona. Uma arquitetura séria trata cada técnica — ângulos, Square of Nine, ciclos, e sobretudo astro-ciclos — como uma hipótese a testar contra dados reais, não como verdade adquirida.
3. **Consolidação explícita.** "Consolidação" não era um passo, era o problema mais difícil do sistema escondido atrás de uma seta. Sem algoritmo de consenso e resolução de conflito, o orquestrador está a improvisar.
4. **Dependências.** A lista de MCPs da v1 tem sete exchanges, cinco fontes de notícias e cinco provedores de IA — uma wishlist, não uma arquitetura mínima viável, e não combina com o teu padrão de stacks self-contained.

O resto deste documento resolve os quatro pontos e mapeia tudo para o OpenCode.

---

## 1. Princípio central: separar cálculo de julgamento

| Módulo | Camada | Justificação |
|---|---|---|
| Geometria de Gann (ângulos, projeções) | Tool determinístico | Trigonometria pura — zero ambiguidade |
| Square of Nine | Tool determinístico | Aritmética modular sobre uma espiral |
| Ciclos de tempo | Tool determinístico | Deteção estatística (FFT, autocorrelação) |
| Data Scientist | Tool determinístico / pipeline | ETL e feature engineering — código, não julgamento |
| Backtesting | Tool determinístico | Simulação sobre histórico — reprodutível |
| Trend Master | Agente LLM | Força relativa e continuidade exigem leitura contextual |
| Market Structure Master | Agente LLM | HH/LL e fases de mercado dependem de interpretação |
| Psychology Master | Agente LLM | Julgamento comportamental sobre o diário do utilizador |
| Astro Master | Agente LLM (experimental) | O cálculo de posição planetária é determinístico; só a leitura simbólica é agêntica |
| Risk Master | Híbrido | A matemática de risco é determinística; funciona como veto, nunca como "opinião" |
| Gann (orquestrador) | Agente LLM | Síntese, gestão de conflito, comunicação |

Resultado: de 11 papéis potencialmente-LLM na v1 para **6** (1 orquestrador + 4 agentes interpretativos + 1 gate híbrido). O resto é uma biblioteca de tools partilhada, testável com testes unitários normais, chamada por qualquer agente que precise dela — incluindo o próprio Gann.

## 2. Fluxo do sistema

```mermaid
flowchart TD
    A["Fontes externas<br/>mercado · calendário · astro"] --> B["Núcleo quantitativo<br/>determinístico"]
    A --> C["Agentes interpretativos<br/>LLM"]
    B --> D["Gann — orquestrador<br/>síntese e decisão"]
    C --> D
    D --> E["Risk gate<br/>motor + veto"]
    E --> F["Parecer final<br/>sinal + confiança"]
    G["Camada de validação<br/>scoreboard contínuo"] -. recalibra pesos .-> D
    B -. resultados .-> G
    C -. resultados .-> G
```

A seta pontilhada é o que faltava na v1: o desempenho real de cada técnica realimenta o peso que ela tem na próxima consolidação.

---

## 3. Camada 1 — Núcleo quantitativo (tools, não agentes)

Implementado como biblioteca partilhada (`packages/quant-core` se fores de monorepo), versionada e testada como qualquer outro código teu — sem prompt, sem modelo, sem custo de inferência.

| Tool | Responsabilidade | Entrada → Saída |
|---|---|---|
| `geometry.ts` | Ângulos de Gann (1x1, 2x1, 4x1...), projeções de preço | preço + tempo → ângulos de suporte/resistência |
| `squareOfNine.ts` | Cálculo da espiral, cruzes cardinal/ordinal, graus de rotação | preço → próximos níveis, preço ⇄ grau |
| `timeCycles.ts` | Deteção de ciclo dominante (30/45/60/90/120/144/180/270/360 dias) | série temporal → ciclos ativos + força estatística |
| `dataScience.ts` | Ingestão, limpeza, features, correlação, volatilidade, liquidez | dados brutos → dataset normalizado |
| `backtest.ts` | Simulação histórica, walk-forward, Monte Carlo | estratégia + histórico → relatório de performance |

Cada função devolve dados estruturados (não texto) — os agentes interpretativos e o orquestrador consomem isto como contexto, nunca o recalculam.

## 4. Camada 2 — Agentes interpretativos (LLM)

Estes quatro justificam o custo de um agente porque a saída certa depende de contexto que não cabe numa fórmula.

- **Trend Master** — força e continuidade de tendência; distingue ruído de mudança estrutural real.
- **Market Structure Master** — HH/LL, distribuição vs. acumulação, fase de mercado; exige ler o "carácter" do preço, não só a sua posição.
- **Psychology Master** — analisa o diário de trading do utilizador, deteta padrões de erro recorrentes, verifica disciplina contra as regras definidas.
- **Astro Master (experimental)** — o cálculo de posição planetária em si é determinístico (Swiss Ephemeris / NASA JPL Horizons); o que é agêntico é a leitura simbólica dessa posição. Marca sempre a saída como `experimental: true` e sujeita-a ao mesmo scoreboard da secção 8 — sem exceção, sem vantagem de confiança a priori.

Cada agente devolve um `MasterVerdict` (schema abaixo), nunca prosa livre não estruturada — o orquestrador precisa de campos, não de um parágrafo para reinterpretar.

```typescript
interface MasterVerdict {
  source: 'trend' | 'structure' | 'psychology' | 'astro';
  timestamp: string;
  asset: string;
  timeframe: string;
  signal: 'bullish' | 'bearish' | 'neutral' | 'no_signal';
  confidence: number;        // 0–1, auto-relatado pelo agente
  reasoning: string;          // explicação curta, legível por humanos
  experimental?: boolean;     // true para o Astro Master
}
```

## 5. Risk gate — motor híbrido, nunca "opinião"

Erro comum em arquiteturas multi-agente de trading: tratar o risco como mais um agente que "vota". Isso significa que uma maioria pode, em teoria, votar para ignorar o risco — inaceitável.

- **Motor determinístico** (`riskEngine.ts`): position sizing, stop-loss, reward/ratio, limite de drawdown, exposição máxima por ativo. Números, não opinião.
- **Veto rígido**: se qualquer regra de risco é violada, o Risk Gate bloqueia — o orquestrador não tem autoridade para anular isto.
- **Camada de sanity-check opcional (LLM, fina)**: pode sinalizar risco qualitativo que a matemática não vê ("este setup ignora um evento macro relevante amanhã") — mas isto é um alerta anexado, nunca substitui o veto numérico.

## 6. Gann — o orquestrador

A personalidade da v1 estava certa e mantém-se: nunca calcula, nunca desenha, nunca faz backtest — só decide, comunica e coordena. O que a v2 adiciona é o contrato de como ele faz isso.

```typescript
interface ConsolidatedVerdict {
  asset: string;
  timestamp: string;
  finalSignal: 'bullish' | 'bearish' | 'neutral' | 'no_signal';
  confidence: number;
  contributingVerdicts: MasterVerdict[];
  conflictsDetected: string[];
  riskGateStatus: 'approved' | 'blocked' | 'reduced_size';
  narrative: string;   // a "voz" do Gann — síntese em linguagem natural
}
```

## 7. Motor de consolidação — não é caixa preta

Consenso ponderado, não média simples:

1. Cada `MasterVerdict` entra com um peso = precisão histórica validada dessa técnica, para aquele ativo e timeframe específicos (vem da camada de governança, secção 8) — não um peso fixo escolhido à mão.
2. Se dois agentes discordam acima de um limiar definido (ex.: Trend diz bullish, Structure diz bearish, ambos com confiança > 0.6), o Gann não força uma média falsa — reduz a confiança final e regista o conflito explicitamente em `conflictsDetected`. Um mestre a sério admite desacordo em vez de o mascarar.
3. O Risk Gate corre sempre por último, sobre o resultado já consolidado — nunca antes, nunca em paralelo onde possa ser diluído por votos.

## 8. Camada de governança e validação (a peça que faltava)

Isto é o que transforma "astrologia é controversa" de aviso decorativo em prática real:

- Cada `MasterVerdict` é gravado junto com o resultado real do mercado N períodos depois.
- Scoreboard contínuo por técnica × ativo × timeframe: taxa de acerto, qualidade tipo-Sharpe.
- Técnicas com desempenho fraco ou negativo perdem peso automaticamente na consolidação (secção 7) — não são apagadas, só deixam de pesar tanto. Isto vale igualmente para ângulos de Gann, Square of Nine, ciclos e astro — nenhuma técnica tem estatuto especial só por vir dos livros do Gann.
- É este mecanismo, não uma frase de aviso, que decide honestamente se o módulo Astro acrescenta alguma coisa.

## 9. Dados e memória — adaptado à tua stack

Sem introduzir fornecedores novos onde o que já usas chega:

- **Supabase (Postgres + pgvector + Realtime)** como fonte única da verdade — cobre base de dados relacional, busca por similaridade (padrões de gráfico parecidos) e updates em tempo real sem adicionar Pinecone nem uma segunda base de dados.
- **Redis** só entra se e quando precisares de cache sub-segundo para preços ao vivo — não é dia-1.

Esboço de tabelas:

| Tabela | Propósito |
|---|---|
| `assets` | Ativos acompanhados, configuração por ativo |
| `sessions` | Cada corrida da orquestração (input, timestamp, ativo) |
| `verdicts` | Todos os `MasterVerdict` emitidos, ligados à sessão |
| `outcomes` | Resultado real do mercado N períodos após cada verdict |
| `technique_scores` | Scoreboard da secção 8 — precisão por técnica × ativo × timeframe |
| `cycles_identified` | Ciclos detetados pelo Time Cycle tool |
| `risk_events` | Cada acionamento do Risk Gate (aprovado/bloqueado/reduzido) |
| `journal` | Entradas analisadas pelo Psychology Master |

## 10. MCPs e dados externos — enxuto, reaproveitado

- **Mercado**: já existem servidores MCP open-source maduros que agregam múltiplas exchanges (Binance, KuCoin, Bybit) com dezenas de indicadores técnicos e backtesting embutido. Vale mais avaliar e adaptar um destes do que construir sete integrações de exchange a partir do zero — principalmente na Fase 0.
- **Calendário/notícias**: FRED (Reserve Federal dos EUA) e SEC EDGAR têm APIs públicas oficiais e gratuitas, estáveis o suficiente para depender delas diretamente. Forex Factory e Investing.com normalmente não têm API pública oficial — planeia um fallback via scraping/webhook se precisares deles, não assumas acesso direto.
- **Astro**: Swiss Ephemeris (Astrodienst) ou NASA JPL Horizons — ambos determinísticos, ambos bem estabelecidos, chamados como tool comum, não como "MCP de IA".
- **"Time MCP"** (sessões de mercado — NYSE, LSE, Tóquio...) não precisa de ser um servidor à parte: é configuração estática, fica dentro do Data Scientist tool.
- **"AI MCP"** (OpenAI, Claude, Gemini...) não é bem um conceito de MCP — MCP serve para dar ferramentas/dados a um agente, não para um agente chamar outro LLM como "servidor". Se quiseres suporte multi-modelo, isso é uma decisão de roteamento de modelo ao nível da orquestração — e o OpenCode já suporta isto nativamente por agente (secção 12).

## 11. Enquadramento prático (breve)

Não sou advogado, mas vale ter isto em mente cedo: se este sistema alguma vez sair do uso pessoal para ser mostrado a terceiros, ferramentas comparáveis neste espaço tipicamente deixam bem claro que a saída é informativa, não aconselhamento financeiro, e que o sistema não executa ordens por conta própria. Vale a pena adotar uma prática semelhante desde já — e, se pensares em produtizar isto, vale a pena confirmar com um advogado se a tua jurisdição trata "sinais de trading automatizados" como serviço regulado. Mantém a análise e a execução real de ordens completamente separadas, com aprovação humana explícita enquanto o scoreboard da secção 8 ainda está a acumular histórico.

## 12. Mapeamento concreto para OpenCode

O OpenCode distingue **agentes primários**, **subagentes** e **tools/MCP** — isto mapeia quase 1:1 com as camadas 1 e 2 acima.

- **Gann** → agente `primary` (é quem conversa diretamente contigo).
- **Trend, Structure, Psychology, Astro** → `subagent`, cada um como markdown com frontmatter em `.opencode/agent/`, invocados automaticamente pelo Gann ou manualmente via `@`.
- **Núcleo quantitativo** (geometria, Square of Nine, ciclos, data science, backtesting) → **não são agentes** — são tools chamadas via MCP ou bash, com `permission: { edit: "deny", bash: "deny" }` onde possível, já que só precisam de ler dados e devolver números.
- **Risk gate** → o mesmo padrão: tool determinístico com permissões restritas; nunca deves dar-lhe permissão de `bash`/`edit` sobre execução real de ordens sem um passo de aprovação humana explícito.
- **Modelo por agente**: o OpenCode permite escolher modelo por agente — vale usar um modelo mais leve/rápido para verificações mais simples (ex. Psychology Master a validar regras) e reservar o modelo mais forte para síntese ambígua (Gann, Trend Master).

```json
{
  "$schema": "https://opencode.ai/config.json",
  "agent": {
    "gann": {
      "mode": "primary",
      "model": "<modelo-anthropic-mais-recente-configurado>",
      "prompt": "{file:./prompts/gann.md}"
    },
    "trend-master": {
      "description": "Interpreta força e continuidade de tendência",
      "mode": "subagent",
      "model": "<modelo-anthropic-mais-recente-configurado>",
      "permission": { "edit": "deny", "bash": "deny" }
    },
    "astro-master": {
      "description": "Leitura simbólica de ciclos planetários — experimental",
      "mode": "subagent",
      "permission": { "edit": "deny", "bash": "deny" }
    }
  }
}
```

*(Confirma o identificador exato do modelo na tua configuração do OpenCode — muda com frequência.)*

Um `AGENTS.md` na raiz do projeto pode literalmente ser uma versão condensada da secção 0–1 deste documento — é o "constitution file" que todos os agentes leem como contexto partilhado.

---

## 13. Roadmap faseado

| Fase | Entrega | Porquê primeiro |
|---|---|---|
| **0 — Fundação** | 1 fonte de dados (via MCP existente), schema Postgres, orquestrador a chamar o núcleo quantitativo diretamente, sem subagentes ainda | Prova o caminho ponta-a-ponta antes de multiplicar agentes |
| **1 — Interpretação** | Trend Master + Structure Master + Risk Gate + motor de consolidação real | Já dá um parecer completo e defensável |
| **2 — Governança** | Scoreboard da secção 8, backtesting histórico, pesos dinâmicos | Sem isto, tudo o resto é opinião não testada |
| **3 — Experimental** | Astro Master (rotulado, no scoreboard desde o primeiro dia), Psychology Master | Só depois de haver forma honesta de o avaliar |
| **4 — Produto** | Dashboard Next.js, alertas, Tunnel Analyst / Market Historian / Mathematical Oracle (ver secção 14) | Camadas de valor acrescentado sobre uma base já validada |

## 14. Evolução futura (preservada da v1, agora ancorada à governança)

- **Tunnel Analyst** — interpreta padrões simbólicos de *The Tunnel Thru the Air*, separando referência histórica de leitura de mercado.
- **Market Historian** — compara comportamento atual com ciclos históricos, identifica analogias.
- **Mathematical Oracle** — unifica geometria, ciclos e estatística em cenários probabilísticos.

Diferença face à v1: estes três só entram depois da Fase 2, porque sem scoreboard não há forma de saber se as suas analogias/cenários têm qualquer valor preditivo real — seriam só mais opinião vestida de sofisticação.

---

*Documento pensado para servir de prompt estruturado para o teu agente autónomo (OpenCode). Cada secção numerada pode virar uma tarefa isolada.*
