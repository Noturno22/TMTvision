import { useEffect, useRef, useState } from 'react'
import { apiGet, apiPost } from '../lib/api'
import { Badge, Card, Notice } from '../components/ui'

type ZonemapResult = {
  ok: boolean
  mode: string
  category?: {
    symbol?: string | null
    timeframe?: string | null
    inferred?: boolean
  } | null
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

type JobStep = { pct: number; stage: string; elapsedSec: number }

type ZonemapJob = {
  jobId: string
  mode: string
  status: 'queued' | 'running' | 'done' | 'error'
  pct: number
  stage: string
  steps: JobStep[]
  elapsedSec: number
  error: string | null
  result: ZonemapResult | null
}

type TouchKind = 'diagonal' | 'horizontal'

type TouchesCounts = {
  reject: number
  break: number
  none: number
  buy: number
  sell: number
  diagonal: number
  horizontal: number
  total: number
}

type TouchesResult = {
  ok: boolean
  rows: Record<string, unknown>[]
  counts: TouchesCounts
  kinds: TouchKind[]
  fit: { slope: number; intercept: number; maxResid: number; nAnchors: number } | null
  overlay: string
  warning: string | null
  files: { zonemap: string; catalog: string; overlay: string }
}

// espelho de AUDIT_COLUMNS (VisionMap/python/touch_audit.py)
const TOUCH_COLUMNS = [
  'timestamp', 'bar_index', 'zone_id', 'zone_kind', 'zone_price', 'close',
  'wick_bar', 'wick_price',
  'lado', 'n_toque_na_zona', 'bars_in_touch', 'touch_end_bar',
  'label', 'direcao', 'label_event_bar', 'latencia_bars', 'reaction_atr',
  'atr14', 'angle_deg', 'price_rising', 'ratio', 'source',
]

type Mode = 'extract' | 'auto'

const POLL_MS = 200
const MAX_WAIT_MS = 5 * 60 * 1000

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

function downloadText(text: string, filename: string, mime: string) {
  const url = URL.createObjectURL(new Blob([text], { type: mime }))
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

function rowsToCSV(rows: Record<string, unknown>[], cols: string[]): string {
  const esc = (v: unknown): string => {
    if (v === null || v === undefined) return ''
    const s = String(v)
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
  }
  const lines = [cols.join(',')]
  for (const r of rows) lines.push(cols.map((c) => esc(r[c])).join(','))
  return lines.join('\r\n')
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
  const [job, setJob] = useState<ZonemapJob | null>(null)
  const [result, setResult] = useState<ZonemapResult | null>(null)
  const [elapsedFinal, setElapsedFinal] = useState<number | null>(null)
  const [touches, setTouches] = useState<TouchesResult | null>(null)
  const [touchesBusy, setTouchesBusy] = useState(false)
  const [touchesError, setTouchesError] = useState<string | null>(null)
  const [kinds, setKinds] = useState<Record<TouchKind, boolean>>({
    diagonal: true,
    horizontal: true,
  })
  const runId = useRef(0)
  const touchesId = useRef(0)

  useEffect(() => () => { runId.current += 1 }, [])

  const onFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0] ?? null
    setFile(f)
    setResult(null)
    setJob(null)
    setElapsedFinal(null)
    setError(null)
    setTouches(null)
    setTouchesError(null)
    touchesId.current += 1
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
    const current = ++runId.current
    setBusy(true)
    setError(null)
    setResult(null)
    setJob(null)
    setElapsedFinal(null)
    setTouches(null)
    setTouchesError(null)
    touchesId.current += 1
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
      const path = mode === 'extract' ? '/api/zonemap/extract' : '/api/zonemap/auto'
      const started = await apiPost<{ jobId: string }>(`${path}?wait=false`, body)
      if (runId.current !== current) return
      setJob({
        jobId: started.jobId,
        mode,
        status: 'queued',
        pct: 0,
        stage: 'Na fila',
        steps: [],
        elapsedSec: 0,
        error: null,
        result: null,
      })

      const t0 = Date.now()
      while (Date.now() - t0 < MAX_WAIT_MS) {
        await new Promise((r) => setTimeout(r, POLL_MS))
        if (runId.current !== current) return
        const snap = await apiGet<ZonemapJob>(`/api/zonemap/jobs/${started.jobId}`)
        if (runId.current !== current) return
        setJob(snap)
        if (snap.status === 'done') {
          setResult(snap.result)
          setElapsedFinal(snap.elapsedSec)
          setJob(null)
          // auto: extract/auto concluiu -> roda os toques sozinho (§ plano
          // 2026-12-27) e mostra o PNG; o botao vira "Recalcular toques".
          if (snap.result?.files?.zonemap) {
            void runTouches(snap.result.files.zonemap, kinds)
          }
          return
        }
        if (snap.status === 'error') {
          setError(snap.error || 'falha no processamento')
          setJob(null)
          return
        }
      }
      setError('Tempo limite atingido aguardando o processamento.')
      setJob(null)
    } catch (err) {
      if (runId.current === current) {
        setError(err instanceof Error ? err.message : String(err))
        setJob(null)
      }
    } finally {
      if (runId.current === current) setBusy(false)
    }
  }

  const runTouches = async (
    zonemapPath: string,
    k: Record<TouchKind, boolean>,
  ) => {
    const list = (['diagonal', 'horizontal'] as TouchKind[]).filter((x) => k[x])
    if (list.length === 0) return
    const id = ++touchesId.current
    setTouchesBusy(true)
    setTouchesError(null)
    try {
      const body = await apiPost<TouchesResult>('/api/zonemap/touches', {
        zonemapPath,
        kinds: list,
      })
      if (id !== touchesId.current) return // resposta obsoleta (novo toggle/run)
      setTouches(body)
    } catch (err) {
      if (id !== touchesId.current) return
      setTouchesError(err instanceof Error ? err.message : String(err))
    } finally {
      if (id === touchesId.current) setTouchesBusy(false)
    }
  }

  const loadTouches = () => {
    if (!result?.files.zonemap) return
    void runTouches(result.files.zonemap, kinds)
  }

  const toggleKind = (kind: TouchKind) => {
    const next = { ...kinds, [kind]: !kinds[kind] }
    if (!next.diagonal || !next.horizontal) return // pelo menos um ativo
    setKinds(next)
    // trocar o toggle recalcula se ja houver resultado (plano 2026-12-27)
    if (result?.files.zonemap) void runTouches(result.files.zonemap, next)
  }

  const s = result?.summary
  const jsonURL = result
    ? `data:application/json;charset=utf-8,${encodeURIComponent(
        JSON.stringify(result.zonemap, null, 2),
      )}`
    : null
  const pct = job ? Math.min(100, Math.max(0, job.pct)) : 0
  const queued = job?.status === 'queued'
  const steps = job?.steps ?? []
  const currentStep = steps.length > 0 ? steps[steps.length - 1] : null
  const etaSec =
    job && !queued && job.pct > 1 && job.elapsedSec > 0
      ? (job.elapsedSec * (100 - job.pct)) / job.pct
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
              disabled={busy}
              className={`pill ${mode === 'extract' ? 'bg-warn text-panel' : 'bg-panel2 text-muted hover:text-white'}`}
            >
              Extrair da imagem
            </button>
            <button
              type="button"
              onClick={() => setMode('auto')}
              disabled={busy}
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
          type="file"
          accept="image/*"
          disabled={busy}
          onChange={onFile}
          className="block w-full text-xs text-muted file:mr-3 file:cursor-pointer file:rounded-md file:border-0 file:bg-warn file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-panel disabled:opacity-50"
        />

        {mode === 'auto' && (
          <div className="mt-3 grid gap-2 sm:grid-cols-3">
            <label className="text-[11px] text-muted">
              CSV M15 (vazio = dataset/XAUUSD_M15.csv)
              <input
                value={m15}
                disabled={busy}
                onChange={(e) => setM15(e.target.value)}
                placeholder="dataset/XAUUSD_M15.csv"
                className="mt-1 w-full rounded-md border border-line bg-panel2 px-2 py-1.5 font-mono text-[11px] text-white"
              />
            </label>
            <label className="text-[11px] text-muted">
              Inicio (YYYY-MM-DD)
              <input
                value={start}
                disabled={busy}
                onChange={(e) => setStart(e.target.value)}
                placeholder="2026-12-01"
                className="mt-1 w-full rounded-md border border-line bg-panel2 px-2 py-1.5 font-mono text-[11px] text-white"
              />
            </label>
            <label className="text-[11px] text-muted">
              Fim (causal)
              <input
                value={end}
                disabled={busy}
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
            {busy ? 'Processando...' : 'Gerar zonemap'}
          </button>
        </div>

        {error && (
          <div className="mt-3">
            <Notice tone="error">{error}</Notice>
          </div>
        )}
      </Card>

      {job && (
        <Card
          title={`Progresso — ${job.mode === 'extract' ? 'extração da imagem' : 'auto-zonemap'}`}
          right={
            <Badge tone="accent" pulse>
              {queued ? 'na fila' : `${Math.round(pct)}%`}
            </Badge>
          }
        >
          <div
            className="h-2.5 w-full overflow-hidden rounded-full bg-panel2"
            role="progressbar"
            aria-valuenow={Math.round(pct)}
            aria-valuemin={0}
            aria-valuemax={100}
          >
            <div
              className={`h-full rounded-full bg-warn transition-[width] duration-200 ease-out${
                queued ? ' w-full animate-pulse opacity-60' : ''
              }`}
              style={queued ? undefined : { width: `${pct}%` }}
            />
          </div>
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px]">
            <span className="font-medium text-white">
              {currentStep?.stage ?? job.stage}
            </span>
            <span className="font-mono text-muted">
              {Math.round(pct)}% · {job.elapsedSec.toFixed(1)}s
              {etaSec != null && <> · ETA {etaSec < 10 ? etaSec.toFixed(1) : Math.round(etaSec)}s</>}
              {' · '}job {job.jobId}
            </span>
          </div>
          {steps.length > 0 && (
            <ol className="mt-3 space-y-1 border-t border-line pt-2 text-[10px] text-muted">
              {steps.slice(-6).map((step, i, arr) => {
                const isCurrent = i === arr.length - 1
                return (
                  <li
                    key={`${step.stage}-${i}`}
                    className={`flex items-center gap-2 ${isCurrent ? 'text-white' : 'opacity-70'}`}
                  >
                    <span
                      className={`w-9 text-right font-mono ${isCurrent ? 'text-warn' : 'text-muted'}`}
                    >
                      {Math.round(step.pct)}%
                    </span>
                    <span className={`truncate ${isCurrent ? 'font-medium' : ''}`}>{step.stage}</span>
                    <span className="ml-auto font-mono">{step.elapsedSec.toFixed(1)}s</span>
                  </li>
                )
              })}
            </ol>
          )}
        </Card>
      )}

      {preview && (
        <Card title="Imagem enviada">
          <img src={preview} alt="preview" className="max-h-72 w-auto rounded-md border border-line" />
        </Card>
      )}

      {result && s && (
        <Card
          title={`Resultado — ${result.mode === 'extract' ? 'zone_extractor' : 'auto_zonemap'}`}
          right={
            <div className="flex items-center gap-2">
              {elapsedFinal != null && <Badge tone="neutral">{elapsedFinal.toFixed(1)}s</Badge>}
              <Badge tone={s.passed === false ? 'warn' : 'up'}>
                {s.passed === false ? 'REF parcial' : 'ok'}
              </Badge>
            </div>
          }
        >
          <div className="mb-3 flex flex-wrap gap-2 text-[11px]">
            {result.category?.timeframe && (
              <Badge tone="accent">
                {result.category.symbol ?? 'Geral'} · {result.category.timeframe}
              </Badge>
            )}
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
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => toggleKind('diagonal')}
                aria-pressed={kinds.diagonal}
                className={`pill ${kinds.diagonal ? 'bg-warn text-panel' : 'bg-panel2 text-muted hover:text-white'}`}
              >
                Diagonais
              </button>
              <button
                type="button"
                onClick={() => toggleKind('horizontal')}
                aria-pressed={kinds.horizontal}
                className={`pill ${kinds.horizontal ? 'bg-warn text-panel' : 'bg-panel2 text-muted hover:text-white'}`}
              >
                Horizontais
              </button>
            </div>
            <button
              type="button"
              onClick={loadTouches}
              disabled={touchesBusy}
              className="rounded-md border border-warn/60 bg-warn/15 px-3 py-1.5 text-[11px] font-semibold text-warn hover:bg-warn/25 disabled:opacity-50"
            >
              {touchesBusy
                ? 'Calculando toques...'
                : touches
                  ? 'Recalcular toques'
                  : 'Ver toques/reações'}
            </button>
          </div>

          {touchesError && (
            <div className="mt-3">
              <Notice tone="error">{touchesError}</Notice>
            </div>
          )}

          {touches && (
            <div className="mt-3 space-y-3 border-t border-line pt-3">
              <div className="flex flex-wrap gap-2 text-[11px]">
                <Badge tone="warn">REJECT {touches.counts.reject}</Badge>
                <Badge tone="accent">BREAK {touches.counts['break']}</Badge>
                <Badge tone="neutral">NONE {touches.counts.none}</Badge>
                <Badge tone="neutral">D {touches.counts.diagonal}</Badge>
                <Badge tone="neutral">H {touches.counts.horizontal}</Badge>
                <Badge tone="up">BUY {touches.counts.buy}</Badge>
                <Badge tone="down">SELL {touches.counts.sell}</Badge>
                <Badge tone="neutral">total {touches.counts.total}</Badge>
                {touches.fit && (
                  <Badge tone="neutral">
                    fit {touches.fit.nAnchors} ânc · {touches.fit.maxResid.toFixed(1)}px
                  </Badge>
                )}
              </div>
              {touches.warning && <Notice tone="warn">{touches.warning}</Notice>}
              <img
                src={touches.overlay}
                alt="overlay de toques e reações"
                className="w-full rounded-md border border-line"
              />
              <button
                type="button"
                onClick={() =>
                  downloadText(
                    rowsToCSV(touches.rows, TOUCH_COLUMNS),
                    'touch_catalog.csv',
                    'text/csv;charset=utf-8',
                  )
                }
                className="rounded-md border border-line bg-panel2 px-3 py-1.5 text-[11px] text-white hover:text-warn"
              >
                Baixar touch_catalog.csv
              </button>
            </div>
          )}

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
