import { useEffect, useState } from 'react'
import AppShell from './components/AppShell'
import CasesBoard from './components/CasesBoard'
import ReplayView from './components/ReplayView'
import InboxView from './components/InboxView'
import CostDashboard from './components/CostDashboard'

export type Screen = 'Cases' | 'Replay' | 'Inbox' | 'Cost'
const SCREENS: Screen[] = ['Cases', 'Replay', 'Inbox', 'Cost']

// The URL hash picks the screen (e.g. #replay, or #replay/5 for step 5, #inbox/3 for the third message), so it can be linked to directly.
function screenFromHash(): Screen {
  const hash = window.location.hash.slice(1).split('/')[0].toLowerCase()
  return SCREENS.find(screen => screen.toLowerCase() === hash) ?? 'Cases'
}
function stepFromHash(): number | null {
  const step = Number(window.location.hash.split('/')[1])
  return Number.isInteger(step) && step > 0 ? step - 1 : null
}

export default function App() {
  const [screen, setScreen] = useState<Screen>(screenFromHash)
  useEffect(() => {
    const onHashChange = () => setScreen(screenFromHash())
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])
  const navigate = (next: Screen) => { window.location.hash = next.toLowerCase() }
  return <AppShell active={screen} onNavigate={navigate}>
    {screen === 'Cases' && <CasesBoard onReplay={() => navigate('Replay')} />}
    {screen === 'Replay' && <ReplayView initialStep={stepFromHash()} />}
    {screen === 'Inbox' && <InboxView initialMoment={stepFromHash()} />}
    {screen === 'Cost' && <CostDashboard />}
  </AppShell>
}
