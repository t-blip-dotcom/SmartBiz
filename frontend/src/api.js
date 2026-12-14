import axios from 'axios'

export const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || '' })
const TZ = 'Africa/Nairobi'
const NO_AUTH = ['/api/auth/login/', '/api/auth/register/', '/api/auth/refresh/']

export const tokens = {
  get: () => ({ access: localStorage.getItem('sb_access'), refresh: localStorage.getItem('sb_refresh') }),
  set: (a, r) => { localStorage.setItem('sb_access', a); if (r) localStorage.setItem('sb_refresh', r) },
  clear: () => { localStorage.removeItem('sb_access'); localStorage.removeItem('sb_refresh') },
}

api.interceptors.request.use((cfg) => {
  const { access } = tokens.get()
  if (access && !cfg.url.startsWith('/api/public/') && !NO_AUTH.includes(cfg.url)) {
    cfg.headers.Authorization = `Bearer ${access}`
  }
  return cfg
})

let refreshing = null
api.interceptors.response.use(
  (r) => r,
  async (err) => {
    const orig = err.config
    const { refresh } = tokens.get()
    if (err.response?.status === 401 && refresh && !orig._retry && !NO_AUTH.includes(orig.url)) {
      orig._retry = true
      refreshing = refreshing || axios.post((import.meta.env.VITE_API_URL || '') + '/api/auth/refresh/', { refresh })
      try {
        const r = await refreshing
        tokens.set(r.data.access, r.data.refresh)
        refreshing = null
        orig.headers.Authorization = `Bearer ${r.data.access}`
        return api(orig)
      } catch (e) {
        refreshing = null
        tokens.clear()
        window.location.href = '/login'
      }
    }
    return Promise.reject(err)
  }
)
// Turn any API error into one readable sentence.
export function errMsg(e) {
  const d = e?.response?.data
  if (!d) return e?.message === 'Network Error' ? 'Cannot reach the server. Check your connection.' : (e?.message || 'Something went wrong.')
  if (typeof d === 'string') return 'The server had a problem. Please try again.'
  if (d.detail) return typeof d.detail === 'string' ? d.detail : JSON.stringify(d.detail)
  return Object.entries(d).map(([k, v]) => `${k.replace(/_/g, ' ')}: ${Array.isArray(v) ? v.join(' ') : typeof v === 'object' ? JSON.stringify(v) : v}`).join(' | ')
}

export const getList = async (url, params = {}) => {
  const r = await api.get(url, { params: { page_size: 500, ...params } })
  return r.data.results ?? r.data
}

export async function download(url, params, filename) {
  const r = await api.get(url, { params, responseType: 'blob' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(r.data)
  a.download = filename
  a.click()
  URL.revokeObjectURL(a.href)
}

// ---- formatting ----
export const money = (n) => 'KSh ' + Number(n || 0).toLocaleString('en-KE', { minimumFractionDigits: 0, maximumFractionDigits: 2 })
export const todayStr = () => new Date().toLocaleDateString('en-CA', { timeZone: TZ })
export const fmtTime = (iso) => new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: TZ })
export const fmtDate = (iso) => new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: TZ })
export const fmtDateTime = (iso) => `${fmtDate(iso)}, ${fmtTime(iso)}`
export const toIso = (date, time) => `${date}T${time}:00+03:00`          // Kenya has no daylight saving
export const addDays = (d, n) => { const x = new Date(d + 'T12:00:00'); x.setDate(x.getDate() + n); return x.toLocaleDateString('en-CA') }
export const mondayOf = (d) => { const x = new Date(d + 'T12:00:00'); const k = (x.getDay() + 6) % 7; return addDays(d, -k) }
export const monthStart = (d) => d.slice(0, 8) + '01'
export const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
