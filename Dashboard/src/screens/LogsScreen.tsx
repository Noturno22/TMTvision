import { useEffect, useMemo, useState } from 'react'
import { apiGet } from '../lib/api'
import { useLive } from '../lib/live'
import { Badge, Card, Empty, Notice, Spinner } from '../components/ui'
import { dt } from '../lib/format'
import type { LogFilePayload, LogsPayload } from '../lib/types'

const TONE: Record<string, 'up' | 'down' | 'warn' | 'accent' | 'live' | 'neutral'> = {
  SIGNAL_DETECTED: 'accent',
  ORDER_PLACED: 'warn',
  ORDER_FILLED: 'warn',
  SL_HIT: 'down',
  TP_HIT: 'up',
  TRAIL_MOVED: 'accent',
  BREAKEVEN: 'up',
  PARTIAL_CLOSE: 'up',
  RISK_BLOCK: 'warn',
  FILTER_BLOCK: 'neutral',
  STRUCTURE_BLOCK: 'neutral',
  EMERGENCY_SHUTDOWN: 'down',
  ERROR: 'down',
  HEARTBEAT: 'neutral',
  RAW: 'neutral',
}

export default function LogsScreen() {
  const { events } = useLive()
  const [typeFilter, setTypeFilter] = useState<string>('')
  const [files, setFiles] = useState<LogsPayload['files']>([])
  const [selected, setSelected] = useState<string>('')
  const [table, setTable] = useState<LogFilePayload | null>(null)
  const [fileError, setFileError] = useState<string | null>(null)
  const [loadingFile, setLoadingFile] = useState(false)

  const fileNames = useMemo(
    () => Array.from(new Set([...files.map((f) => f.name), selected])).filter(Boolean),
    [files, selected],
  )

  // eventos ao vivo jÃ¡ chegam via WS; os arquivos CSV buscam 1Ã— e no refresh manual
  const loadFiles = () => {
    apiGet<LogsPayload>('/api/logs?limit=1')
      .then((res) => setFiles(res.files))
      .catch(() => setFiles([]))
  }

  useEffect(() => {
    loadFiles()
  }, [])

  useEffect(() => {
    if (!selected) {
      setTable(null)
      return
    }
    let alive = true
    setLoadingFile(true)
    setFileError(null)
    apiGet<LogFilePayload>(
      `/api/logs/file?name=${encodeURIComponent(selected)}&limit=500`,
    )
      .then((res) => {
        if (alive) setTable(res)
      })
      .catch((err: unknown) => {
        if (alive) {
          setTable(null)
          setFileError(err instanceof Error ? err.message : String(err))
        }
      })
      .finally(() => {
        if (alive) setLoadingFile(false)
      })
    return () => {
      alive = false
    }
  }, [selected])

  const types = useMemo(() => {
    const set = new Set(events.map((e) => String(e.typeName)))
    return Array.from(set).sort()
  }, [events])

  const visible = typeFilter
    ? [...events].reverse().filter((e) => String(e.typeName) === typeFilter)
    : [...events].reverse()

  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <Card
        title="Eventos ao vivo"
        right={
          <div className="flex items-center gap-2">
            <select
              className="input py-1 text-[11px]"
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
            >
              <option value="">todos os tipos</option>
              {types.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
            <Badge tone="live" pulse>
              {events.length}
            </Badge>
          </div>
        }
      >
        {visible.length === 0 ? (
          <Empty>
            Nenhum evento recebido ainda. O EA envia pelo TCP 9876 quando hÃ¡ atividade
            (sinais, ordens, bloqueios).
          </Empty>
        ) : (
          <ul className="max-h-[70vh] space-y-1.5 overflow-auto pr-1">
            {visible.map((e, i) => (
              <li
                key={`${e.ts}-${i}`}
                className="flex items-start gap-2 rounded-lg border border-line bg-panel2/40 px-2.5 py-1.5"
              >
                <Badge tone={TONE[String(e.typeName)] ?? 'neutral'}>{e.typeName}</Badge>
                <span className="min-w-0 flex-1 font-mono text-[11px] break-words text-body">
                  {e.data}
                </span>
                <span className="shrink-0 font-mono text-[10px] text-muted">
                  {dt(e.ts)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <div className="space-y-4">
        <Card
          title="Arquivos de log (CSV)"
          right={
            <button
              type="button"
              className="pill bg-panel2 text-muted hover:text-white"
              onClick={loadFiles}
            >
              recarregar
            </button>
          }
        >
          {files.length === 0 ? (
            <Empty>Nenhum MT5Robot_*.csv no diretÃ³rio de Files do terminal.</Empty>
          ) : (
            <div className="space-y-1.5">
              {files.map((f) => (
                <button
                  key={f.name}
                  type="button"
                  onClick={() => setSelected(f.name === selected ? '' : f.name)}
                  className={`flex w-full items-center justify-between gap-3 rounded-lg border px-3 py-2 text-left text-xs transition-colors ${
                    selected === f.name
                      ? 'border-warn/60 bg-warn/10'
                      : 'border-line bg-panel2/40 hover:border-accent/50'
                  }`}
                >
                  <span className="truncate font-mono text-white">{f.name}</span>
                  <span className="shrink-0 text-[11px] text-muted">
                    {(f.size / 1024).toFixed(1)} KB Â· {dt(f.mtime)}
                  </span>
                </button>
              ))}
            </div>
          )}
          {fileNames.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-2">
              <select
                className="input flex-1 text-[11px]"
                value={selected}
                onChange={(e) => setSelected(e.target.value)}
              >
                <option value="">selecionar arquivoâ€¦</option>
                {fileNames.map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </div>
          )}
        </Card>

        <Card
          title={selected || 'Visualizador de CSV'}
          right={
            table && (
              <span className="text-[11px] text-muted">
                {table.rows.length}/{table.total} linhas
              </span>
            )
          }
        >
          {fileError && <Notice tone="error">{fileError}</Notice>}
          {loadingFile && <Spinner />}
          {!loadingFile && !fileError && !table && (
            <Empty>Escolha um arquivo para ver o conteÃºdo.</Empty>
          )}
          {table && table.rows.length === 0 && <Empty>Arquivo vazio.</Empty>}
          {table && table.rows.length > 0 && (
            <div className="max-h-[50vh] overflow-auto">
              <table className="w-full text-left font-mono text-[11px]">
                <thead className="sticky top-0 bg-panel">
                  <tr className="border-b border-line text-muted">
                    {table.header.map((h, i) => (
                      <th key={`${h}-${i}`} className="py-1.5 pr-3 whitespace-nowrap">
                        {h || `col${i}`}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {table.rows.map((row, ri) => (
                    <tr key={ri} className="border-b border-line/40 last:border-0">
                      {row.map((cell, ci) => (
                        <td key={ci} className="py-1.5 pr-3 whitespace-nowrap text-body">
                          {cell}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
