import { useEffect, useState } from 'react'
import { apiPost } from '../lib/api'
import { useLive } from '../lib/live'
import { offlineAckMsg, offlineNotice, useLateAck, type PendingAck } from '../lib/ack'
import { Badge, Card, Notice, Toggle } from './ui'
import type { ControlAck, EaStatus } from '../lib/types'

function minToHHMM(min: number): string {
  const m = ((min % 1440) + 1440) % 1440
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`
}

function hhmmToMin(value: string): number | null {
  const match = /^(\d{1,2}):(\d{2})$/.exec(value.trim())
  if (!match) return null
  const h = Number(match[1])
  const m = Number(match[2])
  if (h > 23 || m > 59) return null
  return h * 60 + m
}

function hydrate(ea: EaStatus): { enabled: boolean; start: string; end: string } {
  const sched = ea.offSchedule
  const enabled = sched ? sched.enabled : Boolean(ea.flags.offScheduleEnabled)
  const startMin = sched ? sched.startMin : (ea.params.offStartMin ?? 1320)
  const endMin = sched ? sched.endMin : (ea.params.offEndMin ?? 360)
  return { enabled, start: minToHHMM(startMin), end: minToHHMM(endMin) }
}

function isSupported(ea: EaStatus): boolean {
  return ea.offSchedule !== undefined || typeof ea.flags.offScheduleEnabled === 'boolean'
}

export default function OffScheduleCard() {
  const { status, refresh } = useLive()
  const ea = status?.ea ?? null

  const [enabled, setEnabled] = useState(false)
  const [start, setStart] = useState('22:00')
  const [end, setEnd] = useState('06:00')
  const [dirty, setDirty] = useState(false)
  const [busy, setBusy] = useState(false)
  const [ack, setAck] = useState<{ ok: boolean; msg: string } | null>(null)
  const [pending, setPending] = useState<PendingAck | null>(null)
  const [edits, setEdits] = useState(0)
  const online = Boolean(status?.online)

  useEffect(() => {
    if (!ea || dirty) return
    const next = hydrate(ea)
    setEnabled(next.enabled)
    setStart(next.start)
    setEnd(next.end)
    setDirty(false)
  }, [ea, dirty])

  useLateAck(pending, edits, (revision, cleared) => {
    setPending(null)
    setAck({
      ok: true,
      msg: cleared
        ? `EA confirmou — rev ${revision}`
        : `EA aplicou o comando (rev ${revision}) — alterações locais mantidas`,
    })
    if (cleared) setDirty(false)
    refresh()
  })

  if (!ea) {
    return (
      <Card title="Modo off por horário">
        <p className="text-[11px] text-muted">Aguardando heartbeat do EA…</p>
      </Card>
    )
  }

  const supported = isSupported(ea)
  const current = hydrate(ea)
  const startMin = hhmmToMin(start)
  const endMin = hhmmToMin(end)
  const valid = startMin !== null && endMin !== null
  const changed =
    enabled !== current.enabled || start !== current.start || end !== current.end

  const apply = async () => {
    if (!valid || startMin === null || endMin === null) return
    if (!online) { setAck({ ok: false, msg: offlineAckMsg(status) }); return }
    setBusy(true)
    setAck(null)
    try {
      const res = await apiPost<ControlAck>('/api/control', {
        command: 'apply',
        flags: { offScheduleEnabled: enabled },
        params: { offStartMin: startMin, offEndMin: endMin },
      })
      if (res.applied) {
        setAck({ ok: true, msg: `EA confirmou — rev ${res.revision} (${res.commandId})` })
        setDirty(false)
        setPending(null)
        refresh()
      } else {
        setAck({
          ok: false,
          msg: status?.online === false
            ? offlineAckMsg(status)
            : `Enviado (${res.commandId}), sem ack do EA em 3s — verifique o gráfico.`,
        })
        setPending({ commandId: res.commandId, revision: res.revision, edits })
      }
    } catch (err) {
      setAck({ ok: false, msg: err instanceof Error ? err.message : String(err) })
    } finally {
      setBusy(false)
    }
  }

  const live = ea.offSchedule
  const activeNow = Boolean(live?.active)

  return (
    <Card
      title="Modo off por horário"
      right={
        !supported ? (
          <Badge tone="warn">build antigo</Badge>
        ) : activeNow ? (
          <Badge tone="down" pulse>
            MODO OFF ATIVO AGORA
          </Badge>
        ) : enabled ? (
          <Badge tone="up">agenda armada</Badge>
        ) : (
          <Badge tone="neutral">desativada</Badge>
        )
      }
    >
      {!supported && (
        <Notice tone="warn">
          Este EA não publica a agenda off (build antigo) — recompile o Quan5.mq5 para
          liberar o modo off por horário.
        </Notice>
      )}
      {!online && <Notice tone="warn">{offlineNotice(status)}</Notice>}
      <div className="space-y-2.5">
        <Toggle
          label="Agenda off automática"
          description="Bloqueia novas entradas dentro da janela (horário do servidor); gestão e posições abertas seguem normais"
          danger
          checked={enabled}
          disabled={busy || !supported}
          onChange={(v) => {
            setEnabled(v)
            setDirty(true)
            setAck(null)
            setEdits((e) => e + 1)
          }}
        />
        <div className="grid grid-cols-2 gap-3">
          <label className="block">
            <span className="mb-1 block text-[11px] text-muted">Início da janela off</span>
            <input
              className={`input w-full ${start !== current.start ? 'border-warn/60' : ''}`}
              type="time"
              value={start}
              disabled={busy || !supported}
              onChange={(e) => {
                setStart(e.target.value)
                setDirty(true)
                setAck(null)
                setEdits((v) => v + 1)
              }}
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-[11px] text-muted">Fim da janela off</span>
            <input
              className={`input w-full ${end !== current.end ? 'border-warn/60' : ''}`}
              type="time"
              value={end}
              disabled={busy || !supported}
              onChange={(e) => {
                setEnd(e.target.value)
                setDirty(true)
                setAck(null)
                setEdits((v) => v + 1)
              }}
            />
          </label>
        </div>
        <p className="text-[10px] text-muted/70">
          Horário do servidor do broker{live ? ` — agora ${minToHHMM(live.serverMin)}` : ''}.
          A janela pode cruzar a meia-noite (22:00→06:00). Início = fim ⇒ janela vazia
          (nunca desliga).
        </p>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <button
          type="button"
          className="btn bg-warn text-panel disabled:bg-panel2 disabled:text-muted"
          disabled={busy || !supported || !valid || !changed || !online}
          onClick={apply}
        >
          {busy ? 'Aplicando…' : 'Aplicar agenda'}
        </button>
        {dirty && <Badge tone="warn">alterações pendentes</Badge>}
        {!valid && <Badge tone="down">horário inválido</Badge>}
        {ack && (
          <div className="w-full sm:w-auto">
            <Notice tone={ack.ok ? 'ok' : 'warn'}>{ack.msg}</Notice>
          </div>
        )}
      </div>
    </Card>
  )
}
