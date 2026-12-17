import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
// Bundled, not from Google Fonts, so text looks right offline too.
import '@fontsource-variable/inter'
import '@fontsource-variable/fraunces/opsz.css'
import './index.css'
// Phone v3: tabs, the "Now on tour" bar, sheets, Explore and dark mode.
import './phone.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
