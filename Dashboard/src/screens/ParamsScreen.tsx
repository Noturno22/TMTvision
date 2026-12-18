import { useEffect, useMemo, useRef, useState } from 'react'
import { apiPost } from '../lib/api'
import { useLive } from '../lib/live'
import { offlineAckMsg, offlineNotice, useLateAck, type PendingAck } from '../lib/ack'
import { Badge, Card, Notice, Spinner } from '../components/ui'
import type { ControlAck, ParamKey, Params } from '../lib/types'

interface Field {
  key: ParamKey
  label: string
  step?: number
  min?: number
  max?: number
}

const GROUPS: { id: string; title: string; hint: string; fields: Field[] }[] = [
  {
    id: 'risk',
    title: 'Risco',
    hint: 'Limites de conta e sizing por operação',
    fields: [
      { key: 'riskPerTradePct', label: 'Risco por operação (%)', step: 0.1, min: 0.01, max: 100 },
      { key: 'maxDailyDrawdownPct', label: 'Drawdown diário máximo (%)', step: 0.1, min: 0.01, max: 100 },
      { key: 'maxWeeklyDrawdownPct', label: 'Drawdown semanal máximo (%)', step: 0.1, min: 0.01, max: 100 },
      { key: 'maxConsecLosses', label: 'Perdas consecutivas máx.', step: 1, min: 1, max: 50 },
      { key: 'cooldownMinutes', label: 'Cooldown após bloqueio (min)', step: 1, min: 0, max: 1440 },
      { key: 'stopEquityPct', label: 'Stop por equity (%)', step: 0.1, min: 0.01, max: 99 },
      { key: 'maxRiskPerLegPct', label: 'Risco máximo por perna (%)', step: 0.1, min: 0.01, max: 15 },
      { key: 'marginBuffer', label: 'Buffer de margem (%)', step: 1, min: 1, max: 100 },
    ],
  },
  {
    id: 'boom',
    title: 'Boom',
    hint: 'Parâmetros do setup de varredura/sweep',
    fields: [
      { key: 'boomMinRR', label: 'RR mínimo', step: 0.1, min: 1, max: 20 },
      { key: 'boomWindowMin', label: 'Janela mín. (min)', step: 1, min: 2, max: 240 },
      { key: 'boomWindowMax', label: 'Janela máx. (min)', step: 1, min: 2, max: 240 },
      { key: 'boomHoldbackMin', label: 'Holdback (min)', step: 1, min: 0, max: 240 },
      { key: 'boomMinSlAtrMult', label: 'SL mínimo (× ATR)', step: 0.1, min: 0, max: 10 },
      { key: 'boomSweepMinutes', label: 'Varredura (min)', step: 1, min: 1, max: 240 },
      { key: 'boomVolExpansionMult', label: 'Expansão de volume (×)', step: 0.1, min: 1, max: 10 },
      { key: 'boomMinConfluence', label: 'Confluência mínima', step: 1, min: 1, max: 4 },
    ],
  },
  {
    id: 'strict',
    title: 'Confirmação estrita',
    hint: 'Filtros de toque/cruzamento de média e M1',
    fields: [
      { key: 'maTouchP1', label: 'MA curta (P1)', step: 1, min: 2, max: 1000 },
      { key: 'maTouchP2', label: 'MA longa (P2)', step: 1, min: 2, max: 5000 },
      { key: 'maTouchBars', label: 'Barras para toque', step: 1, min: 1, max: 50 },
      { key: 'm1HhBars', label: 'Barras de HH no M1', step: 1, min: 2, max: 50 },
    ],
  },
  {
    id: 'structure',
    title: 'Estrutura',
    hint: 'Detecção de range e breakout',
    fields: [
      { key: 'structMinTouches', label: 'Toques mínimos', step: 1, min: 1, max: 20 },
      { key: 'structRangeAtrMult', label: 'Range (× ATR)', step: 0.1, min: 0.01, max: 20 },
      { key: 'structBreakoutAtrMult', label: 'Breakout (× ATR)', step: 0.1, min: 0.01, max: 10 },
      { key: 'structBreakoutBars', label: 'Barras de breakout', step: 1, min: 1, max: 50 },
    ],
  },
  {
    id: 'mgmt',
    title: 'Gestão da posição',
    hint: 'Breakeven, trailing e fechamento parcial',
    fields: [
      { key: 'beTriggerATR', label: 'Breakeven em (× ATR)', step: 0.1, min: 0.01, max: 10 },
      { key: 'trailingATR', label: 'Trailing (× ATR)', step: 0.1, min: 0.01, max: 20 },
      { key: 'trailMinStepATR', label: 'Passo mínimo trailing (× ATR)', step: 0.1, min: 0, max: 10 },
      { key: 'partialCloseRatio', label: 'Fechamento parcial (fração)', step: 0.05, min: 0.01, max: 0.99 },
    ],
  },
]

export default function ParamsScreen() {
  const { status, refresh } = useLive()
  const ea = status?.ea ?? null

  const [values, setValues] = useState<Record<string, string>>({})
  const [dirtyKeys, setDirtyKeys] = useState<Set<string>>(new Set())
  const [busy, setBusy] = useState(false)
  const [ack, setAck] = useState<{ ok: boolean; msg: string } | null>(null)
  const [pending, setPending] = useState<PendingAck | null>(null)
  const [edits, setEdits] = useState(0)
  const online = Boolean(status?.online)

  const current: Params = ea?.params ?? {}
  const revRef = useRef<number | null>(null)

  // o status chega 1×/s — só re-hidrata quando a revisão da config muda
  useEffect(() => {
    if (!ea || revRef.current === ea.configRevision) return
    revRef.current = ea.configRevision
    const next: Record<string, string> = {}
    for (const g of GROUPS) for (const f of g.fields) next[f.key] = String(ea.params[f.key] ?? '')
    setValues(next)
    setDirtyKeys(new Set())
    setAck(null)
  }, [ea])

  useLateAck(pending, edits, (revision, cleared) => {
    setPending(null)
    setAck({
      ok: true,
      msg: cleared
        ? `Aplicado (rev ${revision})`
        : `EA aplicou o comando (rev ${revision}) — revise os campos`,
    })
    if (cleared) setDirtyKeys(new Set())
    refresh()
  })

  const changed = useMemo(() => {
    const out: Params = {}
    for (const key of dirtyKeys) {
      const raw = values[key]
      if (raw === undefined || raw.trim() === '') continue
      const n = Number(raw)
      if (Number.isFinite(n)) out[key as ParamKey] = n
    }
    return out
  }, [dirtyKeys, values])

  const setField = (key: ParamKey, value: string) => {
    setValues((prev) => ({ ...prev, [key]: value }))
    setDirtyKeys((prev) => {
      const next = new Set(prev)
      if (value === String(current[key] ?? '')) next.delete(key)
      else next.add(key)
      return next
    })
    setAck(null)
    setEdits((e) => e + 1)
  }

  const apply = async () => {
    if (!online) { setAck({ ok: false, msg: offlineAckMsg(status) }); return }
    setBusy(true)
    setAck(null)
    try {
      const res = await apiPost<ControlAck>('/api/config', changed)
      if (res.applied) {
        setAck({ ok: true, msg: `EA confirmou (rev ${res.revision}) — ${res.commandId}` })
        setPending(null)
        refresh()
      } else {
        setAck({
          ok: false,
          msg: status?.online === false
            ? offlineAckMsg(status)
            : `Enviado (${res.commandId}) sem ack do EA em 3s — o gráfico está com o Quan5 anexado?`,
        })
        setPending({ commandId: res.commandId, revision: res.revision, edits })
      }
    } catch (err) {
      setAck({ ok: false, msg: err instanceof Error ? err.message : String(err) })
    } finally {
      setBusy(false)
    }
  }

  const reset = () => {
    if (!ea) return
    const next: Record<string, string> = {}
    for (const g of GROUPS) for (const f of g.fields) next[f.key] = String(ea.params[f.key] ?? '')
    setValues(next)
    setDirtyKeys(new Set())
    setAck(null)
  }

  if (!ea) return <Spinner label="Aguardando parâmetros do EA…" />

  return (
    <div className="space-y-4">
      {!online && <Notice tone="warn">{offlineNotice(status)}</Notice>}
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          className="btn bg-warn text-panel disabled:bg-panel2 disabled:text-muted"
          disabled={busy || dirtyKeys.size === 0 || !online}
          onClick={apply}
        >
          {busy ? 'Aplicando…' : `Aplicar${dirtyKeys.size ? ` (${dirtyKeys.size})` : ''}`}
        </button>
        <button
          type="button"
          className="btn border border-line bg-panel2 text-muted"
          disabled={busy || dirtyKeys.size === 0 || !online}
          onClick={reset}
        >
          Descartar
        </button>
        <Badge tone="neutral">rev {ea.configRevision}</Badge>
        {dirtyKeys.size > 0 && <Badge tone="warn">{dirtyKeys.size} alterado(s)</Badge>}
        {ack && <Notice tone={ack.ok ? 'ok' : 'warn'}>{ack.msg}</Notice>}
      </div>

      <div className="grid gap-4 lg:grid-cols-2 xl:grid-cols-3">
        {GROUPS.map((group) => (
          <Card
            key={group.id}
            title={group.title}
            right={<span className="text-[11px] text-muted">{group.fields.length} campos</span>}
          >
            <p className="-mt-1 mb-3 text-[11px] text-muted">{group.hint}</p>
            <div className="space-y-2.5">
              {group.fields.map((f) => {
                const isDirty = dirtyKeys.has(f.key)
                const bad = isDirty && !Number.isFinite(Number(values[f.key] ?? ''))
                return (
                  <label key={f.key} className="block">
                    <span
                      className={`mb-1 flex items-center justify-between text-[11px] ${
                        bad ? 'text-down' : isDirty ? 'text-warn' : 'text-muted'
                      }`}
                    >
                      <span>{f.label}</span>
                      {isDirty && <span className="font-mono">{values[f.key]}</span>}
                    </span>
                    <input
                      className={`input w-full ${bad ? 'border-down' : isDirty ? 'border-warn/60' : ''}`}
                      type="number"
                      inputMode="decimal"
                      step={f.step}
                      min={f.min}
                      max={f.max}
                      value={values[f.key] ?? ''}
                      onChange={(e) => setField(f.key, e.target.value)}
                    />
                    <span className="mt-0.5 block text-[10px] text-muted/70">
                      atual: {current[f.key] ?? '—'}
                    </span>
                  </label>
                )
              })}
            </div>
          </Card>
        ))}
      </div>
    </div>
  )
}
