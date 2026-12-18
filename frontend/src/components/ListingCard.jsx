import { CATS, CONDITIONS, euro, fmtDate } from '../api'
import { Gap, Price, RiskBadge, ScoreBadge } from './ui'

export default function ListingCard({ l, onOpen, fields = [] }) {
  const isShoe = l.category === 'nike_running'
  return (
    <div className="card group overflow-hidden animate-fadein transition hover:border-zinc-700">
      <button onClick={() => onOpen?.(l)} className="relative block aspect-[4/3] w-full overflow-hidden bg-zinc-900 text-left">
        {l.photo
          ? <img src={l.photo} alt="" loading="lazy" referrerPolicy="no-referrer" className="h-full w-full object-cover transition duration-500 group-hover:scale-[1.03]" />
          : <div className="flex h-full items-center justify-center text-4xl opacity-30">{CATS[l.category]?.emoji}</div>}
        <div className="absolute left-2 top-2 rounded-lg bg-zinc-950/85 p-0.5 backdrop-blur"><ScoreBadge score={l.score} /></div>
        {l.is_set && <span className="absolute right-2 top-2 rounded-md bg-zinc-950/80 px-2 py-0.5 text-xs font-medium text-green-300">Ensemble</span>}
        {l.status !== 'available' && <span className="absolute bottom-2 left-2 rounded-md bg-red-500/90 px-2 py-0.5 text-xs font-medium">{l.status}</span>}
      </button>
      <div className="space-y-2 p-3.5">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold">{l.model_name || l.title}</div>
            <div className="truncate text-xs text-zinc-500">{l.title}</div>
          </div>
          <div className="whitespace-nowrap text-right"><Price value={l.price} initial={l.initial_price} /></div>
        </div>
        <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-zinc-400">
          <span>Comparable <b className="text-zinc-300">{euro(l.comparable_median)}</b></span>
          <Gap pct={l.price_gap_pct} />
          {isShoe ? <span>Pointure <b className="text-zinc-300">{l.size || '—'}</b></span>
            : <span>Taille <b className="text-zinc-300">{l.is_set && (l.size_top || l.size_bottom) ? `${l.size_top || '?'}/${l.size_bottom || '?'}` : (l.size || '—')}</b></span>}
          {fields.includes('type') && <span>{l.product_type_label}</span>}
          {fields.includes('generation') && l.generation && <span>Gén. {l.generation}</span>}
          {l.color && <span className="capitalize">{l.color}</span>}
          <span>{CONDITIONS[l.condition] || 'État ?'}</span>
        </div>
        <div className="flex items-center justify-between gap-2 pt-1">
          <RiskBadge level={l.risk_level} />
          {l.url && <a href={l.url} target="_blank" rel="noopener noreferrer" className="whitespace-nowrap text-xs font-medium text-zinc-300 underline-offset-2 hover:text-white hover:underline">Voir l'annonce ↗</a>}
        </div>
        <div className="text-[11px] text-zinc-600">{fmtDate(l.published_at || l.first_seen)}</div>
      </div>
    </div>
  )
}
