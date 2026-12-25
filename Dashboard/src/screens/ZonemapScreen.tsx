import { useRef, useState } from 'react'
import { apiPost } from '../lib/api'
import { Badge, Card, Notice, Spinner } from '../components/ui'

type ZonemapResult = {
  ok: boolean
  mode: string
  summary: {
    horizontals?: number
    verticals?: number
    diagonals?: number
    zones?: number
    nodes?: number
    refMatched?: number | null
    refTotal?: number | null
    passed?: boolean | null
    pivots?: number | null
    timeRange?: { start?: string; end?: string } | null
  }
  zonemap: Record<string, unknown>
  overlay: string
  files: { dir?: string; zonemap?: string; overlay?: string }
  m15?: string
}

type Mode = 'extract' | 'auto'

function readFileAsDataURL(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const r = new FileReader()
    r.onload = () => resolve(String(r.result))
    r.onerror = () => reject(r.error ?? new Error('falha ao ler o arquivo'))
    r.readAsDataURL(file)
  })
}

function downloadDataURL(url: string, filename: string) {
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
}

export default function ZonemapScreen() {
  const [mode, setMode] = useState<Mode>('extract')
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [m15, setM15] = useState('')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<ZonemapResult | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const onFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0] ?? null
    setFile(f)
    setResult(null)
    setError(null)
    if (f) {
      try {
        setPreview(await readFileAsDataURL(f))
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err))
      }
    } else {
      setPreview(null)
    }
  }

  const generate = async () => {
    if (!file || !preview) {
      setError('Selecione uma imagem de grafico primeiro.')
      return
    }
    setBusy(true)
    setError(null)
    setResult(null)
    try {
      const body =
        mode === 'extract'
          ? { image: preview, name: file.name }
          : {
              image: preview,
              name: file.name,
              m15: m15.trim() || undefined,
              start: start || undefined,
              end: end || undefined,
            }
      const res = await apiPost<ZonemapResult>(
        mode === 'extract' ? '/api/zonemap/extract' : '/api/zonemap/auto',
        body,
      )
      setResult(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setBusy(false)
    }
  }

  const s = result?.summary
  const jsonURL = result
    ? `data:application/json;charset=utf-8,${encodeURIComponent(
        JSON.stringify(result.zonemap, null, 2),
      )}`
    : null

  return (
    <div className="space-y-4">
      <Card
        title="Zonemap — upload de imagem"
        right={
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setMode('extract')}
              className={`pill ${mode === 'extract' ? 'bg-warn text-panel' : 'bg-panel2 text-muted hover:text-white'}`}
            >
              Extrair da imagem
            </button>
            <button
              type="button"
              onClick={() => setMode('auto')}
              className={`pill ${mode === 'auto' ? 'bg-warn text-panel' : 'bg-panel2 text-muted hover:text-white'}`}
            >
              Auto-zonemap (CSV M15)
            </button>
          </div>
        }
      >
        <p className="mb-3 text-[11px] leading-relaxed text-muted">
          {mode === 'extract'
            ? 'Analisa a propria imagem (linhas, diagonais, gate Gann ±20%) e devolve o zonemap + overlay desenhado por cima.'
            : 'Gera o zonemap a partir dos pivots do CSV M15 (causal, sem lookahead) e usa a imagem como fundo do overlay.'}
        </p>

        <input
          ref={inputRef}
          type="file"
          accept="image/*"
          onChange={onFile}
          className="block w-full text-xs text-muted file:mr-3 file:cursor-pointer file:rounded-md file:border-0 file:bg-warn file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-panel"
        />

        {mode === 'auto' && (
          <div className="mt-3 grid gap-2 sm:grid-cols-3">
            <label className="text-[11px] text-muted">
              CSV M15 (vazio = dataset/XAUUSD_M15.csv)
              <input
                value={m15}
                onChange={(e) => setM15(e.target.value)}
                placeholder="dataset/XAUUSD_M15.csv"
                className="mt-1 w-full rounded-md border border-line bg-panel2 px-2 py-1.5 font-mono text-[11px] text-white"
              />
            </label>
            <label className="text-[11px] text-muted">
              Inicio (YYYY-MM-DD)
              <input
                value={start}
                onChange={(e) => setStart(e.target.value)}
                placeholder="2026-12-01"
                className="mt-1 w-full rounded-md border border-line bg-panel2 px-2 py-1.5 font-mono text-[11px] text-white"
              />
            </label>
            <label className="text-[11px] text-muted">
              Fim (causal)
              <input
                value={end}
                onChange={(e) => setEnd(e.target.value)}
                placeholder="2026-12-10"
                className="mt-1 w-full rounded-md border border-line bg-panel2 px-2 py-1.5 font-mono text-[11px] text-white"
              />
            </label>
          </div>
        )}

        <div className="mt-3 flex items-center gap-3">
          <button
            type="button"
            onClick={generate}
            disabled={busy || !file}
            className="rounded-md bg-warn px-4 py-2 text-xs font-bold text-panel disabled:opacity-50"
          >
            {busy ? 'Gerando...' : 'Gerar zonemap'}
          </button>
          {busy && <Spinner label="Analisando imagem..." />}
        </div>

        {error && (
          <div className="mt-3">
            <Notice tone="error">{error}</Notice>
          </div>
        )}
      </Card>

      {preview && (
        <Card title="Imagem enviada">
          <img src={preview} alt="preview" className="max-h-72 w-auto rounded-md border border-line" />
        </Card>
      )}

      {result && s && (
        <Card
          title={`Resultado — ${result.mode === 'extract' ? 'zone_extractor' : 'auto_zonemap'}`}
          right={
            <Badge tone={s.passed === false ? 'warn' : 'up'}>
              {s.passed === false ? 'REF parcial' : 'ok'}
            </Badge>
          }
        >
          <div className="mb-3 flex flex-wrap gap-2 text-[11px]">
            <Badge tone="neutral">H {s.horizontals ?? 0}</Badge>
            <Badge tone="neutral">V {s.verticals ?? 0}</Badge>
            <Badge tone="neutral">D {s.diagonals ?? 0}</Badge>
            <Badge tone="neutral">Z {s.zones ?? 0}</Badge>
            <Badge tone="neutral">N {s.nodes ?? 0}</Badge>
            {s.pivots != null && <Badge tone="neutral">pivots {s.pivots}</Badge>}
            {s.refTotal ? (
              <Badge tone="neutral">
                REF {s.refMatched}/{s.refTotal}
              </Badge>
            ) : null}
            {s.timeRange?.start && (
              <Badge tone="neutral">
                {String(s.timeRange.start).slice(0, 10)} → {String(s.timeRange.end ?? '').slice(0, 10)}
              </Badge>
            )}
          </div>

          <img
            src={result.overlay}
            alt="overlay do zonemap"
            className="w-full rounded-md border border-line"
          />

          <div className="mt-3 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => downloadDataURL(result.overlay, 'zonemap_overlay.png')}
              className="rounded-md border border-line bg-panel2 px-3 py-1.5 text-[11px] text-white hover:text-warn"
            >
              Baixar overlay.png
            </button>
            {jsonURL && (
              <button
                type="button"
                onClick={() => downloadDataURL(jsonURL, 'zonemap.json')}
                className="rounded-md border border-line bg-panel2 px-3 py-1.5 text-[11px] text-white hover:text-warn"
              >
                Baixar zonemap.json
              </button>
            )}
          </div>

          {result.files.dir && (
            <p className="mt-2 truncate font-mono text-[10px] text-muted" title={result.files.dir}>
              artefatos: {result.files.dir}
            </p>
          )}
        </Card>
      )}
    </div>
  )
}
