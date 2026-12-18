import { useEffect, useState } from 'react'
import { NavLink, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { api, getToken, setToken } from './api'
import Login from './pages/Login'
import Home from './pages/Home'
import CategoryPage from './pages/CategoryPage'
import Deals from './pages/Deals'
import Settings from './pages/Settings'
import History from './pages/History'
import Stats from './pages/Stats'
import Import from './pages/Import'

const NAV = [
  ['/', 'Accueil', '◎'], ['/opportunites', 'Opportunités', '🔥'], ['/nike-running', 'Nike Running', '👟'],
  ['/nike-tech', 'Nike Tech', '🧥'], ['/essentials', 'Essentials', '🖤'], ['/stats', 'Statistiques', '📈'],
  ['/historique', 'Historique', '🕘'], ['/import', 'Ajouter / Sources', '＋'], ['/parametres', 'Paramètres', '⚙'],
]

export default function App() {
  const [authed, setAuthed] = useState(!!getToken())
  const loc = useLocation()
  const [menu, setMenu] = useState(false)
  useEffect(() => {
    const out = () => setAuthed(false)
    window.addEventListener('vsb-logout', out)
    return () => window.removeEventListener('vsb-logout', out)
  }, [])
  useEffect(() => setMenu(false), [loc.pathname])

  if (!authed) return <Login onLogin={(t) => { setToken(t); setAuthed(true) }} />

  const logout = async () => { try { await api('/auth/logout', { method: 'POST' }) } catch { /* */ } setToken(null); setAuthed(false) }
  return (
    <div className="min-h-screen lg:flex">
      <aside className={`fixed inset-y-0 left-0 z-40 w-64 transform border-r border-zinc-800/80 bg-zinc-950 p-4 transition lg:static lg:translate-x-0 ${menu ? 'translate-x-0' : '-translate-x-full'}`}>
        <div className="mb-8 flex items-center gap-2 px-2">
          <img src="/favicon.svg" className="h-8 w-8" alt="" />
          <div><div className="text-sm font-semibold">Vinted Sniper</div><div className="text-[11px] text-zinc-500">Assistant privé</div></div>
        </div>
        <nav className="space-y-1">
          {NAV.map(([to, label, icon]) => (
            <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-2 text-sm transition ${isActive ? 'bg-zinc-800/80 text-white' : 'text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200'}`}>
              <span className="w-5 text-center">{icon}</span>{label}
            </NavLink>
          ))}
        </nav>
        <button onClick={logout} className="btn-ghost mt-8 w-full">Déconnexion</button>
      </aside>
      {menu && <div className="fixed inset-0 z-30 bg-black/60 lg:hidden" onClick={() => setMenu(false)} />}
      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-zinc-800/80 bg-zinc-950/80 px-4 py-3 backdrop-blur lg:hidden">
          <button className="btn-ghost px-3" onClick={() => setMenu(true)} aria-label="Menu">☰</button>
          <span className="text-sm font-semibold">Vinted Sniper</span><span className="w-10" />
        </header>
        <main className="mx-auto max-w-7xl p-4 sm:p-6 lg:p-8">
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/opportunites" element={<Deals />} />
            <Route path="/nike-running" element={<CategoryPage category="nike_running" />} />
            <Route path="/nike-tech" element={<CategoryPage category="nike_tech" />} />
            <Route path="/essentials" element={<CategoryPage category="essentials" />} />
            <Route path="/stats" element={<Stats />} />
            <Route path="/historique" element={<History />} />
            <Route path="/import" element={<Import />} />
            <Route path="/capture" element={<Import capture />} />
            <Route path="/parametres" element={<Settings />} />
            <Route path="*" element={<Navigate to="/" />} />
          </Routes>
        </main>
      </div>
    </div>
  )
}
