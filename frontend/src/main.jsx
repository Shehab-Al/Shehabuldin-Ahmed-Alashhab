import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './styles.css'
import { LangProvider } from './i18n.jsx'
import { StoreProvider } from './store.jsx'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <LangProvider>
      <StoreProvider>
        <App />
      </StoreProvider>
    </LangProvider>
  </StrictMode>,
)
