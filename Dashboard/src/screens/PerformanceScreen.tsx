import { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { apiGet } from '../lib/api'
import { Badge, Card, Empty, Notice, Spinner, StatCard } from '../components/ui'
import { dayLabel, dt, money, pct, signed } from '../lib/format'
import type { PerformancePayload } from '../lib/types'
import { IconList, IconTarget, IconGauge, IconHistory, IconScale, IconDrawdown } from '../components/icons'

const DAYS_OPTIONS = [30, 60, 90, 180, 365]

const tooltipStyle = {
  background: '#1A1A2E',
  border: '1px solid #2C2C5E',
  borderRadius: 8,
  fontSize: 11,
  color: '#E5E7EB',
}

export default function PerformanceScreen() {
  const [days, setDays] = useState(90)
  const [data, setData] = useState<PerformancePayload | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let alive = true
    setLoading(true)
    setError(null)
    apiGet<PerformancePayload>(`/api/performance?days=${days}`)
      .then((res) => {
        if (alive) setData(res)
      })
      .catch((err: unknown) => {
        if (alive) {
          setData(null)
          setError(err instanceof Error ? err.message : String(err))
        }
      })
      .finally(() => {
        if (alive) setLoading(false)
      })
    return () => {
      alive = false
    }
  }, [days])

  const daily = (data?.daily ?? []).map((d) => ({
    ...d,
    label: dayLabel(d.day),
  }))
  const equity = (data?.equity ?? []).map((e) => ({
    ...e,
    label: dt(e.t),
  }))

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-[11px] font-medium tracking-wide text-muted uppercase">
          PerÃ­odo
        </span>
        {DAYS_OPTIONS.map((d) => (
          <button
            key={d}
            type="button"
            onClick={() => setDays(d)}
            className={`pill ${days === d ? 'bg-warn text-panel' : 'bg-panel2 text-muted hover:text-white'}`}
          >
            {d} dias
          </button>
        ))}
        {data?.generatedAt && (
          <span className="ml-auto text-[11px] text-muted">
            gerado Ã s {dt(data.generatedAt)}
          </span>
        )}
      </div>

      {error && <Notice tone="error">{error}</Notice>}
      {loading && <Spinner label="Calculando performanceâ€¦" />}

      {!loading && !error && data && data.count === 0 && (
        <Empty>Sem operaÃ§Ãµes fechadas nos Ãºltimos {days} dias.</Empty>
      )}

      {data && data.count > 0 && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            <StatCard label="Opera??es" value={data.count} icon={<IconList className="h-5 w-5 text-muted" />} />
            <StatCard label="Wins" value={data.wins} tone="text-up" icon={<IconTarget className="h-5 w-5 text-up" />} />
            <StatCard
              label="Taxa de acerto"
              value={pct(data.winRate)}
              tone={data.winRate >= 50 ? 'text-up' : 'text-down'}
              icon={<IconGauge className="h-5 w-5 text-accent" />}
            />
            <StatCard
              label="P/L"
              value={signed(data.pnl)}
              tone={data.pnl >= 0 ? 'text-up' : 'text-down'}
              icon={<IconHistory className="h-5 w-5 text-warn" />}
            />
            <StatCard
              label="Profit factor"
              value={data.profitFactor.toFixed(2)}
              tone={data.profitFactor >= 1 ? 'text-up' : 'text-down'}
              icon={<IconScale className="h-5 w-5 text-live" />}
            />
            <StatCard
              label="Drawdown m?x."
              value={money(data.maxDrawdown)}
              tone="text-down"
              sub="pico a vale da curva"
              icon={<IconDrawdown className="h-5 w-5 text-down" />}
            />
          </div>

          <div className="grid gap-4 xl:grid-cols-2">
            <Card
              title="Curva de equity"
              right={<Badge tone="neutral">{equity.length} pontos</Badge>}
            >
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={equity} margin={{ top: 6, right: 8, left: 0, bottom: 0 }}>
                    <CartesianGrid stroke="#2C2C5E" strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="label"
                      tick={{ fill: '#9CA3AF', fontSize: 10 }}
                      minTickGap={48}
                      stroke="#2C2C5E"
                    />
                    <YAxis
                      tick={{ fill: '#9CA3AF', fontSize: 10 }}
                      width={70}
                      stroke="#2C2C5E"
                    />
                    <Tooltip
                      contentStyle={tooltipStyle}
                      labelStyle={{ color: '#9CA3AF' }}
                      formatter={(value) => [money(Number(value)), 'Equity']}
                    />
                    <Line
                      type="monotone"
                      dataKey="equity"
                      stroke={data.pnl >= 0 ? '#16A43A' : '#EF4444'}
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card title="P/L por dia" right={<Badge tone="neutral">{daily.length} dias</Badge>}>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={daily} margin={{ top: 6, right: 8, left: 0, bottom: 0 }}>
                    <CartesianGrid stroke="#2C2C5E" strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="label"
                      tick={{ fill: '#9CA3AF', fontSize: 10 }}
                      minTickGap={32}
                      stroke="#2C2C5E"
                    />
                    <YAxis
                      tick={{ fill: '#9CA3AF', fontSize: 10 }}
                      width={70}
                      stroke="#2C2C5E"
                    />
                    <Tooltip
                      contentStyle={tooltipStyle}
                      labelStyle={{ color: '#9CA3AF' }}
                      cursor={{ fill: '#2C2C5E33' }}
                      formatter={(value) => [money(Number(value)), 'P/L do dia']}
                    />
                    <Bar dataKey="pnl" radius={[3, 3, 0, 0]}>
                      {daily.map((d) => (
                        <Cell
                          key={d.day}
                          fill={d.pnl >= 0 ? '#16A43A' : '#EF4444'}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>
        </>
      )}
    </div>
  )
}

