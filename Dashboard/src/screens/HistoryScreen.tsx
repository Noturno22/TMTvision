import { useEffect, useState } from 'react'
import { apiGet } from '../lib/api'
import { Card, Empty, Notice, Spinner, Badge } from '../components/ui'
import { dt, money, num, profitTone, signed } from '../lib/format'
import type { HistoryPayload } from '../lib/types'

type PeriodOption = { label: string; days: number; period: string | null }

const PERIODS: PeriodOption[] = [
  { label: 'Hoje', days: 1, period: 'today' },
  { label: '7 dias', days: 7, period: null },
  { label: '14 dias', days: 14, period: null },
  { label: '30 dias', days: 30, period: null },
  { label: '90 dias', days: 90, period: null },
  { label: '180 dias', days: 180, period: null },
]

export default function HistoryScreen() {
  const [selectedIndex, setSelectedIndex] = useState(
    PERIODS.findIndex((option) => option.days === 30),
  )
  const [data, setData] = useState<HistoryPayload | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const selected = PERIODS[selectedIndex]

  useEffect(() => {
    let alive = true
    setLoading(true)
    setError(null)
    const query = selected.period
      ? `period=${selected.period}`
      : `days=${selected.days}`
    apiGet<HistoryPayload>(`/api/history?${query}`)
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
  }, [selectedIndex, selected])

  const totalPnl = data?.deals.reduce((sum, d) => sum + d.profit, 0) ?? 0

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-[11px] font-medium tracking-wide text-muted uppercase">
          Período
        </span>
        {PERIODS.map((option, index) => (
          <button
            key={option.label}
            type="button"
            onClick={() => setSelectedIndex(index)}
            className={`pill ${selectedIndex === index ? 'bg-warn text-panel' : 'bg-panel2 text-muted hover:text-white'}`}
          >
            {option.label}
          </button>
        ))}
        <div className="ml-auto flex items-center gap-2">
          <Badge tone="neutral">{data?.total ?? 0} fechamentos</Badge>
          <Badge tone={totalPnl >= 0 ? 'up' : 'down'}>P/L {signed(totalPnl)}</Badge>
        </div>
      </div>

      {error && (
        <Notice tone="error">
          {error} — histórico depende da API, do Supabase e do MetaTrader5 (terminal aberto).
        </Notice>
      )}

      <Card title="Operações fechadas">
        {loading ? (
          <Spinner label="Carregando histórico…" />
        ) : !data || data.deals.length === 0 ? (
          <Empty>
            {selected.period === 'today'
              ? 'Nenhuma operação fechada hoje.'
              : `Nenhuma operação fechada nos últimos ${selected.days} dias.`}
          </Empty>
        ) : (
          <div className="max-h-[70vh] overflow-auto">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-panel">
                <tr className="border-b border-line text-[11px] text-muted uppercase">
                  <th className="py-2 pr-3">Data</th>
                  <th className="py-2 pr-3">Símbolo</th>
                  <th className="py-2 pr-3">Tipo</th>
                  <th className="py-2 pr-3 text-right">Volume</th>
                  <th className="py-2 pr-3 text-right">Preço</th>
                  <th className="py-2 pr-3 text-right">P/L</th>
                  <th className="py-2 pr-3">Comentário</th>
                </tr>
              </thead>
              <tbody className="font-mono">
                {data.deals.map((d) => (
                  <tr key={d.ticket} className="border-b border-line/50 last:border-0 hover:bg-panel2/40">
                    <td className="py-2 pr-3 whitespace-nowrap text-muted">{dt(d.time)}</td>
                    <td className="py-2 pr-3 text-white">{d.symbol}</td>
                    <td className="py-2 pr-3">
                      <span
                        className={`font-semibold ${d.profit >= 0 ? 'text-up' : 'text-down'}`}
                      >
                        {d.profit >= 0 ? 'BUY' : 'SELL'}
                      </span>
                    </td>
                    <td className="py-2 pr-3 text-right text-white">{num(d.volume)}</td>
                    <td className="py-2 pr-3 text-right text-muted">{num(d.price, 5)}</td>
                    <td className={`py-2 pr-3 text-right ${profitTone(d.profit)}`}>
                      {signed(d.profit)}
                    </td>
                    <td className="max-w-[160px] truncate py-2 pr-3 text-muted" title={d.comment}>
                      {d.comment || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {data && data.deals.length > 0 && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Card title="Total">
            <div className={`font-display text-xl font-bold ${profitTone(totalPnl)}`}>
              {signed(totalPnl)}
            </div>
          </Card>
          <Card title="Ganhos">
            <div className="font-display text-xl font-bold text-up">
              {money(
                data.deals.filter((d) => d.profit > 0).reduce((s, d) => s + d.profit, 0),
              )}
            </div>
          </Card>
          <Card title="Perdas">
            <div className="font-display text-xl font-bold text-down">
              {money(
                data.deals.filter((d) => d.profit < 0).reduce((s, d) => s + d.profit, 0),
              )}
            </div>
          </Card>
          <Card title="Melhor">
            <div className="font-display text-xl font-bold text-white">
              {money(Math.max(...data.deals.map((d) => d.profit)))}
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}
