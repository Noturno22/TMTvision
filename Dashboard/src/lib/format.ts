const nfMoney = new Intl.NumberFormat('pt-BR', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})
const nfInt = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 })

export function money(value: number | null | undefined, currency = ''): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  const sign = value < 0 ? '-' : ''
  return `${sign}${currency ? currency + ' ' : ''}${nfMoney.format(Math.abs(value))}`
}

export function signed(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  const sign = value > 0 ? '+' : value < 0 ? '-' : ''
  return `${sign}${nfMoney.format(Math.abs(value))}`
}

export function pct(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return `${value.toFixed(digits)}%`
}

export function num(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return nfMoney.format(Number(value.toFixed(digits)))
}

export function int(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return nfInt.format(value)
}

export function dt(unixSeconds: number | null | undefined): string {
  if (!unixSeconds) return '—'
  return new Date(unixSeconds * 1000).toLocaleString('pt-BR', {
    day: '2-digit',
    month: '2-digit',
    year: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function dayLabel(unixSeconds: number): string {
  return new Date(unixSeconds * 1000).toLocaleDateString('pt-BR', {
    day: '2-digit',
    month: '2-digit',
  })
}

export function ageLabel(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return 'sem sinal'
  if (seconds < 60) return `${seconds.toFixed(0)}s atrás`
  const min = Math.floor(seconds / 60)
  if (min < 60) return `${min}min atrás`
  return `${Math.floor(min / 60)}h atrás`
}

export function profitTone(value: number): string {
  if (value > 0) return 'text-up'
  if (value < 0) return 'text-down'
  return 'text-muted'
}

/** deal sem comentário explícito: BUY pega lucro positivo, SELL negativo? — melhor via comment */
export function dealSide(profit: number): 'BUY' | 'SELL' {
  return profit >= 0 ? 'BUY' : 'SELL'
}
