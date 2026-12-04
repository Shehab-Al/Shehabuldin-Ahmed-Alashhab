import { useState, useRef, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Eye, EyeOff, Mail, CheckCircle2, ShieldCheck, ClipboardCheck } from 'lucide-react'
import { useStore } from '../store.jsx'
import { useLang } from '../i18n.jsx'
import { Field } from '../components/ui.jsx'
import { Brand, LangToggle } from '../components/Shell.jsx'

export const homeFor = (u) => (u.role === 'member' ? '/member' : `/${u.role}`)

function AuthLayout({ children }) {
  return (
    <div className="auth">
      <div className="auth-head"><Brand to="/login" /><div style={{ position: 'absolute', right: 20 }}><LangToggle /></div></div>
      <div className="auth-body">{children}</div>
    </div>
  )
}

export function Login() {
  const { login, toast } = useStore(); const { t } = useLang(); const nav = useNavigate()
  const [email, setEmail] = useState(''); const [pw, setPw] = useState(''); const [show, setShow] = useState(false)
  const [err, setErr] = useState({}); const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e?.preventDefault()
    const v = {}; if (!email.trim()) v.email = t('Please enter your email or username.'); if (!pw) v.pw = t('Please enter your password.')
    setErr(v); if (Object.keys(v).length) return
    setBusy(true); const r = await login(email, pw); setBusy(false)
    if (!r.ok) return setErr({ form: t(r.error) })
    if (r.needsOtp) { toast(t('Verification code sent'), r.otp ? t('Demo email to {e}: your code is {c}', { e: r.user.email, c: r.otp }) : t('Check your email for the 6-digit code.'), 'info', 20000); nav('/verify') }
    else nav(homeFor(r.user))
  }
  const demo = (e) => { setEmail(e); setPw('demo123'); setErr({}) }
  return (
    <AuthLayout>
      <div className="card auth-card">
        <h1>{t('Sign in to AI-CMS')}</h1>
        <div className="sub">{t('Member • CODEX Staff • Administrator')}</div>
        <form onSubmit={submit} className="stack" style={{ gap: 16, marginTop: 24 }} noValidate>
          {err.form && <div className="alert err" role="alert">{err.form}</div>}
          <Field label={t('Email / Username')} error={err.email} htmlFor="email"><input id="email" className={`input ${err.email ? 'err' : ''}`} type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@example.com" /></Field>
          <Field label={t('Password')} error={err.pw} htmlFor="pw">
            <div style={{ position: 'relative' }}><input id="pw" className={`input ${err.pw ? 'err' : ''}`} type={show ? 'text' : 'password'} autoComplete="current-password" value={pw} onChange={(e) => setPw(e.target.value)} placeholder="••••••••" style={{ paddingRight: 40 }} />
              <button type="button" className="link-btn" style={{ position: 'absolute', right: 10, top: 11, color: 'var(--muted)' }} onClick={() => setShow(!show)} aria-label={show ? t('Hide password') : t('Show password')}>{show ? <EyeOff size={17} /> : <Eye size={17} />}</button></div>
          </Field>
          <div style={{ textAlign: 'right', marginTop: -8 }}><Link to="/reset" className="small">{t('Forgot password?')}</Link></div>
          <button className="btn btn-primary btn-lg btn-block" disabled={busy}>{busy ? t('Signing in…') : t('LOG IN')}</button>
          <Link to="/register" className="btn btn-ghost btn-block" style={{ height: 42 }}>{t('Create member account')}</Link>
        </form>
        <div className="divider" />
        <div className="demo-box">
          <div className="tiny bold muted" style={{ letterSpacing: '.05em', textTransform: 'uppercase' }}>{t('Demo accounts')} · {t('password')} <span className="mono">demo123</span></div>
          <div className="row mt-s"><button className="btn btn-ghost btn-sm" onClick={() => demo('s.ahmed@codex.my')}>{t('Member')}</button><button className="btn btn-ghost btn-sm" onClick={() => demo('husna@codex.my')}>{t('Staff')}</button><button className="btn btn-ghost btn-sm" onClick={() => demo('rushdi@codex.my')}>{t('Admin')}</button></div>
        </div>
        <p className="tiny muted" style={{ textAlign: 'center', marginTop: 16 }}>{t('Role-based redirect • OTP for Staff/Admin')}</p>
        <Link to="/study" className="btn btn-outline btn-block btn-sm mt-s"><ClipboardCheck size={14} />{t('Take part in the usability study')}</Link>
      </div>
    </AuthLayout>
  )
}

export function Verify() {
  const { verifyOtp, resendOtp, toast } = useStore(); const { t } = useLang(); const nav = useNavigate()
  const [d, setD] = useState(['', '', '', '', '', '']); const [err, setErr] = useState(''); const [left, setLeft] = useState(42)
  const refs = useRef([])
  useEffect(() => { const i = setInterval(() => setLeft((l) => Math.max(0, l - 1)), 1000); return () => clearInterval(i) }, [])
  useEffect(() => { refs.current[0]?.focus() }, [])
  const set = (i, v) => {
    const digits = v.replace(/\D/g, '')
    if (digits.length > 1) { const arr = digits.slice(0, 6).split(''); setD([...arr, ...Array(6 - arr.length).fill('')]); refs.current[Math.min(5, arr.length)]?.focus(); return }
    const n = [...d]; n[i] = digits; setD(n); if (digits && i < 5) refs.current[i + 1]?.focus()
  }
  const submit = async (e) => {
    e.preventDefault(); const code = d.join('')
    if (code.length < 6) return setErr(t('Enter all 6 digits.'))
    const r = await verifyOtp(code); if (!r.ok) return setErr(t(r.error))
    nav(homeFor(r.user))
  }
  return (
    <AuthLayout>
      <div className="card auth-card">
        <div style={{ display: 'grid', placeItems: 'center', marginBottom: 10 }}><span className="success-ic" style={{ background: 'var(--blue-50)', borderColor: 'var(--blue-100)', color: 'var(--blue)' }}><ShieldCheck size={26} /></span></div>
        <h1>{t('Two-Factor Verification')}</h1>
        <div className="sub">{t('Enter the 6-digit code sent to your email')}</div>
        <form onSubmit={submit} className="stack" style={{ marginTop: 24 }}>
          <div className="otp" onPaste={(e) => { e.preventDefault(); set(0, e.clipboardData.getData('text')) }}>
            {d.map((v, i) => <input key={i} ref={(el) => (refs.current[i] = el)} value={v} inputMode="numeric" maxLength={6} aria-label={`Digit ${i + 1}`}
              onChange={(e) => set(i, e.target.value)} onKeyDown={(e) => e.key === 'Backspace' && !v && i > 0 && refs.current[i - 1].focus()} />)}
          </div>
          {err && <div className="err-msg" style={{ textAlign: 'center' }} role="alert">{err}</div>}
          <button className="btn btn-primary btn-lg btn-block">{t('VERIFY')}</button>
          <div className="small muted" style={{ textAlign: 'center' }}>
            {left > 0 ? t('Resend code in 00:{s}', { s: String(left).padStart(2, '0') }) : <button type="button" className="link-btn" onClick={async () => { const c = await resendOtp(); setLeft(42); toast(t('New code sent'), c ? t('Demo code: {c}', { c }) : t('Check your email.'), 'info', 15000) }}>{t('Resend code')}</button>}
          </div>
          <div style={{ textAlign: 'center' }}><Link to="/login" className="small">← {t('Back to login')}</Link></div>
        </form>
      </div>
    </AuthLayout>
  )
}

export function Reset() {
  const { resetPassword } = useStore(); const { t } = useLang()
  const [email, setEmail] = useState(''); const [sent, setSent] = useState(false); const [err, setErr] = useState('')
  const submit = (e) => { e.preventDefault(); if (!/^\S+@\S+\.\S+$/.test(email)) return setErr(t('Please enter a valid email address.')); setErr(''); resetPassword(email); setSent(true) }
  return (
    <AuthLayout>
      <div className="card auth-card">
        <div style={{ display: 'grid', placeItems: 'center', marginBottom: 10 }}><span className="success-ic" style={{ background: 'var(--blue-50)', borderColor: 'var(--blue-100)', color: 'var(--blue)' }}><Mail size={24} /></span></div>
        <h1>{t('Reset Password')}</h1>
        <div className="sub">{t("We'll email you a secure reset link")}</div>
        <form onSubmit={submit} className="stack" style={{ marginTop: 24 }} noValidate>
          <Field label={t('Registered email')} error={err} htmlFor="remail"><input id="remail" className={`input ${err ? 'err' : ''}`} type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@example.com" /></Field>
          <button className="btn btn-primary btn-lg btn-block">{t('SEND RESET LINK')}</button>
          {sent && <div className="alert ok" role="status"><CheckCircle2 size={16} />{t('If the email exists, a link has been sent.')}</div>}
          <div style={{ textAlign: 'center' }}><Link to="/login" className="small">← {t('Back to login')}</Link></div>
        </form>
      </div>
    </AuthLayout>
  )
}

export function Register() {
  const { register, toast } = useStore(); const { t } = useLang(); const nav = useNavigate()
  const [f, setF] = useState({ name: '', email: '', phone: '', memberNo: '', sector: '', password: '', confirm: '', agree: false })
  const [err, setErr] = useState({})
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  const strength = [/.{8,}/, /[A-Z]/, /[0-9]/, /[^A-Za-z0-9]/].filter((r) => r.test(f.password)).length
  const submit = async (e) => {
    e.preventDefault(); const v = {}
    if (f.name.trim().length < 3) v.name = t('Please enter your full name.')
    if (!/^\S+@\S+\.\S+$/.test(f.email)) v.email = t('Please enter a valid email address.')
    if (!/^\+?6?0?1\d[-\s]?\d{3,4}\s?\d{4}$/.test(f.phone.replace(/\s/g, ''))) v.phone = t('Use a Malaysian mobile number, e.g. +60 12-345 6789.')
    if (!/^CODEX-\d{6}$/i.test(f.memberNo.trim())) v.memberNo = t('Format: CODEX-123456 (on your membership card).')
    if (!f.sector) v.sector = t('Please select your sector.')
    if (f.password.length < 8) v.password = t('At least 8 characters.')
    if (f.confirm !== f.password) v.confirm = t('Passwords do not match.')
    if (!f.agree) v.agree = t('Please accept the PDPA consent.')
    setErr(v); if (Object.keys(v).length) return
    const r = await register({ ...f, memberNo: f.memberNo.toUpperCase() })
    if (!r.ok) return setErr({ email: t(r.error) })
    toast(t('Account created'), t('You can now sign in with your email.')); nav('/login')
  }
  return (
    <AuthLayout>
      <div className="card auth-card" style={{ maxWidth: 560 }}>
        <h1>{t('Create member account')}</h1>
        <div className="sub">{t('For registered CODEX cooperative members')}</div>
        <form onSubmit={submit} className="form-grid" style={{ marginTop: 24 }} noValidate>
          <Field className="full" label={t('Full name (as per IC)')} req error={err.name} htmlFor="rn"><input id="rn" className={`input ${err.name ? 'err' : ''}`} value={f.name} onChange={set('name')} /></Field>
          <Field label={t('Email')} req error={err.email} htmlFor="re"><input id="re" className={`input ${err.email ? 'err' : ''}`} type="email" value={f.email} onChange={set('email')} placeholder="name@example.com" /></Field>
          <Field label={t('Mobile number')} req error={err.phone} htmlFor="rp"><input id="rp" className={`input ${err.phone ? 'err' : ''}`} value={f.phone} onChange={set('phone')} placeholder="+60 12-345 6789" /></Field>
          <Field label={t('Member ID')} req error={err.memberNo} htmlFor="rm"><input id="rm" className={`input ${err.memberNo ? 'err' : ''}`} value={f.memberNo} onChange={set('memberNo')} placeholder="CODEX-123456" /></Field>
          <Field label={t('Sector')} req error={err.sector} hint={t('Used for insurance discount guidance')} htmlFor="rs">
            <select id="rs" className={`select ${err.sector ? 'err' : ''}`} value={f.sector} onChange={set('sector')}><option value="">{t('Select…')}</option><option value="Government">{t('Government')}</option><option value="Private">{t('Private')}</option><option value="Self-employed">{t('Self-employed')}</option></select>
          </Field>
          <Field label={t('Password')} req error={err.password} htmlFor="rpw"><input id="rpw" className={`input ${err.password ? 'err' : ''}`} type="password" value={f.password} onChange={set('password')} />
            {f.password && <div className="row" style={{ gap: 4 }}>{[0, 1, 2, 3].map((i) => <span key={i} style={{ flex: 1, height: 4, borderRadius: 2, background: i < strength ? ['#ef4444', '#f59e0b', '#10b981', '#059669'][strength - 1] : 'var(--border)' }} />)}<span className="tiny muted" style={{ marginLeft: 6 }}>{[t('Weak'), t('Weak'), t('Fair'), t('Good'), t('Strong')][strength]}</span></div>}
          </Field>
          <Field label={t('Confirm password')} req error={err.confirm} htmlFor="rc"><input id="rc" className={`input ${err.confirm ? 'err' : ''}`} type="password" value={f.confirm} onChange={set('confirm')} /></Field>
          <div className="full"><label className="check"><input type="checkbox" checked={f.agree} onChange={set('agree')} />{t('I consent to CODEX processing my personal data under PDPA 2010.')}</label>{err.agree && <div className="err-msg">{err.agree}</div>}</div>
          <button className="btn btn-primary btn-lg full">{t('Create account')}</button>
          <div className="full" style={{ textAlign: 'center' }}><Link to="/login" className="small">← {t('Already have an account? Log in')}</Link></div>
        </form>
      </div>
    </AuthLayout>
  )
}
