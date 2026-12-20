// Tipos espelhando a API FastAPI (PythonAI/api/*) e o status do EA (ControlChannel.mqh)

export const FLAG_KEYS = [
  'entriesEnabled',
  'hftEnabled',
  'confluenceEnabled',
  'structureGateEnabled',
  'strictObGate',
  'strictMaTouchGate',
  'strictMaCrossGate',
  'strictM1HhGate',
  'managementEnabled',
  'offScheduleEnabled',
  'maCrossEnabled',
  'maCrossAsConfluence',
  'runBoom','runMaCross','runMeanRev','runHft','runAurum','runPullback','runGann','runVisionMap',
  'confBoom','confMaCross','confMeanRev','confHft','confAurum','confPullback','confGann','confVisionMap',
] as const
export type FlagKey = (typeof FLAG_KEYS)[number]
export type Flags = Partial<Record<FlagKey, boolean>>

export const PARAM_KEYS = [
  'riskPerTradePct',
  'maxDailyDrawdownPct',
  'maxWeeklyDrawdownPct',
  'maxConsecLosses',
  'cooldownMinutes',
  'stopEquityPct',
  'maxRiskPerLegPct',
  'marginBuffer',
  'boomMinRR',
  'boomWindowMin',
  'boomWindowMax',
  'boomHoldbackMin',
  'boomMinSlAtrMult',
  'boomSweepMinutes',
  'boomVolExpansionMult',
  'boomMinConfluence',
  'boomMinQuality',
  'maTouchP1',
  'maTouchP2',
  'maTouchBars',
  'm1HhBars',
  'maCrossFast',
  'maCrossSlow',
  'maCrossTouchPeriod',
  'maCrossLookback',
  'maCrossMinRR',
  'maCrossSlAtrMult',
  'offStartMin',
  'offEndMin',
  'structMinTouches',
  'structRangeAtrMult',
  'structBreakoutAtrMult',
  'structBreakoutBars',
  'beTriggerATR',
  'trailingATR',
  'trailMinStepATR',
  'partialCloseRatio',
] as const
export type ParamKey = (typeof PARAM_KEYS)[number]
export type Params = Partial<Record<ParamKey, number>>

export interface Position {
  ticket: number
  type: string
  lots: number
  open: number
  sl: number
  tp: number
  profit: number
}

export interface StrategyInfo {
  name: string
  enabled: boolean
  confluence?: boolean
  engine: string
  positions: number
}

export interface EaStatus {
  heartbeat: string
  heartbeatUnix: number
  symbol: string
  strategy: string
  strategies?: StrategyInfo[]
  configRevision: number
  lastCommandId: string
  lastCommand: string
  lastCommandAt: string
  flags: Flags
  params: Params
  offSchedule?: {
    enabled: boolean
    startMin: number
    endMin: number
    serverMin: number
    active: boolean
  }
  account: {
    balance: number
    equity: number
    marginFree: number
    marginLevel: number
    leverage: number
    currency: string
  }
  risk: {
    state: string
    blocked: boolean
    shutdown: boolean
    cooldownUntilUnix: number
    consecLosses: number
  }
  lastEval: { text: string; time: string }
  closed: {
    count: number
    wins: number
    winRate: number
    pnl: number
    days: number
    lastPnl: number
    lastPnlTime: string
  }
  ai?: {
    enabled: boolean
    paused: boolean
    scoreMin: number
    model: string
    latencyMs?: number
    error?: string
    score?: number
    endpoint?: string
    paperMode?: boolean
    failMode?: string
  }
  positions: Position[]
}

export interface StatusPayload {
  online: boolean
  ageSec: number | null
  ea: EaStatus | null
  serverTime: number
  source?: string
  sources?: { id: string; label: string }[]
  filesDir?: string
}

export interface ControlState {
  online: boolean
  flags: Flags
  params: Params
  lastCommandId: string | null
  configRevision: number | null
  risk: EaStatus['risk'] | null
}

export interface ControlAck {
  commandId: string
  revision: number
  applied: boolean
  command: string
}

export interface Deal {
  time: number
  ticket: number
  symbol: string
  volume: number
  profit: number
  magic: number
  comment: string
  price: number
}

export interface HistoryPayload {
  days: number
  period?: string | null
  total: number
  deals: Deal[]
  source?: string
}

export interface PerformancePayload {
  days: number
  period?: string | null
  count: number
  wins: number
  winRate: number
  pnl: number
  profitFactor: number
  maxDrawdown: number
  daily: { day: number; pnl: number }[]
  equity: { t: number; equity: number }[]
  generatedAt?: number
  source?: string
}

export interface LiveEvent {
  type: number | string
  typeName: string
  data: string
  ts: number
}

export interface LogFile {
  name: string
  size: number
  mtime: number
}

export interface LogsPayload {
  events: LiveEvent[]
  files: LogFile[]
}

export interface LogFilePayload {
  name: string
  header: string[]
  rows: string[][]
  total: number
}
