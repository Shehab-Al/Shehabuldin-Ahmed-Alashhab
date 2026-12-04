import { useState, useRef, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Bot, Send, AlertTriangle, RotateCcw, X, Sparkles } from 'lucide-react'
import { useStore } from '../store.jsx'
import { useLang } from '../i18n.jsx'
import { fmtTime, sstore } from '../util.js'

const SKEY = 'aicms.chatSession'
const rich = (text) => text.split(/(\*\*[^*]+\*\*)/g).map((p, i) => (p.startsWith('**') ? <b key={i}>{p.slice(2, -2)}</b> : p))

export default function ChatWidget({ compact, onClose, showDetails: initialDetails = false }) {
  const { db, chat, escalate, user } = useStore()
  const { t, lang } = useLang()
  const nav = useNavigate()
  const [sid, setSid] = useState(() => sstore.getItem(SKEY))
  const [text, setText] = useState('')
  const [typing, setTyping] = useState(false)
  const [details, setDetails] = useState(initialDetails)
  const [failed, setFailed] = useState(null)
  const [pending, setPending] = useState(null)
  const body = useRef()
  const session = db.sessions.find((s) => s.id === sid && s.userId === user.id)
  const msgs = session?.messages || []
  useEffect(() => { body.current?.scrollTo({ top: body.current.scrollHeight, behavior: 'smooth' }) }, [msgs.length, typing])

  const send = (msg) => {
    const m = (msg ?? text).trim(); if (!m || typing) return
    setText(''); setTyping(true); setPending(m)
    chat(sid, m).then(({ sessionId }) => { setSid(sessionId); sstore.setItem(SKEY, sessionId); setFailed(null) })
      .catch(() => setFailed(m)).finally(() => { setTyping(false); setPending(null) })
  }
  const doEscalate = async () => {
    let id = sid
    if (!id) { const r = await chat(null, lang === 'bm' ? 'Saya nak bercakap dengan staf' : 'I want to talk to staff'); id = r.sessionId; setSid(id); sstore.setItem(SKEY, id) }
    await escalate(id, 'Member pressed Escalate to Staff')
  }
  const act = (a) => { if (a.action === 'escalate') doEscalate(); else if (a.to) { nav(a.to); onClose?.() } }
  const reset = () => { sstore.removeItem(SKEY); setSid(null) }
  const escalated = session?.escalation
  const prompts = lang === 'bm'
    ? ['Semak status aduan', 'Tarikh pembaharuan', 'Kelayakan diskaun', 'Hubungi staf']
    : ['Check complaint status', 'Renewal date', 'Discount eligibility', 'Talk to staff']

  return (
    <div className="chat" data-testid="chat">
      <div className="chat-head">
        <span className="bot"><Bot size={18} /></span>
        <div><h3>{t('AI-CMS Assistant')}</h3><div className="status">{escalated && escalated.status !== 'Resolved' ? (escalated.staff ? t('{s} is chatting', { s: escalated.staff }) : t('Waiting for staff…')) : t('Online · replies instantly')}</div></div>
        <span className="lang-chip" title={t('Detected language')}>{(session?.lang || lang).toUpperCase()}</span>
        <button className="icon-btn" style={{ width: 30, height: 30 }} onClick={reset} title={t('New conversation')} aria-label={t('New conversation')}><RotateCcw size={15} /></button>
        {compact && <button className="icon-btn" style={{ width: 30, height: 30 }} onClick={onClose} aria-label={t('Close')}><X size={16} /></button>}
      </div>
      <div className="chat-body" ref={body} aria-live="polite">
        <div className="bubble bot">{t('Hi! How can I help with your complaint or insurance today?')}<div className="small muted" style={{ marginTop: 4 }}>{t('You can write in BM or English.')}</div></div>
        {msgs.map((m, i) => m.from === 'system'
          ? <div key={i} className="bubble system">⚠ {t(m.text)}</div>
          : <div key={i} className={`bubble ${m.from}`}>
              {m.from === 'staff' && <div className="tiny bold" style={{ color: 'var(--green)', marginBottom: 2 }}>{m.by} · CODEX</div>}
              {rich(m.text)}
              {m.from === 'bot' && m.actions?.length > 0 && <div className="acts">{m.actions.map((a, k) => <button key={k} onClick={() => act(a)}>{a.label}</button>)}</div>}
              {m.from === 'bot' && details && <div className="meta"><span className="tag">intent: {m.intent}</span><span className="tag" style={m.conf < 0.7 ? { color: 'var(--red)' } : undefined}>conf {m.conf?.toFixed(2)}</span><span className="tag">{m.lang?.toUpperCase()}{m.mixed ? ' · mixed' : ''}</span><span className="tag">{m.ms} ms</span></div>}
              <div className="tiny" style={{ opacity: .6, marginTop: 3, textAlign: m.from === 'user' ? 'right' : 'left' }}>{fmtTime(m.at)}</div>
            </div>)}
        {pending && <div className="bubble user" style={{ opacity: .75 }}>{pending}</div>}
        {typing && <div className="bubble bot typing"><span /><span /><span /></div>}
        {failed && !typing && <div className="bubble system">⚠ {t('Message not sent — check your connection.')} <button className="link-btn" onClick={() => send(failed)}>{t('Retry')}</button></div>}
        {!msgs.length && !typing && <div>
          <div className="small bold muted mb-s">{t('Suggested prompts:')}</div>
          <div className="chips">{prompts.map((p) => <button key={p} className="chip" onClick={() => send(p)}>{p}</button>)}</div>
        </div>}
      </div>
      <div className="chat-foot">
        {!escalated && <button className="escalate-btn" onClick={doEscalate} data-testid="escalate"><AlertTriangle size={14} />{t('Escalate to Staff')} →</button>}
        <form className="chat-input" onSubmit={(e) => { e.preventDefault(); send() }}>
          <input className="input" value={text} onChange={(e) => setText(e.target.value)} placeholder={t('Type your message...')} aria-label={t('Message')} data-testid="chat-input" />
          <button className="btn btn-blue" disabled={!text.trim() || typing} aria-label={t('Send')}><Send size={15} />{!compact && t('Send')}</button>
        </form>
        <label className="check tiny muted" style={{ alignSelf: 'flex-start' }}><input type="checkbox" checked={details} onChange={(e) => setDetails(e.target.checked)} /><Sparkles size={12} />{t('Show AI details (intent, confidence, language)')}</label>
      </div>
    </div>
  )
}
