import { useState } from 'react'
import { apiPost } from '../lib/api'
import { useLive } from '../lib/live'
import { Badge, Card, Empty, Notice, Switch } from '../components/ui'

export default function VisionMapScreen() {
  const { status, refresh } = useLive()
  const ea = status?.ea ?? null
  const ai = ea?.ai ?? null

  const [busy, setBusy] = useState(false)
  const [ack, setAck] = useState<{ ok: boolean; msg: string } | null>(null)

  const toggleAi = async (on: boolean) => {
    setBusy(true)
    setAck(null)
    try {
      const res = await apiPost<Record<string, unknown>>(
        on ? '/api/emergency/resume-ai' : '/api/emergency/pause-ai',
      )
      const applied = res.applied !== false
      setAck({ ok: applied, msg: applied ? (on ? 'IA ligada' : 'IA desligada') : `Sem ack do EA — ${JSON.stringify(res)}` })
      refresh()
    } catch (err) {
      setAck({ ok: false, msg: err instanceof Error ? err.message : String(err) })
    } finally {
      setBusy(false)
    }
  }

  if (!ea) {
    return <Empty>Sem conexão com o EA — o estado da IA aparece quando o heartbeat chegar.</Empty>
  }

  if (!ai) {
    return (
      <div className="space-y-4">
        <Card title="VisionMap — Gate da IA">
          <Notice tone="warn">
            O EA não publica o bloco <span className="font-mono">ai</span> no status — (re)inicie o Quan5
            para carregar o build novo. Enquanto isso a IA fica sem estado no painel.
          </Notice>
        </Card>
      </div>
    )
  }

  const aiRunning = ai.enabled && !ai.paused

  return (
    <div className="space-y-4">
      <Card
        title="VisionMap — Gate da IA"
        right={
          <Badge tone={!ai.enabled ? 'neutral' : ai.paused ? 'warn' : ai.error ? 'down' : 'up'} pulse={aiRunning}>
            {!ai.enabled ? 'desligada' : ai.paused ? 'pausada' : ai.error ? 'erro' : 'ativa'}
          </Badge>
        }
      >
        <div className="flex items-center justify-between gap-4 rounded-lg border border-line bg-panel2/40 px-4 py-3">
          <div>
            <label className="flex cursor-pointer items-center gap-2.5 text-sm font-semibold text-white">
              <Switch checked={aiRunning} disabled={busy} onChange={toggleAi} />
              IA ativa
            </label>
            <p className="mt-1 text-[11px] text-muted">
              {ai.enabled
                ? 'Liga só o gate da IA (score ≥ scoreMin) — não toca em nenhuma outra estratégia.'
                : 'Boot saiu com InpAIEnabled = false — o botão acima liga o gate na hora (resume força aiEnabled).'}
            </p>
          </div>
          <div className="text-right">
            <div className="text-[11px] text-muted">Score mínimo</div>
            <div className="font-mono text-lg font-bold text-white">{ai.scoreMin.toFixed(2)}</div>
          </div>
        </div>

        <dl className="mt-4 grid gap-2.5 text-xs sm:grid-cols-2 lg:grid-cols-3">
          <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
            <dt className="text-muted">Modelo</dt>
            <dd className="font-mono text-white">{ai.model || '—'}</dd>
          </div>
          <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
            <dt className="text-muted">Latência</dt>
            <dd className="font-mono text-white">{ai.latencyMs != null ? `${ai.latencyMs.toFixed(0)} ms` : '—'}</dd>
          </div>
          <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
            <dt className="text-muted">Último score</dt>
            <dd className="font-mono text-white">{ai.score != null ? ai.score.toFixed(3) : '—'}</dd>
          </div>
          <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
            <dt className="text-muted">Fail mode</dt>
            <dd className="font-mono text-white">{ai.failMode || '—'}</dd>
          </div>
          <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
            <dt className="text-muted">Paper mode</dt>
            <dd className="font-mono text-white">{ai.paperMode ? 'sim' : 'não'}</dd>
          </div>
          <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
            <dt className="text-muted">Endpoint</dt>
            <dd className="truncate font-mono text-muted" title={ai.endpoint}>{ai.endpoint || '—'}</dd>
          </div>
          {ai.error && (
            <div className="flex justify-between gap-2 rounded-lg border border-down/50 bg-down/10 px-3 py-2 sm:col-span-2 lg:col-span-3">
              <dt className="text-down">Último erro</dt>
              <dd className="font-mono text-down">{ai.error}</dd>
            </div>
          )}
        </dl>

        {ack && (
          <div className="mt-4">
            <Notice tone={ack.ok ? 'ok' : 'error'}>{ack.msg}</Notice>
          </div>
        )}
      </Card>

      <Card title="Como o gate funciona">
        <ul className="space-y-1.5 text-[11px] leading-relaxed text-muted">
          <li>
            1. A cada barra, o EA pede um score ao modelo (<span className="font-mono">{ai.endpoint || '/ai/score'}</span>).
          </li>
          <li>
            2. Sinal com <span className="font-mono text-white">score {'\u2265'} {ai.scoreMin.toFixed(2)}</span> aprova
            (+1 de confiança); abaixo disso a entrada é recusada antes do risco.
          </li>
          <li>
            3. Falha de API: <span className="font-mono text-white">{ai.failMode || 'stub'}</span> —{' '}
            {ai.failMode === 'block' ? 'bloqueia a entrada (live strict)' : 'aprova como stub (trading segue)'}.
          </li>
          <li>
            4. O toggle acima mexe só em <span className="font-mono">aiPaused</span> — nenhuma outra estratégia é afetada.
          </li>
        </ul>
      </Card>
    </div>
  )
}
