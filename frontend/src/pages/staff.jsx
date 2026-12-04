import { useState, useMemo } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { Inbox, FileText, CalendarClock, Headset, Sparkles, AlertTriangle, Send, CheckCircle2, Paperclip, User, Download, Clock, MessagesSquare } from 'lucide-react'
import { useStore, COMPLAINT_FLOW, COMPLAINT_STATES, INSURANCE_FLOW, INSURANCE_STATES } from '../store.jsx'
import { useLang } from '../i18n.jsx'
import { PageHead, Card, Status, Priority, Conf, Field, SearchBox, DataTable, Stat, Empty, FileDrop } from '../components/ui.jsx'
import { Timeline, NotFound } from './member.jsx'
import { fmtDate, fmtDateTime, fmtTime, daysUntil, timeAgo, downloadFile, toCSV } from '../util.js'
import { CONFIDENCE_THRESHOLD, ROUTING, isOverdue, slaMet } from '../constants.js'

const short = (id) => id.replace('CMP-', '#').replace('INS-', '#INS-')

export function StaffDashboard() {
  const { db, user } = useStore(); const { t } = useLang(); const nav = useNavigate()
  const openC = db.complaints.filter((c) => !['Resolved', 'Closed', 'Cancelled'].includes(c.status))
  const pendI = db.insurance.filter((c) => !['Resolved', 'Closed'].includes(c.status))
  const overdue = db.policies.filter((p) => daysUntil(p.renewal) <= 7)
  const esc = db.sessions.filter((s) => s.escalation && s.escalation.status !== 'Resolved')
  const triage = openC.filter((c) => c.manualTriage)
  const lateC = openC.filter(isOverdue)
  const mine = openC.filter((c) => c.assignee === user.short)
  return (
    <>
      <PageHead title={t('Operational Service Dashboard')} />
      <div className="content">
        <div className="grid g4 keep2">
          <Stat value={openC.length} label={t('Open Complaints')} icon={Inbox} tone="blue" onClick={() => nav('/staff/complaints')} delta={lateC.length ? t('{n} overdue now', { n: lateC.length }) : t('None overdue')} deltaColor={lateC.length ? 'var(--red)' : 'var(--green)'} />
          <Stat value={pendI.length} label={t('Pending Insurance')} icon={FileText} tone="teal" onClick={() => nav('/staff/insurance')} />
          <Stat value={overdue.length} label={t('Renewals due ≤ 7 days')} icon={CalendarClock} tone="amber" />
          <Stat value={esc.length} label={t('Escalated Chats')} icon={Headset} tone="red" onClick={() => nav('/staff/escalations')} delta={esc.some((s) => s.escalation.status === 'Waiting') ? t('{n} waiting for reply', { n: esc.filter((s) => s.escalation.status === 'Waiting').length }) : ''} deltaColor="var(--red)" />
        </div>
        {lateC.length > 0 && <div className="alert err mt"><Clock size={16} /><span><b>{t('{n} complaint(s) are past their SLA target', { n: lateC.length })}</b> — {lateC.slice(0, 4).map((c) => <Link key={c.id} to={`/staff/complaints/${c.id}`} style={{ marginRight: 8 }}>#{c.id}</Link>)}</span></div>}
        {mine.length > 0 && <div className="alert info mt"><Inbox size={16} /><span>{t('You have {n} open case(s) assigned to you.', { n: mine.length })} <Link to="/staff/complaints?mine=1">{t('View my cases')}</Link></span></div>}
        {triage.length > 0 && <div className="alert warn mt"><AlertTriangle size={16} /><span><b>{t('{n} complaint(s) need manual triage', { n: triage.length })}</b> — {t('AI confidence below {th} or classifier unavailable.', { th: CONFIDENCE_THRESHOLD.toFixed(2) })} <Link to="/staff/complaints?triage=1">{t('Review now')}</Link></span></div>}
        <div className="grid g2 mt">
          <Card title={t('Complaint Queue')} pad={false} right={<Link to="/staff/complaints" className="small">{t('View all')} →</Link>}>
            {openC.slice(0, 5).map((c) => <div key={c.id} className="list-row"><span className="id bold" style={{ width: 62, color: 'var(--navy)' }}>{short(c.id)}</span><span style={{ width: 80 }} className="small">{c.memberName}</span><span className="small" style={{ flex: 1 }}>{t(c.category).split(' /')[0]}</span><Status s={c.status} /><button className="btn btn-outline btn-sm" onClick={() => nav(`/staff/complaints/${c.id}`)}>{t('Open')}</button></div>)}
            {!openC.length && <Empty title={t('Queue is empty')} />}
          </Card>
          <Card title={t('Insurance Queue')} pad={false} right={<Link to="/staff/insurance" className="small">{t('View all')} →</Link>}>
            {pendI.slice(0, 5).map((c) => <div key={c.id} className="list-row"><span className="bold" style={{ width: 82, color: 'var(--navy)' }}>#{c.id}</span><span style={{ width: 80 }} className="small">{c.memberName}</span><span className="small" style={{ flex: 1 }}>{t(c.type)}</span><Status s={c.status} /><button className="btn btn-outline btn-sm" onClick={() => nav(`/staff/insurance/${c.id}`)}>{t('Open')}</button></div>)}
            {!pendI.length && <Empty title={t('Queue is empty')} />}
          </Card>
        </div>
      </div>
    </>
  )
}

export function ComplaintQueue() {
  const { db } = useStore(); const { t, lang } = useLang(); const nav = useNavigate()
  const { user } = useStore(); const [q, setQ] = useState(''); const [cat, setCat] = useState(''); const [st, setSt] = useState(''); const [as, setAs] = useState(new URLSearchParams(location.hash.split('?')[1]).get('mine') === '1' ? user.short : '')
  const [sp] = useSearchParams(); const [triage, setTriage] = useState(sp.get('triage') === '1')
  const [from, setFrom] = useState(''); const [to, setTo] = useState('')
  const rows = db.complaints
    .filter((c) => !q || `${c.id} ${c.memberName} ${c.subject} ${c.description}`.toLowerCase().includes(q.toLowerCase()))
    .filter((c) => !cat || c.category === cat).filter((c) => !st || c.status === st).filter((c) => !as || (as === 'none' ? !c.assignee : c.assignee === as))
    .filter((c) => !triage || c.manualTriage).filter((c) => !from || c.created >= from).filter((c) => !to || c.created.slice(0, 10) <= to)
  const exportCsv = () => downloadFile('complaint-queue.csv', toCSV(rows.map((c) => ({ ticket: c.id, member: c.memberName, subject: c.subject, category: c.category, ai_confidence: c.confidence, priority: c.priority, status: c.status, assigned: c.assignee || '', created: c.created }))))
  return (
    <>
      <PageHead title={t('Complaint Queue')} sub={t('{n} tickets', { n: rows.length })} actions={<button className="btn btn-ghost btn-sm" onClick={exportCsv}><Download size={14} />CSV</button>} />
      <div className="content">
        <div className="filters" style={{ gridTemplateColumns: '2fr 1fr 1fr 1fr 1fr 1fr' }}>
          <Field label={t('Search')}><SearchBox value={q} onChange={setQ} placeholder={t('Ticket, member or keyword')} /></Field>
          <Field label={t('Category')}><select className="select" value={cat} onChange={(e) => setCat(e.target.value)}><option value="">{t('All')}</option>{db.categories.map((c) => <option key={c.id} value={c.name}>{t(c.name)}</option>)}<option value="Unclassified">{t('Unclassified')}</option></select></Field>
          <Field label={t('Status')}><select className="select" value={st} onChange={(e) => setSt(e.target.value)}><option value="">{t('All')}</option>{COMPLAINT_STATES.map((s) => <option key={s} value={s}>{t(s)}</option>)}</select></Field>
          <Field label={t('Assigned')}><select className="select" value={as} onChange={(e) => setAs(e.target.value)}><option value="">{t('Anyone')}</option><option value="none">{t('Unassigned')}</option>{db.staffList.map((s) => <option key={s}>{s}</option>)}</select></Field>
          <Field label={t('From')}><input type="date" className="input" value={from} onChange={(e) => setFrom(e.target.value)} /></Field>
          <Field label={t('To')}><input type="date" className="input" value={to} onChange={(e) => setTo(e.target.value)} /></Field>
        </div>
        <label className="check small mb-s" style={{ marginBottom: 14 }}><input type="checkbox" checked={triage} onChange={(e) => setTriage(e.target.checked)} />{t('Show only manual-triage tickets (AI confidence < {th})', { th: CONFIDENCE_THRESHOLD.toFixed(2) })}</label>
        <DataTable testId="complaint-queue" pageSize={10} rows={rows} onRow={(r) => nav(`/staff/complaints/${r.id}`)} columns={[
          { key: 'id', label: 'Ticket', render: (r) => <span className="id">{short(r.id)}</span> },
          { key: 'memberName', label: 'Member' },
          { key: 'subject', label: 'Subject', render: (r) => <span style={{ display: 'inline-block', maxWidth: 230, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', verticalAlign: 'middle' }}>{r.subject}</span> },
          { key: 'category', label: 'Category', render: (r) => t(r.category) },
          { key: 'confidence', label: 'AI Conf.', className: 'num', render: (r) => r.aiAvailable === false ? <span className="badge b-pending">{t('offline')}</span> : <span style={{ color: r.confidence < CONFIDENCE_THRESHOLD ? 'var(--amber)' : undefined, fontWeight: r.confidence < CONFIDENCE_THRESHOLD ? 700 : 400 }}>{r.confidence.toFixed(2)}</span> },
          { key: 'priority', label: 'Priority', render: (r) => <Priority p={r.priority} />, sort: (r) => ['Low', 'Normal', 'High', 'Urgent'].indexOf(r.priority) },
          { key: 'status', label: 'Status', render: (r) => <Status s={r.status} /> },
          { key: 'assignee', label: 'Assigned', render: (r) => r.assignee || '—' },
          { key: 'dueAt', label: 'SLA due', render: (r) => ['Resolved', 'Closed'].includes(r.status) ? <span className="tiny muted">{slaMet(r) === false ? t('missed') : t('met')}</span> : <span style={{ color: isOverdue(r) ? 'var(--red)' : undefined, fontWeight: isOverdue(r) ? 700 : 400 }}>{isOverdue(r) ? '⏰ ' + t('Overdue') : fmtDate(r.dueAt, lang)}</span>, sort: (r) => r.dueAt || 'z' },
        ]} />
      </div>
    </>
  )
}

export function ComplaintResolve() {
  const { id } = useParams(); const { db, user, updateComplaint, toast, fileUrl } = useStore(); const { t, lang } = useLang(); const nav = useNavigate()
  const c = db.complaints.find((x) => x.id === id)
  const [f, setF] = useState(() => c ? { category: c.category, priority: c.priority, status: c.status, assignee: c.assignee || '' } : {})
  const [note, setNote] = useState(''); const [reply, setReply] = useState('')
  if (!c) return <NotFound />
  const next = [c.status, ...(COMPLAINT_FLOW[c.status] || [])]
  const save = async (extra = {}) => {
    const r = await updateComplaint(c.id, { ...f, assignee: f.assignee || null, status: f.status, note: note.trim() || undefined, reply: reply.trim() || undefined, ...extra })
    if (!r.ok) return toast(t('Cannot update'), r.error, 'err')
    setNote(''); setReply(''); toast(t('Saved & member notified'), `#${c.id}`)
  }
  const resolveClose = async () => {
    if (c.status === 'Resolved') { const r = await updateComplaint(c.id, { status: 'Closed', reply: reply.trim() || undefined }); if (r.ok) { toast(t('Complaint closed'), '#' + c.id); nav('/staff/complaints') } return }
    if (c.status !== 'In Progress') return toast(t('Not allowed yet'), t('A complaint must be In Progress before it can be resolved (audit trail rule).'), 'warn')
    const r = await updateComplaint(c.id, { ...f, assignee: f.assignee || user.short, status: 'Resolved', reply: reply.trim() || t('Your complaint has been resolved. Thank you for your patience.'), note: note.trim() || undefined })
    if (r.ok) { toast(t('Complaint resolved'), '#' + c.id); setReply(''); setNote(''); setF({ ...f, status: 'Resolved' }) }
  }
  return (
    <>
      <PageHead title={t('Resolve Complaint #{id}', { id: c.id })} crumbs={[{ label: t('Complaint Queue'), to: '/staff/complaints' }, { label: '#' + c.id }]}><Status s={c.status} /></PageHead>
      <div className="content split">
        <div className="card card-pad stack">
          <div><h2 style={{ fontSize: 17 }}>{c.subject}</h2><div className="small muted mt-s">{t('Member')}: {c.memberName} • {t('Submitted')} {fmtDateTime(c.created, lang)} • {c.lang.toUpperCase()}</div></div>
          <div><div className="label">{t('Description')}</div><p style={{ margin: '6px 0 0', whiteSpace: 'pre-wrap' }}>{c.description}</p>{c.attachment && <a className="small mt-s" style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }} href={fileUrl(c.attachment)} target="_blank" rel="noreferrer"><Paperclip size={13} /> {c.attachment.name}</a>}</div>
          <div className="ai-box" data-testid="ai-suggestion">
            {c.aiAvailable === false ? <div className="row"><AlertTriangle size={16} color="var(--amber)" /><span className="small"><b>{t('Classifier was unavailable')}</b> — {t('flagged for manual categorisation.')}</span></div> : <>
              <div className="row"><Sparkles size={15} color="var(--violet)" /><span className="bold small">{t('AI suggested')}: {t(c.aiCategory)}</span><Conf v={c.confidence} /><Priority p={c.priority} />{c.overridden && <span className="badge b-closed">{t('overridden by staff')}</span>}{!c.overridden && !c.verified && c.aiAvailable !== false && <button className="btn btn-ghost btn-sm" style={{ marginLeft: 'auto' }} onClick={async () => { const r = await updateComplaint(c.id, { confirmCategory: true }); r.ok && toast(t('Category confirmed'), t('Added to the AI training data.')) }} data-testid="confirm-ai">✓ {t('Confirm AI category')}</button>}{c.verified && <span className="badge b-resolved" style={{ marginLeft: 'auto' }}>✓ {t('verified')}</span>}</div>
              <div className="tiny muted mt-s">{c.confidence < CONFIDENCE_THRESHOLD ? t('Below {th} → flagged for manual review. Please confirm or override the category.', { th: CONFIDENCE_THRESHOLD.toFixed(2) }) : t('Above {th} → auto-routed to {r}.', { th: CONFIDENCE_THRESHOLD.toFixed(2), r: t(c.routing || ROUTING[c.category] || '') })}</div>
              {c.scores?.length > 0 && <div className="row mt-s" style={{ gap: 6 }}>{c.scores.slice(0, 3).map((s) => <span key={s.c} className="tag tiny" style={{ border: '1px solid var(--border)', borderRadius: 9, padding: '1px 8px' }}>{t(s.c)} {(s.p * 100).toFixed(0)}%</span>)}</div>}
            </>}
          </div>
          <div><div className="label mb-s">{t('Conversation & notes')}</div>
            <div className="stack" style={{ gap: 8 }}>{c.responses.length ? c.responses.map((m, i) => <div key={i} className={`msg ${m.internal ? 'internal' : m.role === 'member' ? 'member' : ''}`}><div className="who">{m.internal ? '🔒 ' + t('Internal note') + ' · ' : ''}{m.by} • {fmtDateTime(m.at, lang)}</div><p>{m.text}</p></div>) : <div className="small muted">{t('No messages yet.')}</div>}</div></div>
          <Field label={t('Internal notes')} hint={t('Visible to staff only')}><textarea className="textarea" style={{ minHeight: 70 }} value={note} onChange={(e) => setNote(e.target.value)} placeholder={t('Add internal note...')} /></Field>
          <Field label={t('Reply to member')}><div className="row" style={{ flexWrap: 'nowrap' }}><input className="input" value={reply} onChange={(e) => setReply(e.target.value)} placeholder={t('Type response to member...')} /><button className="btn btn-primary" disabled={!reply.trim()} onClick={() => save()}><Send size={14} />{t('Send')}</button></div></Field>
        </div>
        <div className="stack">
          {c.dueAt && <div className={`card card-pad sla-card ${isOverdue(c) ? 'late' : ''}`}><Clock size={18} /><div><div className="tiny muted bold" style={{ textTransform: 'uppercase', letterSpacing: '.05em' }}>{t('SLA target')}</div><div className="bold">{fmtDateTime(c.dueAt, lang)}</div><div className="tiny muted">{c.resolvedAt ? (slaMet(c) ? t('Resolved within SLA') : t('Resolved after the target')) : isOverdue(c) ? t('Overdue — please prioritise') : t('{c} target: {n} days', { c: t(c.category), n: db.categories.find((x) => x.name === c.category)?.sla ?? '—' })}</div>{c.csat && <div className="small mt-s">{t('Member rating')}: <b>{c.csat} ★</b>{c.csatComment ? ` — “${c.csatComment}”` : ''}</div>}</div></div>}
          <Card title={t('Case Actions')}>
            <div className="stack" style={{ gap: 14 }}>
              <Field label={t('Category')}><select className="select" value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })}>{c.category === 'Unclassified' && <option value="Unclassified">{t('Unclassified')}</option>}{db.categories.filter((x) => x.active).map((x) => <option key={x.id} value={x.name}>{t(x.name)}</option>)}</select></Field>
              <Field label={t('Priority')}><select className="select" value={f.priority} onChange={(e) => setF({ ...f, priority: e.target.value })}>{['Low', 'Normal', 'High', 'Urgent'].map((p) => <option key={p} value={p}>{t(p)}</option>)}</select></Field>
              <Field label={t('Status')} hint={t('Only valid next states are shown')}><select className="select" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })} data-testid="status-select">{next.map((s) => <option key={s} value={s}>{t(s)}</option>)}</select></Field>
              <Field label={t('Assign to')}><select className="select" value={f.assignee} onChange={(e) => setF({ ...f, assignee: e.target.value })}><option value="">{t('Unassigned')}</option>{db.staffList.map((s) => <option key={s}>{s}</option>)}</select></Field>
              <button className="btn btn-primary btn-lg btn-block" onClick={() => save()} data-testid="save-notify">{t('Save & Notify Member')}</button>
              <button className="btn btn-success btn-lg btn-block" onClick={resolveClose} disabled={['Closed', 'Cancelled'].includes(c.status)}><CheckCircle2 size={16} />{c.status === 'Resolved' ? t('Close Case') : t('Resolve & Close')}</button>
            </div>
          </Card>
          <Card title={t('Status Timeline')}><Timeline item={c} states={COMPLAINT_STATES} /></Card>
        </div>
      </div>
    </>
  )
}

export function InsuranceQueue() {
  const { db } = useStore(); const { t, lang } = useLang(); const nav = useNavigate()
  const [q, setQ] = useState(''); const [prod, setProd] = useState(''); const [st, setSt] = useState(''); const [type, setType] = useState('')
  const rows = db.insurance.filter((c) => !q || `${c.id} ${c.memberName} ${c.policyRef}`.toLowerCase().includes(q.toLowerCase())).filter((c) => !prod || c.product === prod).filter((c) => !st || c.status === st).filter((c) => !type || c.type === type)
  return (
    <>
      <PageHead title={t('Insurance Queue')} sub={t('{n} cases', { n: rows.length })} />
      <div className="content">
        <div className="filters">
          <Field label={t('Search')}><SearchBox value={q} onChange={setQ} placeholder={t('Reference, member or policy')} /></Field>
          <Field label={t('Product')}><select className="select" value={prod} onChange={(e) => setProd(e.target.value)}><option value="">{t('All')}</option>{['Motor Takaful', 'Medical & Health', 'Family Takaful', 'General / Property'].map((x) => <option key={x} value={x}>{t(x)}</option>)}</select></Field>
          <Field label={t('Type')}><select className="select" value={type} onChange={(e) => setType(e.target.value)}><option value="">{t('All')}</option>{['Renewal', 'Enquiry', 'Claim follow-up'].map((x) => <option key={x} value={x}>{t(x)}</option>)}</select></Field>
          <Field label={t('Status')}><select className="select" value={st} onChange={(e) => setSt(e.target.value)}><option value="">{t('All')}</option>{INSURANCE_STATES.map((x) => <option key={x} value={x}>{t(x)}</option>)}</select></Field>
          <button className="btn btn-outline" onClick={() => { setQ(''); setProd(''); setSt(''); setType('') }}>{t('Clear')}</button>
        </div>
        <DataTable rows={rows} pageSize={10} onRow={(r) => nav(`/staff/insurance/${r.id}`)} columns={[
          { key: 'id', label: 'Reference', render: (r) => <span className="id">#{r.id}</span> },
          { key: 'memberName', label: 'Member' },
          { key: 'product', label: 'Product', render: (r) => t(r.product) },
          { key: 'type', label: 'Type', render: (r) => t(r.type) },
          { key: 'policyRef', label: 'Policy', render: (r) => r.policyRef || <span className="badge b-pending">{t('missing')}</span> },
          { key: 'status', label: 'Status', render: (r) => <Status s={r.status} /> },
          { key: 'due', label: 'Due', render: (r) => r.due ? fmtDate(r.due, lang) : '—', sort: (r) => r.due || 'z' },
        ]} />
      </div>
    </>
  )
}

export function InsuranceCase() {
  const { id } = useParams(); const { db, updateInsurance, toast, fileUrl } = useStore(); const { t, lang } = useLang()
  const c = db.insurance.find((x) => x.id === id)
  const [f, setF] = useState(() => c ? { status: c.status, due: c.due?.slice(0, 10) || '', outcome: c.outcome || '' } : {})
  const [note, setNote] = useState(''); const [doc, setDoc] = useState(null)
  if (!c) return <NotFound />
  const save = async () => {
    const r = await updateInsurance(c.id, { status: f.status, due: f.due || null, outcome: f.outcome, note: note.trim() || undefined, file: doc?.file })
    if (!r.ok) return toast(t('Cannot update'), r.error, 'err')
    setNote(''); setDoc(null); toast(t('Saved & member notified'), '#' + c.id)
  }
  return (
    <>
      <PageHead title={t('Insurance Case #{id}', { id: c.id })} crumbs={[{ label: t('Insurance Queue'), to: '/staff/insurance' }, { label: '#' + c.id }]} />
      <div className="content split">
        <div className="card card-pad stack">
          <div><h2 style={{ fontSize: 17 }}>{t(c.product)} — {t(c.type)}</h2><div className="small muted mt-s">{t('Member')}: {c.memberName} • {t('Policy')} {c.policyRef || '—'} • {t('Contact via')} {t(c.contact)}</div><div className="row mt-s"><Status s={c.status} />{c.flagged && <span className="badge b-pending">{t('Policy details incomplete')}</span>}</div></div>
          <div><div className="label">{t('Enquiry details')}</div><p style={{ margin: '6px 0 0' }}>{c.details}</p></div>
          {c.docs?.length > 0 && <div><div className="label">{t('Documents')}</div>{c.docs.map((d, i) => <div key={i} className="small mt-s"><a href={fileUrl(d)} target="_blank" rel="noreferrer"><Paperclip size={13} /> {d.name}</a></div>)}</div>}
          <div><div className="label mb-s">{t('Follow-up history')}</div><div className="stack" style={{ gap: 8 }}>{c.notes.length ? c.notes.map((n, i) => <div key={i} className="msg"><div className="who">{n.by} • {fmtDate(n.at, lang)}</div><p>{n.text}</p></div>) : <div className="small muted">{t('No notes yet.')}</div>}</div></div>
          <Field label={t('New follow-up note')}><textarea className="textarea" style={{ minHeight: 80 }} value={note} onChange={(e) => setNote(e.target.value)} placeholder={t('Record an update...')} /></Field>
        </div>
        <Card title={t('Update Case')}>
          <div className="stack" style={{ gap: 14 }}>
            <Field label={t('Status')}><select className="select" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>{[c.status, ...(INSURANCE_FLOW[c.status] || [])].map((s) => <option key={s} value={s}>{t(s)}</option>)}</select></Field>
            <Field label={t('Due date')}><input type="date" className="input" value={f.due} onChange={(e) => setF({ ...f, due: e.target.value })} /></Field>
            <Field label={t('Outcome')}><select className="select" value={f.outcome} onChange={(e) => setF({ ...f, outcome: e.target.value })}>{['', 'Awaiting documents', 'Policy details incomplete', 'Forwarded to Etiqa', 'Renewal quotation sent', 'Answered', 'Claim update provided'].map((o) => <option key={o} value={o}>{o ? t(o) : '—'}</option>)}</select></Field>
            <Field label={t('Attach doc')}><FileDrop value={doc} onChange={setDoc} label={t('Upload supporting file')} /></Field>
            <button className="btn btn-primary btn-lg btn-block" onClick={save}>{t('Save & Notify Member')}</button>
          </div>
        </Card>
      </div>
    </>
  )
}

export function ChatLogs() {
  const { db } = useStore(); const { t, lang } = useLang()
  const [q, setQ] = useState(''); const [intent, setIntent] = useState(''); const [out, setOut] = useState(''); const [sel, setSel] = useState(null)
  const intents = [...new Set(db.sessions.map((s) => s.intent).filter(Boolean))]
  const rows = db.sessions.filter((s) => !q || `${s.id} ${s.intent} ${s.messages.map((m) => m.text).join(' ')}`.toLowerCase().includes(q.toLowerCase())).filter((s) => !intent || s.intent === intent).filter((s) => !out || s.outcome === out)
  const cur = db.sessions.find((s) => s.id === (sel || rows[0]?.id))
  const stats = { n: db.sessions.length, esc: db.sessions.filter((s) => s.outcome === 'Escalated').length, avg: db.sessions.reduce((a, s) => a + (s.confidence || 0), 0) / (db.sessions.length || 1) }
  return (
    <>
      <PageHead title={t('Chatbot Session Logs')} actions={<button className="btn btn-ghost btn-sm" onClick={() => downloadFile('chat-logs.csv', toCSV(db.sessions.flatMap((s) => s.messages.map((m) => ({ session: s.id, from: m.from, text: m.text, intent: m.intent || '', confidence: m.conf ?? '', at: m.at })))))}><Download size={14} />CSV</button>} />
      <div className="content">
        <div className="grid g3" style={{ marginBottom: 18 }}>
          <Stat value={stats.n} label={t('Sessions logged')} tone="blue" icon={MessagesSquare} /><Stat value={`${Math.round((stats.esc / (stats.n || 1)) * 100)}%`} label={t('Escalation rate')} /><Stat value={stats.avg.toFixed(2)} label={t('Average intent confidence')} />
        </div>
        <div className="filters" style={{ gridTemplateColumns: '2fr 1fr 1fr' }}>
          <Field label={t('Search')}><SearchBox value={q} onChange={setQ} placeholder={t('Session ID, intent or keyword')} /></Field>
          <Field label={t('Intent')}><select className="select" value={intent} onChange={(e) => setIntent(e.target.value)}><option value="">{t('All intents')}</option>{intents.map((i) => <option key={i}>{i}</option>)}</select></Field>
          <Field label={t('Outcome')}><select className="select" value={out} onChange={(e) => setOut(e.target.value)}><option value="">{t('All')}</option>{['Answered', 'Escalated', 'Redirected'].map((o) => <option key={o} value={o}>{t(o)}</option>)}</select></Field>
        </div>
        <div className="split-wide" style={{ gridTemplateColumns: 'minmax(0,1.35fr) minmax(0,1fr)' }}>
          <DataTable rows={rows} onRow={(r) => setSel(r.id)} selected={cur?.id} pageSize={9} columns={[
            { key: 'id', label: 'Session', render: (r) => <span className="id">#{r.id}</span> },
            { key: 'intent', label: 'Intent', render: (r) => <span className="mono">{r.intent}</span> },
            { key: 'lang', label: 'Lang', render: (r) => r.lang?.toUpperCase() },
            { key: 'confidence', label: 'Conf.', className: 'num', render: (r) => <span style={{ color: r.confidence < 0.7 ? 'var(--red)' : undefined }}>{r.confidence?.toFixed(2)}</span> },
            { key: 'outcome', label: 'Outcome', render: (r) => <Status s={r.outcome} /> },
          ]} />
          {cur && <div className="card" style={{ position: 'sticky', top: 80 }}>
            <div className="card-head"><div><h3>{t('Session')} #{cur.id}</h3><div className="tiny muted">{fmtDateTime(cur.started, lang)} · {db.users.find((u) => u.id === cur.userId)?.short}</div></div></div>
            <div className="card-pad">
              <div className="small"><b>{t('Intent')}:</b> <span className="mono">{cur.intent}</span></div>
              <div className="small muted">{t('Confidence')} {cur.confidence?.toFixed(2)} → {t(cur.outcome)}{cur.escalation ? ` (${t(cur.escalation.reason)})` : ''}</div>
              <div className="stack mt" style={{ gap: 8, maxHeight: 360, overflowY: 'auto' }}>
                {cur.messages.map((m, i) => m.from === 'system' ? <div key={i} className="bubble system">⚠ {t(m.text)}</div> : <div key={i} className={`bubble ${m.from === 'user' ? 'bot' : m.from === 'staff' ? 'user' : 'assist'}`} style={{ alignSelf: m.from === 'user' ? 'flex-start' : 'flex-end', maxWidth: '88%' }}>{m.from === 'staff' && <div className="tiny bold">{m.by}</div>}{m.text.replace(/\*\*/g, '')}{m.from === 'bot' && <div className="tiny" style={{ opacity: .8, marginTop: 3 }}>{m.intent} · {m.conf?.toFixed(2)}</div>}</div>)}
              </div>
            </div>
          </div>}
        </div>
      </div>
    </>
  )
}

export function Escalations() {
  const { db, staffChat, toast } = useStore(); const { t, lang } = useLang()
  const [filter, setFilter] = useState('open'); const [sel, setSel] = useState(null); const [text, setText] = useState('')
  const list = db.sessions.filter((s) => s.escalation).filter((s) => filter === 'all' || (filter === 'open' ? s.escalation.status !== 'Resolved' : s.escalation.status === 'Resolved'))
    .sort((a, b) => new Date(b.escalation.at) - new Date(a.escalation.at))
  const cur = db.sessions.find((s) => s.id === (sel || list[0]?.id))
  const member = cur && db.users.find((u) => u.id === cur.userId)
  const quick = lang === 'bm' ? ['Terima kasih, saya sedang semak kes anda.', 'Boleh kongsi nombor tiket atau polisi anda?', 'Saya telah buka aduan untuk anda.'] : ['Thanks, I am checking your case now.', 'Could you share your ticket or policy number?', 'I have opened a complaint ticket for you.']
  const send = (msg, close) => { if (!cur) return; staffChat(cur.id, msg, { close }); setText(''); if (close) toast(t('Conversation closed'), cur.id) }
  return (
    <>
      <PageHead title={t('Live Escalations')} sub={t('Chats handed over by the assistant (low confidence or member request)')} />
      <div className="content">
        <div className="pill-nav" style={{ marginBottom: 16 }}>{[['open', 'Open'], ['resolved', 'Resolved'], ['all', 'All']].map(([k, l]) => <button key={k} className={filter === k ? 'on' : ''} onClick={() => setFilter(k)}>{t(l)}</button>)}</div>
        <div className="split" style={{ gridTemplateColumns: '340px minmax(0,1fr)' }}>
          <div className="card">{list.length ? list.map((s) => { const u = db.users.find((x) => x.id === s.userId); const last = s.messages.filter((m) => m.from === 'user').slice(-1)[0]; return (
            <div key={s.id} className={`list-row click ${cur?.id === s.id ? 'sel' : ''}`} style={cur?.id === s.id ? { background: '#f6f8fc' } : undefined} onClick={() => setSel(s.id)}>
              <div style={{ flex: 1, minWidth: 0 }}><div className="row between"><span className="bold small">{u?.short} · #{s.id}</span><Status s={s.escalation.status} /></div>
                <div className="tiny muted" style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>"{last?.text}"</div>
                <div className="tiny muted">{t(s.escalation.reason)} · {timeAgo(s.escalation.at, t)}</div></div>
            </div>) }) : <Empty icon={Headset} title={t('No escalations')} body={t('Escalated chats will appear here in real time.')} />}</div>
          {cur ? <div className="card" style={{ display: 'flex', flexDirection: 'column', height: 'min(620px, calc(100vh - 220px))', minHeight: 440, overflow: 'hidden' }}>
            <div className="card-head"><User size={16} /><div><h3>{member?.name}</h3><div className="tiny muted">{member?.memberNo} · {member?.email} · {t('Sector')}: {t(member?.sector || '—')}</div></div>
              <div className="right row">{cur.escalation.staff && <span className="small muted">{t('Handled by')} {cur.escalation.staff}</span>}<Status s={cur.escalation.status} /></div></div>
            <div className="chat-body">
              {cur.messages.map((m, i) => m.from === 'system' ? <div key={i} className="bubble system">⚠ {t(m.text)}</div>
                : <div key={i} className={`bubble ${m.from === 'user' ? 'bot' : m.from === 'staff' ? 'user' : 'assist'}`} style={{ alignSelf: m.from === 'user' ? 'flex-start' : 'flex-end' }}>
                  <div className="tiny bold" style={{ opacity: .75 }}>{m.from === 'user' ? member?.short : m.from === 'staff' ? m.by : t('Assistant (bot)')}</div>{m.text.replace(/\*\*/g, '')}
                  {m.from === 'bot' && <div className="tiny" style={{ opacity: .7, marginTop: 3 }}>{m.intent} · conf {m.conf?.toFixed(2)}</div>}<div className="tiny" style={{ opacity: .6 }}>{fmtTime(m.at)}</div></div>)}
            </div>
            {cur.escalation.status !== 'Resolved' ? <div className="chat-foot">
              <div className="chips">{quick.map((q) => <button key={q} className="chip" onClick={() => setText(q)}>{q}</button>)}</div>
              <form className="chat-input" onSubmit={(e) => { e.preventDefault(); text.trim() && send(text.trim()) }}><input className="input" value={text} onChange={(e) => setText(e.target.value)} placeholder={t('Reply to member as staff...')} data-testid="staff-reply" /><button className="btn btn-blue" disabled={!text.trim()}><Send size={15} />{t('Send')}</button></form>
              <div className="row"><Link to="/staff/complaints" className="btn btn-ghost btn-sm">{t('Open complaint queue')}</Link><button className="btn btn-success btn-sm" onClick={() => send('', true)}><CheckCircle2 size={14} />{t('Mark resolved')}</button></div>
            </div> : <div className="chat-foot small muted">{t('This conversation is resolved.')}</div>}
          </div> : <div className="card"><Empty icon={Headset} title={t('Select a conversation')} /></div>}
        </div>
      </div>
    </>
  )
}
