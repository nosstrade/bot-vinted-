import { useEffect, useState } from 'react'
import { api, qs } from '../api'
import FilterBar from '../components/FilterBar'
import ListingCard from '../components/ListingCard'
import ListingModal from '../components/ListingModal'
import { Empty, PageHeader, Spinner } from '../components/ui'

export default function Deals() {
  const [f, setF] = useState({ sort: 'score', min_score: 60, only_passing: true, since_days: 14 })
  const [data, setData] = useState(null)
  const [open, setOpen] = useState(null)
  useEffect(() => {
    const t = setTimeout(() => api(`/listings${qs({ ...f, status: 'available', limit: 100 })}`).then(setData).catch(() => setData({ items: [] })), 250)
    return () => clearTimeout(t)
  }, [f])
  return (
    <>
      <PageHeader title="🔥 Opportunités" subtitle="Les annonces qui méritent ton attention, triées par score. Le score est indicatif et ne garantit aucune revente." />
      <FilterBar f={f} set={setF} showCategory />
      {!data ? <Spinner /> : data.items.length === 0 ? <Empty>Aucune opportunité avec ces filtres.</Empty> : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {data.items.map((l) => <ListingCard key={l.id} l={l} onOpen={(x) => setOpen(x.id)} fields={['type']} />)}
        </div>
      )}
      <ListingModal id={open} onClose={() => setOpen(null)} />
    </>
  )
}
