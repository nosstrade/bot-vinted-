import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, CATS, CONDITIONS } from '../api'
import { PageHeader } from '../components/ui'

const EMPTY = { url: '', title: '', price: '', size: '', condition: '', color: '', brand: '', description: '', photos: '' }

function bookmarklet(origin) {
  // Lit UNIQUEMENT la page que tu as ouverte (balises meta / JSON-LD) et ouvre le formulaire pré-rempli.
  const code = `(()=>{const m=n=>(document.querySelector('meta[property="'+n+'"],meta[name="'+n+'"]')||{}).content||'';let p=m('product:price:amount'),b='',img=[];try{document.querySelectorAll('script[type="application/ld+json"]').forEach(s=>{let j=JSON.parse(s.textContent);j=Array.isArray(j)?j.find(x=>x['@type']==='Product'):j;if(j&&j['@type']==='Product'){p=p||(j.offers&&(j.offers.price||(j.offers[0]||{}).price))||'';b=(j.brand&&j.brand.name)||b;img=[].concat(j.image||[]);}})}catch(e){}const d={url:location.href.split('?')[0],title:m('og:title')||document.title,description:(m('og:description')||'').slice(0,1500),price:p,brand:b,photos:(img.length?img:[m('og:image')]).filter(Boolean).slice(0,5)};window.open('${origin}/capture?d='+encodeURIComponent(JSON.stringify(d)),'_blank');})()`
  return `javascript:${encodeURIComponent(code)}`
}

export default function Import({ capture }) {
  const [params] = useSearchParams()
  const [form, setForm] = useState(EMPTY)
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const [linksCat, setLinksCat] = useState('nike_running')
  const [links, setLinks] = useState(null)
  const bm = useMemo(() => bookmarklet(window.location.origin), [])

  useEffect(() => {
    if (!capture) return
    try {
      const d = JSON.parse(params.get('d') || '{}')
      setForm({ ...EMPTY, ...Object.fromEntries(Object.entries(d).map(([k, v]) => [k, Array.isArray(v) ? v.join('\n') : String(v ?? '')])) })
      setMsg('Annonce capturée depuis ton navigateur : vérifie/complète (taille, état…) puis valide.')
    } catch { setMsg('Données de capture illisibles.') }
  }, [capture, params])
  useEffect(() => { api(`/search-links?category=${linksCat}`).then(setLinks) }, [linksCat])

  const u = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setMsg('')
    const body = { ...form, price: Number(String(form.price).replace(',', '.')), photos: form.photos.split(/\s+/).filter((p) => p.startsWith('http')) }
    Object.keys(body).forEach((k) => { if (body[k] === '') delete body[k] })
    try {
      const r = await api('/listings/manual', { method: 'POST', body })
      setMsg(r.matched === 0 ? 'Annonce non retenue : elle ne correspond à aucune catégorie suivie (ou la catégorie est désactivée).'
        : r.new ? `✅ Annonce analysée et enregistrée (${r.opportunities ? 'opportunité détectée, alerte envoyée' : 'pas une opportunité'}).`
          : r.updated ? '✅ Annonce déjà connue : mise à jour (prix / statut).' : 'Annonce déjà connue, aucun changement.')
      if (r.matched) setForm(EMPTY)
    } catch (e2) { setMsg(`❌ ${e2.message}`) } finally { setBusy(false) }
  }
  const upload = async (e) => {
    const file = e.target.files?.[0]; if (!file) return
    const fd = new FormData(); fd.append('file', file); setMsg('Import en cours…')
    try { const r = await api('/import/upload', { method: 'POST', form: fd }); setMsg(`✅ ${r.fetched} lignes · ${r.matched} reconnues · ${r.new} nouvelles · ${r.opportunities} opportunités${r.errors.length ? ` · ${r.errors.length} erreur(s) : ${r.errors.slice(0, 3).join(' ; ')}` : ''}`) }
    catch (e2) { setMsg(`❌ ${e2.message}`) }
    e.target.value = ''
  }

  return (
    <>
      <PageHeader title={capture ? '📥 Capture d\'annonce' : '＋ Ajouter des annonces / Sources'} subtitle="Le bot n'interroge jamais Vinted automatiquement : ses conditions d'utilisation interdisent bots et scraping. Les annonces arrivent par les canaux ci-dessous." />
      {msg && <div className="card mb-5 p-3 text-sm">{msg}</div>}
      <div className="grid gap-5 lg:grid-cols-2">
        <form onSubmit={submit} className="card space-y-3 p-5">
          <h2 className="font-semibold">Ajout manuel</h2>
          <div><label className="label">Lien de l'annonce Vinted *</label><input className="input" required placeholder="https://www.vinted.fr/items/1234567890-..." value={form.url} onChange={u('url')} /></div>
          <div><label className="label">Titre *</label><input className="input" required value={form.title} onChange={u('title')} /></div>
          <div className="grid grid-cols-3 gap-2">
            <div><label className="label">Prix (€) *</label><input className="input" required inputMode="decimal" value={form.price} onChange={u('price')} /></div>
            <div><label className="label">Taille / pointure</label><input className="input" value={form.size} onChange={u('size')} /></div>
            <div><label className="label">Couleur</label><input className="input" value={form.color} onChange={u('color')} /></div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div><label className="label">État</label><select className="input" value={form.condition} onChange={u('condition')}><option value="">—</option>{Object.values(CONDITIONS).map((c) => <option key={c}>{c}</option>)}</select></div>
            <div><label className="label">Marque</label><input className="input" value={form.brand} onChange={u('brand')} /></div>
          </div>
          <div><label className="label">Description</label><textarea rows={3} className="input" value={form.description} onChange={u('description')} /></div>
          <div><label className="label">Photos (URL, une par ligne)</label><textarea rows={2} className="input font-mono text-xs" value={form.photos} onChange={u('photos')} /></div>
          <button className="btn-green w-full" disabled={busy}>{busy ? 'Analyse…' : 'Analyser et enregistrer'}</button>
        </form>

        <div className="space-y-5">
          <section className="card p-5">
            <h2 className="font-semibold">Capture en un clic (favori)</h2>
            <p className="mt-1 text-sm text-zinc-400">Glisse ce bouton dans ta barre de favoris. Quand tu consultes une annonce Vinted, clique dessus : il lit la page que <b>tu</b> as ouverte et ouvre ce formulaire pré-rempli. Aucune requête automatique.</p>
            <a href={bm} onClick={(e) => e.preventDefault()} className="btn-primary mt-3 cursor-grab">📥 Capturer pour Vinted Sniper</a>
            <p className="mt-2 text-[11px] text-zinc-500">Si un champ (prix, taille, état) n'est pas détecté, complète-le avant de valider. Fonctionne tant que le dashboard est ouvert sur cette adresse.</p>
          </section>
          <section className="card p-5">
            <h2 className="font-semibold">Import de fichier (JSON / CSV)</h2>
            <p className="mt-1 text-sm text-zinc-400">Colonnes : <code className="text-xs">id, url, title, price, size, condition, color, brand, description, photos, published_at, seller_login</code>. Tu peux aussi déposer les fichiers dans <code className="text-xs">data/inbox/</code> : ils sont lus à chaque cycle.</p>
            <input type="file" accept=".json,.csv" onChange={upload} className="mt-3 block w-full text-sm text-zinc-400 file:mr-3 file:rounded-lg file:border-0 file:bg-zinc-800 file:px-3 file:py-2 file:text-zinc-200" />
          </section>
          <section className="card p-5">
            <h2 className="font-semibold">API d'ingestion</h2>
            <p className="mt-1 text-sm text-zinc-400"><code className="text-xs">POST /api/ingest</code> avec l'en-tête <code className="text-xs">X-Ingest-Key</code> (variable <code className="text-xs">INGEST_API_KEY</code>), pour brancher une source autorisée.</p>
          </section>
        </div>
      </div>

      <section className="card mt-5 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div><h2 className="font-semibold">Recherches Vinted prêtes à l'emploi</h2><p className="text-sm text-zinc-500">{links?.note}</p></div>
          <div className="flex gap-2">{Object.entries(CATS).map(([k, c]) => <button key={k} onClick={() => setLinksCat(k)} className={linksCat === k ? 'btn-primary' : 'btn-ghost'}>{c.short}</button>)}</div>
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          {links?.links.map((l) => <a key={l.url} href={l.url} target="_blank" rel="noopener noreferrer" className="chip-off">{l.query} ↗</a>)}
        </div>
        <p className="mt-3 text-[11px] text-zinc-500">Astuce : ouvre une recherche, enregistre-la dans l'app Vinted (« Sauvegarder la recherche ») pour recevoir les alertes natives de Vinted, puis capture les annonces intéressantes ici.</p>
      </section>
    </>
  )
}
