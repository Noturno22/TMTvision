import { useState } from 'react'
import { apiPost } from '../lib/api'
import { useLive } from '../lib/live'
import { Badge, Card, Empty, Notice } from '../components/ui'
import AiCard from '../components/AiCard'

export default function ControlScreen() {
  const { status, refresh } = useLive()
  const ea = status?.ea ?? null

  const [busy, setBusy] = useState(false)
  const [emergency, setEmergency] = useState<{ ok: boolean; msg: string } | null>(null)

  const runEmergency = async (
    path: string,
    confirmMsg: string,
    label: string,
    body?: unknown,
  ) => {
    if (!window.confirm(confirmMsg)) return
    setEmergency(null)
    setBusy(true)
    try {
      const res = await apiPost<Record<string, unknown>>(path, body)
      const applied = res.applied !== false
      setEmergency({
        ok: applied,
        msg: applied
          ? `${label} OK — ${JSON.stringify(res)}`
          : `${label} enviado, sem ack do EA — ${JSON.stringify(res)}`,
      })
      refresh()
    } catch (err) {
      setEmergency({ ok: false, msg: `${label} falhou: ${err instanceof Error ? err.message : String(err)}` })
    } finally {
      setBusy(false)
    }
  }

  if (!ea) {
    return <Empty>Sem conexão com o EA — os comandos aparecem quando o heartbeat chegar.</Empty>
  }

  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <div className="space-y-4 lg:col-span-2">
        <Notice tone="info">
          Gates e filtros de estratégia agora estão na aba{' '}
          <span className="font-semibold">Estratégias</span> — aqui ficam os comandos de
          emergência e o estado do risco.
        </Notice>

        <Card title="Estado do risco">
          <dl className="grid gap-2.5 text-xs sm:grid-cols-2">
            <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
              <dt className="text-muted">Estado</dt>
              <dd className="font-semibold text-white">{ea.risk.state}</dd>
            </div>
            <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
              <dt className="text-muted">Bloqueado</dt>
              <dd>
                <Badge tone={ea.risk.blocked ? 'down' : 'up'}>
                  {ea.risk.blocked ? 'sim' : 'não'}
                </Badge>
              </dd>
            </div>
            <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
              <dt className="text-muted">Shutdown</dt>
              <dd>
                <Badge tone={ea.risk.shutdown ? 'down' : 'up'}>
                  {ea.risk.shutdown ? 'ativo' : 'não'}
                </Badge>
              </dd>
            </div>
            <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2">
              <dt className="text-muted">Perdas seguidas</dt>
              <dd className="font-mono text-white">{ea.risk.consecLosses}</dd>
            </div>
            <div className="flex justify-between gap-2 rounded-lg border border-line bg-panel2/40 px-3 py-2 sm:col-span-2">
              <dt className="text-muted">Última cmd</dt>
              <dd className="font-mono text-muted">{ea.lastCommandId || '—'}</dd>
            </div>
          </dl>
        </Card>

        <AiCard />
      </div>

      <div className="space-y-4">
        <Card title="Emergência">
          <div className="space-y-2.5">
            <button
              type="button"
              className="btn w-full bg-down text-white"
              disabled={busy}
              onClick={() =>
                runEmergency(
                  '/api/emergency/close?via=ea',
                  'FECHAR TODAS as posições BOOM via EA?\n(gestão graciosa — sem forçar)',
                  'Fechar tudo (EA)',
                )
              }
            >
              Fechar tudo · via EA
            </button>
            <button
              type="button"
              className="btn w-full border border-down/60 bg-down/20 text-down"
              disabled={busy}
              onClick={() =>
                runEmergency(
                  '/api/emergency/close?via=force',
                  'FECHAR TODAS as posições pela API do MT5 (FORÇADO)?\nUsar só se a ponte EA estiver fora do ar.',
                  'Fechar tudo (forçado)',
                )
              }
            >
              Fechar tudo · forçado (MT5)
            </button>
            <div className="border-t border-line pt-2.5">
              <button
                type="button"
                className="btn w-full border border-warn/60 bg-warn/15 text-warn"
                disabled={busy}
                onClick={() =>
                  runEmergency(
                    '/api/emergency/reset-block',
                    'Limpar cooldown / bloqueio diário de risco?\n(o shutdown de emergência NÃO é limpo)',
                    'Limpar bloqueio',
                  )
                }
              >
                Limpar bloqueio de risco
              </button>
              <p className="mt-2 text-[11px] text-muted">
                Limpa cooldown, perdas consecutivas e bloqueio diário.{' '}
                <span className="text-warn">Shutdown de emergência permanece.</span>
              </p>
            </div>
          </div>
          {emergency && (
            <div className="mt-3">
              <Notice tone={emergency.ok ? 'ok' : 'error'}>{emergency.msg}</Notice>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
