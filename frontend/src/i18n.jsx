import { createContext, useContext, useState, useCallback, useEffect } from 'react'
import { lstore } from './util.js'
import { BM } from './bm.js'

const LangCtx = createContext({ lang: 'en', setLang: () => {}, t: (s) => s })

export function LangProvider({ children }) {
  const [lang, setLangState] = useState(() => { try { return lstore.getItem('aicms.lang') || 'en' } catch { return 'en' } })
  const setLang = useCallback((l) => { setLangState(l); try { lstore.setItem('aicms.lang', l) } catch { /* ignore */ } }, [])
  useEffect(() => { document.documentElement.lang = lang === 'bm' ? 'ms' : 'en' }, [lang])
  // t('English text', {n: 3}) → translated string with {placeholders}
  const t = useCallback((s, vars) => {
    let out = lang === 'bm' ? (BM[s] ?? s) : s
    if (vars) for (const [k, v] of Object.entries(vars)) out = out.replaceAll(`{${k}}`, v)
    return out
  }, [lang])
  return <LangCtx.Provider value={{ lang, setLang, t }}>{children}</LangCtx.Provider>
}

export const useLang = () => useContext(LangCtx)
