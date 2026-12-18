import { useEffect, useState } from 'react'
import { api, CATS, CONDITIONS, euro, fmtDate } from '../api'
import { Gap, RiskBadge, ScoreBadge } from './ui'

export default function ListingModal({ id, onClose }) {
  const [d, setD] = useState(null)
  useEffect(() => { if (id) api(`/listings/${id}`).then(setD).catch(() => setD(null)) }, [id])
  useEffect(() => {
    const k = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', k)
    return () => window.removeEventListener('keydown', k)
  }, [onClose])
  if (!id) return null
  const sd = d?.score_details || {}
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/70 p-0 backdrop-blur-sm sm:items-center sm:p-6" onClick={onClose}>
      <div className="card max-h-[92vh] w-full max-w-3xl overflow-y-auto rounded-b-none bg-zinc-950 sm:rounded-2xl animate-fadein" onClick={(e) => e.stopPropagation()}>
        {!d ? <div className="p-10 text-center text-zinc-500">Chargement…</div> : (
          <div className="p-5 sm:p-6">
            <div className="flex items-start justify-between gap-4">
              <div>
                <div className="text-xs uppercase tracking-wide text-zinc-500">{CATS[d.category]?.emoji} {d.category_label}</div>
                <h2 className="mt-1 text-xl font-semibold">{d.model_name}</h2>
                <p className="text-sm text-zinc-400">{d.title}</p>
              </div>
              <button onClick={onClose} className="btn-ghost px-2.5" aria-label="Fermer">✕</button>
            </div>
            {d.photos?.length > 0 && (
              <div className="mt-4 flex gap-2 overflow-x-auto pb-1">
                {d.photos.map((p) => <img key={p} src={p} alt="" referrerPolicy="no-referrer" className="h-40 rounded-xl object-cover" />)}
              </div>
            )}
            <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Info label="Prix" value={<span className="text-lg font-semibold">{euro(d.price)}</span>} />
              <Info label="Prix comparable (médiane)" value={euro(d.comparable_median)} />
              <Info label="Écart" value={<><Gap pct={d.price_gap_pct} /> <span className="text-zinc-500">({euro(d.price_gap_eur)})</span></>} />
              <Info label="Score" value={<ScoreBadge score={d.score} />} />
              <Info label={d.category === 'nike_running' ? 'Pointure' : 'Taille'} value={d.is_set ? `Haut ${d.size_top || '?'} · Bas ${d.size_bottom || '?'}` : d.size || '—'} />
              <Info label="État" value={CONDITIONS[d.condition] || 'Non précisé'} />
              <Info label="Couleur" value={d.color || '—'} />
              <Info label="Génération / collection" value={d.generation || '—'} />
              <Info label="Type" value={d.product_type_label} />
              <Info label="Ensemble" value={d.is_set ? `Oui (${d.piece_count} pièces)` : 'Non'} />
              {d.category === 'nike_running' && <Info label="Boîte" value={d.has_box === true ? 'Oui' : d.has_box === false ? 'Non' : '—'} />}
              <Info label="Reconnaissance" value={`${Math.round(d.match_confidence * 100)} %`} />
            </div>
            <Section title="Base de comparaison">
              <p className="text-sm text-zinc-300">{d.comparable_source}{d.comparable_count ? ` — ${d.comparable_count} annonce(s), moyenne ${euro(d.comparable_mean)}` : ''}</p>
              <p className="mt-1 text-xs text-zinc-500">Les prix comparés sont des prix affichés d'annonces, pas des prix de ventes réalisées (non disponibles).</p>
            </Section>
            <Section title={<span className="flex items-center gap-2">Risque <RiskBadge level={d.risk_level} /></span>}>
              {d.risk_signals?.length ? (
                <ul className="space-y-1 text-sm text-zinc-300">{d.risk_signals.map((s, i) => <li key={i}>• {s.explanation}</li>)}</ul>
              ) : <p className="text-sm text-zinc-500">Aucun signal particulier.</p>}
              <p className="mt-2 text-xs text-zinc-500">Ces signaux ne certifient ni l'authenticité ni la contrefaçon : vérifie toujours avant d'acheter.</p>
            </Section>
            <Section title="Détail du score">
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {Object.entries(sd.components || {}).map(([k, v]) => (
                  <div key={k} className="rounded-lg bg-zinc-900 px-3 py-2 text-xs">
                    <div className="text-zinc-500">{LABELS[k] || k}</div>
                    <div className="mt-1 h-1.5 rounded bg-zinc-800"><div className="h-1.5 rounded bg-green-500" style={{ width: `${Math.round(v * 100)}%` }} /></div>
                  </div>
                ))}
              </div>
              {sd.adjustments?.length > 0 && (
                <ul className="mt-3 space-y-1 text-xs text-zinc-400">
                  {sd.adjustments.map((a, i) => <li key={i}><span className={a.points >= 0 ? 'text-green-400' : 'text-red-400'}>{a.points > 0 ? '+' : ''}{a.points}</span> {a.reason}</li>)}
                </ul>
              )}
              {(sd.notes || []).map((n, i) => <p key={i} className="mt-1 text-xs text-zinc-500">ℹ {n}</p>)}
            </Section>
            {d.price_history?.length > 1 && (
              <Section title="Évolution du prix">
                <div className="flex flex-wrap gap-2 text-xs">{d.price_history.map((p, i) => <span key={i} className="rounded bg-zinc-900 px-2 py-1">{fmtDate(p.at)} · <b>{euro(p.price)}</b></span>)}</div>
              </Section>
            )}
            {d.description && <Section title="Description"><p className="whitespace-pre-line text-sm text-zinc-400">{d.description}</p></Section>}
            <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
              <span className="text-xs text-zinc-500">Détectée le {fmtDate(d.first_seen)} · {d.seller?.login ? `vendeur ${d.seller.login}` : ''}</span>
              {d.url && <a className="btn-green" href={d.url} target="_blank" rel="noopener noreferrer">VOIR L'ANNONCE ↗</a>}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

const LABELS = { price: 'Prix', condition: 'État', demand: 'Demande', rarity: 'Rareté', photos: 'Photos', reliability: 'Fiabilité', color: 'Couleur' }
const Info = ({ label, value }) => (
  <div className="rounded-xl bg-zinc-900/70 px-3 py-2"><div className="text-[11px] uppercase tracking-wide text-zinc-500">{label}</div><div className="mt-0.5 text-sm">{value}</div></div>
)
const Section = ({ title, children }) => (
  <div className="mt-5"><h3 className="mb-2 text-sm font-semibold text-zinc-300">{title}</h3>{children}</div>
)
