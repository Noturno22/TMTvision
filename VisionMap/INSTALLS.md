# INSTALLS — Instalações por fase (VisionMap)

> Regra (D8): nada instalado antes da fase que precisa.
> Ambiente: `PythonAI/.venv` existente (Python com numpy, pandas, pytest, fastapi, metatrader5).

## Status do ambiente (verificado 2026-12-16)

**Já instalados (não precisa nada):**
`numpy 2.5.5`, `pandas 3.1.2`, `pytest 9.2.0`, `fastapi`, `uvicorn`,
`metatrader5 5.0.6231`, `pydantic`, `python-dotenv`, `pyyaml`

**Ferramentas do sistema:**
- `winget` — ✅ disponível
- `choco` — ❌ não instalado (não precisa)
- `tesseract` — ❌ não instalado (opcional, adiado)

---

## Por fase

### Fase 0 — Extrator de zonas

```powershell
.\PythonAI\.venv\Scripts\python.exe -m pip install opencv-python
```

| Pacote | Para quê | Tamanho |
|---|---|---|
| `opencv-python` | HoughLinesP, LSD, imread, cor (zonas rosadas) | ~60 MB |

**Opcional (adiar — só se OCR de eixo se mostrar necessário):**
```powershell
winget install --id UB-Mannheim.TesseractOCR   # binário
.\PythonAI\.venv\Scripts\python.exe -m pip install pytesseract
```
*Por que adiar: MT5 `ChartScreenShot` + propriedades do gráfico dão preço↔pixel direto;
os 26 REF_LEVELS já estão transcritos. Tesseract só seria útil para screenshots
genéricos do TradingView sem calibração conhecida.*

### Fase 1 — Walker + features

**Nenhuma instalação.** numpy + pandas já presentes.
(CSV para dataset; `pyarrow` para parquet seria opcional — não instalar agora.)

### Fase 2 — Modelo

```powershell
.\PythonAI\.venv\Scripts\python.exe -m pip install lightgbm scikit-learn
```

| Pacote | Para quê | Tamanho |
|---|---|---|
| `lightgbm` | classificador REJECT/BREAK/NONE | ~3 MB |
| `scikit-learn` | **obrigatório** — `LGBMClassifier` (`lightgbm.sklearn` levanta `LightGBMError` sem ele) + métricas (`f1_score`, `log_loss`, `permutation_importance`) | ~10 MB |

*Instalado em 2026-12-17: lightgbm 4.7.0, scikit-learn 1.10.0 (+ scipy, narwhals, joblib, threadpoolctl, cloudpickle).*

**Alternativa (se lightgbm der problema de compilação no Windows):**
só `scikit-learn` já traz GradientBoosting/LogisticRegression — baseline
suficiente. LightGBM é preferido por speed/quality (é o usado em
`VisionMap/python/model.py`).

### Fase 3 — Ao vivo MT5

**Nenhuma instalação.** FastAPI + uvicorn já presentes (rota `POST /ai/score`
entra na app existente `PythonAI/api/app.py`).

### Fase 4 — Leitura web (Playwright)

```powershell
.\PythonAI\.venv\Scripts\python.exe -m pip install playwright
.\PythonAI\.venv\Scripts\python.exe -m playwright install chromium
```

| Item | Para quê | Tamanho |
|---|---|---|
| `playwright` (pip) | API de browser automation (screenshot) | ~40 MB |
| `chromium` (browser) | navegador para abrir TradingView/Exness | ~150 MB |

*Não usar para enviar ordens (D3) — só screenshot/leitura.*

---

## Resumo rápido

| Fase | Comando | Total |
|---|---|---|
| **0** | `pip install opencv-python` | ~60 MB |
| **1** | *(nada)* | 0 |
| **2** | `pip install lightgbm scikit-learn` | ~13 MB |
| **3** | *(nada)* | 0 |
| **4** | `pip install playwright` + `playwright install chromium` | ~190 MB |
| opcional | Tesseract via winget + pytesseract | ~30 MB |

## Verificação pós-instalação

```powershell
# Fase 0
.\PythonAI\.venv\Scripts\python.exe -c "import cv2; print(cv2.__version__)"

# Fase 2
.\PythonAI\.venv\Scripts\python.exe -c "import lightgbm, sklearn; print(lightgbm.__version__, sklearn.__version__)"

# Fase 4
.\PythonAI\.venv\Scripts\python.exe -c "import playwright; print('ok')"
.\PythonAI\.venv\Scripts\python.exe -m playwright install --dry-run
```

## Rollback

```powershell
.\PythonAI\.venv\Scripts\python.exe -m pip uninstall -y opencv-python
.\PythonAI\.venv\Scripts\python.exe -m pip uninstall -y lightgbm
.\PythonAI\.venv\Scripts\python.exe -m pip uninstall -y playwright
```
(Não afeta o resto do projeto — nenhuma dependência existente depende desses pacotes.)
