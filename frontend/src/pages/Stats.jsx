import { useEffect, useState } from 'react'
import { api, CATS, download, euro } from '../api'
import { PageHeader, StatTile } from '../components/ui'

export default function Stats() {
  const [days, setDays] = useState(30)
  const [s, setS] = useState(null)
  useEffect(() => { api(`/stats?days=${days}`).then(setS) }, [days])
  if (!s) return <div className="text-zinc-500">Chargement…</div>
  const maxDay = Math.max(1, ...s.per_day.map((d) => d.listings))
  const maxModel = Math.max(1, ...s.top_models.map((m) => m.count))
  return (
    <>
      <PageHeader title="📈 Statistiques" subtitle={s.note}>
        <select className="input w-auto" value={days} onChange={(e) => setDays(Number(e.target.value))}>
          <option value={1}>24 h</option><option value={7}>7 jours</option><option value={30}>30 jours</option><option value={90}>90 jours</option><option value={365}>1 an</option>
        </select>
        <button className="btn-ghost" onClick={() => download(`/stats/export.csv?days=${days}`, 'statistiques.csv')}>⤓ Stats CSV</button>
        <button className="btn-ghost" onClick={() => download('/listings/export.csv', 'annonces.csv')}>⤓ Annonces CSV</button>
      </PageHeader>
      <div className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatTile label="Annonces analysées" value={s.analyzed} />
        <StatTile label="Annonces retenues" value={s.listings} />
        <StatTile label="Opportunités" value={s.opportunities} hint={`${s.opportunity_rate} % des annonces retenues`} accent="text-green-400" />
        <StatTile label="Alertes envoyées" value={s.alerts.sent} hint={`${s.alerts.failed} échec(s) · ${s.alerts.skipped} ignorée(s)`} />
        <StatTile label="Ensembles détectés" value={s.sets_detected} />
        <StatTile label="Baisses de prix" value={s.price_drops} />
        {Object.entries(CATS).slice(0, 2).map(([k, c]) => <StatTile key={k} label={c.label} value={s.per_category[k]} hint={s.prices[k] ? `moy. ${euro(s.prices[k].mean)} · méd. ${euro(s.prices[k].median)}` : ''} />)}
      </div>
      <div className="mb-6 grid gap-3 md:grid-cols-3">
        <StatTile label={CATS.essentials.label} value={s.per_category.essentials} hint={s.prices.essentials ? `moy. ${euro(s.prices.essentials.mean)} · méd. ${euro(s.prices.essentials.median)}` : ''} />
      </div>
      <div className="grid gap-5 lg:grid-cols-2">
        <section className="card p-5">
          <h2 className="mb-4 font-semibold">Annonces retenues par jour</h2>
          {s.per_day.length === 0 ? <p className="text-sm text-zinc-500">Pas encore de données.</p> : (
            <div className="space-y-1.5">{s.per_day.slice(-30).map((d) => (
              <div key={d.date} className="flex items-center gap-3 text-xs" title={`${d.listings} annonces, ${d.opportunities} opportunités, ${d.analyzed} analysées`}>
                <span className="w-20 shrink-0 tabular-nums text-zinc-500">{new Date(d.date).toLocaleDateString('fr-FR', { day: '2-digit', month: 'short' })}</span>
                <div className="h-4 flex-1 rounded bg-zinc-900"><div className="h-4 rounded bg-zinc-400" style={{ width: `${(d.listings / maxDay) * 100}%` }} /></div>
                <span className="w-16 shrink-0 text-right tabular-nums text-zinc-300">{d.listings}<span className="text-green-400"> · {d.opportunities}</span></span>
              </div>))}</div>
          )}
          <p className="mt-3 text-[11px] text-zinc-500">Barre : annonces retenues · chiffre vert : opportunités.</p>
        </section>
        <section className="card p-5">
          <h2 className="mb-4 font-semibold">Modèles les plus vus</h2>
          {s.top_models.length === 0 ? <p className="text-sm text-zinc-500">Pas encore de données.</p> : (
            <div className="space-y-1.5">{s.top_models.map((m) => (
              <div key={m.model} className="flex items-center gap-3 text-xs">
                <span className="w-48 shrink-0 truncate text-zinc-300">{m.model}</span>
                <div className="h-4 flex-1 rounded bg-zinc-900"><div className="h-4 rounded bg-zinc-400" style={{ width: `${(m.count / maxModel) * 100}%` }} /></div>
                <span className="w-8 text-right tabular-nums">{m.count}</span>
              </div>))}</div>
          )}
        </section>
      </div>
    </>
  )
}
