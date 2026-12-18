import { CONDITIONS } from '../api'

export default function FilterBar({ f, set, showCategory, showSet = true }) {
  const u = (k) => (e) => set({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  return (
    <div className="card mb-5 grid grid-cols-2 gap-3 p-4 sm:grid-cols-4 lg:grid-cols-8">
      <div className="col-span-2"><label className="label">Recherche</label><input className="input" placeholder="vomero 5, gris…" value={f.q || ''} onChange={u('q')} /></div>
      {showCategory && (
        <div><label className="label">Catégorie</label>
          <select className="input" value={f.category || ''} onChange={u('category')}>
            <option value="">Toutes</option><option value="nike_running">Nike Running</option>
            <option value="nike_tech">Nike Tech</option><option value="essentials">Essentials</option>
          </select></div>
      )}
      <div><label className="label">Score min</label><input type="number" min="0" max="100" className="input" value={f.min_score || ''} onChange={u('min_score')} /></div>
      <div><label className="label">Prix min</label><input type="number" min="0" className="input" value={f.min_price || ''} onChange={u('min_price')} /></div>
      <div><label className="label">Prix max</label><input type="number" min="0" className="input" value={f.max_price || ''} onChange={u('max_price')} /></div>
      <div><label className="label">Taille(s)</label><input className="input" placeholder="M,L / 42" value={f.size || ''} onChange={u('size')} /></div>
      <div><label className="label">État</label>
        <select className="input" value={f.condition || ''} onChange={u('condition')}>
          <option value="">Tous</option>{Object.entries(CONDITIONS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select></div>
      <div><label className="label">Modèle</label><input className="input" placeholder="pegasus" value={f.model || ''} onChange={u('model')} /></div>
      <div><label className="label">Depuis</label>
        <select className="input" value={f.since_days || ''} onChange={u('since_days')}>
          <option value="">Tout</option><option value="1">24 h</option><option value="3">3 jours</option><option value="7">7 jours</option><option value="30">30 jours</option>
        </select></div>
      <div><label className="label">Tri</label>
        <select className="input" value={f.sort || 'date'} onChange={u('sort')}>
          <option value="date">Plus récentes</option><option value="score">Meilleur score</option><option value="gap">Plus gros écart</option>
          <option value="price">Prix croissant</option><option value="price_desc">Prix décroissant</option>
        </select></div>
      {showSet && (
        <div><label className="label">Ensemble</label>
          <select className="input" value={f.is_set ?? ''} onChange={u('is_set')}>
            <option value="">Tous</option><option value="true">Ensembles</option><option value="false">Pièces seules</option>
          </select></div>
      )}
      <label className="col-span-2 flex items-end gap-2 pb-2 text-sm text-zinc-400"><input type="checkbox" checked={!!f.only_passing} onChange={u('only_passing')} className="accent-green-500" /> Uniquement les annonces qui passent mes filtres</label>
    </div>
  )
}
