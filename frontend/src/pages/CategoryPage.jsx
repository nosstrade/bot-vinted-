import { useEffect, useState } from 'react'
import { api, CATS, download, qs } from '../api'
import FilterBar from '../components/FilterBar'
import ListingCard from '../components/ListingCard'
import ListingModal from '../components/ListingModal'
import { Empty, PageHeader, Spinner } from '../components/ui'

const FIELDS = { nike_running: ['generation'], nike_tech: ['type', 'generation'], essentials: ['type', 'generation'] }
const SUB = {
  nike_running: 'Modèle, pointure, prix, état, score — générations jamais mélangées dans les comparaisons.',
  nike_tech: 'Type de pièce, tailles haut/bas, génération et détection des ensembles complets.',
  essentials: 'Type de pièce, coloris, collection et détection des ensembles hoodie + jogging.',
}

export default function CategoryPage({ category }) {
  const [f, setF] = useState({ sort: 'date' })
  const [data, setData] = useState(null)
  const [open, setOpen] = useState(null)
  const [limit, setLimit] = useState(48)
  useEffect(() => { setF({ sort: 'date' }); setLimit(48) }, [category])
  useEffect(() => {
    const t = setTimeout(() => api(`/listings${qs({ ...f, category, limit })}`).then(setData).catch(() => setData({ items: [], total: 0 })), 250)
    return () => clearTimeout(t)
  }, [f, category, limit])
  const c = CATS[category]
  return (
    <>
      <PageHeader title={`${c.emoji} ${c.label}`} subtitle={SUB[category]}>
        <button className="btn-ghost" onClick={() => download(`/listings/export.csv?category=${category}`, `${category}.csv`)}>⤓ Export CSV</button>
      </PageHeader>
      <FilterBar f={f} set={setF} showSet={category !== 'nike_running'} />
      {!data ? <Spinner /> : data.items.length === 0 ? <Empty>Aucune annonce ne correspond.</Empty> : (
        <>
          <p className="mb-3 text-sm text-zinc-500">{data.total} annonce(s)</p>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {data.items.map((l) => <ListingCard key={l.id} l={l} onOpen={(x) => setOpen(x.id)} fields={FIELDS[category]} />)}
          </div>
          {data.total > data.items.length && <div className="mt-6 text-center"><button className="btn-ghost" onClick={() => setLimit(limit + 48)}>Afficher plus</button></div>}
        </>
      )}
      <ListingModal id={open} onClose={() => setOpen(null)} />
    </>
  )
}
