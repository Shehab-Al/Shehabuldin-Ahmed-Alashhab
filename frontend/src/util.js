const MON = { en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], bm: ['Jan', 'Feb', 'Mac', 'Apr', 'Mei', 'Jun', 'Jul', 'Ogo', 'Sep', 'Okt', 'Nov', 'Dis'] }
const p2 = (n) => String(n).padStart(2, '0')
export const fmtDate = (iso, lang = 'en', year = false) => { if (!iso) return '—'; const d = new Date(iso); return `${p2(d.getDate())} ${MON[lang][d.getMonth()]}${year ? ' ' + d.getFullYear() : ''}` }
export const fmtDateTime = (iso, lang = 'en') => { if (!iso) return '—'; const d = new Date(iso); return `${fmtDate(iso, lang, true)}, ${p2(d.getHours())}:${p2(d.getMinutes())}` }
export const fmtTime = (iso) => { const d = new Date(iso); return `${p2(d.getHours())}:${p2(d.getMinutes())}` }
export const daysUntil = (iso) => Math.ceil((new Date(iso).setHours(0, 0, 0, 0) - new Date().setHours(0, 0, 0, 0)) / 86400000)
export const timeAgo = (iso, t) => {
  const s = (Date.now() - new Date(iso)) / 1000
  if (s < 60) return t('just now')
  if (s < 3600) return t('{n} min ago', { n: Math.floor(s / 60) })
  if (s < 86400) return t('{n} h ago', { n: Math.floor(s / 3600) })
  return t('{n} d ago', { n: Math.floor(s / 86400) })
}
export const initials = (name = '') => name.replace(/^(Dr\.|Encik|Puan)\s+/i, '').split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase()
// Minimal pure-JS SHA-256 (fallback when crypto.subtle is unavailable, e.g. non-secure embedding contexts)
function sha256js(bytes) {
  const K = [0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]
  const H = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]
  const l = bytes.length, n = ((l + 9 + 63) >> 6) << 6, m = new Uint8Array(n); m.set(bytes); m[l] = 0x80
  const dv = new DataView(m.buffer); dv.setUint32(n - 4, l * 8); dv.setUint32(n - 8, Math.floor(l / 0x20000000))
  const w = new Uint32Array(64), r = (x, k) => (x >>> k) | (x << (32 - k))
  for (let o = 0; o < n; o += 64) {
    for (let i = 0; i < 16; i++) w[i] = dv.getUint32(o + i * 4)
    for (let i = 16; i < 64; i++) { const s0 = r(w[i-15],7) ^ r(w[i-15],18) ^ (w[i-15] >>> 3), s1 = r(w[i-2],17) ^ r(w[i-2],19) ^ (w[i-2] >>> 10); w[i] = (w[i-16] + s0 + w[i-7] + s1) | 0 }
    let [a, b, c, d, e, f, g, h] = H
    for (let i = 0; i < 64; i++) {
      const t1 = (h + (r(e,6) ^ r(e,11) ^ r(e,25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) | 0
      const t2 = ((r(a,2) ^ r(a,13) ^ r(a,22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0
      h = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0
    }
    H[0]=(H[0]+a)|0; H[1]=(H[1]+b)|0; H[2]=(H[2]+c)|0; H[3]=(H[3]+d)|0; H[4]=(H[4]+e)|0; H[5]=(H[5]+f)|0; H[6]=(H[6]+g)|0; H[7]=(H[7]+h)|0
  }
  return H.map((x) => (x >>> 0).toString(16).padStart(8, '0')).join('')
}
export async function hashPassword(pw) {
  const bytes = new TextEncoder().encode('aicms:' + pw)
  try { if (crypto?.subtle) { const buf = await crypto.subtle.digest('SHA-256', bytes); return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('') } } catch { /* fall through */ }
  return sha256js(bytes)
}
export const statusClass = (s) => ({ New: 'b-new', Open: 'b-open', Assigned: 'b-assigned', 'In Progress': 'b-progress', 'Pending Member': 'b-pending', Resolved: 'b-resolved', Closed: 'b-closed', Cancelled: 'b-cancelled', Waiting: 'b-pending', Active: 'b-active', Inactive: 'b-inactive', Answered: 'b-resolved', Escalated: 'b-urgent', Redirected: 'b-assigned' }[s] || 'b-new')
export const priorityClass = (p) => ({ Urgent: 'b-urgent', High: 'b-high', Normal: 'b-normal', Low: 'b-low' }[p] || 'b-normal')
// Downloads: inside a published Claude artifact use the platform `downloads` capability; otherwise a normal <a download>
export const isHosted = () => typeof window !== 'undefined' && !!window.claude?.use
export async function downloadFile(name, content, type = 'text/csv') {
  if (isHosted()) {
    try {
      const dl = await window.claude.use('downloads')
      if (dl) { await dl.save({ filename: name, data: content }); return true }
    } catch (e) { if (e?.code === 'declined') return false }
  }
  const blob = new Blob([content], { type }); const a = document.createElement('a')
  a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000)
  return true
}
export const toCSV = (rows) => { if (!rows.length) return ''; const keys = Object.keys(rows[0]); const esc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`; return [keys.join(','), ...rows.map((r) => keys.map((k) => esc(r[k])).join(','))].join('\n') }

// Storage that never throws (some embedded / privacy contexts block Web Storage) — falls back to memory
const mem = { local: new Map(), session: new Map() }
const wrap = (kind) => ({
  getItem(k) { try { return (kind === 'local' ? localStorage : sessionStorage).getItem(k) } catch { return mem[kind].has(k) ? mem[kind].get(k) : null } },
  setItem(k, v) { try { (kind === 'local' ? localStorage : sessionStorage).setItem(k, v) } catch { mem[kind].set(k, String(v)) } },
  removeItem(k) { try { (kind === 'local' ? localStorage : sessionStorage).removeItem(k) } catch { mem[kind].delete(k) } },
})
export const lstore = wrap('local')
export const sstore = wrap('session')
