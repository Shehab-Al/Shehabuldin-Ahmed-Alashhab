import { useState, useMemo, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { FileWarning, Inbox, ShieldCheck, CalendarClock, Plus, Download, Sparkles, Power, RotateCcw, FileText, Timer, Star, Gauge, Mail, RefreshCw, Database, TrendingUp, Trash2 } from 'lucide-react'
import { useStore } from '../store.jsx'
import { useLang } from '../i18n.jsx'
import { PageHead, Card, Status, Priority, Field, SearchBox, DataTable, Stat, Modal, ConfirmButton, BarChart, Donut, Empty, LineChart, Meter } from '../components/ui.jsx'
import { fmtDate, fmtDateTime, daysUntil, downloadFile, toCSV, isHosted } from '../util.js'
import { CONFIDENCE_THRESHOLD, ESCALATION_THRESHOLD, INTENTS, isOverdue, slaMet } from '../constants.js'

const SERIES = ['var(--s1)', 'var(--s2)', 'var(--s3)', 'var(--s4)', 'var(--s5)', '#9aa1ad']
const MONTHS = { en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], bm: ['Jan', 'Feb', 'Mac', 'Apr', 'Mei', 'Jun', 'Jul', 'Ogo', 'Sep', 'Okt', 'Nov', 'Dis'] }
const hours = (a, b) => (new Date(b) - new Date(a)) / 3600000
const mean = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : null)

/** Service analytics computed from live database records */
export function useAnalytics(range = '0') {
  const { db } = useStore()
  return useMemo(() => {
    const inRange = (iso) => range === '0' || (Date.now() - new Date(iso)) / 86400000 <= +range
    const comps = db.complaints.filter((c) => inRange(c.created))
    const ins = db.insurance.filter((c) => inRange(c.created))
    const resolved = comps.filter((c) => c.resolvedAt)
    const slaKnown = resolved.map(slaMet).filter((x) => x !== null)
    const csat = comps.filter((c) => c.csat).map((c) => c.csat)
    const staff = db.staffList.map((s) => {
      const mine = comps.filter((c) => c.assignee === s); const done = mine.filter((c) => c.resolvedAt)
      const met = done.map(slaMet).filter((x) => x !== null)
      return { id: s, name: s, assigned: mine.length, open: mine.filter((c) => !['Resolved', 'Closed', 'Cancelled'].includes(c.status)).length, resolved: done.length,
        avgHours: mean(done.map((c) => hours(c.created, c.resolvedAt))), sla: met.length ? met.filter(Boolean).length / met.length : null,
        csat: mean(mine.filter((c) => c.csat).map((c) => c.csat)), overdue: mine.filter(isOverdue).length }
    })
    return {
      comps, ins, resolved, unresolved: comps.filter((c) => !['Resolved', 'Closed', 'Cancelled'].includes(c.status)), overdue: comps.filter(isOverdue),
      slaRate: slaKnown.length ? slaKnown.filter(Boolean).length / slaKnown.length : null, csat: mean(csat), csatN: csat.length,
      avgHours: mean(resolved.map((c) => hours(c.created, c.resolvedAt))), triage: comps.filter((c) => c.manualTriage && !['Resolved', 'Closed'].includes(c.status)),
      openIns: ins.filter((c) => !['Resolved', 'Closed'].includes(c.status)), staff,
      aiAgree: (() => { const v = comps.filter((c) => c.verified && c.aiCategory); return v.length ? v.filter((c) => c.aiCategory === c.category).length / v.length : null })(),
    }
  }, [db, range])
}

export function AdminDashboard() {
  const { db } = useStore(); const { t, lang } = useLang(); const nav = useNavigate()
  const [range, setRange] = useState('0')
  const A = useAnalytics(range)
  const due = db.policies.map((p) => ({ ...p, n: daysUntil(p.renewal), member: db.users.find((u) => u.id === p.memberId)?.short })).filter((p) => p.n >= 0 && p.n <= 30).sort((a, b) => a.n - b.n)
  const now = new Date(); const weeks = [...Array(8)].map((_, i) => { const end = new Date(now - (7 - i) * 7 * 86400000); return { end, start: new Date(end - 7 * 86400000) } })
  const trendIn = weeks.map(({ start, end }) => ({ k: fmtDate(end.toISOString(), lang), v: db.complaints.filter((c) => new Date(c.created) > start && new Date(c.created) <= end).length }))
  const trendOut = weeks.map(({ start, end }) => db.complaints.filter((c) => c.resolvedAt && new Date(c.resolvedAt) > start && new Date(c.resolvedAt) <= end).length)
  const cats = db.categories.map((c, i) => ({ k: t(c.name), v: A.comps.filter((x) => x.category === c.name).length, color: SERIES[i % SERIES.length] })).filter((x) => x.v)
  const high = A.unresolved.filter((c) => ['High', 'Urgent'].includes(c.priority) || isOverdue(c)).sort((a, b) => (isOverdue(b) - isOverdue(a)) || (new Date(a.dueAt) - new Date(b.dueAt)))
  const pct = (x) => (x == null ? '—' : `${Math.round(x * 100)}%`)
  return (
    <>
      <PageHead title={t('Service Performance Overview')} sub={t('Live from the database')} actions={
        <select className="select" style={{ height: 34, width: 'auto' }} value={range} onChange={(e) => setRange(e.target.value)} aria-label={t('Date range')}><option value="0">{t('All time')}</option><option value="7">{t('Last 7 days')}</option><option value="30">{t('Last 30 days')}</option><option value="90">{t('Last 90 days')}</option></select>} />
      <div className="content">
        <div className="grid g4 keep2">
          <Stat value={A.comps.length} label={t('Total Complaints')} icon={Inbox} tone="blue" delta={t('{n} unresolved', { n: A.unresolved.length })} />
          <Stat value={pct(A.slaRate)} label={t('Resolved within SLA')} icon={Timer} tone={A.slaRate == null || A.slaRate >= 0.8 ? 'green' : 'amber'} delta={A.overdue.length ? t('{n} overdue now', { n: A.overdue.length }) : t('None overdue')} deltaColor={A.overdue.length ? 'var(--red)' : 'var(--green)'} onClick={() => nav('/admin/complaints?overdue=1')} />
          <Stat value={A.csat ? A.csat.toFixed(1) + ' / 5' : '—'} label={t('Member satisfaction (CSAT)')} icon={Star} tone="amber" delta={t('{n} ratings', { n: A.csatN })} />
          <Stat value={A.avgHours ? (A.avgHours < 48 ? `${A.avgHours.toFixed(0)} h` : `${(A.avgHours / 24).toFixed(1)} d`) : '—'} label={t('Average resolution time')} icon={Gauge} tone="violet" delta={t('{n} resolved', { n: A.resolved.length })} />
        </div>
        <div className="grid g4 keep2 mt">
          <Stat value={A.openIns.length} label={t('Open Insurance')} icon={ShieldCheck} tone="teal" small onClick={() => nav('/staff/insurance')} />
          <Stat value={due.length} label={t('Renewals Due (30d)')} icon={CalendarClock} tone="amber" small />
          <Stat value={A.triage.length} label={t('Awaiting manual triage')} icon={FileWarning} tone="red" small />
          <Stat value={pct(A.aiAgree)} label={t('AI category confirmed by staff')} icon={Sparkles} tone="violet" small onClick={() => nav('/admin/ai')} />
        </div>
        <div className="grid mt" style={{ gridTemplateColumns: 'minmax(0,1.3fr) minmax(0,1fr)' }}>
          <Card title={t('Complaints received vs resolved')} right={<span className="tiny muted">{t('per week, last 8 weeks')}</span>}>
            <LineChart labels={trendIn.map((x) => x.k)} series={[{ name: t('Received'), color: 'var(--s1)', values: trendIn.map((x) => x.v) }, { name: t('Resolved'), color: 'var(--s3)', values: trendOut }]} />
          </Card>
          <Card title={t('Category Breakdown')}>{cats.length ? <Donut data={cats} /> : <Empty title={t('No data for the selected filter')} />}</Card>
        </div>
        <Card title={t('Staff performance')} className="mt" pad={false} right={<span className="tiny muted">{t('SLA = resolved before the category target date')}</span>}>
          <div className="table-wrap"><table className="table"><thead><tr><th>{t('Staff')}</th><th>{t('Assigned')}</th><th>{t('Open')}</th><th>{t('Overdue')}</th><th>{t('Resolved')}</th><th>{t('Avg. resolution')}</th><th>{t('SLA met')}</th><th>{t('CSAT')}</th></tr></thead>
            <tbody>{A.staff.map((s) => <tr key={s.id}><td className="bold">{s.name}</td><td className="num">{s.assigned}</td><td className="num">{s.open}</td><td className="num" style={{ color: s.overdue ? 'var(--red)' : undefined, fontWeight: s.overdue ? 700 : 400 }}>{s.overdue}</td><td className="num">{s.resolved}</td>
              <td className="num">{s.avgHours ? (s.avgHours < 48 ? `${s.avgHours.toFixed(0)} h` : `${(s.avgHours / 24).toFixed(1)} d`) : '—'}</td><td style={{ minWidth: 130 }}>{s.sla == null ? '—' : <Meter value={s.sla} />}</td><td className="num">{s.csat ? `${s.csat.toFixed(1)} ★` : '—'}</td></tr>)}</tbody></table></div>
        </Card>
        <div className="grid g2 mt">
          <Card title={t('Needs attention')} pad={false} right={<span className="tiny muted">{t('overdue or high priority')}</span>}>
            {high.length ? <table className="table"><thead><tr><th>{t('Ticket')}</th><th>{t('Category')}</th><th>{t('Due')}</th><th>{t('Status')}</th></tr></thead>
              <tbody>{high.slice(0, 6).map((c) => <tr key={c.id} className="click" onClick={() => nav(`/admin/complaint/${c.id}`)}><td className="id">#{c.id}</td><td>{t(c.category)}</td><td style={{ color: isOverdue(c) ? 'var(--red)' : undefined, fontWeight: isOverdue(c) ? 700 : 400 }}>{isOverdue(c) ? t('Overdue') : fmtDate(c.dueAt, lang)}</td><td><Status s={c.status} /></td></tr>)}</tbody></table>
              : <Empty title={t('Nothing urgent')} />}
          </Card>
          <Card title={t('Renewals Due')} pad={false}>
            {due.length ? <table className="table"><thead><tr><th>{t('Policy')}</th><th>{t('Member')}</th><th>{t('Product')}</th><th>{t('Due in')}</th></tr></thead>
              <tbody>{due.slice(0, 6).map((p) => <tr key={p.id}><td className="id">{p.policyNo}</td><td>{p.member}</td><td>{t(p.product)}</td><td style={{ color: p.n <= 7 ? 'var(--red)' : undefined, fontWeight: p.n <= 7 ? 700 : 400 }}>{t('{n} days', { n: p.n })}</td></tr>)}</tbody></table>
              : <Empty title={t('No renewals in the next 30 days')} />}
          </Card>
        </div>
      </div>
    </>
  )
}

export function Categories() {
  const { db, saveCategory, deleteCategory, toast } = useStore(); const { t } = useLang()
  const [q, setQ] = useState(''); const [edit, setEdit] = useState(null); const [err, setErr] = useState('')
  const rows = db.categories.filter((c) => !q || (c.name + c.description).toLowerCase().includes(q.toLowerCase())).map((c) => ({ ...c, count: db.complaints.filter((x) => x.category === c.name).length }))
  const save = async () => { if (!edit.name.trim()) return setErr(t('Name is required.')); const r = await saveCategory(edit); if (!r.ok) return setErr(t(r.error)); setEdit(null); setErr(''); toast(t('Category saved')) }
  return (
    <>
      <PageHead title={t('Manage Complaint Categories')} />
      <div className="content">
        <div className="row between" style={{ marginBottom: 16 }}><div style={{ width: 360 }}><SearchBox value={q} onChange={setQ} placeholder={t('Search categories')} /></div><button className="btn btn-primary" onClick={() => setEdit({ name: '', description: '', active: true, sla: 5 })}><Plus size={15} />{t('Add Category')}</button></div>
        <DataTable rows={rows} columns={[
          { key: 'name', label: 'Category', render: (r) => <b>{t(r.name)}</b> },
          { key: 'description', label: 'Description', render: (r) => t(r.description) },
          { key: 'count', label: 'Complaints', className: 'num' },
          { key: 'sla', label: 'SLA (days)', className: 'num' },
          { key: 'active', label: 'Status', render: (r) => <Status s={r.active ? 'Active' : 'Inactive'} /> },
          { key: 'actions', label: 'Actions', sort: false, render: (r) => <div className="row" style={{ gap: 14 }}><button className="link-btn" onClick={() => setEdit(r)}>{t('Edit')}</button>
            <ConfirmButton className="link-btn danger" confirmText={r.count ? t('This category has {n} complaints. Deactivate it instead of deleting to keep history.', { n: r.count }) : t('Delete "{n}"?', { n: r.name })} onConfirm={async () => { await deleteCategory(r.id); toast(r.count ? t('Category deactivated') : t('Category deleted')) }}>{t('Delete')}</ConfirmButton></div> },
        ]} />
        <p className="tiny muted mt">{t('Note: the AI classifier is trained on the 5 core categories. New categories are available for manual assignment and should be added to the training data before the next retraining cycle.')}</p>
      </div>
      {edit && <Modal title={edit.id ? t('Edit category') : t('Add category')} onClose={() => { setEdit(null); setErr('') }} footer={<><button className="btn btn-ghost" onClick={() => setEdit(null)}>{t('Cancel')}</button><button className="btn btn-primary" onClick={save}>{t('Save')}</button></>}>
        <div className="stack">
          <Field label={t('Name')} req error={err}><input className="input" value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} autoFocus /></Field>
          <Field label={t('Description')}><input className="input" value={edit.description} onChange={(e) => setEdit({ ...edit, description: e.target.value })} /></Field>
          <Field label={t('Target resolution (days)')}><input className="input" type="number" min={1} value={edit.sla} onChange={(e) => setEdit({ ...edit, sla: +e.target.value })} /></Field>
          <label className="check"><input type="checkbox" checked={edit.active} onChange={(e) => setEdit({ ...edit, active: e.target.checked })} />{t('Active')}</label>
        </div></Modal>}
    </>
  )
}

export function KnowledgeBase() {
  const { db, saveArticle, deleteArticle, recognise, toast } = useStore(); const { t } = useLang()
  const [q, setQ] = useState(''); const [sel, setSel] = useState(db.kb[0]?.id); const [draft, setDraft] = useState(null); const [test, setTest] = useState('')
  const rows = db.kb.filter((a) => !q || `${a.intent} ${a.title} ${a.answer_en} ${a.answer_bm}`.toLowerCase().includes(q.toLowerCase()))
  const cur = draft || db.kb.find((a) => a.id === sel)
  const [tr, setTr] = useState(null)
  useEffect(() => { if (!test.trim()) { setTr(null); return } const id = setTimeout(() => recognise(test).then(setTr).catch(() => {}), 300); return () => clearTimeout(id) }, [test]) // eslint-disable-line
  return (
    <>
      <PageHead title={t('Knowledge Base & Chatbot FAQ')} />
      <div className="content">
        <div className="row between" style={{ marginBottom: 16 }}><div style={{ width: 360 }}><SearchBox value={q} onChange={setQ} placeholder={t('Search articles / intents')} /></div><button className="btn btn-primary" onClick={() => setDraft({ intent: INTENTS[0], title: '', answer_en: '', answer_bm: '', active: true })}><Plus size={15} />{t('Add Article')}</button></div>
        <div className="split-wide">
          <DataTable rows={rows} onRow={(r) => { setSel(r.id); setDraft(null) }} selected={cur?.id} columns={[
            { key: 'intent', label: 'Intent', render: (r) => <span className="mono">{r.intent}</span> },
            { key: 'title', label: 'Article title' },
            { key: 'lang', label: 'Lang', sort: false, render: () => 'BM/EN' },
            { key: 'active', label: 'Status', render: (r) => <Status s={r.active ? 'Active' : 'Inactive'} /> },
          ]} />
          {cur && <Card title={draft && !draft.id ? t('New Article') : t('Edit Article')}>
            <ArticleForm key={cur.id || 'new'} a={cur} onSave={(a) => { if (!a.title.trim() || !a.answer_en.trim() || !a.answer_bm.trim()) return toast(t('Title and both answers are required'), '', 'err'); saveArticle(a).then((r) => { if (!r.ok) return toast(t('Could not save'), t(r.error), 'err'); setDraft(null); toast(t('Article saved'), t('The chatbot now uses the updated answer.')) }) }}
              onDelete={cur.id ? () => { deleteArticle(cur.id); setSel(db.kb[0]?.id); toast(t('Article deleted')) } : null} />
          </Card>}
        </div>
        <Card title={t('Test the intent recogniser')} className="mt" right={<span className="tiny muted">{t('escalates below {th}', { th: ESCALATION_THRESHOLD })}</span>}>
          <input className="input" value={test} onChange={(e) => setTest(e.target.value)} placeholder={t('Type a member question in BM or EN…')} />
          {tr && <div className="row mt-s"><span className="mono small">{tr.intent}</span><span className={`badge ${tr.confidence >= ESCALATION_THRESHOLD ? 'b-conf' : 'b-urgent'}`}>conf {tr.confidence.toFixed(2)}</span><span className="small muted">{tr.confidence >= ESCALATION_THRESHOLD ? t('→ answer from KB') : t('→ escalate to staff')}</span></div>}
        </Card>
      </div>
    </>
  )
}
function ArticleForm({ a, onSave, onDelete }) {
  const { t } = useLang(); const [f, setF] = useState(a)
  return <div className="stack" style={{ gap: 14 }}>
    <Field label={t('Intent')}><select className="select mono" value={f.intent} onChange={(e) => setF({ ...f, intent: e.target.value })}>{INTENTS.map((i) => <option key={i}>{i}</option>)}</select></Field>
    <Field label={t('Title')}><input className="input" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
    <Field label={t('Answer (BM)')}><textarea className="textarea" style={{ minHeight: 90 }} value={f.answer_bm} onChange={(e) => setF({ ...f, answer_bm: e.target.value })} /></Field>
    <Field label={t('Answer (EN)')}><textarea className="textarea" style={{ minHeight: 90 }} value={f.answer_en} onChange={(e) => setF({ ...f, answer_en: e.target.value })} /></Field>
    <label className="check"><input type="checkbox" checked={f.active} onChange={(e) => setF({ ...f, active: e.target.checked })} />{t('Active (used by chatbot)')}</label>
    <div className="row"><button className="btn btn-primary" onClick={() => onSave(f)}>{t('Save Article')}</button>{onDelete && <ConfirmButton className="btn btn-danger" onConfirm={onDelete}>{t('Delete')}</ConfirmButton>}</div>
  </div>
}

export function UsersAdmin() {
  const { db, saveUser, resetUserPassword, toast } = useStore(); const { t } = useLang()
  const [q, setQ] = useState(''); const [role, setRole] = useState(''); const [st, setSt] = useState(''); const [edit, setEdit] = useState(null); const [err, setErr] = useState('')
  const rows = db.users.filter((u) => !q || `${u.name} ${u.email} ${u.id} ${u.memberNo || ''}`.toLowerCase().includes(q.toLowerCase())).filter((u) => !role || u.role === role).filter((u) => !st || u.status === st)
  const RL = { member: 'Member', staff: 'CODEX Staff', admin: 'Administrator' }
  const save = async () => { if (!edit.name.trim() || !/^\S+@\S+\.\S+$/.test(edit.email)) return setErr(t('Name and a valid email are required.')); const r = await saveUser(edit); if (!r.ok) return setErr(t(r.error)); setEdit(null); setErr(''); toast(t('User saved'), edit.id ? '' : t('Temporary password: demo123')) }
  return (
    <>
      <PageHead title={t('User Accounts')} sub={t('{n} users', { n: rows.length })} />
      <div className="content">
        <div className="filters" style={{ gridTemplateColumns: '2fr 1fr 1fr auto' }}>
          <Field label={t('Search')}><SearchBox value={q} onChange={setQ} placeholder={t('Name, email or ID')} /></Field>
          <Field label={t('Role')}><select className="select" value={role} onChange={(e) => setRole(e.target.value)}><option value="">{t('All roles')}</option>{Object.entries(RL).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}</select></Field>
          <Field label={t('Status')}><select className="select" value={st} onChange={(e) => setSt(e.target.value)}><option value="">{t('All')}</option><option value="Active">{t('Active')}</option><option value="Inactive">{t('Inactive')}</option></select></Field>
          <button className="btn btn-primary" onClick={() => setEdit({ name: '', email: '', role: 'member', status: 'Active', phone: '', sector: 'Government' })}><Plus size={15} />{t('Add User')}</button>
        </div>
        <DataTable rows={rows} pageSize={10} columns={[
          { key: 'name', label: 'Name', render: (r) => <b>{r.name}</b> },
          { key: 'email', label: 'Email' },
          { key: 'role', label: 'Role', render: (r) => t(RL[r.role]) },
          { key: 'status', label: 'Status', render: (r) => <Status s={r.status} /> },
          { key: 'actions', label: 'Actions', sort: false, render: (r) => <div className="row" style={{ gap: 14 }}><button className="link-btn" onClick={() => setEdit(r)}>{t('Edit')}</button>
            <ConfirmButton className="link-btn" confirmText={t('Reset password for {e}? A temporary password will be emailed.', { e: r.email })} onConfirm={async () => { const res = await resetUserPassword(r.id); toast(t('Password reset'), res.temporary ? t('Temporary password: {p}', { p: res.temporary }) : t('A temporary password was emailed.')) }}>{t('Reset')}</ConfirmButton></div> },
        ]} />
      </div>
      {edit && <Modal title={edit.id ? t('Edit user') : t('Add user')} onClose={() => { setEdit(null); setErr('') }} footer={<><button className="btn btn-ghost" onClick={() => setEdit(null)}>{t('Cancel')}</button><button className="btn btn-primary" onClick={save}>{t('Save')}</button></>}>
        <div className="form-grid">
          <Field className="full" label={t('Full name')} req><input className="input" value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></Field>
          <Field className="full" label={t('Email')} req error={err}><input className="input" value={edit.email} onChange={(e) => setEdit({ ...edit, email: e.target.value })} /></Field>
          <Field label={t('Role')}><select className="select" value={edit.role} onChange={(e) => setEdit({ ...edit, role: e.target.value })}>{Object.entries(RL).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}</select></Field>
          <Field label={t('Status')}><select className="select" value={edit.status} onChange={(e) => setEdit({ ...edit, status: e.target.value })}><option value="Active">{t('Active')}</option><option value="Inactive">{t('Inactive')}</option></select></Field>
          <Field label={t('Phone')}><input className="input" value={edit.phone || ''} onChange={(e) => setEdit({ ...edit, phone: e.target.value })} /></Field>
          {edit.role === 'member' && <Field label={t('Sector')}><select className="select" value={edit.sector || ''} onChange={(e) => setEdit({ ...edit, sector: e.target.value })}>{['Government', 'Private', 'Self-employed'].map((x) => <option key={x} value={x}>{t(x)}</option>)}</select></Field>}
        </div></Modal>}
    </>
  )
}

export function NotificationTemplates() {
  const { db, saveTemplate, setSetting, toast } = useStore(); const { t } = useLang()
  const [sel, setSel] = useState(db.templates[0].id); const cur = db.templates.find((x) => x.id === sel); const [f, setF] = useState(cur)
  const pick = (id) => { setSel(id); setF(db.templates.find((x) => x.id === id)) }
  const sample = { name: 'Encik Ahmed', ticket: '#CMP-1043', status: 'In Progress', product: 'Motor Takaful', days: 12, policy: 'ETQ-2025-00231', date: '10 Dec 2026', ref: '#INS-0312' }
  const fill = (s) => s.replace(/\{(\w+)\}/g, (_, k) => sample[k] ?? `{${k}}`)
  return (
    <>
      <PageHead title={t('Notification Templates & Rules')} />
      <div className="content">
        <div className="grid g3" style={{ marginBottom: 18 }}>
          <div className="card card-pad"><div className="bold small">{t('Renewal reminders')}</div><div className="small muted">{t('Sent 30, 14 and 3 days before policy renewal')}</div></div>
          <div className="card card-pad"><div className="bold small">{t('Status-change alerts')}</div><div className="small muted">{t('Sent on every complaint / insurance status change')}</div></div>
          <div className="card card-pad row between" style={{ flexWrap: 'nowrap' }}><div><div className="bold small">{t('OTP for staff & admin logins')}</div><div className="small muted">{t('Two-factor verification by email')}</div></div><button className={`switch ${db.settings.otpForStaff ? 'on' : ''}`} aria-pressed={db.settings.otpForStaff} aria-label={t('OTP for staff & admin logins')} onClick={() => setSetting('otpForStaff', !db.settings.otpForStaff)} /></div>
        </div>
        <div className="split" style={{ gridTemplateColumns: 'minmax(0,1fr) minmax(0,1.2fr)' }}>
          <DataTable rows={db.templates} onRow={(r) => pick(r.id)} selected={sel} columns={[
            { key: 'event', label: 'Event', render: (r) => <b>{t(r.event)}</b> },
            { key: 'channel', label: 'Channel', render: (r) => t(r.channel) },
            { key: 'active', label: 'Status', render: (r) => <Status s={r.active ? 'Active' : 'Inactive'} /> },
          ]} />
          <Card title={t(f.event)} key={f.id}>
            <div className="stack" style={{ gap: 14 }}>
              <div className="form-grid"><Field label={t('Channel')}><select className="select" value={f.channel} onChange={(e) => setF({ ...f, channel: e.target.value })}>{['Email + In-app', 'Email + SMS', 'In-app', 'Email'].map((c) => <option key={c} value={c}>{t(c)}</option>)}</select></Field>
                <Field label={t('Subject')}><input className="input" value={f.subject} onChange={(e) => setF({ ...f, subject: e.target.value })} /></Field></div>
              <Field label={t('Message (EN)')}><textarea className="textarea" style={{ minHeight: 80 }} value={f.body_en} onChange={(e) => setF({ ...f, body_en: e.target.value })} /></Field>
              <Field label={t('Message (BM)')}><textarea className="textarea" style={{ minHeight: 80 }} value={f.body_bm} onChange={(e) => setF({ ...f, body_bm: e.target.value })} /></Field>
              <div className="hint">{t('Placeholders')}: {'{name} {ticket} {status} {product} {days} {policy} {date} {ref}'}</div>
              <div className="msg"><div className="who">{t('Preview')} · {fill(f.subject)}</div><p>{fill(f.body_en)}</p><p className="muted">{fill(f.body_bm)}</p></div>
              <div className="row"><label className="check"><input type="checkbox" checked={f.active} onChange={(e) => setF({ ...f, active: e.target.checked })} />{t('Active')}</label><button className="btn btn-primary" style={{ marginLeft: 'auto' }} onClick={async () => { const r = await saveTemplate(f); r.ok ? toast(t('Template saved')) : toast(t('Could not save'), t(r.error), 'err') }}>{t('Save Template')}</button></div>
            </div>
          </Card>
        </div>
      </div>
    </>
  )
}


function ConfMatrix({ ev, short }) {
  const max = Math.max(...ev.cm.flat(), 1)
  return <div className="table-wrap"><table className="cm"><thead><tr><th className="tiny muted" style={{ textAlign: 'left' }}>actual ↓ / predicted →</th>{ev.labels.map((l) => <th key={l} className="tiny" title={l}>{short(l)}</th>)}</tr></thead>
    <tbody>{ev.cm.map((row, i) => <tr key={i}><th className="tiny" style={{ textAlign: 'left', whiteSpace: 'nowrap' }}>{short(ev.labels[i])}</th>{row.map((v, j) => <td key={j} style={{ background: v ? (i === j ? `rgba(37,125,224,${0.15 + 0.75 * v / max})` : `rgba(244,114,48,${0.2 + 0.6 * v / max})`) : '#f7f8fa', color: v / max > 0.55 && i === j ? '#fff' : 'var(--ink)' }}>{v}</td>)}</tr>)}</tbody></table></div>
}

export function AIPerformance() {
  const { db, setSetting, aiMetrics, retrain, classify, toast } = useStore(); const { t } = useLang()
  const [M, setM] = useState(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  const [tab, setTab] = useState('clf'); const [s, setS] = useState('Charged twice'); const [d, setD] = useState('My premium was deducted twice this month, please refund')
  const [live, setLive] = useState(null)
  const load = () => aiMetrics().then(setM).catch((e) => setErr(e.message))
  useEffect(() => { load() }, []) // eslint-disable-line
  useEffect(() => { const id = setTimeout(() => classify(s, d).then(setLive).catch(() => {}), 350); return () => clearTimeout(id) }, [s, d, db.settings.aiOutage]) // eslint-disable-line
  const pct = (x) => (x * 100).toFixed(1) + '%'
  const pass = (ok) => <span className={`badge ${ok ? 'b-resolved' : 'b-urgent'}`}>{ok ? t('Target met') : t('Below target')}</span>
  const shortCat = (l) => ({ 'Payment / Premium': 'Payment', 'Service Delay': 'Delay', 'Technical Issue': 'Technical', 'Insurance / Takaful': 'Insurance', 'General Enquiries': 'General', check_complaint_status: 'status', submit_insurance_enquiry: 'insurance', ask_renewal_date: 'renewal', ask_discount_eligibility: 'discount', escalate_to_staff: 'escalate', greeting_general: 'greeting' }[l] || l)
  const doRetrain = async () => { setBusy(true); try { const m = await retrain(); toast(t('Model retrained'), t('Macro F1 {f} on the held-out test set', { f: m.lr.macroF1.toFixed(3) })); await load() } catch (e) { toast(t('Retraining failed'), e.message, 'err') } setBusy(false) }
  if (err) return <div className="content"><div className="alert err">{err}</div></div>
  if (!M) return <><PageHead title={t('AI Model Performance')} /><div className="content"><div className="skeleton" style={{ height: 120 }} /><div className="skeleton mt" style={{ height: 300 }} /></div></>
  const m = M.classifier, c = M.chatbot
  return (
    <>
      <PageHead title={t('AI Model Performance')} sub={t('Evaluated on held-out test data (SRS NFR 7.1–7.3)')} />
      <div className="content">
        <div className={`alert ${db.settings.aiOutage ? 'err' : 'info'}`} style={{ marginBottom: 18 }}>
          <Power size={16} /><span style={{ flex: 1 }}><b>{t('Classifier service')}: {db.settings.aiOutage ? t('SIMULATED OUTAGE') : t('Online')}</b> — {t('Toggle to demonstrate NFR 3.2: complaints are still accepted and flagged for manual categorisation when the classifier is unavailable.')}</span>
          <button className={`switch ${!db.settings.aiOutage ? 'on' : ''}`} aria-label={t('Classifier online')} onClick={() => setSetting('aiOutage', !db.settings.aiOutage)} data-testid="outage-toggle" />
        </div>
        <div className="tabs">{[['clf', 'Complaint classifier'], ['bot', 'Chatbot intent model'], ['ver', 'Model versions & retraining']].map(([k, l]) => <button key={k} className={`tab ${tab === k ? 'on' : ''}`} onClick={() => setTab(k)}>{t(l)}</button>)}</div>
        {tab === 'clf' && <>
          <div className="grid g4 keep2">
            <Stat value={m.lr.macroF1.toFixed(3)} label={t('Macro F1 (Logistic Regression)')} tone="blue" delta={<>{t('target 0.70–0.80')} {pass(m.lr.macroF1 >= 0.7)}</>} />
            <Stat value={pct(m.lr.accuracy)} label={t('Accuracy on test set')} tone="green" delta={`n = ${m.dataset.test}`} />
            <Stat value={m.nb.macroF1.toFixed(3)} label={t('Macro F1 (Naive Bayes baseline)')} tone="violet" />
            <Stat value={pct(m.lowConfidenceRate)} label={t('Routed to manual triage (conf < {th})', { th: CONFIDENCE_THRESHOLD })} tone="amber" delta={t('{a} accuracy on auto-routed', { a: pct(m.autoAccuracy) })} />
          </div>
          <div className="grid g2 mt">
            <Card title={t('Confusion matrix — test set')}><ConfMatrix ev={m.lr} short={shortCat} /></Card>
            <Card title={t('Per-class metrics')} pad={false}><table className="table"><thead><tr><th>{t('Category')}</th><th>P</th><th>R</th><th>F1</th><th>n</th></tr></thead><tbody>{m.lr.per.map((p) => <tr key={p.label}><td>{t(p.label)}</td><td className="num">{p.precision.toFixed(2)}</td><td className="num">{p.recall.toFixed(2)}</td><td className="num bold">{p.f1.toFixed(2)}</td><td className="num">{p.support}</td></tr>)}</tbody></table></Card>
          </div>
          <div className="grid g2 mt">
            <Card title={t('Confidence distribution (test set)')}><BarChart data={m.confidenceHistogram.map((v, i) => ({ k: (i / 10).toFixed(1), v, highlight: i < 6 }))} height={170} />
              <div className="tiny muted">{t('Dark bars = below the 0.60 threshold → manual triage')}</div></Card>
            <Card title={t('Most indicative terms per category')} pad={false}><table className="table"><tbody>{m.topTerms.map((x) => <tr key={x.category}><td className="bold small" style={{ whiteSpace: 'nowrap' }}>{t(x.category)}</td><td className="mono small">{x.terms.join(', ')}</td></tr>)}</tbody></table></Card>
          </div>
          <div className="grid g2 mt">
            <Card title={t('Dataset & pipeline')}><ul className="small" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.9 }}>
              <li>{t('{n} labelled complaints · {c} classes · {bm} BM / {en} EN (synthetic, CODEX-style)', { n: m.dataset.total, c: m.dataset.classes, bm: m.dataset.bm, en: m.dataset.en })}{m.dataset.extra_verified ? ` + ${m.dataset.extra_verified} ${t('staff-verified')}` : ''}</li>
              <li>{t('80/20 split with unseen phrasing templates held out for testing')} ({m.dataset.train}/{m.dataset.test})</li>
              <li>{t('Pre-processing: lowercase, punctuation removal, tokenisation, BM+EN stop-words, affix stemming, bigrams')}</li>
              <li>{t('TF-IDF features ({v} terms) → Multinomial NB & Logistic Regression', { v: m.dataset.vocab })} · scikit-learn</li>
              <li>{t('5-fold CV on training set: mean macro F1 {f}', { f: m.cvMean.toFixed(3) })}</li>
              <li>{t('Trained')} {fmtDateTime(m.trained_at + 'Z')} · {m.train_seconds}s</li>
            </ul></Card>
            <Card title={t('Live classifier test')}>
              <div className="stack" style={{ gap: 10 }}><input className="input" value={s} onChange={(e) => setS(e.target.value)} aria-label={t('Subject')} /><textarea className="textarea" style={{ minHeight: 64 }} value={d} onChange={(e) => setD(e.target.value)} aria-label={t('Description')} />
                {live && (live.available ? <div className="row"><Sparkles size={14} color="var(--violet)" /><b>{t(live.category)}</b><span className={`badge b-conf ${live.manualTriage ? 'low' : ''}`}>{live.confidence.toFixed(2)}</span><span className="badge b-high">{t(live.priority)}</span><span className="small muted">{t(live.routing)} · {live.ms} ms</span></div> : <div className="alert warn small">{t('Classifier offline → manual triage')}</div>)}</div>
            </Card>
          </div>
        </>}
        {tab === 'bot' && <>
          <div className="grid g4 keep2">
            <Stat value={pct(c.accuracy)} label={t('Intent accuracy (held-out)')} tone="blue" delta={<>{t('target ≥ 85%')} {pass(c.accuracy >= 0.85)}</>} />
            <Stat value={pct(c.langAccuracy)} label={t('Language detection accuracy')} tone="green" delta={`n = ${c.n}`} />
            <Stat value={pct(c.answeredPrecision)} label={t('Precision when answering (conf ≥ {th})', { th: ESCALATION_THRESHOLD })} tone="violet" delta={t('{a} of queries answered', { a: pct(c.answerRate) })} />
            <Stat value={pct(c.oosEscalationRate)} label={t('Out-of-scope queries escalated')} tone="amber" delta={`n = ${c.oosN}`} />
          </div>
          <div className="grid g2 mt">
            <Card title={t('Confusion matrix — intents')}><ConfMatrix ev={c} short={shortCat} /></Card>
            <Card title={t('Misclassified test queries')} pad={false}><table className="table"><thead><tr><th>{t('Query')}</th><th>{t('Expected')}</th><th>{t('Predicted')}</th></tr></thead><tbody>{c.errors.map((e, i) => <tr key={i}><td>"{e.text}"</td><td className="mono tiny">{e.expected}</td><td className="mono tiny" style={{ color: 'var(--red)' }}>{e.got}</td></tr>)}</tbody></table></Card>
          </div>
          <Card title={t('Model design')} className="mt"><ul className="small" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.9 }}>
            <li>{t('Retrieval-based: 6 intents × 20 BM + 20 EN examples ({n} total)', { n: c.trainExamples })}</li>
            <li>{t('Language detection → TF-IDF cosine similarity (top-3 mean per intent) → knowledge-base answer')}</li>
            <li>{t('Confidence = softmax share × coverage; below {th} the chat is escalated to staff', { th: ESCALATION_THRESHOLD })}</li>
            <li>{t('Dynamic answers use live data: ticket status, renewal dates, member sector')}</li>
          </ul></Card>
        </>}
        {tab === 'ver' && <>
          <div className="alert info"><RefreshCw size={16} /><span style={{ flex: 1 }}>{t('Continuous improvement: every complaint whose category staff confirm, override or resolve becomes a verified training example. Retraining adds them to the dataset and re-evaluates on the same held-out test set.')} <b>{t('{n} verified complaints available.', { n: M.verifiedAvailable })}</b></span>
            <button className="btn btn-primary btn-sm" disabled={busy} onClick={doRetrain} data-testid="retrain"><RefreshCw size={14} />{busy ? t('Training…') : t('Retrain now')}</button></div>
          <DataTable rows={db.modelVersions} pageSize={10} columns={[
            { key: 'id', label: 'Version', render: (r) => <b>v{r.id}</b> }, { key: 'at', label: 'Trained', render: (r) => fmtDateTime(r.at) }, { key: 'by', label: 'By' },
            { key: 'note', label: 'Note' }, { key: 'macroF1', label: 'Macro F1', className: 'num', render: (r) => r.macroF1?.toFixed(3) }, { key: 'accuracy', label: 'Accuracy', className: 'num', render: (r) => pct(r.accuracy) },
          ]} />
        </>}
      </div>
    </>
  )
}

export function Audit() {
  const { db, exportCsv, resetDemo, startEmpty, toast } = useStore(); const { t, lang } = useLang()
  const [q, setQ] = useState(''); const [role, setRole] = useState(''); const [from, setFrom] = useState(''); const [to, setTo] = useState('')
  const rows = db.audit.filter((a) => !q || `${a.user} ${a.action} ${a.target}`.toLowerCase().includes(q.toLowerCase())).filter((a) => !role || a.role === role).filter((a) => !from || a.at >= from).filter((a) => !to || a.at.slice(0, 10) <= to)
  const exp = async (kind) => { try { await downloadFile(`aicms-${kind}.csv`, await exportCsv(kind)) } catch (e) { toast(t('Export failed'), e.message, 'err') } }
  const exportPdf = () => {
    const by = (arr, k) => Object.entries(arr.reduce((a, x) => ((a[x[k]] = (a[x[k]] || 0) + 1), a), {}))
    const resolved = db.complaints.filter((c) => c.resolvedAt); const met = resolved.filter((c) => new Date(c.resolvedAt) <= new Date(c.dueAt)).length
    const cs = db.complaints.filter((c) => c.csat).map((c) => c.csat)
    const esc = (s) => String(s).replace(/[&<>"]/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]))
    const tbl = (rows2, h) => `<table><tr><th>${h}</th><th>Count</th></tr>${rows2.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${v}</td></tr>`).join('')}</table>`
    const html = `<html><head><meta charset="utf-8"><title>AI-CMS Summary Report</title><style>body{font-family:Inter,Arial;padding:32px;color:#1f2430}h1{color:#1b2a4a}table{border-collapse:collapse;width:100%;margin:10px 0 24px}td,th{border:1px solid #ddd;padding:6px 10px;text-align:left;font-size:13px}th{background:#f3f4f6}.k{display:inline-block;margin:0 24px 12px 0}.k b{display:block;font-size:22px;color:#1b2a4a}</style></head><body>
      <h1>AI-CMS — Service Summary Report</h1><p>Koperasi Pakar Digital Kedah Berhad (CODEX) · Generated ${fmtDateTime(new Date().toISOString())}</p>
      <div><span class="k"><b>${db.complaints.length}</b>complaints</span><span class="k"><b>${resolved.length ? Math.round((met / resolved.length) * 100) : 0}%</b>resolved within SLA</span><span class="k"><b>${cs.length ? (cs.reduce((a, b) => a + b, 0) / cs.length).toFixed(2) : '—'}</b>average CSAT (of 5)</span><span class="k"><b>${db.sessions.length}</b>chatbot sessions</span></div>
      <h3>Complaints by status</h3>${tbl(by(db.complaints, 'status'), 'Status')}<h3>Complaints by category</h3>${tbl(by(db.complaints, 'category'), 'Category')}
      <h3>Insurance requests by status</h3>${tbl(by(db.insurance, 'status'), 'Status')}<h3>Chatbot outcomes</h3>${tbl(by(db.sessions, 'outcome'), 'Outcome')}
      <p style="color:#6b7280;font-size:12px">Use your browser's Print → Save as PDF.</p></body></html>`
    if (isHosted()) { downloadFile('AI-CMS-summary-report.html', html, 'text/html'); return }
    const w = window.open('', '_blank'); if (!w) return downloadFile('AI-CMS-summary-report.html', html, 'text/html')
    w.document.write(html.replace('</body>', '<script>setTimeout(()=>print(),300)</script></body>')); w.document.close()
  }
  return (
    <>
      <PageHead title={t('Audit Log & Reports')} />
      <div className="content">
        <div className="grid g2">
          <Card title={t('Export Reports')}><div className="row"><button className="btn btn-outline" onClick={() => exp('complaints')}><Download size={15} />{t('Complaints (CSV)')}</button><button className="btn btn-outline" onClick={() => exp('insurance')}><Download size={15} />{t('Insurance (CSV)')}</button><button className="btn btn-outline" onClick={() => exp('audit')}><Download size={15} />{t('Audit log (CSV)')}</button><button className="btn btn-outline" onClick={exportPdf}><FileText size={15} />{t('Summary (PDF)')}</button></div></Card>
          <Card title={t('System data')}><p className="small muted" style={{ margin: '0 0 12px' }}>{t('Start empty: deletes every complaint, insurance request, chat, notification and log so you can start receiving real cases. Accounts, categories and the knowledge base are kept. Reset demo data: restores the sample records. Usability-study results are kept in both cases.')}</p>
            <div className="row">
              <ConfirmButton className="btn btn-danger" confirmText={t('Delete all complaints, insurance requests, chats, notifications and logs and start with an empty system? This cannot be undone.')} onConfirm={async () => { const r = await startEmpty(); r.ok ? toast(t('All records cleared — the system is empty')) : toast(t('Reset failed'), r.error, 'err') }}><Trash2 size={15} />{t('Start empty')}</ConfirmButton>
              <ConfirmButton className="btn btn-outline" confirmText={t('Reset all complaints, users, chats and settings to the demo data? Study results are kept. This cannot be undone.')} onConfirm={async () => { const r = await resetDemo(); r.ok ? toast(t('Demo data reset')) : toast(t('Reset failed'), r.error, 'err') }}><Database size={15} />{t('Reset demo data')}</ConfirmButton>
            </div></Card>
        </div>
        <h2 className="section-title">{t('Activity Audit Log')}</h2>
        <div className="filters" style={{ gridTemplateColumns: '2fr 1fr 1fr 1fr' }}>
          <Field label={t('Search')}><SearchBox value={q} onChange={setQ} placeholder={t('User, action or target')} /></Field>
          <Field label={t('Role')}><select className="select" value={role} onChange={(e) => setRole(e.target.value)}><option value="">{t('All')}</option>{['Member', 'Staff', 'Admin', 'System'].map((r) => <option key={r} value={r}>{t(r)}</option>)}</select></Field>
          <Field label={t('From')}><input type="date" className="input" value={from} onChange={(e) => setFrom(e.target.value)} /></Field>
          <Field label={t('To')}><input type="date" className="input" value={to} onChange={(e) => setTo(e.target.value)} /></Field>
        </div>
        <DataTable rows={rows} pageSize={12} columns={[
          { key: 'at', label: 'Timestamp', render: (r) => fmtDateTime(r.at, lang) },
          { key: 'user', label: 'User' }, { key: 'role', label: 'Role', render: (r) => t(r.role) },
          { key: 'action', label: 'Action' }, { key: 'target', label: 'Target', render: (r) => <span className="mono">{r.target}</span> },
        ]} />
      </div>
    </>
  )
}

export function Outbox() {
  const { db } = useStore(); const { t, lang } = useLang()
  const [q, setQ] = useState(''); const [sel, setSel] = useState(null)
  const rows = db.outbox.filter((o) => !q || `${o.to} ${o.subject} ${o.body}`.toLowerCase().includes(q.toLowerCase()))
  const cur = rows.find((r) => r.id === sel) || rows[0]
  return (
    <>
      <PageHead title={t('Email Outbox')} sub={t('Every e-mail the system sends: OTP codes, status updates, renewal reminders, password resets')} />
      <div className="content">
        <div className="alert info" style={{ marginBottom: 16 }}><Mail size={16} /><span>{t('In testing mode e-mails are recorded here instead of being delivered. Set SMTP_HOST, SMTP_USER and SMTP_PASS on the server to deliver real e-mail.')}</span></div>
        <div style={{ width: 360, marginBottom: 14 }}><SearchBox value={q} onChange={setQ} placeholder={t('Recipient, subject or text')} /></div>
        <div className="split-wide">
          <DataTable rows={rows} pageSize={12} onRow={(r) => setSel(r.id)} selected={cur?.id} columns={[
            { key: 'at', label: 'Sent', render: (r) => fmtDateTime(r.at, lang) }, { key: 'to', label: 'To' }, { key: 'subject', label: 'Subject' },
            { key: 'status', label: 'Status', render: (r) => <span className={`badge ${r.status === 'sent' ? 'b-resolved' : r.status === 'failed' ? 'b-urgent' : 'b-closed'}`}>{t(r.status)}</span> },
          ]} />
          {cur ? <Card title={cur.subject}><div className="small muted">{t('To')}: {cur.to} · {fmtDateTime(cur.at, lang)}</div><pre className="email-body">{cur.body}</pre></Card> : <Card><Empty icon={Mail} title={t('No e-mails yet')} /></Card>}
        </div>
      </div>
    </>
  )
}

/** Admin read-only complaint list with overdue filter (drill-down from the dashboard) */
export function AdminComplaints() {
  const { db } = useStore(); const { t, lang } = useLang(); const nav = useNavigate()
  const [over, setOver] = useState(location.hash.includes('overdue=1'))
  const rows = db.complaints.filter((c) => !over || isOverdue(c))
  return (
    <>
      <PageHead title={t('All Complaints')} sub={t('{n} tickets', { n: rows.length })} />
      <div className="content">
        <label className="check small" style={{ marginBottom: 14 }}><input type="checkbox" checked={over} onChange={(e) => setOver(e.target.checked)} />{t('Show only overdue (past SLA target)')}</label>
        <DataTable rows={rows} pageSize={12} onRow={(r) => nav(`/admin/complaint/${r.id}`)} columns={[
          { key: 'id', label: 'Ticket', render: (r) => <span className="id">#{r.id}</span> }, { key: 'memberName', label: 'Member' }, { key: 'category', label: 'Category', render: (r) => t(r.category) },
          { key: 'priority', label: 'Priority', render: (r) => <Priority p={r.priority} /> }, { key: 'status', label: 'Status', render: (r) => <Status s={r.status} /> },
          { key: 'assignee', label: 'Assigned', render: (r) => r.assignee || '—' },
          { key: 'dueAt', label: 'Due', render: (r) => <span style={{ color: isOverdue(r) ? 'var(--red)' : undefined, fontWeight: isOverdue(r) ? 700 : 400 }}>{isOverdue(r) ? t('Overdue') : fmtDate(r.dueAt, lang)}</span> },
          { key: 'csat', label: 'CSAT', render: (r) => (r.csat ? `${r.csat} ★` : '—') },
        ]} />
      </div>
    </>
  )
}
