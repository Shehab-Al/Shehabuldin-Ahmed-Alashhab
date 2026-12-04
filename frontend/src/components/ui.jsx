import { useState, useRef, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { X, Search, Inbox, CheckCircle2, AlertTriangle, Info, XCircle, ChevronUp, ChevronDown } from 'lucide-react'
import { useLang } from '../i18n.jsx'
import { statusClass, priorityClass } from '../util.js'

export function PageHead({ title, sub, crumbs, actions, children }) {
  return (
    <div className="page-head">
      <div>
        {crumbs && <div className="crumbs">{crumbs.map((c, i) => <span key={i}>{i > 0 && '› '}{c.to ? <Link to={c.to}>{c.label}</Link> : c.label}</span>)}</div>}
        <div className="row" style={{ gap: 14 }}><h1>{title}</h1>{sub && <span className="sub">{sub}</span>}{children}</div>
      </div>
      {actions && <div className="actions">{actions}</div>}
    </div>
  )
}

export const Card = ({ title, right, children, pad = true, className = '', ...p }) => (
  <section className={`card ${className}`} {...p}>
    {title && <div className="card-head"><h3>{title}</h3>{right && <div className="right">{right}</div>}</div>}
    {pad ? <div className="card-pad">{children}</div> : children}
  </section>
)

export function Status({ s }) { const { t } = useLang(); return <span className={`badge ${statusClass(s)}`}>{t(s)}</span> }
export function Priority({ p }) { const { t } = useLang(); return <span className={`badge ${priorityClass(p)}`}>{t(p)}</span> }
export function Conf({ v }) { const { t } = useLang(); if (v == null || v === 0) return <span className="badge b-closed">{t('n/a')}</span>; return <span className={`badge b-conf ${v < 0.6 ? 'low' : ''}`}>{t('Confidence')} {v.toFixed(2)}</span> }

export function Field({ label, req, error, hint, children, className = '', htmlFor }) {
  return (
    <div className={`field ${className}`}>
      {label && <label className="label" htmlFor={htmlFor}>{label}{req && <span className="req"> *</span>}</label>}
      {children}
      {error ? <span className="err-msg" role="alert">{error}</span> : hint ? <span className="hint">{hint}</span> : null}
    </div>
  )
}

export function SearchBox({ value, onChange, placeholder, id }) {
  return <div className="search-input"><Search size={15} /><input id={id} className="input" value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} /></div>
}

export function Empty({ icon: Ic = Inbox, title, body, action }) {
  return <div className="empty"><Ic size={34} /><div className="bold" style={{ color: 'var(--ink-2)' }}>{title}</div>{body && <div className="small mt-s">{body}</div>}{action && <div className="mt">{action}</div>}</div>
}

export function Modal({ title, onClose, children, footer, width = 520 }) {
  useEffect(() => { const k = (e) => e.key === 'Escape' && onClose(); window.addEventListener('keydown', k); return () => window.removeEventListener('keydown', k) }, [onClose])
  return (
    <div className="modal-back" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="card modal" style={{ maxWidth: width }} role="dialog" aria-modal="true" aria-label={title}>
        <div className="card-head"><h3>{title}</h3><button className="link-btn right" style={{ color: 'var(--muted)' }} onClick={onClose} aria-label="Close"><X size={18} /></button></div>
        <div className="card-pad">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  )
}

export function Toasts({ items, onClose }) {
  const icons = { ok: CheckCircle2, err: XCircle, warn: AlertTriangle, info: Info }
  return (
    <div className="toasts" aria-live="polite">
      {items.map((t) => { const Ic = icons[t.kind] || Info; return (
        <div key={t.id} className={`toast ${t.kind}`} role="status">
          <Ic size={18} style={{ flex: 'none', color: { ok: 'var(--green)', err: 'var(--red)', warn: '#c58a00', info: 'var(--blue)' }[t.kind] }} />
          <div style={{ flex: 1 }}><div className="ttl">{t.title}</div>{t.body && <div className="small muted">{t.body}</div>}</div>
          <button className="link-btn" style={{ color: 'var(--muted)' }} onClick={() => onClose(t.id)} aria-label="Dismiss"><X size={14} /></button>
        </div>) })}
    </div>
  )
}

export function Stat({ value, label, icon: Ic, delta, deltaColor, onClick, tone = 'blue', small }) {
  return (
    <div className={`card stat tone-${tone} ${small ? 'small' : ''} ${onClick ? 'clickable' : ''}`} onClick={onClick} role={onClick ? 'button' : undefined} tabIndex={onClick ? 0 : undefined} onKeyDown={onClick ? (e) => e.key === 'Enter' && onClick() : undefined}>
      {Ic && <div className="ic"><Ic size={small ? 16 : 19} /></div>}
      <div style={{ minWidth: 0 }}><div className="num">{value}</div><div className="lbl">{label}</div>{delta && <div className="delta" style={{ color: deltaColor || 'var(--muted)' }}>{delta}</div>}</div>
    </div>
  )
}

export function Meter({ value }) {
  const pct = Math.round(value * 100); const color = value >= 0.8 ? 'var(--green)' : value >= 0.6 ? '#d99a00' : 'var(--red)'
  return <div className="row" style={{ gap: 8, flexWrap: 'nowrap' }}><div className="bar" style={{ flex: 1 }}><span style={{ width: `${pct}%`, background: color }} /></div><span className="tiny bold" style={{ width: 34, textAlign: 'right' }}>{pct}%</span></div>
}

/** Multi-series line chart with hover crosshair */
export function LineChart({ labels, series, height = 220 }) {
  const tip = useTip(); const W = 600, H = height, pl = 28, pr = 10, pt = 14, pb = 26
  const max = Math.max(1, ...series.flatMap((s) => s.values)); const nice = Math.ceil(max / 2) * 2
  const x = (i) => pl + (i * (W - pl - pr)) / Math.max(1, labels.length - 1); const y = (v) => H - pb - (v / nice) * (H - pb - pt)
  const [hi, setHi] = useState(null)
  return (
    <div style={{ position: 'relative' }}>
      <div className="row" style={{ gap: 16, marginBottom: 6 }}>{series.map((s) => <span key={s.name} className="row small" style={{ gap: 6 }}><span style={{ width: 14, height: 3, borderRadius: 2, background: s.color }} />{s.name}</span>)}</div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={series.map((s) => s.name).join(', ')} onMouseLeave={() => { setHi(null); tip.hide() }}>
        {[0, nice / 2, nice].map((v) => <g key={v}><line x1={pl} x2={W - pr} y1={y(v)} y2={y(v)} stroke="#eef0f3" /><text x={pl - 6} y={y(v) + 3} fontSize="10" fill="#9aa1ad" textAnchor="end">{v}</text></g>)}
        {labels.map((l, i) => (i % Math.ceil(labels.length / 8) === 0 || i === labels.length - 1) && <text key={i} x={x(i)} y={H - 7} fontSize="10.5" fill="#6b7280" textAnchor="middle">{l}</text>)}
        {hi !== null && <line x1={x(hi)} x2={x(hi)} y1={pt} y2={H - pb} stroke="#c7ccd6" strokeDasharray="3 3" />}
        {series.map((s) => <g key={s.name}>
          <path d={`M${s.values.map((v, i) => `${x(i)},${y(v)}`).join(' L')} L${x(s.values.length - 1)},${H - pb} L${x(0)},${H - pb} Z`} fill={s.color} opacity=".07" />
          <polyline fill="none" stroke={s.color} strokeWidth="2.2" strokeLinejoin="round" strokeLinecap="round" points={s.values.map((v, i) => `${x(i)},${y(v)}`).join(' ')} />
          {s.values.map((v, i) => <circle key={i} cx={x(i)} cy={y(v)} r={hi === i ? 4.5 : 3} fill="#fff" stroke={s.color} strokeWidth="2" />)}
        </g>)}
        {labels.map((l, i) => <rect key={i} x={x(i) - (W - pl - pr) / labels.length / 2} y={pt} width={(W - pl - pr) / labels.length} height={H - pb - pt} fill="transparent"
          onMouseMove={(e) => { setHi(i); tip.show(e, `${l} — ${series.map((s) => `${s.name}: ${s.values[i]}`).join(' · ')}`) }} />)}
      </svg>
      {tip.el}
    </div>
  )
}

/** Sortable table: columns = [{key, label, render?, sort?: fn|false, className}] */
export function DataTable({ columns, rows, onRow, selected, empty, pageSize = 8, testId }) {
  const { t } = useLang()
  const [sort, setSort] = useState(null)
  const [page, setPage] = useState(0)
  useEffect(() => setPage(0), [rows.length])
  let data = rows
  if (sort) { const col = columns.find((c) => c.key === sort.key); const get = typeof col.sort === 'function' ? col.sort : (r) => r[col.key]; data = [...rows].sort((a, b) => { const x = get(a), y = get(b); return (x > y ? 1 : x < y ? -1 : 0) * sort.dir }) }
  const pages = Math.max(1, Math.ceil(data.length / pageSize))
  const shown = data.slice(page * pageSize, page * pageSize + pageSize)
  return (
    <div className="card" data-testid={testId}>
      <div className="table-wrap">
        <table className="table">
          <thead><tr>{columns.map((c) => <th key={c.key} className={c.className}>
            {c.sort === false ? t(c.label) : <button className="th-sort" onClick={() => setSort((s) => ({ key: c.key, dir: s?.key === c.key ? -s.dir : 1 }))}>{t(c.label)}{sort?.key === c.key && (sort.dir > 0 ? <ChevronUp size={12} /> : <ChevronDown size={12} />)}</button>}
          </th>)}</tr></thead>
          <tbody>
            {shown.map((r, i) => <tr key={r.id || i} className={`${onRow ? 'click' : ''} ${selected && selected === r.id ? 'sel' : ''}`} onClick={onRow ? () => onRow(r) : undefined} tabIndex={onRow ? 0 : undefined} onKeyDown={onRow ? (e) => e.key === 'Enter' && onRow(r) : undefined}>
              {columns.map((c) => <td key={c.key} className={c.className}>{c.render ? c.render(r) : r[c.key]}</td>)}
            </tr>)}
          </tbody>
        </table>
        {!rows.length && (empty || <Empty title={t('No records found')} body={t('Try changing the search or filters.')} />)}
      </div>
      {rows.length > pageSize && <div className="table-foot">
        <span>{t('Showing {a}–{b} of {n}', { a: page * pageSize + 1, b: Math.min(rows.length, (page + 1) * pageSize), n: rows.length })}</span>
        <div className="row"><button className="btn btn-ghost btn-sm" disabled={page === 0} onClick={() => setPage(page - 1)}>{t('Previous')}</button><button className="btn btn-ghost btn-sm" disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>{t('Next')}</button></div>
      </div>}
    </div>
  )
}

export function FileDrop({ value, onChange, label }) {
  const { t } = useLang(); const ref = useRef(); const [over, setOver] = useState(false)
  const pick = (f) => { if (!f) return; if (f.size > 5 * 1024 * 1024) { alertSize(); return } if (!/\.(pdf|jpe?g|png)$/i.test(f.name)) { onChange({ error: t('Only PDF, JPG or PNG files are accepted.') }); return } onChange({ name: f.name, size: f.size, type: f.type, file: f }) }
  const alertSize = () => onChange({ error: t('File is larger than 5 MB.') })
  return (
    <div>
      <div className={`drop ${over ? 'over' : ''}`} role="button" tabIndex={0} onClick={() => ref.current.click()} onKeyDown={(e) => e.key === 'Enter' && ref.current.click()}
        onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); setOver(false); pick(e.dataTransfer.files[0]) }}>
        {value?.name ? <span>📎 <b>{value.name}</b> · {(value.size / 1024).toFixed(0)} KB · <button type="button" className="link-btn danger" onClick={(e) => { e.stopPropagation(); onChange(null) }}>{t('Remove')}</button></span>
          : <span>⬆ {label || t('Drag a file here or click to upload')}<div className="tiny mt-s">{t('PDF, JPG or PNG · max 5 MB')}</div></span>}
      </div>
      {value?.error && <span className="err-msg">{value.error}</span>}
      <input ref={ref} type="file" hidden accept=".pdf,.jpg,.jpeg,.png" onChange={(e) => pick(e.target.files[0])} />
    </div>
  )
}

export function ConfirmButton({ children, onConfirm, className, confirmText }) {
  const { t } = useLang(); const [ask, setAsk] = useState(false)
  return <>
    <button className={className} onClick={() => setAsk(true)}>{children}</button>
    {ask && <Modal title={t('Please confirm')} onClose={() => setAsk(false)} footer={<><button className="btn btn-ghost" onClick={() => setAsk(false)}>{t('Cancel')}</button><button className="btn btn-danger" onClick={() => { setAsk(false); onConfirm() }}>{t('Confirm')}</button></>}>
      <p style={{ margin: 0 }}>{confirmText || t('Are you sure?')}</p></Modal>}
  </>
}

// Lightweight tooltip for charts
export function useTip() {
  const [tip, setTip] = useState(null)
  const el = tip && <div className="viz-tip" style={{ left: tip.x + 12, top: tip.y - 30 }}>{tip.text}</div>
  return { el, show: (e, text) => setTip({ x: e.clientX, y: e.clientY, text }), hide: () => setTip(null) }
}

export function BarChart({ data, height = 190, color = 'var(--s1)', unit = '' }) {
  const tip = useTip(); const max = Math.max(...data.map((d) => d.v), 1); const W = 560, H = height, pb = 24, pt = 14
  const bw = Math.min(36, (W / data.length) * 0.5); const step = W / data.length
  const ticks = [0, Math.round(max / 2), max]
  return (
    <div style={{ position: 'relative' }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Bar chart">
        {ticks.map((tk) => { const y = H - pb - (tk / max) * (H - pb - pt); return <g key={tk}><line x1="0" x2={W} y1={y} y2={y} stroke="#eef0f3" /><text x="0" y={y - 3} fontSize="10" fill="#9aa1ad">{tk}</text></g> })}
        {data.map((d, i) => { const h = (d.v / max) * (H - pb - pt); const x = i * step + step / 2 - bw / 2; return (
          <g key={d.k} onMouseMove={(e) => tip.show(e, `${d.k}: ${d.v}${unit}`)} onMouseLeave={tip.hide}>
            <rect x={i * step} y={pt} width={step} height={H - pb - pt} fill="transparent" />
            <path d={`M${x},${H - pb} V${H - pb - h + 4} Q${x},${H - pb - h} ${x + 4},${H - pb - h} H${x + bw - 4} Q${x + bw},${H - pb - h} ${x + bw},${H - pb - h + 4} V${H - pb} Z`} fill={d.highlight ? 'var(--navy)' : color} />
            <text x={i * step + step / 2} y={H - 6} fontSize="11" fill="#6b7280" textAnchor="middle">{d.k}</text>
          </g>) })}
      </svg>
      {tip.el}
    </div>
  )
}

export function Donut({ data, size = 170 }) {
  const tip = useTip(); const total = data.reduce((s, d) => s + d.v, 0) || 1; const r = 62, c = 2 * Math.PI * r
  let acc = 0
  return (
    <div className="row" style={{ gap: 26, alignItems: 'center', flexWrap: 'nowrap' }}>
      <svg viewBox="0 0 170 170" width={size} height={size} role="img" aria-label="Category breakdown" style={{ flex: 'none' }}>
        <g transform="rotate(-90 85 85)">
          {data.map((d) => { const len = (d.v / total) * c; const gap = data.length > 1 ? 2 : 0; const el = <circle key={d.k} cx="85" cy="85" r={r} fill="none" stroke={d.color} strokeWidth="26" strokeDasharray={`${Math.max(0, len - gap)} ${c}`} strokeDashoffset={-acc} onMouseMove={(e) => tip.show(e, `${d.k}: ${d.v} (${Math.round((d.v / total) * 100)}%)`)} onMouseLeave={tip.hide} />; acc += len; return el })}
        </g>
        <text x="85" y="82" textAnchor="middle" fontSize="24" fontWeight="700" fill="#1b2a4a">{total}</text>
        <text x="85" y="100" textAnchor="middle" fontSize="10.5" fill="#6b7280">total</text>
      </svg>
      <div className="legend">{data.map((d) => <div key={d.k} className="row" style={{ gap: 8, flexWrap: 'nowrap' }}><span className="sw" style={{ background: d.color }} /><span>{d.k}</span><span className="muted">({Math.round((d.v / total) * 100)}%)</span></div>)}</div>
      {tip.el}
    </div>
  )
}
