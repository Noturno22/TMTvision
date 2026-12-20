# HANDOFF — Linha D13 do bigmap (ponto H10/D8 → rótulo "2") — 2026-12-20

> Stream A (CEO/VisionMap). Sessão interrompida no meio da implementação.
> `AGENTS.md` vale (§3 git, §4 qualidade, §7.2 «minha vez»).
> Continuar exatamente do checklist §5 abaixo, sem reexplicar contexto.

## 1. Objetivo (pedido do usuário)

O usuário conferiu `VisionMap/output/overlays/bigmap_at__2030.overlay.png`
e pediu (2026-12-19/20): traçar **uma diagonal que ainda não está no
overlay**, começando **no ponto H10 onde está o rótulo `D8 r=1.0`** e
**terminando no rótulo "2"** do eixo temporal (canto inferior direito).

Histórico das respostas do usuário (para não perguntar de novo):
1. Feedback inicial: «quase perfeito, apenas uma linha diagonal não
   traçada que iria do ponto H10 onde temos D8 r=1 até a parte inferior
   do canto esquerdo».
2. Eu apresentei 3 candidatas marcadas em imagem
   (`%TEMP%\opencode\candidatos.png`: A=ciano vertical V0, B=azul até
   x≈244, C=magenta até (0,512)) → ele escolheu **C**.
3. Correção final (vale como spec): **«a linha é a azul e começou no
   ponto certo, agora deve terminar até ao rótulo 2»** → ou seja:
   **começo de B = ponto (20,277) ✓ confirmado; fim = rótulo "2"**.

## 2. Especificação da linha (definida)

| Campo | Valor |
|---|---|
| de | `(20.0, 277.0)` — ponto H10/D8 (mesmo from-point de D8) |
| até | `(925.0, 502.0)` — borda direita do plot (x=925.5 é a borda), encostando no rótulo "2" |
| slope pixel | (502−277)/(925−20) = **0,2486 ≈ 0,249** = slope exato das ratio 0.5 (D5/D7) |
| ratio | `0.5` (Gann 1×2), `angle_deg: 26.57` (= atan 0,5, convenção de D7) |
| id | **`D13`** (D0–D12 já existem) |
| honestidade | **NÃO detectada na imagem** → `support_px: 0`, `confidence: 0.0`, `manual: true` + `note` explicando |
| rótulo | `label_offset: [180, 60]` → rótulo em (200,337) — **obrigatório**, senão cobre o rótulo `D8 r=1.0` (mesmo from-point, deslocamento padrão (7,18) é igual ao de D8) |

Localização do rótulo "2" (medido na imagem): glifo em
**x≈930–937, y≈500–507** (à direita da borda vertical x=925–926 que
atravessa a imagem toda). Por isso o fim em (925,502).

## 3. Análise já concluída (não refazer)

- **A linha NÃO existe no screenshot** `magic/bigmap até 2030.png`
  (arquivo de 2026-12-15 — provavelmente desenhada no TradingView depois
  da captura): perfil de cinza ao longo de (20,277)→(925,502) com band ±2:
  **30/50 amostras brancas (255)**; escuridões só em cruzamentos
  (H11, D5, candles, fan do canto). Thresholds 140/150/220 não acham
  nada contínuo.
- **Todo o resto do overlay está completo** (verificado 3 formas):
  Hough sem diagonal faltando (≥80 px), diff original×overlay com
  **0 pixels não-tracados** na região x<560, y 277–512, e amostragem de
  colunas confirmando que todas as linhas do original = D0–D12 + H + V.
- **Overlay atual**: 13 D + 16 H + 8 V, todos desenhados = 1,00
  (verificação por cor específica em `check_drawn.py`), REF 16/16 passed.
- **Único problema real de render**: rótulos empilham no from-point
  (D2 coberto por D8; D10 coberto por D12; D13 cobriria D8) → origem do
  suporte a `label_offset`.
- Candidatas A/B/C da imagem: A = V0 (vertical, existe e está traçada em
  ciano), B/C não existem no original — descartadas pelo usuário.

## 4. Estado atual (CONCLUÍDO 2026-12-20 — passos 1–8, nada commitado)

- [x] **`VisionMap/python/zone_extractor.py` — EDIT APLICADO** em
  `render_overlay` (linhas ~752): rótulo de diagonal agora usa
  `ox, oy = dg.get("label_offset") or (7, 18)` (default inalterado,
  retro-compatível).
- [x] zonemap `D13` (passo 1) — D13 após D12, nodes 147→163 (passo 3)
- [x] teste novo (passo 2) — `test_render_overlay_label_offset`;
  janela do controle ajustada 36→38 pela sessão Passo 2 (Fortuna):
  caixas PASSADO/FUTURO terminam na linha 37
- [x] `--add-nodes` (passo 3) — `nodes: 163`
- [x] regenerar overlay (passo 4/5) — `H=16 D=14 N=163`
- [x] verificação numérica (passo 5/6) — vermelho contínuo
  (20,277)→(925,502) = **0,9735** das colunas (> 0,95); colunas
  restantes = caixa do rótulo D13 + marcadores magneta de cruzamento +
  linha chart center (desenhados depois, por design). Rótulo D13 em
  (200,337) e D8 `r=1.0` intacto (recortes visuais conferidos);
  `ZoneMap.model_validate` OK.
- [x] suíte (passo 6/7) — **305 passed** (baseline 301 + teste novo +
  3 testes de calibração M5/M15/M30 da sessão Passo 2)
- [x] `dica.txt` (passo 7/8) — linha STREAM A anexada
- [ ] commit **só se o usuário pedir** (passo 8/9)

Nada commitado até aqui. Nenhum arquivo de outra stream tocado
(`touch_audit.py`, `signal_r1`, `DECISIONS.md`, `ref_levels.py`,
`MQL5/**` intactos).

**Aviso:** `test_zone_extractor.py` contém também os 3 testes novos da
sessão Passo 2 (Fortuna) — se o pedido de commit vier, avisar antes de
stagear o arquivo (ou stagear junto e mencionar na mensagem).

## 5. Checklist de continuação (em ordem, com comandos)

Raiz: `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5`
Python: `& "PythonAI\.venv\Scripts\python.exe"`

1. **Início de sessão (§5 do AGENTS.md):** `.\sync.ps1` (pull+push
   automático), `git status`, anunciar em `dica.txt`
   (`STREAM A ...`), ler este handoff + README do CEO.
2. **Adicionar D13** em `VisionMap/python/zones/zonemap_bigmap.json`
   (inserir após o objeto `D12`, antes de `],` que fecha `diagonals` —
   hoje nas linhas ~468–489; JSON indent=2, final do array é
   `"confidence": 1.0\n    }` seguido de `  ],`):

```json
    {
      "id": "D13",
      "anchor": "top",
      "anchor_point": {
        "x": 20.0,
        "y": 277.0
      },
      "from": {
        "x": 20.0,
        "y": 277.0
      },
      "to": {
        "x": 925.0,
        "y": 502.0
      },
      "ratio": 0.5,
      "ratio_estimated": false,
      "angle_deg": 26.57,
      "support_px": 0,
      "confidence": 0.0,
      "manual": true,
      "note": "manual: linha pedida pelo usuario (ponto H10/D8 -> rotulo 2); nao detectada no screenshot 2026-12-15 (suporte 0)",
      "label_offset": [
        180,
        60
      ]
    }
```

   (campo extra é seguro: `ZoneMap` pydantic usa `extra="allow"` e
   `diagonals: list[dict[str, Any]]` — `schemas.py:184`.)

3. **Teste novo** em `VisionMap/python/tests/test_zone_extractor.py`
   (colar depois de `test_render_overlay_uses_chart_center_pixel_x`,
   ~linha 221; seguir estilo `_blank`/`_count_color` já usados):

```python
def test_render_overlay_label_offset():
    img = _blank(400, 300)
    zm = {
        "roi": {"x0": 0, "y0": 0, "x1": 399, "y1": 299},
        "horizontals": [], "verticals": [], "zones": [],
        "diagonals": [
            {"id": "D0", "from": {"x": 10.0, "y": 10.0},
             "to": {"x": 310.0, "y": 60.0}, "ratio": 0.5,
             "label_offset": [150, 40]},
        ],
    }
    out = render_overlay(zm, img)
    # caixa preta do rotulo deslocada perto de (10+150, 10+40)
    win = out[36:56, 150:230]
    assert _count_color(win, (0, 0, 0)) > 50
    # sem offset a mesma janela fica limpa (controle)
    zm["diagonals"][0].pop("label_offset")
    out2 = render_overlay(zm, img)
    assert _count_color(out2[36:56, 150:230], (0, 0, 0)) == 0
```

4. **Recalcular nodes** (D13 cria cruzamentos novos):
   `& "PythonAI\.venv\Scripts\python.exe" -m VisionMap.python.zone_extractor --add-nodes VisionMap\python\zones\zonemap_bigmap.json`
   (esperado: nodes sobem de 147; imprimirá `nodes: N ...`).

5. **Regenerar overlay:**
   `& "PythonAI\.venv\Scripts\python.exe" -m VisionMap.python.auto_zonemap --render VisionMap\python\zones\zonemap_bigmap.json --overlay VisionMap\output\overlays\bigmap_at__2030.overlay.png --bg-image "magic\bigmap até 2030.png"`
   (esperado: `overlay: ... | H=16 D=14 N=...`).

6. **Verificação numérica** (script curto com `imread_u`):
   - vermelho contínuo ao longo de (20,277)→(925,502) (banda ±3,
     `near(cor,(0,0,255))` > 0,95);
   - caixa preta do rótulo `D13 r=0.5` perto de (200,337) **e** rótulo
     `D8 r=1.0` ainda visível perto de (27,295);
   - `ZoneMap.model_validate` do JSON passa.
   - Conferência visual: abrir o PNG gerado.

7. **Suíte verde** (§3.5): `& "PythonAI\.venv\Scripts\python.exe" -m pytest VisionMap/python/tests -q`
   — baseline atual **301 passed** (README 2026-12-20); com o teste novo
   deve virar **302**. Se tocar em `PythonAI/`: rodar também
   `pytest PythonAI/tests` (203).

8. **`dica.txt` — anexar no fim** (1–2 linhas, ex.):
   `STREAM A: bigmap D13 manual (20,277)->(925,502) ratio 0.5 pedido do usuario (H10/D8 -> rotulo 2); label_offset no render; nodes+overlay regenerados; suíte N passed. Nao detectada no screenshot 2026-12-15 (suporte 0, manual=true).`

9. **Commit só com pedido explícito do usuário** (§3): prefixo
   `[VISIONMAP]`, stage só dos arquivos alterados
   (`VisionMap/python/zone_extractor.py`,
   `VisionMap/python/zones/zonemap_bigmap.json`,
   `VisionMap/python/tests/test_zone_extractor.py`,
   `VisionMap/output/overlays/bigmap_at__2030.overlay.png`,
   este handoff + `dica.txt` + `Colaboradores/CEO/README.md`).

## 6. Riscos / avisos

- **`touch_audit` (sessão paralela)** audita `zonemap_bigmap` × M15 —
  D13 entra como linha a mais nos próximos audios deles; não editar
  `touch_audit.py`/testes (arquivo alheio sujo). Aviso em `dica.txt`
  cobre isso.
- **`DECISIONS.md`:** D36/D37 já tomados (sessão «item 2 diagonais») —
  próximo número livre **D38+**; este trabalho é conteúdo de zonemap,
  não precisa de entrada de decisão (documentado aqui + dica).
- **Re-extração futura** do bigmap apagaria D13 (não está na imagem) —
  por isso `manual: true` + `note`; quem re-extrair deve religar o
  registro manual.
- Overlay anterior (01:13) é o que o usuário viu; o novo overlay só
  muda +1 diagonal + rótulo D13 + nodes.

## 7. Arquivos

| Arquivo | Papel |
|---|---|
| `VisionMap/python/zone_extractor.py` | **já editado** (`label_offset` em `render_overlay`) |
| `VisionMap/python/zones/zonemap_bigmap.json` | adicionar D13 (passo 2) |
| `VisionMap/python/tests/test_zone_extractor.py` | teste novo (passo 3) |
| `VisionMap/output/overlays/bigmap_at__2030.overlay.png` | regenerar (passo 5) |
| `magic/bigmap até 2030.png` | fonte (não alterar) |
| `%TEMP%\opencode\candidatos.png`, `sbs_left.png`, `sbs_edge.png`, `check_drawn.py`, `color_check.py`, `untraced_left.py` | artefatos da análise (descartáveis) |
