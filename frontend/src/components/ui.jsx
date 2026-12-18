import { euro } from '../api'

export function scoreTone(score) {
  if (score >= 90) return 'bg-green-500 text-zinc-950'
  if (score >= 75) return 'bg-green-500/20 text-green-300 ring-1 ring-green-500/40'
  if (score >= 60) return 'bg-lime-500/15 text-lime-300 ring-1 ring-lime-500/30'
  if (score >= 40) return 'bg-zinc-800 text-zinc-300'
  return 'bg-zinc-900 text-zinc-500 ring-1 ring-zinc-800'
}

export function ScoreBadge({ score, big }) {
  return (
    <span className={`inline-flex items-center justify-center rounded-lg font-semibold tabular-nums ${scoreTone(score)} ${big ? 'px-3 py-1.5 text-lg' : 'px-2 py-0.5 text-xs'}`}>
      {score}<span className="ml-0.5 opacity-60 text-[0.7em]">/100</span>
    </span>
  )
}

const RISK = {
  low: ['Risque faible', 'text-zinc-400 bg-zinc-800/60'],
  verify: ['À vérifier', 'text-amber-300 bg-amber-500/10 ring-1 ring-amber-500/30'],
  high: ['Risque élevé', 'text-red-300 bg-red-500/10 ring-1 ring-red-500/40'],
}
export function RiskBadge({ level }) {
  const [label, cls] = RISK[level] || RISK.low
  return <span className={`whitespace-nowrap rounded-md px-2 py-0.5 text-xs ${cls}`}>{label}</span>
}

export function Gap({ pct }) {
  if (pct === null || pct === undefined) return <span className="text-zinc-600">—</span>
  const good = pct < 0
  return <span className={`tabular-nums font-medium ${good ? 'text-green-400' : 'text-red-400'}`}>{pct > 0 ? '+' : ''}{Math.round(pct)} %</span>
}

export function StatTile({ label, value, hint, accent }) {
  return (
    <div className="card p-4 animate-fadein">
      <div className="text-xs font-medium uppercase tracking-wide text-zinc-500">{label}</div>
      <div className={`mt-1 text-2xl font-semibold tabular-nums ${accent || 'text-zinc-100'}`}>{value}</div>
      {hint && <div className="mt-0.5 text-xs text-zinc-500">{hint}</div>}
    </div>
  )
}

export function Dot({ ok }) {
  return <span className={`inline-block h-2 w-2 rounded-full ${ok ? 'bg-green-500 shadow-[0_0_8px] shadow-green-500/60' : 'bg-zinc-600'}`} />
}

export function Empty({ children }) {
  return <div className="card p-10 text-center text-sm text-zinc-500">{children}</div>
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-zinc-500">{subtitle}</p>}
      </div>
      {children && <div className="flex flex-wrap gap-2">{children}</div>}
    </div>
  )
}

export function Toggle({ checked, onChange, label }) {
  return (
    <label className="inline-flex cursor-pointer items-center gap-2 text-sm">
      <button type="button" onClick={() => onChange(!checked)}
        className={`relative h-5 w-9 rounded-full transition ${checked ? 'bg-green-500' : 'bg-zinc-700'}`}>
        <span className={`absolute top-0.5 h-4 w-4 rounded-full bg-white transition ${checked ? 'left-[18px]' : 'left-0.5'}`} />
      </button>
      {label}
    </label>
  )
}

export function Price({ value, initial }) {
  return (
    <span className="tabular-nums">
      {initial && initial > value && <span className="mr-1 text-xs text-zinc-500 line-through">{euro(initial)}</span>}
      <span className="font-semibold">{euro(value)}</span>
    </span>
  )
}

export function Spinner() {
  return <div className="h-5 w-5 animate-spin rounded-full border-2 border-zinc-700 border-t-zinc-200" />
}
