import type { ReactNode } from 'react'

export function Card({
  title,
  right,
  children,
  className = '',
}: {
  title?: ReactNode
  right?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section className={`card p-4 ${className}`}>
      {(title || right) && (
        <header className="mb-3 flex items-center justify-between gap-3">
          <h2 className="font-display text-sm font-semibold tracking-wide text-white uppercase">
            {title}
          </h2>
          {right}
        </header>
      )}
      {children}
    </section>
  )
}

export function StatCard({
  label,
  value,
  sub,
  tone = 'text-white',
  icon,
}: {
  label: string
  value: ReactNode
  sub?: ReactNode
  tone?: string
  icon?: ReactNode
}) {
  return (
    <div className="card flex items-start gap-3 p-4">
      {icon && <span className="mt-0.5 shrink-0">{icon}</span>}
      <div className="min-w-0">
        <div className="truncate text-[11px] font-medium tracking-wide text-muted uppercase">
          {label}
        </div>
        <div className={`font-display truncate text-2xl font-bold ${tone}`}>{value}</div>
        {sub && <div className="mt-0.5 truncate text-[11px] text-muted">{sub}</div>}
      </div>
    </div>
  )
}

export function Badge({
  children,
  tone = 'neutral',
  pulse = false,
}: {
  children: ReactNode
  tone?: 'up' | 'down' | 'warn' | 'accent' | 'live' | 'neutral'
  pulse?: boolean
}) {
  const tones: Record<string, string> = {
    up: 'border-up/60 bg-up/15 text-up',
    down: 'border-down/60 bg-down/15 text-down',
    warn: 'border-warn/60 bg-warn/15 text-warn',
    accent: 'border-accent/60 bg-accent/15 text-accent',
    live: 'border-live/60 bg-live/15 text-live',
    neutral: 'border-line bg-panel2 text-muted',
  }
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${tones[tone]}`}
    >
      {pulse && <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-live" />}
      {children}
    </span>
  )
}

export function Switch({
  checked,
  onChange,
  disabled = false,
  danger = false,
}: {
  checked: boolean
  onChange: (value: boolean) => void
  disabled?: boolean
  danger?: boolean
}) {
  const on = checked && !danger
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={`relative h-6 w-11 shrink-0 rounded-full border transition-colors ${
        checked
          ? danger
            ? 'border-down/60 bg-down/30'
            : 'border-up/60 bg-up/40'
          : 'border-line bg-panel2'
      } ${disabled ? 'opacity-50' : 'cursor-pointer'}`}
    >
      <span
        className={`absolute top-0.5 left-0.5 h-4.5 w-4.5 rounded-full bg-white transition-transform ${
          checked ? 'translate-x-5' : ''
        } ${on ? '' : 'opacity-80'}`}
      />
    </button>
  )
}

export function Toggle({
  label,
  description,
  checked,
  onChange,
  danger = false,
  disabled = false,
}: {
  label: string
  description?: string
  checked: boolean
  onChange: (value: boolean) => void
  danger?: boolean
  disabled?: boolean
}) {
  return (
    <div
      className={`flex items-center justify-between gap-4 rounded-lg border px-3 py-2.5 ${
        danger && !checked ? 'border-down/50 bg-down/10' : 'border-line bg-panel2/40'
      }`}
    >
      <div className="min-w-0">
        <div
          className={`text-sm font-semibold ${
            danger && !checked ? 'text-down' : 'text-white'
          }`}
        >
          {label}
        </div>
        {description && <div className="text-[11px] text-muted">{description}</div>}
      </div>
      <Switch checked={checked} onChange={onChange} disabled={disabled} danger={danger} />
    </div>
  )
}

export function Notice({
  tone,
  children,
}: {
  tone: 'ok' | 'error' | 'warn' | 'info'
  children: ReactNode
}) {
  const tones = {
    ok: 'border-up/50 bg-up/10 text-up',
    error: 'border-down/50 bg-down/10 text-down',
    warn: 'border-warn/50 bg-warn/10 text-warn',
    info: 'border-accent/50 bg-accent/10 text-accent',
  }
  return (
    <div className={`rounded-lg border px-3 py-2 text-xs font-medium ${tones[tone]}`}>
      {children}
    </div>
  )
}

export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-line px-4 py-8 text-center text-xs text-muted">
      {children}
    </div>
  )
}

export function Spinner({ label = 'Carregando…' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-8 text-xs text-muted">
      <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-line border-t-accent" />
      {label}
    </div>
  )
}
