import { HashRouter, MemoryRouter, Routes, Route, Navigate } from 'react-router-dom'
import { useEffect } from 'react'
import { useStore } from './store.jsx'
import { useLang } from './i18n.jsx'
import Shell from './components/Shell.jsx'
import { Toasts } from './components/ui.jsx'
import { Login, Verify, Reset, Register, homeFor } from './pages/auth.jsx'
import * as M from './pages/member.jsx'
import * as S from './pages/staff.jsx'
import * as A from './pages/admin.jsx'
import { StudyStart, StudyBanner, StudyResults } from './pages/study.jsx'
import Landing from './pages/landing.jsx'

// Role-based access control (SRS FR 1.2, NFR 4.1)
function Guard({ roles }) {
  const { user, toast, loading, token } = useStore(); const { t } = useLang()
  const denied = user && !roles.includes(user.role)
  useEffect(() => { if (denied) toast(t('Access denied'), t('Your role does not have access to that page.'), 'err') }, [denied]) // eslint-disable-line
  if (token && (loading || !user)) return <div className="boot"><div className="spinner" /><div className="small muted">{t('Loading…')}</div></div>
  if (!user) return <Navigate to="/login" replace />
  if (denied) return <Navigate to={homeFor(user)} replace />
  return <Shell role={user.role} />
}
function Home() { const { user } = useStore(); return <Navigate to={user ? homeFor(user) : '/login'} replace /> }
function AdminComplaint() { return <S.ComplaintResolve /> }

// Inside the hosted artifact frame the URL hash is managed by the host, so routing stays in memory there.
const framed = (() => { try { return window.self !== window.top } catch { return true } })()
const Router = framed ? MemoryRouter : HashRouter

export default function App() {
  const { toasts, dismissToast } = useStore()
  return (
    <Router>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/verify" element={<Verify />} />
        <Route path="/reset" element={<Reset />} />
        <Route path="/register" element={<Register />} />
        <Route path="/study" element={<StudyStart />} />

        <Route path="/member" element={<Guard roles={['member']} />}>
          <Route index element={<M.MemberDashboard />} />
          <Route path="complaints/new" element={<M.ComplaintNew />} />
          <Route path="complaints/:id/submitted" element={<M.ComplaintSubmitted />} />
          <Route path="complaints/:id" element={<M.ComplaintDetail />} />
          <Route path="complaints" element={<M.Complaints />} />
          <Route path="chatbot" element={<M.ChatbotPage />} />
          <Route path="insurance/new" element={<M.InsuranceNew />} />
          <Route path="insurance/products" element={<M.Products />} />
          <Route path="insurance/:id/submitted" element={<M.InsuranceSubmitted />} />
          <Route path="insurance" element={<M.InsuranceList />} />
          <Route path="notifications" element={<M.Notifications />} />
          <Route path="profile" element={<M.Profile />} />
          <Route path="*" element={<M.NotFound />} />
        </Route>

        <Route path="/staff" element={<Guard roles={['staff']} />}>
          <Route index element={<S.StaffDashboard />} />
          <Route path="complaints" element={<S.ComplaintQueue />} />
          <Route path="complaints/:id" element={<S.ComplaintResolve />} />
          <Route path="insurance" element={<S.InsuranceQueue />} />
          <Route path="insurance/:id" element={<S.InsuranceCase />} />
          <Route path="escalations" element={<S.Escalations />} />
          <Route path="chatlogs" element={<S.ChatLogs />} />
          <Route path="study" element={<StudyResults />} />
          <Route path="profile" element={<M.Profile />} />
          <Route path="*" element={<M.NotFound />} />
        </Route>

        <Route path="/admin" element={<Guard roles={['admin']} />}>
          <Route index element={<A.AdminDashboard />} />
          <Route path="categories" element={<A.Categories />} />
          <Route path="knowledge" element={<A.KnowledgeBase />} />
          <Route path="users" element={<A.UsersAdmin />} />
          <Route path="notifications" element={<A.NotificationTemplates />} />
          <Route path="ai" element={<A.AIPerformance />} />
          <Route path="audit" element={<A.Audit />} />
          <Route path="complaint/:id" element={<AdminComplaint />} />
          <Route path="complaints" element={<A.AdminComplaints />} />
          <Route path="outbox" element={<A.Outbox />} />
          <Route path="study" element={<StudyResults />} />
          <Route path="*" element={<M.NotFound />} />
        </Route>

        <Route path="/study/results" element={<Guard roles={['staff', 'admin']} />}>
          <Route index element={<StudyResults />} />
        </Route>
        <Route path="*" element={<Home />} />
      </Routes>
      <StudyBanner />
      <Toasts items={toasts} onClose={dismissToast} />
    </Router>
  )
}
