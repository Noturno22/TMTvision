import { useState } from 'react'
import { LiveProvider, useLive } from './lib/live'
import { apiPost } from './lib/api'
import { Badge } from './components/ui'
import { ageLabel } from './lib/format'
import DashboardScreen from './screens/DashboardScreen'
import ControlScreen from './screens/ControlScreen'
import StrategyScreen from './screens/StrategyScreen'
import ParamsScreen from './screens/ParamsScreen'
import HistoryScreen from './screens/HistoryScreen'
import LogsScreen from './screens/LogsScreen'
import PerformanceScreen from './screens/PerformanceScreen'
import ZonemapScreen from './screens/ZonemapScreen'

const TABS = [
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'zonemap', label: 'Zonemap' },
  { id: 'strategies', label: 'EstratǸgias' },
  { id: 'controle', label: 'Controle' },
  { id: 'params', label: 'Parǽmetros' },
  { id: 'history', label: 'Hist��rico' },
  { id: 'logs', label: 'Logs' },
  { id: 'perf', label: 'Performance' },
] as const

type TabId = (typeof TABS)[number]['id']

function Header({ tab, onTab }: { tab: TabId; onTab: (id: TabId) => void }) {
  const { status, connected, refresh } = useLive()
  const online = Boolean(status?.online)
  const ea = status?.ea ?? null
  const [switching, setSwitching] = useState(false)

  const onSource = async (source: string) => {
    if (!source || source === status?.source || switching) return
    setSwitching(true)
    try {
      await apiPost('/api/source', { source })
      refresh()
    } finally {
      setSwitching(false)
    }
  }

  return (
    <header className="sticky top-0 z-20 border-b border-line bg-bg/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 gap-y-3 px-4 py-3">
        <div className="flex items-center gap-3">
          <div className="font-display flex h-9 w-9 items-center justify-center rounded-lg border border-warn/50 bg-warn/10 font-bold text-warn">
            Q5
          </div>
          <div>
            <div className="font-display text-base leading-tight font-bold text-white">
              Quan5 <span className="text-muted">�� Painel de Controle</span>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted">
              <span>{ea?.symbol ?? '�?"'}</span>
              <span className="text-line">|</span>
              <span>{ea?.strategy ?? '�?"'}</span>
              <span className="text-line">|</span>
              <span>rev {ea?.configRevision ?? '�?"'}</span>
            </div>
          </div>
        </div>

        <div className="ml-auto flex items-center gap-2">
          <select
            value={status?.source ?? 'terminal'}
            onChange={(e) => void onSource(e.target.value)}
            disabled={switching}
            className="rounded-md border border-line bg-panel2 px-2 py-1 text-[11px] text-white"
            title="Fonte de dados"
          >
            {(status?.sources?.length ? status.sources : [
              { id: 'terminal', label: 'Conta real' },
              { id: 'tester', label: 'Strategy Tester' },
            ]).map((s) => (
              <option key={s.id} value={s.id}>{s.label}</option>
            ))}
          </select>
          <Badge tone={connected ? 'live' : 'neutral'} pulse={connected}>
            WS {connected ? 'ao vivo' : 'off'}
          </Badge>
          <Badge tone={online ? 'up' : 'down'} pulse={online}>
            EA {online ? 'online' : 'offline'}
          </Badge>
          <span className="hidden text-[11px] text-muted sm:inline">
            {ageLabel(status?.ageSec)}
          </span>
        </div>

        <nav className="flex w-full flex-wrap gap-2 overflow-x-auto">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => onTab(t.id)}
              className={`pill ${tab === t.id ? 'bg-warn text-panel' : 'bg-panel2 text-muted hover:text-white'}`}
            >
              {t.label}
            </button>
          ))}
        </nav>
      </div>
    </header>
  )
}

function Shell() {
  const [tab, setTab] = useState<TabId>('dashboard')

  return (
    <div className="min-h-full">
      <Header tab={tab} onTab={setTab} />
      <main className="mx-auto max-w-7xl px-4 py-5">
        {tab === 'dashboard' && <DashboardScreen />}
        {tab === 'zonemap' && <ZonemapScreen />}
        {tab === 'strategies' && <StrategyScreen />}
        {tab === 'controle' && <ControlScreen />}
        {tab === 'params' && <ParamsScreen />}
        {tab === 'history' && <HistoryScreen />}
        {tab === 'logs' && <LogsScreen />}
        {tab === 'perf' && <PerformanceScreen />}
      </main>
    </div>
  )
}

export default function App() {
  return (
    <LiveProvider>
      <Shell />
    </LiveProvider>
  )
}
