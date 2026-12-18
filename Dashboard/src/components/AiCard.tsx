import { useState } from 'react'
import { apiPost } from '../lib/api'
import { useLive } from '../lib/live'
import { Badge, Card, Notice, Switch } from './ui'

export default function AiCard() {
  const { status, refresh } = useLive()
  const ea = status?.ea ?? null
  const ai = ea?.ai ?? null

  const [busy, setBusy] = useState(false)
  const [ack, setAck] = useState<{ ok: boolean; msg: string } | null>(null)

  const runAiCommand = async (path: string, label: string, confirmMsg?: string) => {
    if (confirmMsg && !window.confirm(confirmMsg)) return
    setAck(null)
    setBusy(true)
    try {
      const res = await apiPost<Record<string, unknown>>(path)
      const applied = res.applied !== false
      setAck({
        ok: applied,
        msg: applied
          ? `${label} OK`
          : `${label} enviado, sem ack do EA — ${JSON.stringify(res)}`,
      })
      refresh()
    } catch (err) {
      setAck({ ok: false, msg: `${label} falhou: ${err instanceof Error ? err.message : String(err)}` })
    } finally {
      setBusy(false)
    }
  }

  const toggleAi = (on: boolean) => {
    void runAiCommand(
      on ? '/api/emergency/resume-ai' : '/api/emergency/pause-ai',
      on ? 'IA ligada' : 'IA desligada',
    )
  }

  return (
    <Card title="IA (VisionMap)">
      {!ea ? (
        <Notice tone="warn">Sem conexão com o EA — status da IA aparece quando o heartbeat chegar.</Notice>
      ) : !ai ? (
        <Notice tone="warn">
          EA sem bloco <span className="font-mono">ai</span> no status — (re)inicie o Quan5 para carregar o
          build novo.
        </Notice>
      ) : (
        <>
          <dl className="grid gap-2.5 text-xs sm:grid-cols-2">
            <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
              <dt className="text-muted">Estado</dt>
              <dd>
                <Badge tone={!ai.enabled ? 'neutral' : ai.paused ? 'warn' : ai.error ? 'down' : 'up'}>
                  {!ai.enabled ? 'desabilitada' : ai.paused ? 'pausada' : ai.error ? 'erro' : 'ativa'}
                </Badge>
              </dd>
            </div>
            <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
              <dt className="text-muted">Modelo</dt>
              <dd className="font-mono text-white">{ai.model || '—'}</dd>
            </div>
            <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
              <dt className="text-muted">Latência</dt>
              <dd className="font-mono text-white">
                {ai.latencyMs != null ? `${ai.latencyMs.toFixed(0)} ms` : '—'}
              </dd>
            </div>
            <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
              <dt className="text-muted">Score mínimo</dt>
              <dd className="font-mono text-white">{ai.scoreMin.toFixed(2)}</dd>
            </div>
            <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
              <dt className="text-muted">Último score</dt>
              <dd className="font-mono text-white">{ai.score != null ? ai.score.toFixed(3) : '—'}</dd>
            </div>
            <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
              <dt className="text-muted">Fail mode</dt>
              <dd className="font-mono text-muted">{ai.failMode || '—'}</dd>
            </div>
            {ai.error && (
              <div className="flex justify-between gap-2 rounded-lg border border-down/50 bg-down/10 px-3 py-2 sm:col-span-2">
                <dt className="text-down">Erro</dt>
                <dd className="font-mono text-down">{ai.error}</dd>
              </div>
            )}
          </dl>
          <div className="mt-3 flex items-center justify-between gap-3 rounded-lg border border-line bg-panel2/40 px-3 py-2.5">
            <div>
              <label className="flex cursor-pointer items-center gap-2.5 text-xs font-semibold text-white">
                <Switch
                  checked={ai.enabled && !ai.paused}
                  disabled={busy}
                  onChange={toggleAi}
                />
                IA ativa
              </label>
              <p className="mt-1 text-[11px] text-muted">
                {ai.enabled
                  ? 'Liga só o gate da IA — não toca em nenhuma outra estratégia.'
                  : 'Boot saiu com InpAIEnabled = false — o botão acima liga o gate na hora.'}
              </p>
            </div>
            <Badge tone={!ai.enabled ? 'neutral' : ai.paused ? 'warn' : ai.error ? 'down' : 'up'}>
              {!ai.enabled ? 'desligada' : ai.paused ? 'pausada' : ai.error ? 'erro' : 'ativa'}
            </Badge>
          </div>
          <p className="mt-2 text-[11px] text-muted">
            Pausa/retoma via flags do EA (<span className="font-mono">aiPaused</span>) — reflete no próximo
            heartbeat.
          </p>
          {ack && (
            <div className="mt-3">
              <Notice tone={ack.ok ? 'ok' : 'error'}>{ack.msg}</Notice>
            </div>
          )}
        </>
      )}
    </Card>
  )
}
