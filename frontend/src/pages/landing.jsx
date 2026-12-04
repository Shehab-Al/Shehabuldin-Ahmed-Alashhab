import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { FilePlus2, ListChecks, Bot, ShieldCheck, Sparkles, Languages, Clock, Lock, ArrowRight, Star, CheckCircle2, MessageCircle } from 'lucide-react'
import { useStore, api } from '../store.jsx'
import { useLang } from '../i18n.jsx'
import { Brand, LangToggle } from '../components/Shell.jsx'

export default function Landing() {
  const { user } = useStore(); const { t } = useLang()
  const [stats, setStats] = useState(null)
  useEffect(() => { api('/public/stats', { token: null }).then(setStats).catch(() => {}) }, [])
  const home = user ? (user.role === 'member' ? '/member' : `/${user.role}`) : '/login'
  const features = [
    { ic: FilePlus2, h: 'Lodge a complaint in minutes', p: 'Write in Bahasa Malaysia or English. AI sorts it to the right team instantly and you get a ticket number.' },
    { ic: ListChecks, h: 'Track every step', p: 'See status, staff replies and the target resolution date. Get notified the moment anything changes.' },
    { ic: Bot, h: '24/7 bilingual assistant', p: 'Ask about ticket status, renewal dates or sector discounts — and reach a real staff member when you need one.' },
    { ic: ShieldCheck, h: 'Etiqa insurance services', p: 'Renewals, enquiries and claim follow-ups in one place, with reminders before your policy expires.' },
  ]
  return (
    <div className="landing">
      <header className="l-nav">
        <Brand to="/" /><span className="brand-org">Koperasi Pakar Digital Kedah Berhad (CODEX)</span>
        <div className="header-spacer" />
        <LangToggle />
        <Link to={home} className="btn btn-blue btn-sm" data-testid="landing-signin">{user ? t('Open dashboard') : t('Sign in')}</Link>
      </header>
      <section className="l-hero">
        <div className="l-hero-text">
          <span className="l-eyebrow"><Sparkles size={14} />{t('AI-assisted member services')}</span>
          <h1>{t('Complaints and insurance, answered faster.')}</h1>
          <p>{t('One place for CODEX members to raise complaints, follow Etiqa renewals and claims, and get instant bilingual help — with every case tracked to a service-level target.')}</p>
          <div className="row" style={{ gap: 12, marginTop: 26 }}>
            <Link to={user ? home : '/login'} className="btn btn-blue btn-lg">{t('Get started')} <ArrowRight size={16} /></Link>
            <Link to="/register" className="btn btn-lg l-ghost">{t('Create member account')}</Link>
          </div>
          <div className="l-trust"><span><Lock size={14} />{t('Encrypted passwords & 2-step staff login')}</span><span><Languages size={14} />BM · EN</span></div>
        </div>
        <div className="l-hero-art" aria-hidden="true">
          <div className="l-card l-card-1"><div className="row between"><b>#CMP-1044</b><span className="badge b-progress">{t('In Progress')}</span></div><div className="small muted mt-s">{t('Charged twice for premium')}</div>
            <div className="l-steps">{['New', 'Assigned', 'In Progress', 'Resolved'].map((s, i) => <span key={s} className={i < 3 ? 'on' : ''}>{t(s)}</span>)}</div></div>
          <div className="l-card l-card-2"><div className="row" style={{ gap: 8 }}><span className="l-bot"><Bot size={15} /></span><b className="small">{t('AI-CMS Assistant')}</b></div>
            <div className="l-bubble u">bila polisi motor saya tamat?</div><div className="l-bubble b">{t('Your Motor Takaful renews on 13 Dec — in 12 days.')}</div></div>
          <div className="l-card l-card-3"><Sparkles size={15} color="var(--violet)" /><div><div className="tiny muted">{t('AI category')}</div><b className="small">{t('Payment / Premium')}</b> <span className="badge b-conf">0.99</span></div></div>
        </div>
      </section>
      <section className="l-stats">
        <div><b>{stats ? stats.complaints : '—'}</b><span>{t('complaints handled')}</span></div>
        <div><b>{stats?.avgResolutionHours ? (stats.avgResolutionHours < 48 ? `${Math.round(stats.avgResolutionHours)} h` : `${(stats.avgResolutionHours / 24).toFixed(1)} d`) : '—'}</b><span>{t('average resolution time')}</span></div>
        <div><b>{stats?.csat ? <>{stats.csat.toFixed(1)} <Star size={18} fill="currentColor" /></> : '—'}</b><span>{t('member satisfaction')}</span></div>
        <div><b>24/7</b><span>{t('assistant availability')}</span></div>
      </section>
      <section className="l-section">
        <h2>{t('Everything members need, in one place')}</h2>
        <div className="grid g4 l-features">{features.map((f) => <div key={f.h} className="card l-feature"><div className="ic"><f.ic size={20} /></div><h3>{t(f.h)}</h3><p>{t(f.p)}</p></div>)}</div>
      </section>
      <section className="l-section l-how">
        <h2>{t('How it works')}</h2>
        <ol className="l-flow">{[['Submit', 'Describe the issue in BM or English, attach a document if you have one.'], ['AI routes it', 'The classifier suggests a category, priority and team. Unclear cases go to a person.'], ['Staff resolve', 'An officer is assigned and works to the category’s service-level target.'], ['You stay informed', 'Status updates arrive in-app and by e-mail. Rate the service when it is done.']].map(([h, p], i) => <li key={h}><span className="l-num">{i + 1}</span><b>{t(h)}</b><p>{t(p)}</p></li>)}</ol>
      </section>
      <section className="l-cta">
        <div><h2>{t('Already a CODEX member?')}</h2><p>{t('Sign in with your registered e-mail, or create your account with your member ID.')}</p></div>
        <div className="row" style={{ gap: 10 }}><Link to="/login" className="btn btn-blue btn-lg">{t('Sign in')}</Link><Link to="/study" className="btn btn-lg l-ghost"><CheckCircle2 size={16} />{t('Join the usability study')}</Link></div>
      </section>
      <footer className="l-foot"><span>© {new Date().getFullYear()} Koperasi Pakar Digital Kedah Berhad (CODEX) · AI-CMS</span><span><Clock size={13} /> {t('Office hours: Mon–Fri, 8:30am–5:00pm')}</span><span><MessageCircle size={13} /> {t('Need help? Sign in and ask the assistant.')}</span></footer>
    </div>
  )
}
