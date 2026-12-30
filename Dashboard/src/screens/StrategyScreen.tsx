import { useEffect, useMemo, useState } from 'react'
import { apiPost } from '../lib/api'
import { useLive } from '../lib/live'
import { offlineAckMsg, offlineNotice, useLateAck, type PendingAck } from '../lib/ack'
import { Badge, Card, Empty, Notice, Switch } from '../components/ui'
import OffScheduleCard from '../components/OffScheduleCard'
import type { ControlAck, Flags, StrategyInfo } from '../lib/types'

const META: Record<string, { label: string; desc: string; engine: string; run: keyof Flags; conf: keyof Flags }> = {
  BOOM:           { label: 'BOOM',           desc: 'Clock marks + pre-boom entry',         engine: 'CBoomStrategyEngine',          run: 'runBoom',     conf: 'confBoom' },
  MA_CROSS:       { label: 'MA CROSS',       desc: 'SMA cross + toque (trend following)',  engine: 'CMACrossStrategyEngine',       run: 'runMaCross',  conf: 'confMaCross' },
  MEAN_REVERSION: { label: 'MEAN REVERSION', desc: 'Reversao a media (stretch ATR + RSI)', engine: 'CMeanReversionStrategyEngine', run: 'runMeanRev',  conf: 'confMeanRev' },
  HFT:            { label: 'HFT SCALP',      desc: 'Scalper por tick (z-score micro)',     engine: 'CHftScalpStrategyEngine',      run: 'runHft',      conf: 'confHft' },
  AURUM:          { label: 'AURUM',          desc: 'Multi-layer (zones + clock)',          engine: 'CAurumStrategyEngine',         run: 'runAurum',    conf: 'confAurum' },
  PULLBACK:       { label: 'PULLBACK',       desc: 'Legado (trend + pullback)',            engine: 'CEntryStrategyEngine',         run: 'runPullback', conf: 'confPullback' },
  GANN:           { label: 'GANN MAP',       desc: 'Grade preco/tempo + diagonais',        engine: 'CGannStrategyEngine',          run: 'runGann',     conf: 'confGann' },
  VISIONMAP:      { label: 'VISIONMAP R1',   desc: 'Sinal R1 do zonemap (entry/sl/tp do servidor)', engine: 'CVisionMapStrategyEngine', run: 'runVisionMap', conf: 'confVisionMap' },
}
const ORDER = ['BOOM', 'MA_CROSS', 'MEAN_REVERSION', 'HFT', 'AURUM', 'PULLBACK', 'GANN', 'VISIONMAP'] as const

export default function StrategyScreen() {
  const { status, refresh } = useLive()
  const ea = status?.ea ?? null
  const [draft, setDraft] = useState<Record<string, any>>({})
  const [dirty, setDirty] = useState(false)
  const [busy, setBusy] = useState(false)
  const [ack, setAck] = useState<{ ok: boolean; msg: string } | null>(null)
  const [pending, setPending] = useState<PendingAck | null>(null)
  const [edits, setEdits] = useState(0)
  const online = Boolean(status?.online)

  useEffect(() => { if (!dirty && ea?.flags) setDraft({ ...ea.flags }) }, [ea?.flags, dirty])

  useLateAck(pending, edits, (revision, cleared) => {
    setPending(null)
    setAck({
      ok: true,
      msg: cleared
        ? `Aplicado (rev ${revision})`
        : `EA aplicou o comando (rev ${revision}) — alterações locais mantidas`,
    })
    if (cleared) setDirty(false)
    refresh()
  })

  const strategies = useMemo(() => {
    if (!ea) return [] as StrategyInfo[]
    const src = (Array.isArray(ea.strategies) && ea.strategies.length > 0)
      ? ea.strategies
      : ORDER.map((name) => ({ name, enabled: false, confluence: false, engine: META[name].engine, positions: 0 }))
    return ORDER.map((n) => src.find((s) => s.name === n) ?? { name: n, enabled: false, confluence: false, engine: META[n].engine, positions: 0 })
  }, [ea])

  const setFlag = (key: string, value: boolean | number) => { setDraft((p) => ({ ...p, [key]: value })); setDirty(true); setAck(null); setEdits((e) => e + 1) }

  const changed = useMemo(() => {
    const out: Record<string, unknown> = {}
    for (const [k, v] of Object.entries(draft)) { if (v !== undefined && (ea?.flags as any)?.[k] !== v) out[k] = v }
    return out
  }, [draft, ea?.flags])

  const apply = async () => {
    if (!online) { setAck({ ok: false, msg: offlineAckMsg(status) }); return }
    setBusy(true); setAck(null)
    try {
      const res = await apiPost<ControlAck>('/api/control', { command: 'apply', flags: Object.keys(changed).length ? changed : draft })
      if (res.applied) {
        setAck({ ok: true, msg: `Aplicado (rev ${res.revision})` })
        setDirty(false); setPending(null); refresh()
      } else {
        setAck({ ok: false, msg: status?.online === false ? offlineAckMsg(status) : `Enviado (${res.commandId}), sem ack do EA em 3s.` })
        setPending({ commandId: res.commandId, revision: res.revision, edits })
      }
    } catch (err) { setAck({ ok: false, msg: err instanceof Error ? err.message : String(err) }) }
    finally { setBusy(false) }
  }

  if (!ea) return <Empty>Sem conexao com o EA - estrategias aparecem quando o heartbeat chegar.</Empty>

  const comboMode = Number(draft.comboMode ?? 0)
  const comboMin = Number(draft.comboMin ?? 2)
  const ai = ea?.ai ?? null
  const aiRunning = Boolean(ai && ai.enabled && !ai.paused)
  const vmRunning = Boolean(draft.runVisionMap ?? strategies.find((s) => s.name === 'VISIONMAP')?.enabled)
  const runningCount =
    strategies.filter((s) => Boolean(draft[META[s.name].run as string] ?? s.enabled)).length +
    (aiRunning ? 1 : 0)

  const toggleAi = async (on: boolean) => {
    setBusy(true)
    setAck(null)
    try {
      const res = await apiPost<ControlAck>(on ? '/api/emergency/resume-ai' : '/api/emergency/pause-ai')
      const applied = res.applied !== false
      setAck({ ok: applied, msg: applied ? (on ? 'IA ligada' : 'IA desligada') : 'Sem ack do EA' })
      refresh()
    } catch (err) {
      setAck({ ok: false, msg: err instanceof Error ? err.message : String(err) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-4">
      <Card title="Estrategias (independentes)" right={<Badge tone="neutral">{runningCount} rodando</Badge>}>
        <p className="mb-3 text-[11px] text-muted">
          Cada estrategia roda separada (magic/PNL proprio). <span className="text-warn">Rodar</span> executa sozinha.
          <span className="text-warn"> Confluencia</span> + combo exige acordo entre as marcadas antes de entrar.
        </p>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {strategies.map((s) => {
            const meta = META[s.name]
            const running = Boolean(draft[meta.run as string] ?? s.enabled)
            const conf = Boolean(draft[meta.conf as string])
            return (
              <div key={s.name} className={`card flex flex-col gap-3 p-4 ${running ? 'border-up/50 bg-up/5' : 'opacity-80'}`}>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="font-display text-base font-bold text-white">{meta.label}</div>
                    <div className="mt-0.5 font-mono text-[11px] text-muted">{s.engine}</div>
                  </div>
                  <Badge tone={running ? 'up' : 'neutral'} pulse={running}>{running ? 'rodando' : 'off'}</Badge>
                </div>
                <p className="text-[11px] leading-relaxed text-muted">{meta.desc}</p>
                <div className="flex items-center justify-between gap-3 border-t border-line pt-2.5 text-[11px]">
                  <label className="flex items-center gap-2 text-white"><Switch checked={running} onChange={(v) => setFlag(meta.run as string, v)} disabled={busy} />Rodar</label>
                  <label className="flex items-center gap-2 text-muted"><Switch checked={conf} onChange={(v) => setFlag(meta.conf as string, v)} disabled={busy} />Confluencia</label>
                </div>
                <div className="text-[11px] text-muted">Posicoes (magic): <span className="font-mono text-white">{s.positions}</span></div>
              </div>
            )
          })}

          <div className={`card flex flex-col gap-3 p-4 ${vmRunning ? 'border-up/50 bg-up/5' : 'opacity-80'}`}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="font-display text-base font-bold text-white">VISIONMAP</div>
                <div className="mt-0.5 font-mono text-[11px] text-muted">CVisionMapStrategyEngine</div>
              </div>
              <Badge tone={vmRunning ? 'up' : 'neutral'} pulse={vmRunning}>
                {vmRunning ? 'rodando' : 'off'}
              </Badge>
            </div>
            <p className="text-[11px] leading-relaxed text-muted">
              Rodar = estratégia (Aplicar). Gate IA = score {'\u2265'} min antes do risco.
            </p>
            <div className="flex items-center justify-between gap-3 border-t border-line pt-2.5 text-[11px]">
              <label className="flex items-center gap-2 text-white">
                <Switch checked={vmRunning} onChange={(v) => setFlag('runVisionMap', v)} disabled={busy} />
                Rodar
              </label>
              <label className="flex items-center gap-2 text-muted">
                <Switch checked={aiRunning} onChange={toggleAi} disabled={busy || !ai} />
                Gate IA
              </label>
              <span className="text-muted">
                min: <span className="font-mono text-white">{ai ? ai.scoreMin.toFixed(2) : '—'}</span>
              </span>
            </div>
            {!ai ? (
              <div className="text-[11px] text-warn">EA sem bloco ai — (re)inicie o Quan5.</div>
            ) : (
              <div className="text-[11px] text-muted">
                Último score: <span className="font-mono text-white">{ai.score != null ? ai.score.toFixed(3) : '—'}</span>
                {' · '}Latência: <span className="font-mono text-white">{ai.latencyMs != null ? `${ai.latencyMs.toFixed(0)} ms` : '—'}</span>
              </div>
            )}
          </div>
        </div>
      </Card>

      <Card title="Modo de confluencia (combo)">
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-[11px] text-muted">Modo
            <select className="ml-2 rounded border border-line bg-panel2 px-2 py-1 text-white" value={comboMode} onChange={(e) => setFlag('comboMode', Number(e.target.value))} disabled={busy}>
              <option value={0}>Independente (sem combo)</option>
              <option value={3}>N-de-M (voto)</option>
              <option value={1}>AND (todas concordam)</option>
              <option value={2}>OR (qualquer concorda)</option>
            </select>
          </label>
          {comboMode === 3 && (
            <label className="text-[11px] text-muted">Minimo (N)
              <input type="number" min={1} max={8} className="ml-2 w-20 rounded border border-line bg-panel2 px-2 py-1 text-white" value={comboMin} onChange={(e) => setFlag('comboMin', Number(e.target.value))} disabled={busy} />
            </label>
          )}
          <span className="text-[11px] text-muted">No combo, so entra quando as estrategias marcadas em &quot;Confluencia&quot; concordam na direcao.</span>
        </div>
      </Card>

      <OffScheduleCard />

      {!online && <Notice tone="warn">{offlineNotice(status)}</Notice>}
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className="btn bg-warn text-panel disabled:bg-panel2 disabled:text-muted" disabled={busy || !dirty || !online} onClick={apply}>{busy ? 'Aplicando...' : 'Aplicar'}</button>
        <button type="button" className="btn border border-line bg-panel2 text-muted" disabled={busy || !dirty || !online} onClick={() => { if (ea.flags) setDraft({ ...ea.flags }); setDirty(false); setAck(null) }}>Descartar</button>
        {dirty && <Badge tone="warn">alteracoes pendentes</Badge>}
        {ack && <div className="w-full sm:w-auto"><Notice tone={ack.ok ? 'ok' : 'warn'}>{ack.msg}</Notice></div>}
      </div>
    </div>
  )
}
