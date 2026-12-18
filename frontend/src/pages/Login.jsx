import { useState } from 'react'
import { api } from '../api'

export default function Login({ onLogin }) {
  const [password, setPassword] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr('')
    try { const r = await api('/auth/login', { method: 'POST', body: { password } }); onLogin(r.token) }
    catch (e2) { setErr(e2.message) } finally { setBusy(false) }
  }
  return (
    <div className="flex min-h-screen items-center justify-center bg-[radial-gradient(ellipse_at_top,rgba(34,197,94,0.08),transparent_60%)] p-4">
      <form onSubmit={submit} className="card w-full max-w-sm p-7 animate-fadein">
        <img src="/favicon.svg" className="mb-5 h-10 w-10" alt="" />
        <h1 className="text-xl font-semibold">Vinted Sniper</h1>
        <p className="mb-6 mt-1 text-sm text-zinc-500">Dashboard privé — accès réservé au propriétaire.</p>
        <label className="label" htmlFor="pw">Mot de passe</label>
        <input id="pw" type="password" autoFocus autoComplete="current-password" className="input" value={password} onChange={(e) => setPassword(e.target.value)} />
        {err && <p className="mt-3 text-sm text-red-400">{err}</p>}
        <button className="btn-primary mt-5 w-full" disabled={busy || !password}>{busy ? 'Connexion…' : 'Se connecter'}</button>
      </form>
    </div>
  )
}
