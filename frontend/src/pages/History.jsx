import { useEffect, useState } from 'react'
import { api, CATS, euro, fmtDate } from '../api'
import { Empty, PageHeader } from '../components/ui'
import ListingModal from '../components/ListingModal'

const KIND = { created: ['Détectée', 'text-zinc-300'], price_drop: ['Baisse de prix', 'text-green-400'], price_up: ['Hausse de prix', 'text-red-400'],
  status: ['Disponibilité', 'text-amber-300'], content: ['Modifiée', 'text-blue-300'] }
const NSTATUS = { sent: 'text-green-400', failed: 'text-red-400', skipped: 'text-zinc-500', pending: 'text-amber-300' }

export default function History() {
  const [tab, setTab] = useState('events')
  const [kind, setKind] = useState('')
  const [d, setD] = useState(null)
  const [open, setOpen] = useState(null)
  useEffect(() => { api(`/history?limit=300${kind ? `&kind=${kind}` : ''}`).then(setD) }, [kind])
  const fmt = (k, v) => (k.startsWith('price') || k === 'created' ? euro(Number(v)) : v)
  return (
    <>
      <PageHeader title="🕘 Historique" subtitle="Annonces détectées, changements de prix et de disponibilité, notifications envoyées, cycles de collecte." />
      <div className="mb-4 flex flex-wrap gap-2">
        {[['events', 'Événements'], ['notifications', 'Notifications'], ['runs', 'Cycles']].map(([k, l]) => <button key={k} onClick={() => setTab(k)} className={tab === k ? 'btn-primary' : 'btn-ghost'}>{l}</button>)}
        {tab === 'events' && (
          <select className="input w-auto" value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="">Tous les événements</option>{Object.entries(KIND).map(([k, [l]]) => <option key={k} value={k}>{l}</option>)}
          </select>
        )}
      </div>
      {!d ? null : tab === 'events' ? (d.events.length === 0 ? <Empty>Aucun événement.</Empty> : (
        <div className="card overflow-x-auto"><table className="w-full text-sm">
          <thead className="text-left text-xs uppercase text-zinc-500"><tr><th className="p-3">Date</th><th>Événement</th><th>Annonce</th><th>Prix</th><th>Score initial → actuel</th><th>Statut</th></tr></thead>
          <tbody className="divide-y divide-zinc-800/80">{d.events.map((e, i) => (
            <tr key={i} className="cursor-pointer hover:bg-zinc-900" onClick={() => setOpen(e.listing_id)}>
              <td className="whitespace-nowrap p-3 text-zinc-500">{fmtDate(e.at)}</td>
              <td className={KIND[e.kind]?.[1]}>{KIND[e.kind]?.[0] || e.kind}</td>
              <td className="max-w-xs truncate">{CATS[e.category]?.emoji} {e.model_name || e.title}</td>
              <td className="whitespace-nowrap">{e.old ? `${fmt(e.kind, e.old)} → ` : ''}{fmt(e.kind, e.new)}</td>
              <td>{e.initial_score} → {e.score}</td><td className="text-zinc-400">{e.status}</td>
            </tr>))}</tbody></table></div>
      )) : tab === 'notifications' ? (d.notifications.length === 0 ? <Empty>Aucune notification.</Empty> : (
        <div className="card overflow-x-auto"><table className="w-full text-sm">
          <thead className="text-left text-xs uppercase text-zinc-500"><tr><th className="p-3">Date</th><th>Type</th><th>Statut</th><th>Annonce</th><th>Détail</th></tr></thead>
          <tbody className="divide-y divide-zinc-800/80">{d.notifications.map((n) => (
            <tr key={n.id} className="cursor-pointer hover:bg-zinc-900" onClick={() => n.listing_id && setOpen(n.listing_id)}>
              <td className="whitespace-nowrap p-3 text-zinc-500">{fmtDate(n.at)}</td><td>{n.type}</td><td className={NSTATUS[n.status]}>{n.status}</td>
              <td className="max-w-sm truncate">{n.title}</td><td className="max-w-xs truncate text-xs text-zinc-500">{n.error}</td>
            </tr>))}</tbody></table></div>
      )) : (d.runs.length === 0 ? <Empty>Aucun cycle.</Empty> : (
        <div className="card overflow-x-auto"><table className="w-full text-sm">
          <thead className="text-left text-xs uppercase text-zinc-500"><tr><th className="p-3">Date</th><th>Source</th><th>Reçues</th><th>Reconnues</th><th>Nouvelles</th><th>Mises à jour</th><th>Opportunités</th><th>Erreur</th></tr></thead>
          <tbody className="divide-y divide-zinc-800/80">{d.runs.map((r, i) => (
            <tr key={i}><td className="whitespace-nowrap p-3 text-zinc-500">{fmtDate(r.at)}</td><td>{r.source}</td><td>{r.fetched}</td><td>{r.matched}</td><td>{r.new}</td><td>{r.updated}</td><td className="text-green-400">{r.opportunities}</td><td className="max-w-xs truncate text-xs text-red-400">{r.error}</td></tr>
          ))}</tbody></table></div>
      ))}
      <ListingModal id={open} onClose={() => setOpen(null)} />
    </>
  )
}
