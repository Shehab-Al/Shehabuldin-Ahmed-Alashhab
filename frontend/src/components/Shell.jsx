import { useState, useEffect } from 'react'
import { NavLink, Link, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Menu, Bell, LogOut, LayoutDashboard, FilePlus2, ListChecks, Bot, ShieldCheck, UserRound, Inbox, FileText, MessagesSquare, Headset,
  Tags, BookOpen, Users, BellRing, ClipboardList, BrainCircuit, PackageSearch, X, MessageCircle, Mail, WifiOff } from 'lucide-react'
import { useStore } from '../store.jsx'
import { useLang } from '../i18n.jsx'
import { initials } from '../util.js'
import ChatWidget from './ChatWidget.jsx'

export const NAV = {
  member: [
    { to: '/member', label: 'Dashboard', icon: LayoutDashboard, end: true },
    { to: '/member/complaints/new', label: 'Submit Complaint', icon: FilePlus2 },
    { to: '/member/complaints', label: 'Track Complaint', icon: ListChecks, match: /^\/member\/complaints(?!\/new)/ },
    { to: '/member/chatbot', label: 'Chatbot', icon: Bot },
    { to: '/member/insurance', label: 'Insurance & Renewals', icon: ShieldCheck },
    { to: '/member/notifications', label: 'Notifications', icon: Bell, badge: 'notif' },
    { to: '/member/profile', label: 'Profile', icon: UserRound },
  ],
  staff: [
    { to: '/staff', label: 'Service Dashboard', icon: LayoutDashboard, end: true },
    { to: '/staff/complaints', label: 'Complaint Queue', icon: Inbox },
    { to: '/staff/insurance', label: 'Insurance Queue', icon: FileText },
    { to: '/staff/escalations', label: 'Live Escalations', icon: Headset, badge: 'esc' },
    { to: '/staff/chatlogs', label: 'Chatbot Logs', icon: MessagesSquare },
    { to: '/staff/profile', label: 'Profile', icon: UserRound },
  ],
  admin: [
    { to: '/admin', label: 'Dashboard', icon: LayoutDashboard, end: true },
    { to: '/admin/complaints', label: 'All Complaints', icon: Inbox },
    { to: '/admin/categories', label: 'Categories', icon: Tags },
    { to: '/admin/knowledge', label: 'Knowledge Base', icon: BookOpen },
    { to: '/admin/users', label: 'User Accounts', icon: Users },
    { to: '/admin/notifications', label: 'Notifications', icon: BellRing },
    { to: '/admin/outbox', label: 'Email Outbox', icon: Mail },
    { to: '/admin/ai', label: 'AI Model Performance', icon: BrainCircuit },
    { to: '/admin/audit', label: 'Audit & Reports', icon: ClipboardList },
  ],
}
const ROLE_LABEL = { member: 'Member', staff: 'CODEX Staff', admin: 'Management / Admin' }

export function LangToggle({ light }) {
  const { lang, setLang } = useLang()
  return <div className={`lang-toggle ${light ? 'light' : ''}`} role="group" aria-label="Language">
    <button className={lang === 'bm' ? 'on' : ''} onClick={() => setLang('bm')} aria-pressed={lang === 'bm'}>BM</button>
    <button className={lang === 'en' ? 'on' : ''} onClick={() => setLang('en')} aria-pressed={lang === 'en'}>EN</button>
  </div>
}

export function Brand({ to = '/' }) {
  return <Link to={to} className="brand" aria-label="AI-CMS home"><span className="brand-mark">AI</span><span className="brand-name">AI-CMS</span></Link>
}

export default function Shell({ role }) {
  const { user, db, logout, online } = useStore()
  const { t } = useLang()
  const nav = useNavigate(); const loc = useLocation()
  const [open, setOpen] = useState(false)
  const [chat, setChat] = useState(false)
  useEffect(() => setOpen(false), [loc.pathname])
  const unread = db.notifications.filter((n) => n.userId === user.id && !n.read).length
  const esc = db.sessions.filter((s) => s.escalation && s.escalation.status !== 'Resolved').length
  const counts = { notif: unread, esc }
  const notifLink = role === 'member' ? '/member/notifications' : role === 'staff' ? '/staff/escalations' : '/admin/notifications'

  return (
    <>
      <header className="header">
        <button className="icon-btn menu-btn" onClick={() => setOpen(!open)} aria-label="Menu">{open ? <X size={20} /> : <Menu size={20} />}</button>
        <Brand to={`/${role === 'member' ? 'member' : role}`} />
        <span className="brand-org">Koperasi Pakar Digital Kedah Berhad (CODEX)</span>
        <div className="header-spacer" />
        <button className="icon-btn" onClick={() => nav(notifLink)} aria-label={t('Notifications')} title={t('Notifications')}>
          <Bell size={18} />{(role === 'staff' ? esc : unread) > 0 && <span className="dot">{role === 'staff' ? esc : unread}</span>}
        </button>
        <div className="role-pill"><span className="role-text">{t(ROLE_LABEL[role])}</span><span className="avatar" title={user.name}>{initials(user.name)}</span></div>
        <LangToggle />
      </header>
      <div className={`scrim ${open ? 'open' : ''}`} onClick={() => setOpen(false)} />
      <nav className={`sidebar ${open ? 'open' : ''}`} aria-label="Main">
        <div className="nav-section">{t(ROLE_LABEL[role])}</div>
        {NAV[role].map((n) => (
          <NavLink key={n.to} to={n.to} end={n.end} className={({ isActive }) => `nav-link ${(n.match ? n.match.test(loc.pathname) : isActive) ? 'active' : ''}`}>
            <n.icon size={17} />{t(n.label)}{n.badge && counts[n.badge] > 0 && <span className="count">{counts[n.badge]}</span>}
          </NavLink>
        ))}
        {role !== 'member' && <><div className="nav-section">{t('Research')}</div><NavLink to={`/${role}/study`} className="nav-link"><PackageSearch size={17} />{t('Usability Study')}</NavLink></>}
        <button className="nav-link" style={{ border: 0, background: 'none', width: '100%', marginTop: 8 }} onClick={() => { logout(); nav('/login') }}><LogOut size={17} />{t('Log out')}</button>
        <div className="sidebar-foot">
          <div className="bold" style={{ color: 'var(--ink-2)' }}>{user.name}</div>
          <div>{user.email}</div>
          <div className="mt-s">AI-CMS v2.0</div>
        </div>
      </nav>
      <main className="main" id="main">{!online && <div className="offline-bar"><WifiOff size={14} />{t('Connection lost — retrying…')}</div>}<Outlet /></main>
      {role === 'member' && !loc.pathname.startsWith('/member/chatbot') && <>
        {chat && <div className="chat-pop"><ChatWidget compact onClose={() => setChat(false)} /></div>}
        <button className="fab" onClick={() => setChat(!chat)} aria-label={t('Open chatbot')} data-testid="chat-fab">
          {chat ? <X size={24} /> : <div style={{ display: 'grid', placeItems: 'center' }}><MessageCircle size={22} /><span className="lbl">{t('Chat')}</span></div>}
        </button>
      </>}
    </>
  )
}
