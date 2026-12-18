// Client API : jeton stocké en sessionStorage (fermé avec l'onglet) + cookie httpOnly côté serveur.
const KEY = 'vsb_token'
export const getToken = () => sessionStorage.getItem(KEY)
export const setToken = (t) => (t ? sessionStorage.setItem(KEY, t) : sessionStorage.removeItem(KEY))

export class ApiError extends Error {
  constructor(status, message) { super(message); this.status = status }
}

export async function api(path, { method = 'GET', body, raw, form } = {}) {
  const headers = {}
  const t = getToken()
  if (t) headers.Authorization = `Bearer ${t}`
  let payload
  if (form) payload = form
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }
  const res = await fetch(`/api${path}`, { method, headers, body: payload, credentials: 'same-origin' })
  if (res.status === 401 && !path.startsWith('/auth')) {
    setToken(null)
    window.dispatchEvent(new Event('vsb-logout'))
  }
  if (!res.ok) {
    let msg = res.statusText
    try {
      const j = await res.json()
      msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail)
    } catch { /* ignore */ }
    throw new ApiError(res.status, msg)
  }
  return raw ? res : res.json()
}

export async function download(path, filename) {
  const res = await api(path, { raw: true })
  const blob = await res.blob()
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  a.click()
  URL.revokeObjectURL(a.href)
}

export const qs = (o) => {
  const p = new URLSearchParams()
  Object.entries(o).forEach(([k, v]) => { if (v !== '' && v !== null && v !== undefined && v !== false) p.set(k, v) })
  const s = p.toString()
  return s ? `?${s}` : ''
}

export const CATS = {
  nike_running: { label: 'Nike Running', short: 'Running', emoji: '👟', path: '/nike-running' },
  nike_tech: { label: 'Nike Tech Fleece', short: 'Tech', emoji: '🧥', path: '/nike-tech' },
  essentials: { label: 'Fear of God Essentials', short: 'Essentials', emoji: '🖤', path: '/essentials' },
}
export const CONDITIONS = {
  new_with_tags: 'Neuf avec étiquette', new_without_tags: 'Neuf sans étiquette', very_good: 'Très bon état',
  good: 'Bon état', satisfactory: 'Satisfaisant',
}
export const euro = (v) => (v === null || v === undefined ? '—' : `${Number(v).toLocaleString('fr-FR', { maximumFractionDigits: 2 })} €`)
export const fmtDate = (s) => (s ? new Date(s + (s.endsWith('Z') || s.includes('+') ? '' : 'Z')).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' }) : '—')
