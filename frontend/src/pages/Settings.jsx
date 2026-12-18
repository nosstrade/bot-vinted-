import { useEffect, useState } from 'react'
import { api, CATS, CONDITIONS } from '../api'
import { PageHeader, Toggle } from '../components/ui'

const TYPE_LABELS = { veste: 'Veste seule', pantalon: 'Pantalon seul', hoodie: 'Hoodie seul', ensemble: 'Ensemble complet', sweat: 'Sweat / crewneck',
  short: 'Short', tshirt: 'T-shirt', long_sleeve: 'Manches longues', knit: 'Maille', lot: 'Lot', default: 'Autres (défaut)' }
const WEIGHT_LABELS = { price: 'Prix', condition: 'État', demand: 'Demande', rarity: 'Rareté', photos: 'Photos', reliability: 'Fiabilité', color: 'Couleur' }

function Chips({ options, value, onChange, labels }) {
  const toggle = (o) => onChange(value.includes(o) ? value.filter((x) => x !== o) : [...value, o])
  return <div className="flex flex-wrap gap-1.5">{options.map((o) => <span key={o} onClick={() => toggle(o)} className={value.includes(o) ? 'chip-on' : 'chip-off'}>{labels?.[o] || o}</span>)}</div>
}

function Card({ title, children, desc }) {
  return <section className="card p-5"><h2 className="font-semibold">{title}</h2>{desc && <p className="mb-4 mt-1 text-xs text-zinc-500">{desc}</p>}<div className={desc ? '' : 'mt-4'}>{children}</div></section>
}

const Num = ({ value, onChange, ...p }) => <input type="number" className="input" value={value} onChange={(e) => onChange(e.target.value === '' ? 0 : Number(e.target.value))} {...p} />

export default function Settings() {
  const [cfg, setCfg] = useState(null)
  const [opts, setOpts] = useState(null)
  const [refs, setRefs] = useState([])
  const [msg, setMsg] = useState('')
  const [newPrice, setNewPrice] = useState({})
  useEffect(() => {
    api('/settings').then(setCfg); api('/settings/options').then(setOpts); api('/reference-prices').then(setRefs)
  }, [])
  if (!cfg || !opts) return <div className="text-zinc-500">Chargement…</div>
  const up = (path, v) => {
    const next = structuredClone(cfg); let o = next
    path.slice(0, -1).forEach((k) => { o = o[k] }); o[path[path.length - 1]] = v; setCfg(next)
  }
  const save = async () => {
    setMsg('')
    try { setCfg(await api('/settings', { method: 'PUT', body: cfg })); setMsg('✅ Paramètres enregistrés') }
    catch (e) { setMsg(`❌ ${e.message}`) }
  }
  const reset = async () => { if (confirm('Rétablir tous les paramètres par défaut ?')) { setCfg(await api('/settings/reset', { method: 'POST' })); setMsg('Paramètres par défaut rétablis') } }
  const saveRef = async (r) => { await api('/reference-prices', { method: 'PUT', body: { category: r.category, model_key: r.model_key, product_type: r.product_type, price: Number(r.price), note: r.note || '' } }); setRefs(await api('/reference-prices')); setMsg('✅ Prix de référence enregistré') }
  const delRef = async (id) => { await api(`/reference-prices/${id}`, { method: 'DELETE' }); setRefs(await api('/reference-prices')) }

  return (
    <>
      <PageHeader title="⚙ Paramètres" subtitle="Toutes les valeurs sont appliquées dès l'enregistrement (aucun redémarrage).">
        <button className="btn-ghost" onClick={reset}>Valeurs par défaut</button>
        <button className="btn-green" onClick={save}>Enregistrer</button>
      </PageHeader>
      {msg && <div className="card mb-5 p-3 text-sm">{msg}</div>}
      <div className="space-y-5">
        <div className="grid gap-5 lg:grid-cols-2">
          <Card title="Surveillance" desc="Fréquence de lecture des sources autorisées (dossier d'import, flux autorisé).">
            <div className="grid grid-cols-2 gap-3">
              <div className="col-span-2"><Toggle checked={cfg.monitoring.running} onChange={(v) => up(['monitoring', 'running'], v)} label="Surveillance active" /></div>
              <div><label className="label">Fréquence (s, min 30)</label><Num min="30" value={cfg.monitoring.interval_seconds} onChange={(v) => up(['monitoring', 'interval_seconds'], v)} /></div>
              <div><label className="label">Sources simultanées</label><Num min="1" max="10" value={cfg.monitoring.max_concurrent_sources} onChange={(v) => up(['monitoring', 'max_concurrent_sources'], v)} /></div>
              <div><label className="label">Annonces max / cycle</label><Num min="1" value={cfg.monitoring.max_items_per_run} onChange={(v) => up(['monitoring', 'max_items_per_run'], v)} /></div>
              <div><label className="label">Âge max annonce (jours)</label><Num min="1" value={cfg.monitoring.max_age_days} onChange={(v) => up(['monitoring', 'max_age_days'], v)} /></div>
              <div><label className="label">Comparables min</label><Num min="1" value={cfg.min_comparables} onChange={(v) => up(['min_comparables'], v)} /></div>
              <div><label className="label">Fenêtre comparaison (j)</label><Num min="7" value={cfg.comparable_window_days} onChange={(v) => up(['comparable_window_days'], v)} /></div>
            </div>
          </Card>
          <Card title="Notifications Discord" desc="Les alertes arrivent dans ton salon privé. Mention = notification push sur ton téléphone.">
            <div className="grid grid-cols-2 gap-3">
              <div className="col-span-2 flex flex-wrap gap-4">
                <Toggle checked={cfg.notifications.enabled} onChange={(v) => up(['notifications', 'enabled'], v)} label="Activées" />
                <Toggle checked={cfg.notifications.notify_price_drops} onChange={(v) => up(['notifications', 'notify_price_drops'], v)} label="Baisses de prix" />
                <Toggle checked={cfg.notifications.notify_sets} onChange={(v) => up(['notifications', 'notify_sets'], v)} label="Ensembles" />
                <Toggle checked={cfg.notifications.notify_verify} onChange={(v) => up(['notifications', 'notify_verify'], v)} label="Annonces à vérifier" />
              </div>
              <div><label className="label">Max / heure</label><Num min="1" value={cfg.notifications.max_per_hour} onChange={(v) => up(['notifications', 'max_per_hour'], v)} /></div>
              <div><label className="label">Mention si score ≥</label><Num min="0" max="101" value={cfg.notifications.priority_mention_score} onChange={(v) => up(['notifications', 'priority_mention_score'], v)} /></div>
              <div><label className="label">Baisse min (%)</label><Num min="0" max="100" value={cfg.notifications.min_price_drop_pct} onChange={(v) => up(['notifications', 'min_price_drop_pct'], v)} /></div>
              <div><label className="label">Hors budget si score ≥</label><Num min="0" max="101" value={cfg.exceptional_override_score} onChange={(v) => up(['exceptional_override_score'], v)} /></div>
              <div className="col-span-2"><label className="label">Mots exclus (séparés par des virgules)</label>
                <input className="input" value={cfg.exclude_keywords.join(', ')} onChange={(e) => up(['exclude_keywords'], e.target.value.split(',').map((s) => s.trim()).filter(Boolean))} /></div>
            </div>
          </Card>
        </div>

        {Object.entries(CATS).map(([key, c]) => {
          const cc = cfg.categories[key]; const isShoe = key === 'nike_running'
          const P = (k) => ['categories', key, k]
          return (
            <Card key={key} title={<span className="flex items-center justify-between">{c.emoji} {c.label}<Toggle checked={cc.enabled} onChange={(v) => up(P('enabled'), v)} label={cc.enabled ? 'Active' : 'Désactivée'} /></span>}>
              <div className="grid gap-5 lg:grid-cols-2">
                <div className="space-y-4">
                  <div>
                    <label className="label">Prix maximum (€)</label>
                    <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                      {Object.entries(cc.max_prices).map(([t, v]) => (
                        <div key={t} className="flex items-center gap-1">
                          <div className="min-w-0 flex-1"><div className="truncate text-[11px] text-zinc-500">{TYPE_LABELS[t] || opts.nike_models.find((m) => m.key === t)?.name || t}</div>
                            <Num min="0" value={v} onChange={(nv) => up([...P('max_prices'), t], nv)} /></div>
                          <button className="mt-4 text-zinc-600 hover:text-red-400" title="Supprimer" onClick={() => { const m = { ...cc.max_prices }; delete m[t]; up(P('max_prices'), m) }}>✕</button>
                        </div>
                      ))}
                    </div>
                    <div className="mt-2 flex gap-2">
                      <select className="input" value={newPrice[key] || ''} onChange={(e) => setNewPrice({ ...newPrice, [key]: e.target.value })}>
                        <option value="">+ Ajouter un plafond…</option>
                        {(isShoe ? opts.nike_models.map((m) => [m.key, m.name]) : Object.entries(TYPE_LABELS)).filter(([k]) => !(k in cc.max_prices)).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
                      </select>
                      <button className="btn-ghost" disabled={!newPrice[key]} onClick={() => { up([...P('max_prices'), newPrice[key]], 50); setNewPrice({ ...newPrice, [key]: '' }) }}>Ajouter</button>
                    </div>
                    <p className="mt-1 text-[11px] text-zinc-500">Une annonce plus chère n'est pas exclue : elle n'est notifiée que si son score atteint le seuil « hors budget ».</p>
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    <div><label className="label">Score min</label><Num min="0" max="100" value={cc.min_score} onChange={(v) => up(P('min_score'), v)} /></div>
                    <div><label className="label">Prix min</label><Num min="0" value={cc.min_price} onChange={(v) => up(P('min_price'), v)} /></div>
                    <div><label className="label">Bonus ensemble</label><Num min="0" max="30" value={cc.set_bonus} onChange={(v) => up(P('set_bonus'), v)} /></div>
                  </div>
                  <div><label className="label">{isShoe ? 'Pointures (vide = toutes)' : 'Tailles (vide = toutes)'}</label>
                    <Chips options={isShoe ? opts.shoe_sizes : opts.clothing_sizes} value={cc.sizes} onChange={(v) => up(P('sizes'), v)} /></div>
                  <div><label className="label">États acceptés (vide = tous)</label><Chips options={Object.keys(CONDITIONS)} labels={CONDITIONS} value={cc.conditions} onChange={(v) => up(P('conditions'), v)} /></div>
                </div>
                <div className="space-y-4">
                  <div><label className="label">Couleurs à privilégier</label><Chips options={opts.colors} value={cc.preferred_colors} onChange={(v) => up(P('preferred_colors'), v)} />
                    <div className="mt-2"><Toggle checked={cc.strict_colors} onChange={(v) => up(P('strict_colors'), v)} label="Exclure les autres couleurs" /></div></div>
                  {isShoe
                    ? <div><label className="label">Modèles suivis (vide = tous)</label><Chips options={opts.nike_models.map((m) => m.key)} labels={Object.fromEntries(opts.nike_models.map((m) => [m.key, m.name.replace('Nike ', '')]))} value={cc.models} onChange={(v) => up(P('models'), v)} /></div>
                    : <div><label className="label">Types suivis (vide = tous)</label><Chips options={Object.keys(TYPE_LABELS).filter((t) => t !== 'default')} labels={TYPE_LABELS} value={cc.product_types} onChange={(v) => up(P('product_types'), v)} />
                      <div className="mt-2"><Toggle checked={cc.only_sets} onChange={(v) => up(P('only_sets'), v)} label="Ensembles complets uniquement" /></div></div>}
                  <div><label className="label">Mots-clés de recherche (un par ligne)</label>
                    <textarea rows={5} className="input font-mono text-xs" value={cc.keywords.join('\n')} onChange={(e) => up(P('keywords'), e.target.value.split('\n'))} onBlur={(e) => up(P('keywords'), e.target.value.split('\n').map((s) => s.trim()).filter(Boolean))} /></div>
                  <div><label className="label">Pondération du score</label>
                    <div className="grid grid-cols-4 gap-2">{Object.entries(cc.weights).map(([w, v]) => (
                      <div key={w}><div className="text-[11px] text-zinc-500">{WEIGHT_LABELS[w]}</div><input type="number" step="0.01" min="0" className="input" value={v} onChange={(e) => up([...P('weights'), w], Number(e.target.value))} /></div>
                    ))}</div></div>
                </div>
              </div>
            </Card>
          )
        })}

        <Card title="Prix de référence (estimations)" desc="Utilisés uniquement tant qu'il n'y a pas assez d'annonces comparables en base. Valeurs « très bon état », ajustées automatiquement selon l'état.">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs uppercase text-zinc-500"><tr><th className="py-2">Catégorie</th><th>Modèle</th><th>Type</th><th>Prix (€)</th><th /></tr></thead>
              <tbody className="divide-y divide-zinc-800/80">
                {refs.map((r, i) => (
                  <tr key={r.id}>
                    <td className="py-1.5 text-zinc-400">{CATS[r.category]?.short}</td><td>{r.model_key || '—'}</td><td>{r.product_type || '—'}</td>
                    <td className="w-28"><input type="number" className="input py-1" value={r.price} onChange={(e) => { const n = [...refs]; n[i] = { ...r, price: e.target.value }; setRefs(n) }} /></td>
                    <td className="whitespace-nowrap pl-2 text-right"><button className="btn-ghost px-2 py-1 text-xs" onClick={() => saveRef(r)}>Enregistrer</button> <button className="px-2 text-zinc-600 hover:text-red-400" onClick={() => delRef(r.id)}>✕</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
      <div className="sticky bottom-4 mt-6 flex justify-end"><button className="btn-green shadow-lg shadow-black/50" onClick={save}>Enregistrer les paramètres</button></div>
    </>
  )
}
