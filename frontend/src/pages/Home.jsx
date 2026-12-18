import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, CATS, euro, fmtDate } from '../api'
import { Dot, Gap, PageHeader, ScoreBadge, StatTile } from '../components/ui'
import ListingModal from '../components/ListingModal'

export default function Home() {
  const [st, setSt] = useState(null)
  const [deals, setDeals] = useState([])
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState('')
  const [open, setOpen] = useState(null)
  const load = useCallback(() => {
    api('/status').then(setSt).catch((e) => setMsg(e.message))
    api('/deals?limit=6').then((r) => setDeals(r.items)).catch(() => {})
  }, [])
  useEffect(() => { load(); const t = setInterval(load, 15000); return () => clearInterval(t) }, [load])
  const control = async (action) => {
    setBusy(action); setMsg('')
    try {
      const r = await api(`/control/${action}`, { method: 'POST' })
      if (r.result) setMsg(`Cycle terminé : ${r.result.fetched} reçues, ${r.result.matched} reconnues, ${r.result.new} nouvelles, ${r.result.opportunities} opportunités.`)
      load()
    } catch (e) { setMsg(e.message) } finally { setBusy('') }
  }
  if (!st) return <div className="text-zinc-500">{msg || 'Chargement…'}</div>
  return (
    <>
      <PageHeader title="Accueil" subtitle={`Dernière actualisation : ${fmtDate(st.last_run)} · toutes les ${st.interval_seconds} s`}>
        {st.running
          ? <button className="btn-ghost" onClick={() => control('pause')} disabled={!!busy}>⏸ Pause</button>
          : <button className="btn-green" onClick={() => control('resume')} disabled={!!busy}>▶ Reprendre</button>}
        <button className="btn-primary" onClick={() => control('run')} disabled={!!busy}>{busy === 'run' ? 'Analyse…' : '↻ Lancer un cycle'}</button>
      </PageHeader>
      {msg && <div className="card mb-5 border-zinc-700 p-3 text-sm text-zinc-300">{msg}</div>}
      <div className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <div className="card flex flex-col justify-between p-4">
          <div className="text-xs font-medium uppercase tracking-wide text-zinc-500">État du bot</div>
          <div className="mt-2 flex items-center gap-2 text-lg font-semibold"><Dot ok={st.running} />{st.running ? 'Surveillance active' : 'En pause'}</div>
          <div className="mt-1 flex items-center gap-2 text-xs text-zinc-500"><Dot ok={st.discord.connected} /> Discord {st.discord.connected ? 'connecté' : st.discord.configured ? 'déconnecté' : 'non configuré'}</div>
        </div>
        <StatTile label="Annonces analysées" value={st.analyzed_total.toLocaleString('fr-FR')} hint={`${st.total_listings} retenues en base`} />
        <StatTile label="Nouvelles (24 h)" value={st.new_24h} />
        <StatTile label="Opportunités actives" value={st.opportunities} accent="text-green-400" />
      </div>
      <div className="mb-8 grid gap-3 md:grid-cols-3">
        {Object.entries(CATS).map(([k, c]) => (
          <Link key={k} to={c.path} className="card flex items-center justify-between p-4 transition hover:border-zinc-700">
            <div><div className="text-sm text-zinc-400">{c.emoji} {c.label}</div><div className="mt-1 text-2xl font-semibold tabular-nums">{st.per_category[k]}</div></div>
            <span className={`rounded-md px-2 py-0.5 text-xs ${st.categories?.[k] ? 'bg-green-500/10 text-green-300' : 'bg-zinc-800 text-zinc-500'}`}>{st.categories?.[k] ? 'Active' : 'Désactivée'}</span>
          </Link>
        ))}
      </div>
      <div className="mb-3 flex items-center justify-between"><h2 className="text-lg font-semibold">Meilleures opportunités</h2><Link to="/opportunites" className="text-sm text-zinc-400 hover:text-white">Tout voir →</Link></div>
      {deals.length === 0 ? (
        <div className="card p-6 text-sm text-zinc-500">
          Aucune opportunité pour l'instant. Ajoute des annonces (page <Link className="underline" to="/import">Ajouter / Sources</Link>) ou{' '}
          <button className="underline" onClick={() => control('demo')}>charge le jeu de démonstration</button>.
        </div>
      ) : (
        <div className="card divide-y divide-zinc-800/80">
          {deals.map((l) => (
            <button key={l.id} onClick={() => setOpen(l.id)} className="flex w-full items-center gap-3 p-3 text-left transition hover:bg-zinc-900">
              <ScoreBadge score={l.score} />
              {l.photo ? <img src={l.photo} referrerPolicy="no-referrer" className="h-11 w-11 rounded-lg object-cover" alt="" /> : <div className="h-11 w-11 rounded-lg bg-zinc-900" />}
              <div className="min-w-0 flex-1"><div className="truncate text-sm font-medium">{l.model_name}</div><div className="truncate text-xs text-zinc-500">{CATS[l.category]?.short} · {l.size || '—'} · {l.color || '—'}{l.is_set ? ' · Ensemble' : ''}</div></div>
              <div className="text-right"><div className="text-sm font-semibold">{euro(l.price)}</div><div className="text-xs"><Gap pct={l.price_gap_pct} /></div></div>
            </button>
          ))}
        </div>
      )}
      {st.sources && (
        <div className="mt-8 grid gap-3 md:grid-cols-2">
          <div className="card p-4"><h3 className="mb-2 text-sm font-semibold">Sources autorisées</h3>
            {st.sources.map((s) => <div key={s.name} className="flex items-center gap-2 py-1 text-sm text-zinc-400"><Dot ok={s.configured} /> <b className="text-zinc-300">{s.name}</b> — {s.description}</div>)}
          </div>
          <div className="card p-4 text-sm text-zinc-400"><h3 className="mb-2 text-sm font-semibold text-zinc-200">Fonctionnement</h3>
            Le bot n'interroge jamais Vinted automatiquement (interdit par leurs conditions). Les annonces arrivent par import, capture manuelle ou flux autorisé, puis sont analysées, notées et envoyées sur Discord.
            {st.last_error && <p className="mt-2 text-red-400">Dernière erreur : {st.last_error}</p>}
          </div>
        </div>
      )}
      <ListingModal id={open} onClose={() => setOpen(null)} />
    </>
  )
}
