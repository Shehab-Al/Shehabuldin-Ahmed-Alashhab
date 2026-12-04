import { useState, useMemo, useEffect } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { FilePlus2, ShieldCheck, Bot, Check, Sparkles, AlertTriangle, Clock, Bell, CheckCheck, MessageSquare, Info, Car, HeartPulse, Users2, Home, BadgePercent, ArrowRight, Paperclip, CalendarClock } from 'lucide-react'
import { useStore, COMPLAINT_STATES } from '../store.jsx'
import { useLang } from '../i18n.jsx'
import { PageHead, Card, Status, Priority, Conf, Field, SearchBox, DataTable, FileDrop, Empty } from '../components/ui.jsx'
import ChatWidget from '../components/ChatWidget.jsx'
import { CONFIDENCE_THRESHOLD, isOverdue } from '../constants.js'
import { fmtDate, fmtDateTime, daysUntil, timeAgo } from '../util.js'

const firstName = (u) => u.name.split(' ')[0]

export function MemberDashboard() {
  const { db, user } = useStore(); const { t, lang } = useLang(); const nav = useNavigate()
  const active = db.complaints.filter((c) => c.memberId === user.id && !['Closed', 'Cancelled'].includes(c.status))
  const ins = db.insurance.filter((c) => c.memberId === user.id && !['Closed', 'Resolved'].includes(c.status))
  const soon = db.policies.filter((p) => p.memberId === user.id).map((p) => ({ ...p, n: daysUntil(p.renewal) })).filter((p) => p.n >= 0 && p.n <= 30).sort((a, b) => a.n - b.n)[0]
  const tickets = [...active.map((c) => ({ ...c, kind: 'c' })), ...ins.map((c) => ({ ...c, subject: `${c.product} — ${t(c.type)}`, kind: 'i' }))].sort((a, b) => new Date(b.updated) - new Date(a.updated))
  return (
    <>
      <div className="content">
        <div className="hero-band">
          <div style={{ position: 'relative', zIndex: 1 }}><h1>{t('Welcome back, {name}', { name: firstName(user) })}</h1><p>{fmtDate(new Date().toISOString(), lang, true)} · {t('Member')} {user.memberNo}</p></div>
          <div className="hb-stats">
            <div><b>{active.length}</b><span>{t('open complaints')}</span></div>
            <div><b>{ins.length}</b><span>{t('insurance requests')}</span></div>
            <div><b>{db.notifications.filter((n) => !n.read).length}</b><span>{t('unread updates')}</span></div>
          </div>
        </div>
        {soon && <div className="alert warn" style={{ marginBottom: 20 }}><AlertTriangle size={16} style={{ flex: 'none', marginTop: 1 }} /><span><b>{t('Reminder:')}</b> {t('your Etiqa {p} policy renews in {n} days', { p: t(soon.product), n: soon.n })} — <Link to="/member/insurance">{t('view renewal details')}</Link></span></div>}
        <div className="grid g3">
          {[{ ic: FilePlus2, h: 'Submit a Complaint', p: 'Lodge a new complaint in BM/EN', b: '+ New Complaint', to: '/member/complaints/new' },
            { ic: ShieldCheck, h: 'Insurance & Renewals', p: 'Etiqa enquiries, renewals, claims', b: '+ New Enquiry', to: '/member/insurance/new' },
            { ic: Bot, h: 'Ask the Chatbot', p: 'Bilingual first-line self-service', b: 'Open Chatbot', to: '/member/chatbot' }].map((a) => (
            <div key={a.h} className="card action-card"><div className="ic"><a.ic size={19} /></div><h3>{t(a.h)}</h3><p>{t(a.p)}</p><Link to={a.to} className="btn btn-primary btn-sm">{t(a.b)}</Link></div>))}
        </div>
        <div className="row between"><h2 className="section-title">{t('Your Active Tickets')}</h2><Link to="/member/complaints" className="small">{t('View all')} →</Link></div>
        <div className="card">
          {tickets.length ? tickets.map((c) => (
            <div key={c.id} className="list-row click" onClick={() => nav(c.kind === 'c' ? `/member/complaints/${c.id}` : '/member/insurance')} role="link" tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && nav(c.kind === 'c' ? `/member/complaints/${c.id}` : '/member/insurance')}>
              <span className="bold" style={{ color: 'var(--navy)', width: 96 }}>#{c.id}</span>
              <span style={{ flex: 1, minWidth: 0 }}>{c.subject}<div className="tiny muted">{t('Updated')} {timeAgo(c.updated, t)}</div></span>
              <Status s={c.status} />
            </div>)) : <Empty title={t('No active tickets')} body={t('Everything is resolved. Need help? Ask the chatbot.')} />}
        </div>
        <div className="grid g3 mt">
          <div className="card stat"><div><div className="num">{db.complaints.filter((c) => c.memberId === user.id).length}</div><div className="lbl">{t('Complaints lodged')}</div></div></div>
          <div className="card stat"><div><div className="num">{db.policies.filter((p) => p.memberId === user.id).length}</div><div className="lbl">{t('Active Etiqa policies')}</div></div></div>
          <div className="card stat"><div><div className="num">{db.complaints.filter((c) => c.memberId === user.id && ['Resolved', 'Closed'].includes(c.status)).length}</div><div className="lbl">{t('Resolved complaints')}</div></div></div>
        </div>
      </div>
    </>
  )
}

export function ComplaintNew() {
  const { submitComplaint, classify, toast } = useStore(); const { t, lang } = useLang(); const nav = useNavigate()
  const [f, setF] = useState({ subject: '', description: '', lang, attachment: null })
  const [err, setErr] = useState({}); const [busy, setBusy] = useState(false)
  const [preview, setPreview] = useState(null)
  useEffect(() => {
    if ((f.subject + f.description).trim().length < 12) { setPreview(null); return }
    let live = true
    const id = setTimeout(() => classify(f.subject, f.description).then((r) => live && setPreview(r)).catch(() => {}), 400)
    return () => { live = false; clearTimeout(id) }
  }, [f.subject, f.description]) // eslint-disable-line
  const submit = (e) => {
    e.preventDefault(); const v = {}
    if (f.subject.trim().length < 5) v.subject = t('Please enter a short subject (min. 5 characters).')
    if (f.description.trim().length < 20) v.description = t('Please describe the issue in more detail (min. 20 characters).')
    if (f.attachment?.error) v.attachment = f.attachment.error
    setErr(v); if (Object.keys(v).length) return
    setBusy(true)
    submitComplaint({ subject: f.subject, description: f.description, lang: f.lang, file: f.attachment?.file }).then((rec) => nav(`/member/complaints/${rec.id}/submitted`)).catch((er) => { setBusy(false); toast(t('Could not submit'), t(er.message), 'err') })
  }
  return (
    <>
      <PageHead title={t('New Complaint')} />
      <div className="content split">
        <form className="card card-pad stack" onSubmit={submit} noValidate>
          <div className="row" style={{ justifyContent: 'flex-end' }}><span className="small muted">{t('Language:')}</span>
            <div className="lang-toggle light">{['bm', 'en'].map((l) => <button type="button" key={l} className={f.lang === l ? 'on' : ''} onClick={() => setF({ ...f, lang: l })}>{l.toUpperCase()}</button>)}</div></div>
          <Field label={t('Subject')} req error={err.subject} htmlFor="cs"><input id="cs" className={`input ${err.subject ? 'err' : ''}`} value={f.subject} maxLength={120} onChange={(e) => setF({ ...f, subject: e.target.value })} placeholder={f.lang === 'bm' ? 'Ringkasan ringkas aduan anda' : 'Brief summary of your complaint'} /></Field>
          <Field label={t('Description')} req error={err.description} hint={`${f.description.length}/2000`} htmlFor="cd"><textarea id="cd" className={`textarea ${err.description ? 'err' : ''}`} rows={6} maxLength={2000} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} placeholder={f.lang === 'bm' ? 'Terangkan isu secara terperinci...' : 'Describe the issue in detail...'} /></Field>
          <Field label={t('Attachment (optional)')} error={err.attachment}><FileDrop value={f.attachment} onChange={(a) => setF({ ...f, attachment: a })} /></Field>
          <div className="row"><button className="btn btn-primary btn-lg" disabled={busy}>{busy ? t('Submitting & classifying…') : t('Submit Complaint')}</button><span className="small muted">{t('A unique ticket ID is generated on submit')}</span></div>
        </form>
        <div className="stack">
          <Card title={t('How it works')}>
            <ol style={{ margin: 0, paddingLeft: 18, color: 'var(--ink-2)', fontSize: 13, lineHeight: 2 }}>
              <li>{t('You submit the complaint')}</li><li>{t('AI suggests a category')}</li><li>{t('Staff is notified & assigns it')}</li><li>{t('You track status updates')}</li></ol>
          </Card>
          <div className="ai-box" aria-live="polite" data-testid="ai-preview">
            <div className="ttl"><Sparkles size={14} />{t('AI Classifier — live preview')}</div>
            {!preview ? <p className="small muted" style={{ margin: '8px 0 0' }}>{t('Start typing — the classifier will suggest a category. If it is unavailable, your complaint is stored and flagged for manual triage — submission is never blocked.')}</p>
              : !preview.available ? <div className="alert warn mt-s small"><AlertTriangle size={15} />{t('Classifier unavailable — your complaint will be flagged for manual triage.')}</div>
              : <div className="mt-s">
                  <div className="row"><span className="bold">{t(preview.category)}</span><Conf v={preview.confidence} /></div>
                  <div className="stack mt-s" style={{ gap: 6 }}>{preview.scores.slice(0, 3).map((s) => <div key={s.category}><div className="row between tiny"><span>{t(s.category)}</span><span className="muted">{(s.p * 100).toFixed(0)}%</span></div><div className="bar"><span style={{ width: `${s.p * 100}%`, background: s.category === preview.category ? 'var(--violet)' : 'var(--muted-2)' }} /></div></div>)}</div>
                  {preview.manualTriage && <div className="tiny mt-s" style={{ color: 'var(--amber)' }}>{t('Below {th} — staff will verify the category.', { th: CONFIDENCE_THRESHOLD.toFixed(2) })}</div>}
                  <div className="tiny muted mt-s">{t('Detected language')}: {preview.lang.lang.toUpperCase()}{preview.lang.mixed ? ` (${t('mixed')})` : ''} · {preview.ms} ms</div>
                </div>}
          </div>
        </div>
      </div>
    </>
  )
}

export function ComplaintSubmitted() {
  const { id } = useParams(); const { db } = useStore(); const { t, lang } = useLang()
  const c = db.complaints.find((x) => x.id === id); if (!c) return <NotFound />
  return (
    <>
      <PageHead title={t('Complaint Submitted')} />
      <div className="content"><div className="card card-pad" style={{ padding: '32px 34px' }}>
        <div className="row" style={{ gap: 18 }}><span className="success-ic"><Check size={26} /></span><div><h2 style={{ fontSize: 18 }}>{t('Your complaint has been received')}</h2><div className="small muted">{t('Ticket created and saved. Staff have been notified.')}</div></div></div>
        <div className="kv mt" style={{ marginTop: 26 }}>
          <div><div className="k">{t('Ticket ID')}</div><div className="v big" data-testid="ticket-id">#{c.id}</div></div>
          <div><div className="k">{t('Submitted')}</div><div className="v">{fmtDateTime(c.created, lang)}</div></div>
          <div><div className="k">{t('Status')}</div><div className="v"><Status s={c.status} /></div></div>
        </div>
        <div className="mt" style={{ marginTop: 24 }}>
          <div className="label">{t('AI-suggested category')}</div>
          {c.aiAvailable === false ? <div className="alert warn mt-s"><AlertTriangle size={15} />{t('The AI classifier was unavailable. Your complaint was stored and flagged for manual triage by staff.')}</div>
            : <div className="row mt-s"><span className="badge b-ai">{t(c.aiCategory)}</span><Conf v={c.confidence} /><Priority p={c.priority} />
              {c.manualTriage && <span className="small" style={{ color: 'var(--amber)' }}>{t('Low confidence — staff will verify the category.')}</span>}</div>}
          {c.routing && <div className="small muted mt-s">{t('Routed to')}: <b>{t(c.routing)}</b></div>}
        </div>
        <div className="row" style={{ marginTop: 28 }}><Link to={`/member/complaints/${c.id}`} className="btn btn-primary btn-lg">{t('Track this complaint')}</Link><Link to="/member" className="btn btn-ghost btn-lg">{t('Back to dashboard')}</Link></div>
      </div></div>
    </>
  )
}

const RANGES = { 30: 'Last 30 days', 90: 'Last 90 days', 365: 'Last 12 months', 0: 'All time' }
export function Complaints() {
  const { db, user } = useStore(); const { t, lang } = useLang(); const nav = useNavigate()
  const [q, setQ] = useState(''); const [cat, setCat] = useState(''); const [st, setSt] = useState(''); const [range, setRange] = useState('90')
  const rows = db.complaints.filter((c) => c.memberId === user.id)
    .filter((c) => !q || (c.id + ' ' + c.subject + ' ' + c.description).toLowerCase().includes(q.toLowerCase()))
    .filter((c) => !cat || c.category === cat).filter((c) => !st || c.status === st)
    .filter((c) => range === '0' || (Date.now() - new Date(c.created)) / 86400000 <= +range)
  return (
    <>
      <PageHead title={t('My Complaints')} actions={<Link to="/member/complaints/new" className="btn btn-primary btn-sm">+ {t('New Complaint')}</Link>} />
      <div className="content">
        <div className="filters">
          <Field label={t('Search')}><SearchBox value={q} onChange={setQ} placeholder={t('Search by ticket ID or keyword')} /></Field>
          <Field label={t('Category')}><select className="select" value={cat} onChange={(e) => setCat(e.target.value)}><option value="">{t('All categories')}</option>{db.categories.map((c) => <option key={c.id} value={c.name}>{t(c.name)}</option>)}</select></Field>
          <Field label={t('Status')}><select className="select" value={st} onChange={(e) => setSt(e.target.value)}><option value="">{t('All statuses')}</option>{COMPLAINT_STATES.map((s) => <option key={s} value={s}>{t(s)}</option>)}</select></Field>
          <Field label={t('Date range')}><select className="select" value={range} onChange={(e) => setRange(e.target.value)}>{Object.entries(RANGES).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}</select></Field>
          <button className="btn btn-outline" onClick={() => { setQ(''); setCat(''); setSt(''); setRange('90') }}>{t('Clear')}</button>
        </div>
        <DataTable testId="my-complaints" onRow={(r) => nav(`/member/complaints/${r.id}`)} rows={rows} columns={[
          { key: 'id', label: 'Ticket ID', render: (r) => <span className="id">#{r.id}</span> },
          { key: 'subject', label: 'Subject' },
          { key: 'category', label: 'Category', render: (r) => t(r.category) },
          { key: 'status', label: 'Status', render: (r) => <Status s={r.status} /> },
          { key: 'updated', label: 'Updated', render: (r) => fmtDate(r.updated, lang), sort: (r) => r.updated },
        ]} />
      </div>
    </>
  )
}

export function Timeline({ item, states }) {
  const { t, lang } = useLang()
  const reached = Object.fromEntries(item.history.map((h) => [h.status, h.at]))
  const flow = states.filter((s) => s !== 'Pending Member' || reached['Pending Member'])
  const curIdx = flow.indexOf(item.status)
  return (
    <ul className="timeline">{flow.map((s, i) => {
      const cls = i < curIdx ? 'done' : i === curIdx ? (['Closed', 'Resolved'].includes(s) && i === flow.length - 1 ? 'done' : 'current done') : 'todo'
      return <li key={s} className={cls}><span className="node" /><div className="t">{t(s)}</div><div className="d">{reached[s] ? fmtDate(reached[s], lang) : '—'}</div></li>
    })}</ul>
  )
}

export function ComplaintDetail() {
  const { id } = useParams(); const { db, user, memberReply, toast, fileUrl } = useStore(); const { t, lang } = useLang()
  const [reply, setReply] = useState('')
  const c = db.complaints.find((x) => x.id === id && x.memberId === user.id); if (!c) return <NotFound />
  const msgs = c.responses.filter((r) => !r.internal)
  return (
    <>
      <PageHead title={`${t('Complaint')} #${c.id}`} crumbs={[{ label: t('My Complaints'), to: '/member/complaints' }, { label: '#' + c.id }]} />
      <div className="content split">
        <div className="card card-pad stack">
          <div><h2 style={{ fontSize: 17 }}>{c.subject}</h2><div className="row mt-s"><Status s={c.status} /><span className="badge b-assigned">{t(c.category)}</span><Priority p={c.priority} /><span className="small muted">{t('Submitted')} {fmtDateTime(c.created, lang)}</span></div></div>
          <div><div className="label">{t('Description')}</div><p style={{ margin: '6px 0 0', whiteSpace: 'pre-wrap' }}>{c.description}</p>{c.attachment && <a className="small mt-s" style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }} href={fileUrl(c.attachment)} target="_blank" rel="noreferrer"><Paperclip size={13} /> {c.attachment.name}</a>}</div>
          {['Resolved', 'Closed'].includes(c.status) && <Feedback c={c} />}
          <hr style={{ border: 0, borderTop: '1px solid var(--border)', width: '100%', margin: 0 }} />
          <div className="label">{t('Staff responses')}</div>
          {msgs.length ? msgs.map((m, i) => <div key={i} className={`msg ${m.role === 'member' ? 'member' : ''}`}><div className="who">{m.role === 'member' ? t('You') : m.by} • {fmtDate(m.at, lang)}</div><p>{m.text}</p></div>)
            : <div className="small muted">{t('No responses yet. Staff will reply here.')}</div>}
          {c.status === 'Pending Member' && <div className="alert warn small"><Info size={15} />{t('Staff are waiting for more information from you. Please reply below.')}</div>}
          {!['Closed', 'Cancelled'].includes(c.status) ? <form className="row" style={{ flexWrap: 'nowrap' }} onSubmit={(e) => { e.preventDefault(); if (!reply.trim()) return; memberReply(c.id, reply.trim()); setReply(''); toast(t('Reply sent'), t('Staff will be notified.')) }}>
            <input className="input" value={reply} onChange={(e) => setReply(e.target.value)} placeholder={t('Add a reply...')} aria-label={t('Reply')} /><button className="btn btn-primary" disabled={!reply.trim()}>{t('Send')}</button></form>
            : <div className="small muted">{t('This complaint is closed.')} <Link to="/member/complaints/new">{t('Submit a new complaint')}</Link></div>}
        </div>
        <div className="stack">
          <Card title={t('Status Timeline')}><Timeline item={c} states={COMPLAINT_STATES} />{c.assignee && <div className="small muted">{t('Handled by')} <b>{c.assignee}</b></div>}</Card>
          {c.dueAt && <div className={`card card-pad sla-card ${isOverdue(c) ? 'late' : ''}`}><Clock size={18} /><div><div className="tiny muted bold" style={{ textTransform: 'uppercase', letterSpacing: '.05em' }}>{t('Target resolution')}</div>
            <div className="bold">{fmtDate(c.dueAt, lang, true)}</div><div className="tiny muted">{c.resolvedAt ? t('Resolved on {d}', { d: fmtDate(c.resolvedAt, lang, true) }) : isOverdue(c) ? t('Past target — staff have been alerted') : t('Service standard for {c}', { c: t(c.category) })}</div></div></div>}
        </div>
      </div>
    </>
  )
}

function Feedback({ c }) {
  const { giveFeedback, toast } = useStore(); const { t } = useLang()
  const [r, setR] = useState(0); const [hover, setHover] = useState(0); const [txt, setTxt] = useState(''); const [busy, setBusy] = useState(false)
  if (c.csat) return <div className="alert ok small"><CheckCheck size={15} />{t('Thank you — you rated this service {n}/5.', { n: c.csat })}{c.csatComment ? ` “${c.csatComment}”` : ''}</div>
  return (
    <div className="csat" data-testid="csat">
      <div className="bold">{t('How satisfied are you with how this was handled?')}</div>
      <div className="stars" role="radiogroup" aria-label={t('Rating')}>{[1, 2, 3, 4, 5].map((n) => <button key={n} type="button" role="radio" aria-checked={r === n} aria-label={`${n}/5`} className={(hover || r) >= n ? 'on' : ''} onMouseEnter={() => setHover(n)} onMouseLeave={() => setHover(0)} onClick={() => setR(n)}>★</button>)}
        <span className="small muted">{['', t('Very dissatisfied'), t('Dissatisfied'), t('Neutral'), t('Satisfied'), t('Very satisfied')][hover || r]}</span></div>
      {r > 0 && <div className="row" style={{ flexWrap: 'nowrap' }}><input className="input" value={txt} onChange={(e) => setTxt(e.target.value)} placeholder={t('Any comment? (optional)')} />
        <button className="btn btn-primary" disabled={busy} onClick={async () => { setBusy(true); const res = await giveFeedback(c.id, r, txt); setBusy(false); res.ok ? toast(t('Thank you for your feedback')) : toast(t('Could not save'), t(res.error), 'err') }}>{t('Submit')}</button></div>}
    </div>
  )
}

export function ChatbotPage() {
  const { t } = useLang()
  return (
    <>
      <PageHead title={t('AI-CMS Assistant')} sub={t('Bilingual BM / EN')} />
      <div className="content split-wide" style={{ gridTemplateColumns: 'minmax(0,1fr) minmax(0,1.1fr)' }}>
        <div className="stack">
          <Card title={t('About the Assistant')}>
            <div className="stack" style={{ gap: 12, fontSize: 13, color: 'var(--ink-2)' }}>
              <div className="row" style={{ flexWrap: 'nowrap', alignItems: 'flex-start' }}><MessageSquare size={16} style={{ flex: 'none', color: 'var(--blue)', marginTop: 2 }} />{t('Answers FAQs about complaints and Etiqa insurance in BM & EN.')}</div>
              <div className="row" style={{ flexWrap: 'nowrap', alignItems: 'flex-start' }}><Sparkles size={16} style={{ flex: 'none', color: 'var(--violet)', marginTop: 2 }} />{t('Detects intent + language, then retrieves a knowledge-base answer.')}</div>
              <div className="row" style={{ flexWrap: 'nowrap', alignItems: 'flex-start' }}><AlertTriangle size={16} style={{ flex: 'none', color: 'var(--red)', marginTop: 2 }} />{t('Low-confidence or complex queries are escalated to human staff.')}</div>
            </div>
          </Card>
          <Card title={t('Try asking')}>
            <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, lineHeight: 1.9, color: 'var(--ink-2)' }}>
              <li>"What is the status of CMP-1039?"</li><li>"Bila polisi motor saya tamat?"</li><li>"Ada diskaun untuk penjawat awam?"</li><li>"How do I claim my motor takaful?"</li><li>"Saya nak cakap dengan staf"</li></ul>
          </Card>
        </div>
        <div className="card" style={{ height: 'min(640px, calc(100vh - 190px))', minHeight: 480, overflow: 'hidden', display: 'flex' }}><ChatWidget showDetails /></div>
      </div>
    </>
  )
}

const PRODUCTS = [
  { k: 'Motor Takaful', ic: Car, d: 'Comprehensive or third-party cover for cars and motorcycles, with windscreen and flood add-ons.' },
  { k: 'Medical & Health', ic: HeartPulse, d: 'Hospitalisation, surgical and outpatient benefits with a cashless medical card.' },
  { k: 'Family Takaful', ic: Users2, d: 'Life protection with savings element for you and your family; nominee payout.' },
  { k: 'General / Property', ic: Home, d: 'House owner and householder cover against fire, theft and special perils.' },
]
export function InsuranceNew() {
  const { submitInsurance, user, toast } = useStore(); const { t } = useLang(); const nav = useNavigate(); const [sp] = useSearchParams(); const [busy, setBusy] = useState(false)
  const [f, setF] = useState({ type: sp.get('type') || '', product: sp.get('product') || '', policyRef: '', sector: user.sector || '', details: '', contact: 'Email', attachment: null })
  const [err, setErr] = useState({})
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const disc = { Government: 15, Private: 10, 'Self-employed': 5 }[f.sector]
  const submit = (e) => {
    e.preventDefault(); const v = {}
    if (!f.type) v.type = t('Select a request type.'); if (!f.product) v.product = t('Select a product.')
    if (f.policyRef && !/^ETQ-\d{4}-\d{5}$/i.test(f.policyRef.trim())) v.policyRef = t('Format: ETQ-2025-00231. Leave blank if unknown — staff will verify.')
    if (f.details.trim().length < 10) v.details = t('Please add a few details (min. 10 characters).')
    setErr(v); if (Object.keys(v).length) return
    setBusy(true); submitInsurance({ ...f, attachment: undefined, file: f.attachment?.file }).then((rec) => nav(`/member/insurance/${rec.id}/submitted`)).catch((er) => { setBusy(false); toast(t('Could not submit'), t(er.message), 'err') })
  }
  return (
    <>
      <PageHead title={t('Etiqa Insurance — Enquiry / Renewal')} />
      <div className="content split">
        <form className="card card-pad form-grid" onSubmit={submit} noValidate>
          <Field label={t('Request type')} req error={err.type} htmlFor="it"><select id="it" className={`select ${err.type ? 'err' : ''}`} value={f.type} onChange={set('type')}><option value="">{t('Renewal / Enquiry / Claim follow-up')}</option>{['Renewal', 'Enquiry', 'Claim follow-up'].map((x) => <option key={x} value={x}>{t(x)}</option>)}</select></Field>
          <Field label={t('Product type')} req error={err.product} htmlFor="ip"><select id="ip" className={`select ${err.product ? 'err' : ''}`} value={f.product} onChange={set('product')}><option value="">{t('Motor / Medical / Life / General')}</option>{PRODUCTS.map((p) => <option key={p.k} value={p.k}>{t(p.k)}</option>)}</select></Field>
          <Field label={t('Policy reference')} error={err.policyRef} hint={t('Optional for new enquiries')} htmlFor="ir"><input id="ir" className={`input ${err.policyRef ? 'err' : ''}`} value={f.policyRef} onChange={set('policyRef')} placeholder="e.g. ETQ-2025-00231" /></Field>
          <Field label={t('Sector')} htmlFor="is"><select id="is" className="select" value={f.sector} onChange={set('sector')}><option value="">{t('Government / Private / Self-employed')}</option>{['Government', 'Private', 'Self-employed'].map((x) => <option key={x} value={x}>{t(x)}</option>)}</select></Field>
          <Field className="full" label={t('Enquiry details')} req error={err.details} htmlFor="id"><textarea id="id" className={`textarea ${err.details ? 'err' : ''}`} value={f.details} onChange={set('details')} placeholder={t('Describe your enquiry, renewal or claim follow-up...')} /></Field>
          <Field className="full" label={t('Supporting document (optional)')}><FileDrop value={f.attachment} onChange={(a) => setF({ ...f, attachment: a })} /></Field>
          <Field className="full" label={t('Preferred contact method')}><div className="radio-row">{['Email', 'Phone', 'WhatsApp'].map((m) => <label key={m} className="radio"><input type="radio" name="contact" checked={f.contact === m} onChange={() => setF({ ...f, contact: m })} />{t(m)}</label>)}</div></Field>
          <div className="full"><button className="btn btn-primary btn-lg" disabled={busy}>{busy ? t('Submitting…') : t('Submit Request')}</button></div>
        </form>
        <div className="stack">
          <Card title={t('Etiqa Products')}><ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, lineHeight: 2 }}>{PRODUCTS.map((p) => <li key={p.k}>{t(p.k)}</li>)}</ul><Link to="/member/insurance/products" className="small">{t('Compare products')} →</Link></Card>
          <Card title={t('Sector Discount')}>
            {disc ? <div className="alert ok small"><BadgePercent size={16} /><span>{t('{s} members may get up to {p}% off eligible premiums.', { s: t(f.sector), p: disc })}</span></div> : <p className="small muted" style={{ margin: 0 }}>{t('Discount guidance is shown based on the selected sector.')}</p>}
            <p className="small muted" style={{ margin: '12px 0 0' }}>{t("Incomplete policy details → flagged 'Pending Member Confirmation'.")}</p>
          </Card>
        </div>
      </div>
    </>
  )
}

export function InsuranceSubmitted() {
  const { id } = useParams(); const { db } = useStore(); const { t } = useLang()
  const c = db.insurance.find((x) => x.id === id); if (!c) return <NotFound />
  return (
    <>
      <PageHead title={t('Insurance Request Submitted')} />
      <div className="content"><div className="card card-pad" style={{ padding: '32px 34px' }}>
        <div className="row" style={{ gap: 18 }}><span className="success-ic"><Check size={26} /></span><div><h2 style={{ fontSize: 18 }}>{t('Insurance request received')}</h2><div className="small muted">{t('A staff member will follow up on your case.')}</div></div></div>
        <div className="kv" style={{ marginTop: 26 }}>
          <div><div className="k">{t('Reference no.')}</div><div className="v big" data-testid="ins-id">#{c.id}</div></div>
          <div><div className="k">{t('Request type')}</div><div className="v">{t(c.type)} · {t(c.product)}</div></div>
          <div><div className="k">{t('Status')}</div><div className="v"><Status s={c.status} /></div></div>
        </div>
        {c.flagged && <div className="alert warn mt"><AlertTriangle size={16} />{t('Your policy reference is missing or incomplete, so the request is marked "Pending Member" for manual verification. Staff will contact you via {m}.', { m: t(c.contact) })}</div>}
        <div className="row" style={{ marginTop: 28 }}><Link to="/member/insurance" className="btn btn-primary btn-lg">{t('View my requests')}</Link><Link to="/member" className="btn btn-ghost btn-lg">{t('Back to dashboard')}</Link></div>
      </div></div>
    </>
  )
}

export function InsuranceList() {
  const { db, user } = useStore(); const { t, lang } = useLang()
  const [q, setQ] = useState(''); const [type, setType] = useState(''); const [st, setSt] = useState(''); const [sel, setSel] = useState(null)
  const pols = db.policies.filter((p) => p.memberId === user.id)
  const rows = db.insurance.filter((c) => c.memberId === user.id).filter((c) => !q || (c.id + c.policyRef + c.product).toLowerCase().includes(q.toLowerCase())).filter((c) => !type || c.type === type).filter((c) => !st || c.status === st)
  const cur = rows.find((r) => r.id === sel)
  return (
    <>
      <PageHead title={t('My Insurance Requests')} actions={<><Link to="/member/insurance/products" className="btn btn-ghost btn-sm">{t('Products & discounts')}</Link><Link to="/member/insurance/new" className="btn btn-primary btn-sm">+ {t('New Enquiry')}</Link></>} />
      <div className="content">
        {pols.length > 0 && <div className="grid g2" style={{ marginBottom: 20 }}>{pols.map((p) => { const n = daysUntil(p.renewal); return (
          <div key={p.id} className="card card-pad row" style={{ flexWrap: 'nowrap' }}>
            <div className="ic" style={{ width: 40, height: 40, borderRadius: 9, background: n <= 30 ? 'var(--amber-bg)' : 'var(--blue-50)', color: n <= 30 ? 'var(--amber)' : 'var(--blue)', display: 'grid', placeItems: 'center', flex: 'none' }}><CalendarClock size={19} /></div>
            <div style={{ flex: 1 }}><div className="bold">{t(p.product)}</div><div className="tiny muted">{p.policyNo} · {p.premium}</div></div>
            <div style={{ textAlign: 'right' }}><div className="small">{t('Renews')} {fmtDate(p.renewal, lang, true)}</div><div className="tiny bold" style={{ color: n <= 30 ? 'var(--amber)' : 'var(--muted)' }}>{t('in {n} days', { n })}</div></div>
            {n <= 30 && <Link to={`/member/insurance/new?type=Renewal&product=${encodeURIComponent(p.product)}`} className="btn btn-primary btn-sm">{t('Renew')}</Link>}
          </div>) })}</div>}
        <div className="filters" style={{ gridTemplateColumns: '2fr 1fr 1fr' }}>
          <Field label={t('Search')}><SearchBox value={q} onChange={setQ} placeholder={t('Search by reference no.')} /></Field>
          <Field label={t('Type')}><select className="select" value={type} onChange={(e) => setType(e.target.value)}><option value="">{t('All types')}</option>{['Renewal', 'Enquiry', 'Claim follow-up'].map((x) => <option key={x} value={x}>{t(x)}</option>)}</select></Field>
          <Field label={t('Status')}><select className="select" value={st} onChange={(e) => setSt(e.target.value)}><option value="">{t('All statuses')}</option>{['New', 'In Progress', 'Pending Member', 'Resolved', 'Closed'].map((x) => <option key={x} value={x}>{t(x)}</option>)}</select></Field>
        </div>
        <div className={cur ? 'split' : ''}>
          <DataTable rows={rows} onRow={(r) => setSel(r.id === sel ? null : r.id)} selected={sel} columns={[
            { key: 'id', label: 'Reference', render: (r) => <span className="id">#{r.id}</span> },
            { key: 'product', label: 'Product', render: (r) => t(r.product) },
            { key: 'type', label: 'Type', render: (r) => t(r.type) },
            { key: 'status', label: 'Status', render: (r) => <Status s={r.status} /> },
            { key: 'updated', label: 'Updated', render: (r) => fmtDate(r.updated, lang), sort: (r) => r.updated },
          ]} />
          {cur && <Card title={`#${cur.id}`} right={<Status s={cur.status} />}>
            <div className="small"><b>{t(cur.product)}</b> · {t(cur.type)}</div><div className="tiny muted">{cur.policyRef || t('No policy reference')}</div>
            <p className="small" style={{ whiteSpace: 'pre-wrap' }}>{cur.details}</p>
            <div className="label">{t('Follow-up history')}</div>
            <div className="stack mt-s" style={{ gap: 8 }}>{cur.notes.length ? cur.notes.map((n, i) => <div key={i} className="msg"><div className="who">{n.by} • {fmtDate(n.at, lang)}</div><p>{n.text}</p></div>) : <div className="small muted">{t('No updates yet.')}</div>}</div>
          </Card>}
        </div>
      </div>
    </>
  )
}

export function Products() {
  const { user } = useStore(); const { t } = useLang()
  const tiers = [['Government', 15], ['Private', 10], ['Self-employed', 5]]
  return (
    <>
      <PageHead title={t('Etiqa Products & Sector Discounts')} crumbs={[{ label: t('Insurance & Renewals'), to: '/member/insurance' }, { label: t('Products') }]} />
      <div className="content">
        <div className="grid g2">{PRODUCTS.map((p) => (
          <div key={p.k} className="card action-card"><div className="ic"><p.ic size={19} /></div><h3>{t(p.k)}</h3><p>{t(p.d)}</p>
            <div className="row"><Link to={`/member/insurance/new?type=Enquiry&product=${encodeURIComponent(p.k)}`} className="btn btn-outline btn-sm">{t('Enquire')}</Link><Link to={`/member/insurance/new?type=Renewal&product=${encodeURIComponent(p.k)}`} className="btn btn-ghost btn-sm">{t('Renew')} <ArrowRight size={13} /></Link></div></div>))}
        </div>
        <h2 className="section-title">{t('Sector-based discount guidance')}</h2>
        <div className="grid g3">{tiers.map(([s, pct]) => (
          <div key={s} className="card card-pad" style={user.sector === s ? { borderColor: 'var(--blue)', boxShadow: '0 0 0 3px var(--blue-100)' } : undefined}>
            <div className="row between"><span className="bold">{t(s)}</span>{user.sector === s && <span className="badge b-assigned">{t('Your sector')}</span>}</div>
            <div className="num" style={{ fontSize: 30, fontWeight: 700, color: 'var(--navy)', marginTop: 6 }}>{t('up to')} {pct}%</div>
            <div className="small muted">{t('off eligible Etiqa premiums')}</div>
          </div>))}
        </div>
        <p className="tiny muted mt">{t('Guidance only. Final pricing and eligibility are confirmed by Etiqa. AI-CMS does not perform underwriting or claims approval.')}</p>
      </div>
    </>
  )
}

export function Notifications() {
  const { db, user, markRead, markAllRead } = useStore(); const { t, lang } = useLang(); const nav = useNavigate()
  const [tab, setTab] = useState('all')
  const all = db.notifications.filter((n) => n.userId === user.id)
  const list = all.filter((n) => tab === 'all' || (tab === 'unread' ? !n.read : n.kind === tab))
  const ic = { renewal: [CalendarClock, 'var(--amber-bg)', 'var(--amber)'], status: [Clock, 'var(--blue-50)', 'var(--blue)'], chat: [MessageSquare, 'var(--green-bg)', 'var(--green)'], info: [Info, 'var(--gray-bg)', 'var(--gray)'] }
  return (
    <>
      <PageHead title={t('Notifications')} sub={t('{n} unread', { n: all.filter((n) => !n.read).length })} actions={<button className="btn btn-ghost btn-sm" onClick={markAllRead}><CheckCheck size={15} />{t('Mark all as read')}</button>} />
      <div className="content" style={{ maxWidth: 900 }}>
        <div className="tabs">{[['all', 'All'], ['unread', 'Unread'], ['status', 'Status updates'], ['renewal', 'Renewals'], ['chat', 'Chat']].map(([k, l]) => <button key={k} className={`tab ${tab === k ? 'on' : ''}`} onClick={() => setTab(k)}>{t(l)}</button>)}</div>
        <div className="card">
          {list.length ? list.map((n) => { const [Ic, bg, fg] = ic[n.kind] || ic.info; return (
            <div key={n.id} className={`notif ${n.read ? '' : 'unread'}`} style={{ cursor: 'pointer' }} onClick={() => { markRead(n.id); n.link && nav(n.link) }}>
              <span className="nic" style={{ background: bg, color: fg }}><Ic size={17} /></span>
              <div style={{ flex: 1 }}><div className="ttl">{lang === 'bm' && n.bm ? n.bm.title : n.title}</div><div className="bd">{lang === 'bm' && n.bm ? n.bm.body : n.body}</div><div className="tiny muted mt-s">{fmtDateTime(n.at, lang)} · {timeAgo(n.at, t)}</div></div>
              {!n.read && <span style={{ width: 9, height: 9, borderRadius: '50%', background: 'var(--blue)', flex: 'none', marginTop: 6 }} aria-label={t('Unread')} />}
            </div>) }) : <Empty icon={Bell} title={t("You're all caught up")} body={t('New status updates and renewal reminders will appear here.')} />}
        </div>
      </div>
    </>
  )
}

export function Profile() {
  const { user, db, updateProfile, changePassword, logout, toast } = useStore(); const { t, lang } = useLang(); const nav = useNavigate()
  const [f, setF] = useState({ name: user.name, email: user.email, phone: user.phone || '', prefLang: user.prefLang || 'English', notifPref: user.notifPref || 'Email + In-app', sector: user.sector || '' })
  const [pw, setPw] = useState(null); const [pwErr, setPwErr] = useState('')
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const roleTxt = { member: 'Member • CODEX', staff: 'CODEX Staff', admin: 'Management / Admin' }[user.role]
  const save = async (e) => { e.preventDefault(); if (!/^\S+@\S+\.\S+$/.test(f.email)) return toast(t('Invalid email'), '', 'err'); const r = await updateProfile(f); r.ok ? toast(t('Profile saved'), t('Your changes have been saved.')) : toast(t('Could not save'), t(r.error), 'err') }
  return (
    <>
      <PageHead title={t('My Profile & Settings')} />
      <div className="content split">
        <form className="card card-pad" onSubmit={save}>
          <div className="row" style={{ gap: 16, marginBottom: 22 }}><span className="avatar lg">{user.name.split(' ').slice(0, 2).map((w) => w[0]).join('')}</span><div><div className="bold" style={{ fontSize: 16 }}>{user.name.split(' ').slice(0, 2).join(' ')}</div><div className="small muted">{t(roleTxt)}</div></div></div>
          <div className="form-grid">
            <Field label={t('Full name')} htmlFor="pn"><input id="pn" className="input" value={f.name} onChange={set('name')} /></Field>
            <Field label={user.role === 'member' ? t('Member ID') : t('Staff ID')}><input className="input" value={user.memberNo || user.staffNo} disabled /></Field>
            <Field label={t('Email')} htmlFor="pe"><input id="pe" className="input" value={f.email} onChange={set('email')} /></Field>
            <Field label={t('Phone')} htmlFor="pp"><input id="pp" className="input" value={f.phone} onChange={set('phone')} /></Field>
            <Field label={t('Preferred language')}><select className="select" value={f.prefLang} onChange={set('prefLang')}><option>Bahasa Malaysia</option><option>English</option></select></Field>
            <Field label={t('Notifications')}><select className="select" value={f.notifPref} onChange={set('notifPref')}>{['Email + In-app', 'In-app only', 'Email only', 'Email + SMS'].map((x) => <option key={x} value={x}>{t(x)}</option>)}</select></Field>
            {user.role === 'member' && <Field label={t('Sector')}><select className="select" value={f.sector} onChange={set('sector')}>{['Government', 'Private', 'Self-employed'].map((x) => <option key={x} value={x}>{t(x)}</option>)}</select></Field>}
          </div>
          <div className="row" style={{ marginTop: 26 }}><button className="btn btn-primary btn-lg">{t('Save Changes')}</button><button type="button" className="btn btn-ghost btn-lg" onClick={() => setPw({ cur: '', next: '', conf: '' })}>{t('Change Password')}</button></div>
          {pw && <div className="card card-pad mt" style={{ background: 'var(--field)' }}>
            <div className="form-grid">
              <Field label={t('Current password')}><input className="input" type="password" value={pw.cur} onChange={(e) => setPw({ ...pw, cur: e.target.value })} /></Field><div />
              <Field label={t('New password')}><input className="input" type="password" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} /></Field>
              <Field label={t('Confirm new password')}><input className="input" type="password" value={pw.conf} onChange={(e) => setPw({ ...pw, conf: e.target.value })} /></Field>
            </div>
            {pwErr && <div className="err-msg mt-s">{pwErr}</div>}
            <div className="row mt"><button type="button" className="btn btn-primary btn-sm" onClick={async () => {
              if (pw.next.length < 8) return setPwErr(t('At least 8 characters.')); if (pw.next !== pw.conf) return setPwErr(t('Passwords do not match.'))
              const r = await changePassword(pw.cur, pw.next); if (!r.ok) return setPwErr(t(r.error)); setPw(null); setPwErr(''); toast(t('Password changed'))
            }}>{t('Update password')}</button><button type="button" className="btn btn-ghost btn-sm" onClick={() => { setPw(null); setPwErr('') }}>{t('Cancel')}</button></div>
          </div>}
        </form>
        <Card title={t('Account')}>
          <div className="stack small" style={{ gap: 10, color: 'var(--ink-2)' }}>
            <div>{t('Member since')}: {fmtDate(user.joined, lang, true)}</div>
            {user.role === 'member' && <><div>{t('Active policies')}: {db.policies.filter((p) => p.memberId === user.id).length}</div><div>{t('Open complaints')}: {db.complaints.filter((c) => c.memberId === user.id && !['Closed', 'Resolved'].includes(c.status)).length}</div></>}
            <div>{t('Role')}: {t(roleTxt)}</div>
          </div>
          <button className="btn btn-danger btn-block mt" onClick={() => { logout(); nav('/login') }}>{t('Log out')}</button>
        </Card>
      </div>
    </>
  )
}

export function NotFound() {
  const { t } = useLang()
  return <div className="content"><Empty title={t('Page not found')} body={t('The record may not exist or you may not have access.')} action={<Link to="/" className="btn btn-primary btn-sm">{t('Go home')}</Link>} /></div>
}
