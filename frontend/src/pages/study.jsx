// Usability study module — supports the Field Testing Report (SUS ≥ 68 target, SRS NFR 1.4; ≤ 4 steps, NFR 1.3)
import { useState, useEffect } from 'react'
import { Link, useNavigate, useLocation } from 'react-router-dom'
import { ClipboardCheck, Timer, Flag, CheckCircle2, XCircle, Download, Trash2, Users, Gauge, Target, Clock } from 'lucide-react'
import { useStore } from '../store.jsx'
import { useLang } from '../i18n.jsx'
import { PageHead, Card, Field, Stat, Empty, ConfirmButton, BarChart } from '../components/ui.jsx'
import { Brand, LangToggle } from '../components/Shell.jsx'
import { downloadFile, toCSV, fmtDateTime, sstore } from '../util.js'

const KEY = 'aicms.study'
export const getStudy = () => { try { return JSON.parse(sstore.getItem(KEY)) } catch { return null } }
const setStudy = (s) => { if (s) sstore.setItem(KEY, JSON.stringify(s)); else sstore.removeItem(KEY); window.dispatchEvent(new Event('study')) }

export const TASKS = [
  { id: 'T1', en: 'Submit a complaint: your premium was deducted twice this month.', bm: 'Hantar aduan: premium anda dipotong dua kali bulan ini.', start: '/member' },
  { id: 'T2', en: 'Find the current status of your complaint “Unable to update contact number” and who is handling it.', bm: 'Cari status terkini aduan anda “Unable to update contact number” dan siapa yang mengendalikannya.', start: '/member' },
  { id: 'T3', en: 'Use the chatbot to find out when your motor policy must be renewed.', bm: 'Gunakan chatbot untuk mengetahui bila polisi motor anda perlu diperbaharui.', start: '/member' },
  { id: 'T4', en: 'Submit a renewal request for your Motor Takaful policy (ETQ-2025-00231).', bm: 'Hantar permohonan pembaharuan polisi Takaful Motor anda (ETQ-2025-00231).', start: '/member' },
  { id: 'T5', en: 'Switch the interface to Bahasa Malaysia and open your notifications.', bm: 'Tukar antara muka kepada Bahasa Malaysia dan buka notifikasi anda.', start: '/member' },
]

// Automatic success detection per task
function detect(task, db, path, lang, since, userId, ticket) {
  const after = (iso) => new Date(iso) >= new Date(since)
  switch (task.id) {
    case 'T1': return db.complaints.some((c) => c.memberId === userId && after(c.created))
    case 'T2': return path === `/member/complaints/${ticket}`
    case 'T3': return db.sessions.some((s) => s.userId === userId && s.messages.some((m) => m.from === 'bot' && m.intent === 'ask_renewal_date' && after(m.at)))
    case 'T4': return db.insurance.some((c) => c.memberId === userId && c.type === 'Renewal' && after(c.created))
    case 'T5': return lang === 'bm' && path === '/member/notifications'
    default: return false
  }
}

export const SUS_ITEMS = [
  ['I think that I would like to use this system frequently.', 'Saya rasa saya ingin menggunakan sistem ini dengan kerap.'],
  ['I found the system unnecessarily complex.', 'Saya dapati sistem ini terlalu rumit tanpa sebab.'],
  ['I thought the system was easy to use.', 'Saya rasa sistem ini mudah digunakan.'],
  ['I think that I would need the support of a technical person to be able to use this system.', 'Saya rasa saya memerlukan bantuan orang teknikal untuk menggunakan sistem ini.'],
  ['I found the various functions in this system were well integrated.', 'Saya dapati pelbagai fungsi dalam sistem ini disepadukan dengan baik.'],
  ['I thought there was too much inconsistency in this system.', 'Saya rasa terdapat terlalu banyak ketidakselarasan dalam sistem ini.'],
  ['I would imagine that most people would learn to use this system very quickly.', 'Saya bayangkan kebanyakan orang akan belajar menggunakan sistem ini dengan cepat.'],
  ['I found the system very cumbersome to use.', 'Saya dapati sistem ini sangat menyusahkan untuk digunakan.'],
  ['I felt very confident using the system.', 'Saya berasa sangat yakin menggunakan sistem ini.'],
  ['I needed to learn a lot of things before I could get going with this system.', 'Saya perlu belajar banyak perkara sebelum boleh menggunakan sistem ini.'],
]
export const susScore = (a) => a.reduce((s, v, i) => s + (i % 2 === 0 ? v - 1 : 5 - v), 0) * 2.5
export const susGrade = (s) => (s >= 80.3 ? 'A — Excellent' : s >= 68 ? 'B/C — Good (above average)' : s >= 51 ? 'D — OK (below average)' : 'F — Poor')

function StudyLayout({ children }) {
  return <div className="auth"><div className="auth-head"><Brand to="/study" /><div style={{ position: 'absolute', right: 20 }}><LangToggle /></div></div><div className="auth-body">{children}</div></div>
}

export function StudyStart() {
  const { startStudy, logout } = useStore(); const { t, lang } = useLang(); const nav = useNavigate()
  const [st, setSt] = useState(getStudy())
  const [p, setP] = useState({ code: '', age: '', gender: '', education: '', occupation: '', literacy: '', language: lang === 'bm' ? 'BM' : 'EN', consent: false })
  const [err, setErr] = useState('')
  useEffect(() => { const on = () => setSt(getStudy()); window.addEventListener('study', on); return () => window.removeEventListener('study', on) }, [])
  const [busy, setBusy] = useState(false)
  const begin = async () => {
    if (!p.consent || !p.age || !p.gender || !p.education || !p.literacy) return setErr(t('Please complete all fields and give consent.'))
    setBusy(true); setErr('')
    try {
      logout()
      const r = await startStudy({ age: p.age, gender: p.gender, education: p.education, occupation: p.occupation, literacy: p.literacy, language: p.language, consent: true }, p.code || undefined)
      setStudy({ studyId: r.studyId, ticket: r.ticket, participant: { ...p, code: r.code }, idx: 0, startedAt: new Date().toISOString(), taskStart: new Date().toISOString(), results: [], phase: 'tasks' })
      nav(TASKS[0].start)
    } catch (e) { setErr(t(e.message)); setBusy(false) }
  }
  if (st?.phase === 'sus') return <Sus />
  if (st?.phase === 'done') return <StudyDone />
  return (
    <StudyLayout>
      <div className="card auth-card" style={{ maxWidth: 640 }}>
        <div style={{ display: 'grid', placeItems: 'center', marginBottom: 10 }}><span className="success-ic" style={{ background: 'var(--blue-50)', borderColor: 'var(--blue-100)', color: 'var(--blue)' }}><ClipboardCheck size={24} /></span></div>
        <h1>{t('AI-CMS Usability Study')}</h1>
        <div className="sub">{t('About 10–15 minutes · 5 short tasks + a 10-question survey')}</div>
        <div className="alert info small mt" style={{ marginTop: 20 }}><span>{t('You will use the system as a CODEX member. A bar at the bottom of the screen shows your current task and a timer. We are testing the system, not you — there are no wrong answers. Your responses are anonymous (participant code only).')}</span></div>
        <div className="form-grid mt">
          <Field label={t('Participant code')} hint={t('Leave blank to number automatically')}><input className="input" value={p.code} onChange={(e) => setP({ ...p, code: e.target.value })} placeholder="P01" /></Field>
          <Field label={t('Age group')}><select className="select" value={p.age} onChange={(e) => setP({ ...p, age: e.target.value })}><option value="">{t('Select…')}</option>{['18–24', '25–34', '35–44', '45–54', '55+'].map((x) => <option key={x}>{x}</option>)}</select></Field>
          <Field label={t('Gender')}><select className="select" value={p.gender} onChange={(e) => setP({ ...p, gender: e.target.value })}><option value="">{t('Select…')}</option>{['Male', 'Female', 'Prefer not to say'].map((x) => <option key={x} value={x}>{t(x)}</option>)}</select></Field>
          <Field label={t('Highest education')}><select className="select" value={p.education} onChange={(e) => setP({ ...p, education: e.target.value })}><option value="">{t('Select…')}</option>{['SPM', 'Diploma', "Bachelor's degree", 'Postgraduate', 'Other'].map((x) => <option key={x} value={x}>{t(x)}</option>)}</select></Field>
          <Field label={t('Occupation / group')}><select className="select" value={p.occupation} onChange={(e) => setP({ ...p, occupation: e.target.value })}><option value="">{t('Select…')}</option>{['CODEX member', 'CODEX staff', 'Student', 'Other'].map((x) => <option key={x} value={x}>{t(x)}</option>)}</select></Field>
          <Field label={t('Digital literacy (self-rated)')}><select className="select" value={p.literacy} onChange={(e) => setP({ ...p, literacy: e.target.value })}><option value="">{t('Select…')}</option>{['Low', 'Medium', 'High'].map((x) => <option key={x} value={x}>{t(x)}</option>)}</select></Field>
          <div className="full"><label className="check"><input type="checkbox" checked={p.consent} onChange={(e) => setP({ ...p, consent: e.target.checked })} />{t('I agree to take part. My task times, ratings and answers may be used anonymously in a final-year project report.')}</label></div>
        </div>
        {err && <div className="err-msg mt-s">{err}</div>}
        <button className="btn btn-primary btn-lg btn-block mt" onClick={begin} disabled={busy}>{busy ? t('Preparing your session…') : t('Start study')}</button>
        <div style={{ textAlign: 'center', marginTop: 12 }}><Link to="/login" className="small">← {t('Back to login')}</Link></div>
      </div>
    </StudyLayout>
  )
}

/** Floating banner shown during the task phase */
export function StudyBanner() {
  const { db, user } = useStore(); const { t, lang } = useLang(); const loc = useLocation(); const nav = useNavigate()
  const [st, setSt] = useState(getStudy()); const [now, setNow] = useState(Date.now()); const [rate, setRate] = useState(null)
  useEffect(() => { const on = () => setSt(getStudy()); window.addEventListener('study', on); const i = setInterval(() => setNow(Date.now()), 1000); return () => { window.removeEventListener('study', on); clearInterval(i) } }, [])
  const task = st?.phase === 'tasks' && TASKS[st.idx]
  const done = task && user && detect(task, db, loc.pathname, lang, st.taskStart, user.id, st.ticket)
  useEffect(() => { if (done && !rate) setRate({ success: true, auto: true }) }, [done]) // eslint-disable-line
  if (!task) return null
  const secs = Math.round((now - new Date(st.taskStart)) / 1000)
  const finish = (seq) => {
    const results = [...st.results, { task: task.id, success: rate.success, auto: !!rate.auto, timeSec: Math.round((Date.now() - new Date(st.taskStart)) / 1000), seq }]
    setRate(null)
    if (st.idx + 1 < TASKS.length) { setStudy({ ...st, idx: st.idx + 1, taskStart: new Date().toISOString(), results }); nav(TASKS[st.idx + 1].start) }
    else { setStudy({ ...st, results, phase: 'sus' }); nav('/study') }
  }
  return (
    <div className="study-banner" role="region" aria-label={t('Study task')} data-testid="study-banner">
      {!rate ? <>
        <span className="badge b-assigned">{t('Task')} {st.idx + 1}/{TASKS.length}</span>
        <span style={{ maxWidth: 520 }}>{task[lang]}</span>
        <span className="row" style={{ gap: 4, opacity: .8 }}><Timer size={14} />{Math.floor(secs / 60)}:{String(secs % 60).padStart(2, '0')}</span>
        <button className="btn btn-blue btn-sm" onClick={() => setRate({ success: true })}><CheckCircle2 size={14} />{t('I\'m done')}</button>
        <button className="btn btn-sm" style={{ background: 'transparent', color: '#fff', borderColor: 'rgba(255,255,255,.4)' }} onClick={() => setRate({ success: false })}><Flag size={14} />{t('Skip')}</button>
      </> : <>
        <span>{rate.auto ? '✅ ' + t('Task completed!') + ' ' : ''}{t('How easy was this task?')}</span>
        <div className="row" style={{ gap: 4 }}>{[1, 2, 3, 4, 5, 6, 7].map((n) => <button key={n} className="btn btn-sm" style={{ minWidth: 34, padding: 0, background: '#fff', color: 'var(--ink)' }} onClick={() => finish(n)}>{n}</button>)}</div>
        <span className="tiny" style={{ opacity: .7 }}>1 = {t('very difficult')} · 7 = {t('very easy')}</span>
      </>}
    </div>
  )
}

function Sus() {
  const { finishStudy, logout } = useStore(); const { t, lang } = useLang(); const [busy, setBusy] = useState(false)
  const st = getStudy(); const [a, setA] = useState(Array(10).fill(0)); const [comments, setComments] = useState(''); const [err, setErr] = useState('')
  const submit = async () => {
    if (a.some((v) => !v)) return setErr(t('Please answer all 10 statements.'))
    setBusy(true)
    try { const r = await finishStudy(st.studyId, { sus: a, tasks: st.results, comments, uiLang: lang }); setStudy({ ...st, phase: 'done', susScore: r.susScore }); logout() }
    catch (e) { setErr(t(e.message)); setBusy(false) }
  }
  return (
    <StudyLayout>
      <div className="card auth-card" style={{ maxWidth: 760 }}>
        <h1>{t('System Usability Scale (SUS)')}</h1>
        <div className="sub">{t('Rate each statement: 1 = strongly disagree, 5 = strongly agree')}</div>
        <div className="stack mt" style={{ gap: 18, marginTop: 24 }}>
          {SUS_ITEMS.map((q, i) => <div key={i}>
            <div className="small bold" style={{ marginBottom: 8 }}>{i + 1}. {lang === 'bm' ? q[1] : q[0]}</div>
            <div className="likert" role="radiogroup" aria-label={`Q${i + 1}`}>{[1, 2, 3, 4, 5].map((v) => <button key={v} role="radio" aria-checked={a[i] === v} className={a[i] === v ? 'on' : ''} onClick={() => { const n = [...a]; n[i] = v; setA(n) }}>{v}</button>)}</div>
            <div className="row between tiny muted" style={{ marginTop: 3 }}><span>{t('Strongly disagree')}</span><span>{t('Strongly agree')}</span></div>
          </div>)}
          <Field label={t('Any comments or suggestions? (optional)')}><textarea className="textarea" value={comments} onChange={(e) => setComments(e.target.value)} /></Field>
          {err && <div className="err-msg">{err}</div>}
          <button className="btn btn-primary btn-lg" onClick={submit} disabled={busy}>{busy ? t('Saving…') : t('Submit survey')}</button>
        </div>
      </div>
    </StudyLayout>
  )
}

function StudyDone() {
  const { t } = useLang(); const st = getStudy(); const nav = useNavigate()
  return (
    <StudyLayout>
      <div className="card auth-card" style={{ textAlign: 'center' }}>
        <div style={{ display: 'grid', placeItems: 'center' }}><span className="success-ic"><CheckCircle2 size={26} /></span></div>
        <h1 style={{ marginTop: 12 }}>{t('Thank you!')}</h1>
        <p className="muted">{t('Your responses have been recorded.')}</p>
        <div className="kv" style={{ gridTemplateColumns: '1fr', marginTop: 16 }}><div><div className="k">{t('Your SUS score')}</div><div className="v big">{st?.susScore?.toFixed(1)}</div></div></div>
        <button className="btn btn-primary btn-block mt" onClick={() => { setStudy(null); nav('/study') }}>{t('Next participant')}</button>
        <Link to="/login" className="btn btn-ghost btn-block mt-s">{t('Back to login')}</Link>
      </div>
    </StudyLayout>
  )
}

export function StudyResults() {
  const { db, deleteStudy, toast } = useStore(); const { t, lang } = useLang()
  const S = db.study; const n = S.length
  const mean = (arr) => (arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : 0)
  const sd = (arr) => { const m = mean(arr); return arr.length > 1 ? Math.sqrt(arr.reduce((a, b) => a + (b - m) ** 2, 0) / (arr.length - 1)) : 0 }
  const sus = S.map((s) => s.susScore)
  const per = TASKS.map((tk) => { const r = S.map((s) => s.tasks.find((x) => x.task === tk.id)).filter(Boolean); return { ...tk, n: r.length, success: mean(r.map((x) => (x.success ? 1 : 0))), time: mean(r.filter((x) => x.success).map((x) => x.timeSec)), seq: mean(r.map((x) => x.seq)) } })
  const exportRaw = () => downloadFile('usability-study-raw.csv', toCSV(S.map((s) => ({ participant: s.code, date: s.date, age: s.age, gender: s.gender, education: s.education, occupation: s.occupation, literacy: s.literacy, ui_language: s.uiLang,
    ...Object.fromEntries(s.sus.map((v, i) => [`SUS_Q${i + 1}`, v])), SUS_score: s.susScore,
    ...Object.fromEntries(s.tasks.flatMap((x) => [[`${x.task}_success`, x.success ? 1 : 0], [`${x.task}_time_s`, x.timeSec], [`${x.task}_SEQ`, x.seq]])), comments: s.comments }))))
  const demo = (k) => Object.entries(S.reduce((a, s) => ((a[s[k] || '—'] = (a[s[k] || '—'] || 0) + 1), a), {})).map(([kk, v]) => `${t(kk)} (${v})`).join(', ')
  return (
    <>
      <PageHead title={t('Usability Study Results')} sub={t('{n} participants', { n })} actions={<><Link to="/study" className="btn btn-ghost btn-sm">{t('Open participant link')}</Link><button className="btn btn-primary btn-sm" disabled={!n} onClick={exportRaw}><Download size={14} />{t('Export raw data (CSV)')}</button></>} />
      <div className="content">
        <div className="card card-pad" style={{ marginBottom: 18 }}><div className="bold small mb-s">{t('Participant link — send this to testers (works on any phone or computer)')}</div>
          <div className="share-link"><code>{`${location.origin}${location.pathname}#/study`}</code><button className="btn btn-primary btn-sm" onClick={() => { navigator.clipboard?.writeText(`${location.origin}${location.pathname}#/study`).then(() => toast(t('Link copied'))).catch(() => {}) }}>{t('Copy link')}</button></div>
          <div className="tiny muted mt-s">{t('Each participant gets a private practice account with identical starting data, so sessions never interfere with each other.')}</div></div>
        {!n ? <div className="card"><Empty icon={Users} title={t('No participants yet')} body={t('Share the study link with participants. Results from every device appear here automatically.')} action={<Link to="/study" className="btn btn-primary btn-sm">{t('Start a session')}</Link>} /></div> : <>
        <div className="grid g4 keep2">
          <Stat value={mean(sus).toFixed(1)} label={t('Mean SUS score')} icon={Gauge} delta={`SD ${sd(sus).toFixed(1)} · ${t(susGrade(mean(sus)))}`} deltaColor={mean(sus) >= 68 ? 'var(--green)' : 'var(--red)'} />
          <Stat value={`${Math.round(mean(per.map((p) => p.success)) * 100)}%`} label={t('Overall task success')} icon={Target} />
          <Stat value={`${Math.round(mean(per.map((p) => p.time)))} s`} label={t('Mean time per task (successful)')} icon={Clock} />
          <Stat value={n} label={t('Participants')} icon={Users} />
        </div>
        <div className="grid g2 mt">
          <Card title={t('Task performance')} pad={false}><table className="table"><thead><tr><th>{t('Task')}</th><th>{t('Success')}</th><th>{t('Mean time')}</th><th>{t('Ease (SEQ 1–7)')}</th></tr></thead>
            <tbody>{per.map((p) => <tr key={p.id}><td><b>{p.id}</b> <span className="small muted">{p[lang].slice(0, 46)}…</span></td><td className="num">{Math.round(p.success * 100)}%</td><td className="num">{p.time ? `${Math.round(p.time)} s` : '—'}</td><td className="num">{p.seq.toFixed(1)}</td></tr>)}</tbody></table></Card>
          <Card title={t('SUS score per participant')} right={<span className="tiny muted">{t('benchmark 68')}</span>}><BarChart data={S.map((s) => ({ k: s.code, v: Math.round(s.susScore) }))} /></Card>
        </div>
        <div className="grid g2 mt">
          <Card title={t('Participant profile')}><div className="stack small" style={{ gap: 8 }}><div><b>{t('Age')}:</b> {demo('age')}</div><div><b>{t('Gender')}:</b> {demo('gender')}</div><div><b>{t('Education')}:</b> {demo('education')}</div><div><b>{t('Occupation')}:</b> {demo('occupation')}</div><div><b>{t('Digital literacy')}:</b> {demo('literacy')}</div></div></Card>
          <Card title={t('SUS item means')} pad={false}><table className="table"><tbody>{SUS_ITEMS.map((q, i) => <tr key={i}><td className="small">{i + 1}. {lang === 'bm' ? q[1] : q[0]}</td><td className="num bold">{mean(S.map((s) => s.sus[i])).toFixed(2)}</td></tr>)}</tbody></table></Card>
        </div>
        <Card title={t('Sessions')} className="mt" pad={false}><table className="table"><thead><tr><th>{t('Code')}</th><th>{t('Date')}</th><th>SUS</th><th>{t('Tasks passed')}</th><th>{t('Comments')}</th><th /></tr></thead>
          <tbody>{S.map((s, i) => <tr key={i}><td className="id">{s.code}</td><td>{fmtDateTime(s.date, lang)}</td><td className="num bold">{s.susScore.toFixed(1)}</td><td>{s.tasks.filter((x) => x.success).length}/{s.tasks.length}</td><td className="small">{s.comments || '—'}</td><td><ConfirmButton className="link-btn danger" onConfirm={() => deleteStudy(s.id)}><Trash2 size={14} /></ConfirmButton></td></tr>)}</tbody></table></Card>
        </>}
      </div>
    </>
  )
}
