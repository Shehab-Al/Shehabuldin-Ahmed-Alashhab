// AI-CMS client data layer — talks to the Flask REST API (backend/aicms/app.py).
// Keeps a role-scoped snapshot (GET /api/bootstrap) that is refreshed after every change and polled every 5 s for live updates.
import { createContext, useContext, useEffect, useRef, useState, useCallback, useMemo } from 'react'
import { sstore } from './util.js'

export const COMPLAINT_FLOW = {
  New: ['Assigned'], Assigned: ['In Progress', 'Pending Member'], 'In Progress': ['Pending Member', 'Resolved'],
  'Pending Member': ['In Progress'], Resolved: ['Closed', 'In Progress'], Closed: [], Cancelled: [],
}
export const COMPLAINT_STATES = ['New', 'Assigned', 'In Progress', 'Pending Member', 'Resolved', 'Closed']
export const INSURANCE_FLOW = { New: ['In Progress', 'Pending Member'], 'In Progress': ['Pending Member', 'Resolved'], 'Pending Member': ['In Progress'], Resolved: ['Closed'], Closed: [] }
export const INSURANCE_STATES = ['New', 'In Progress', 'Pending Member', 'Resolved', 'Closed']

const API = (import.meta.env.VITE_API_URL || '') + '/api'
const TOKEN = 'aicms.token'
const EMPTY = { users: [], complaints: [], insurance: [], policies: [], categories: [], kb: [], templates: [], sessions: [], notifications: [], audit: [], outbox: [], study: [], modelVersions: [], staffList: [], settings: {} }

export class ApiError extends Error { constructor(msg, status, data) { super(msg); this.status = status; this.data = data } }

export async function api(path, { method = 'GET', body, token = sstore.getItem(TOKEN), form } = {}) {
  let res
  try {
    res = await fetch(API + path, {
      method, headers: { ...(token ? { Authorization: 'Bearer ' + token } : {}), ...(form ? {} : body !== undefined ? { 'Content-Type': 'application/json' } : {}) },
      body: form || (body !== undefined ? JSON.stringify(body) : undefined),
    })
  } catch { throw new ApiError('Cannot reach the server. Check your connection.', 0) }
  const ct = res.headers.get('content-type') || ''
  const data = ct.includes('json') ? await res.json() : await res.text()
  if (!res.ok) throw new ApiError((data && data.error) || `Request failed (${res.status})`, res.status, data)
  return data
}

const Ctx = createContext(null)

export function StoreProvider({ children }) {
  const [db, setDb] = useState(EMPTY)
  const [token, setToken] = useState(() => sstore.getItem(TOKEN))
  const [loading, setLoading] = useState(!!sstore.getItem(TOKEN))
  const [online, setOnline] = useState(true)
  const [toasts, setToasts] = useState([])
  const tokenRef = useRef(token); tokenRef.current = token

  const toast = useCallback((title, body = '', kind = 'ok', ms = 4200) => {
    const id = Math.random().toString(36).slice(2)
    setToasts((t) => [...t, { id, title, body, kind }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), ms)
  }, [])
  const dismissToast = (id) => setToasts((t) => t.filter((x) => x.id !== id))

  const refresh = useCallback(async () => {
    if (!tokenRef.current) return
    try {
      const d = await api('/bootstrap', { token: tokenRef.current })
      setDb({ ...EMPTY, ...d }); setOnline(true)
    } catch (e) {
      if (e.status === 401) { sstore.removeItem(TOKEN); setToken(null); setDb(EMPTY) } else if (e.status === 0) setOnline(false)
    } finally { setLoading(false) }
  }, [])

  useEffect(() => { if (token) { setLoading(true); refresh() } }, [token, refresh])
  // live updates: poll every 5 s while visible, and on focus
  useEffect(() => {
    if (!token) return
    const tick = () => document.visibilityState === 'visible' && refresh()
    const id = setInterval(tick, 5000)
    window.addEventListener('focus', tick)
    return () => { clearInterval(id); window.removeEventListener('focus', tick) }
  }, [token, refresh])

  const user = token ? db.me || null : null
  const call = async (path, opts) => { const r = await api(path, { ...opts, token: tokenRef.current }); await refresh(); return r }
  const wrap = async (fn) => { try { const r = await fn(); return { ok: true, ...(r && typeof r === 'object' && !Array.isArray(r) ? r : {}), data: r } } catch (e) { return { ok: false, error: e.message, status: e.status } } }
  const startSession = (s) => { sstore.setItem(TOKEN, s.token); tokenRef.current = s.token; setDb((d) => ({ ...d, me: s.user })); setToken(s.token) }

  const uploadFile = async (file) => {
    if (!file) return null
    const fd = new FormData(); fd.append('file', file)
    return api('/uploads', { method: 'POST', form: fd, token: tokenRef.current })
  }

  const apiObj = {
    db, user, loading, online, toasts, toast, dismissToast, refresh, token,
    fileUrl: (a) => (a?.url ? `${API.replace(/\/api$/, '')}${a.url}?t=${encodeURIComponent(tokenRef.current || '')}` : null),

    // ---------- Auth ----------
    async login(email, password) {
      try {
        const r = await api('/auth/login', { method: 'POST', body: { email, password }, token: null })
        if (r.otpRequired) { sstore.setItem('aicms.otp', JSON.stringify(r)); return { ok: true, needsOtp: true, otp: r.demoCode, user: { email: r.email } } }
        startSession(r); return { ok: true, user: r.user }
      } catch (e) { return { ok: false, error: e.message } }
    },
    async verifyOtp(code) {
      const ch = JSON.parse(sstore.getItem('aicms.otp') || 'null')
      if (!ch) return { ok: false, error: 'Code expired. Please request a new code.' }
      try { const r = await api('/auth/verify-otp', { method: 'POST', body: { challenge: ch.challenge, code }, token: null }); sstore.removeItem('aicms.otp'); startSession(r); return { ok: true, user: r.user } }
      catch (e) { return { ok: false, error: e.message } }
    },
    async resendOtp() {
      const ch = JSON.parse(sstore.getItem('aicms.otp') || 'null'); if (!ch) return null
      try { const r = await api('/auth/resend-otp', { method: 'POST', body: { challenge: ch.challenge }, token: null }); return r.demoCode || '' } catch { return null }
    },
    startSession,
    logout() { sstore.removeItem(TOKEN); sstore.removeItem('aicms.chatSession'); tokenRef.current = null; setToken(null); setDb(EMPTY) },
    register: (f) => wrap(() => api('/auth/register', { method: 'POST', body: f, token: null })),
    resetPassword: (email) => wrap(() => api('/auth/forgot', { method: 'POST', body: { email }, token: null })),
    changePassword: (current, next) => wrap(() => call('/auth/change-password', { method: 'POST', body: { current, next } })),
    updateProfile: (patch) => wrap(() => call('/me', { method: 'PATCH', body: patch })),

    // ---------- Complaints ----------
    uploadFile,
    classify: (subject, description) => api('/classify', { method: 'POST', body: { subject, description }, token: tokenRef.current }),
    async submitComplaint({ subject, description, lang, file }) {
      const att = file ? await uploadFile(file) : null
      return call('/complaints', { method: 'POST', body: { subject, description, lang, attachmentId: att?.id } })
    },
    memberReply: (id, text) => wrap(() => call(`/complaints/${id}/reply`, { method: 'POST', body: { text } })),
    giveFeedback: (id, rating, comment) => wrap(() => call(`/complaints/${id}/feedback`, { method: 'POST', body: { rating, comment } })),
    updateComplaint: (id, patch) => wrap(() => call(`/complaints/${id}`, { method: 'PATCH', body: patch })),

    // ---------- Insurance ----------
    async submitInsurance(form) {
      const att = form.file ? await uploadFile(form.file) : null
      const { file, ...rest } = form
      return call('/insurance', { method: 'POST', body: { ...rest, attachmentId: att?.id } })
    },
    async updateInsurance(id, patch) {
      return wrap(async () => { const att = patch.file ? await uploadFile(patch.file) : null; const { file, ...rest } = patch; return call(`/insurance/${id}`, { method: 'PATCH', body: { ...rest, attachmentId: att?.id } }) })
    },

    // ---------- Chat ----------
    chat: (sessionId, message) => call('/chat', { method: 'POST', body: { sessionId, message } }),
    escalate: (sid, reason) => wrap(() => call(`/chat/${sid}/escalate`, { method: 'POST', body: { reason } })),
    staffChat: (sid, text, { close } = {}) => wrap(() => call(`/chat/${sid}/staff`, { method: 'POST', body: { text, close } })),
    recognise: (text) => api('/chat/recognise', { method: 'POST', body: { text }, token: tokenRef.current }),

    // ---------- Notifications ----------
    markRead: (id) => call(`/notifications/${id}/read`, { method: 'POST' }).catch(() => {}),
    markAllRead: () => call('/notifications/read-all', { method: 'POST' }).catch(() => {}),

    // ---------- Admin ----------
    saveCategory: (c) => wrap(() => call(c.id ? `/admin/categories/${c.id}` : '/admin/categories', { method: c.id ? 'PUT' : 'POST', body: c })),
    deleteCategory: (id) => wrap(() => call(`/admin/categories/${id}`, { method: 'DELETE' })),
    saveArticle: (a) => wrap(() => call(a.id ? `/admin/kb/${a.id}` : '/admin/kb', { method: a.id ? 'PUT' : 'POST', body: a })),
    deleteArticle: (id) => wrap(() => call(`/admin/kb/${id}`, { method: 'DELETE' })),
    saveUser: (u) => wrap(() => call(u.id ? `/admin/users/${u.id}` : '/admin/users', { method: u.id ? 'PUT' : 'POST', body: u })),
    resetUserPassword: (id) => wrap(() => call(`/admin/users/${id}/reset-password`, { method: 'POST' })),
    saveTemplate: (t) => wrap(() => call(`/admin/templates/${t.id}`, { method: 'PUT', body: t })),
    setSetting: (k, v) => wrap(() => call('/admin/settings', { method: 'PUT', body: { [k]: v } })),
    aiMetrics: () => api('/admin/ai/metrics', { token: tokenRef.current }),
    retrain: () => call('/admin/ai/retrain', { method: 'POST' }),
    exportCsv: async (kind) => {
      const res = await fetch(`${API}/admin/export/${kind}.csv`, { headers: { Authorization: 'Bearer ' + tokenRef.current } })
      if (!res.ok) throw new ApiError('Export failed', res.status); return res.text()
    },
    resetDemo: () => wrap(() => call('/admin/reset-demo', { method: 'POST' })),
    startEmpty: () => wrap(() => call('/admin/start-empty', { method: 'POST' })),

    // ---------- Usability study ----------
    startStudy: async (profile, code) => { const r = await api('/study/start', { method: 'POST', body: { profile, code }, token: null }); startSession(r); return r },
    finishStudy: (id, payload) => api(`/study/${id}/finish`, { method: 'POST', body: payload, token: null }),
    deleteStudy: (id) => wrap(() => call(`/study/${id}`, { method: 'DELETE' })),
  }
  const value = useMemo(() => apiObj, [db, token, loading, online, toasts]) // eslint-disable-line
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export const useStore = () => useContext(Ctx)
