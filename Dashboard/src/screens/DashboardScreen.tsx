import { useState } from 'react'
import { apiPost } from '../lib/api'
import { useLive } from '../lib/live'
import { Badge, Card, Empty, Notice, StatCard, Toggle } from '../components/ui'
import { ageLabel, money, num, pct, profitTone, signed } from '../lib/format'
import type { ControlAck } from '../lib/types'
import { IconWallet, IconTrendUp, IconShield, IconHistory, IconTarget, IconGauge } from '../components/icons'

export default function DashboardScreen() {
  const { status, connected, refresh } = useLive()
  const ea = status?.ea ?? null
  const [busy, setBusy] = useState(false)
  const [ack, setAck] = useState<{ ok: boolean; msg: string } | null>(null)

  const account = ea?.account
  const risk = ea?.risk
  const closed = ea?.closed

  const quickToggle = async (value: boolean) => {
    setBusy(true)
    setAck(null)
    try {
      const res = await apiPost<ControlAck>('/api/control', {
        command: 'apply',
        flags: { entriesEnabled: value },
      })
      setAck({
        ok: res.applied,
        msg: res.applied
          ? `Entradas ${value ? 'ATIVADAS' : 'DESATIVADAS'} — EA confirmou (${res.commandId})`
          : `Comando enviado (${res.commandId}) mas o EA não confirmou — está rodando em gráfico?`,
      })
      refresh()
    } catch (err) {
      setAck({ ok: false, msg: err instanceof Error ? err.message : String(err) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <StatCard label="Saldo" value={money(account?.balance, account?.currency)} icon={<IconWallet className="h-5 w-5 text-warn" />} />
        <StatCard label="Equity" value={money(account?.equity, account?.currency)} icon={<IconTrendUp className="h-5 w-5 text-accent" />} />
        <StatCard
          label="Margem livre"
          value={money(account?.marginFree, account?.currency)}
          sub={`n?vel ${num(account?.marginLevel, 1)}%`}
          icon={<IconShield className="h-5 w-5 text-live" />}
        />
        <StatCard
          label="P/L fechado"
          value={signed(closed?.pnl)}
          tone={profitTone(closed?.pnl ?? 0)}
          sub={`${closed?.count ?? 0} fechamentos ? ${closed?.days ?? 0}d`}
          icon={<IconHistory className="h-5 w-5 text-warn" />}
        />
        <StatCard
          label="Win rate"
          value={pct(closed?.winRate)}
          tone={(closed?.winRate ?? 0) >= 50 ? 'text-up' : 'text-down'}
          sub={`${closed?.wins ?? 0} wins`}
          icon={<IconTarget className="h-5 w-5 text-up" />}
        />
        <StatCard
          label="Risk guard"
          value={risk?.shutdown ? 'SHUTDOWN' : risk?.blocked ? 'BLOQUEADO' : 'OK'}
          tone={risk?.shutdown ? 'text-down' : risk?.blocked ? 'text-warn' : 'text-up'}
          sub={`perdas seguidas: ${risk?.consecLosses ?? 0}`}
          icon={<IconGauge className="h-5 w-5 text-muted" />}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="Entradas rápidas" className="lg:col-span-1">
          {!ea ? (
            <Empty>Sem dados do EA — verifique se o Quan5 está num gráfico live/demo.</Empty>
          ) : (
            <div className="space-y-3">
              <Toggle
                label="Entradas habilitadas"
                description="Mestre: desliga novas entradas sem fechar as abertas"
                checked={Boolean(ea.flags.entriesEnabled)}
                danger
                disabled={busy}
                onChange={quickToggle}
              />
              {ea.offSchedule && (
                <div className="flex items-center justify-between text-xs">
                  <span className="text-muted">Off por horário</span>
                  <Badge tone={ea.offSchedule.active ? 'down' : 'neutral'}>
                    {ea.offSchedule.active
                      ? 'MODO OFF AGORA'
                      : ea.offSchedule.enabled
                        ? 'agenda armada'
                        : 'desativada'}
                  </Badge>
                </div>
              )}
              <div className="flex items-center justify-between text-xs">
                <span className="text-muted">Gestão de posições</span>
                <Badge tone={ea.flags.managementEnabled ? 'up' : 'neutral'}>
                  {ea.flags.managementEnabled ? 'ativo' : 'off'}
                </Badge>
              </div>
              <div className="flex items-center justify-between text-xs">
                <span className="text-muted">Filtro de confluência</span>
                <Badge tone={ea.flags.confluenceEnabled ? 'up' : 'neutral'}>
                  {ea.flags.confluenceEnabled ? 'ativo' : 'off'}
                </Badge>
              </div>
              <div className="flex items-center justify-between text-xs">
                <span className="text-muted">Gate de estrutura</span>
                <Badge tone={ea.flags.structureGateEnabled ? 'up' : 'neutral'}>
                  {ea.flags.structureGateEnabled ? 'ativo' : 'off'}
                </Badge>
              </div>
              {ack && <Notice tone={ack.ok ? 'ok' : 'warn'}>{ack.msg}</Notice>}
            </div>
          )}
        </Card>

        <Card title="Última avaliação" className="lg:col-span-2">
          {!ea ? (
            <Empty>Aguardando heartbeat do EA…</Empty>
          ) : (
            <div className="space-y-3">
              <div className="rounded-lg border border-line bg-panel2/50 p-3">
                <div className="font-mono text-sm break-words text-white">
                  {ea.lastEval?.text || '—'}
                </div>
                <div className="mt-1 text-[11px] text-muted">
                  {ea.lastEval?.time || '—'} · heartbeat {ageLabel(status?.ageSec)}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                <div>
                  <div className="text-muted">Estado do risco</div>
                  <div className="font-semibold text-white">{risk?.state ?? '—'}</div>
                </div>
                <div>
                  <div className="text-muted">Cooldown</div>
                  <div className="font-semibold text-white">
                    {risk?.cooldownUntilUnix
                      ? new Date(risk.cooldownUntilUnix * 1000).toLocaleTimeString('pt-BR')
                      : '—'}
                  </div>
                </div>
                <div>
                  <div className="text-muted">Últ. fechamento</div>
                  <div className={`font-semibold ${profitTone(closed?.lastPnl ?? 0)}`}>
                    {signed(closed?.lastPnl)}
                  </div>
                </div>
                <div>
                  <div className="text-muted">Horário</div>
                  <div className="font-semibold text-white">{closed?.lastPnlTime || '—'}</div>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                <Badge tone="neutral">última cmd: {ea.lastCommand || '—'}</Badge>
                <Badge tone="neutral">{ea.lastCommandId || 'sem comando'}</Badge>
                <Badge tone={connected ? 'live' : 'neutral'} pulse={connected}>
                  {ageLabel(status?.ageSec)}
                </Badge>
              </div>
            </div>
          )}
        </Card>
      </div>

      <Card
        title="Posições abertas"
        right={
          <span className="text-[11px] text-muted">
            {ea?.positions?.length ?? 0} aberta(s)
          </span>
        }
      >
        {!ea || ea.positions.length === 0 ? (
          <Empty>Nenhuma posição aberta.</Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-line text-[11px] text-muted uppercase">
                  <th className="py-2 pr-3">Ticket</th>
                  <th className="py-2 pr-3">Tipo</th>
                  <th className="py-2 pr-3">Lotes</th>
                  <th className="py-2 pr-3">Abertura</th>
                  <th className="py-2 pr-3">SL</th>
                  <th className="py-2 pr-3">TP</th>
                  <th className="py-2 pr-3 text-right">Lucro</th>
                </tr>
              </thead>
              <tbody className="font-mono">
                {ea.positions.map((p) => (
                  <tr key={p.ticket} className="border-b border-line/50 last:border-0">
                    <td className="py-2 pr-3 text-muted">{p.ticket}</td>
                    <td className="py-2 pr-3">
                      <Badge tone={p.type.toUpperCase().includes('BUY') ? 'up' : 'down'}>
                        {p.type}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3 text-white">{num(p.lots)}</td>
                    <td className="py-2 pr-3 text-white">{num(p.open, 5)}</td>
                    <td className="py-2 pr-3 text-muted">{num(p.sl, 5)}</td>
                    <td className="py-2 pr-3 text-muted">{num(p.tp, 5)}</td>
                    <td className={`py-2 pr-3 text-right ${profitTone(p.profit)}`}>
                      {signed(p.profit)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}
