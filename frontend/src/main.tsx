import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { demoMode } from '@/lib/env'
import './index.css'

const root = createRoot(document.getElementById('root')!)
const app = demoMode ? import('./DemoApp') : import('./App')
void app.then(({ default: App }) => {
  root.render(<StrictMode><App /></StrictMode>)
}).catch(() => {
  root.render(<p role="alert">Unable to start the app. Check the frontend environment configuration and reload.</p>)
})
