import { lazy, Suspense, useEffect } from 'react'
import SettingsPage from './admin/SettingsPage'
import AppShell from './AppShell'
import StartPage from './home/StartPage'
import { SessionProvider } from './auth/SessionContext'
import { replacePage } from './services/navigation'
import { useLocale } from './localeContext'
import { message } from './messages'
import ConsentPage from './auth/ConsentPage'
import AvatarPage from './avatars/AvatarPage'
import CreditsPage from './avatars/CreditsPage'
import CasePage from './panel/CasePage'
import PlatformPage from './platform/PlatformPage'
import HealthPage from './panel/HealthPage'
import OfficePage from './panel/OfficePage'
import PanelPage from './panel/PanelPage'

// The flow view brings React Flow: loaded only when it is opened.
const FlowPage = lazy(() => import('./panel/FlowPage'))

/** The pages, reached by plain links: the server and the dev server answer every path with the app shell. */
export default function App() {
  return <SessionProvider><Page /></SessionProvider>
}

/** An old address that moved: the page at its new one. */
function Redirect({ to }: { to: string }) {
  useEffect(() => replacePage(to), [to])
  return null
}

function Page() {
  const { locale } = useLocale()
  const path = window.location.pathname
  if (path === '/admin') return <Redirect to="/settings" />
  const section = path.match(/^\/settings(?:\/([a-z]+))?$/)
  if (section) {
    return <AppShell title={message(locale, 'admin.title')}><SettingsPage section={section[1] ?? null} /></AppShell>
  }
  if (path === '/panel') {
    return <AppShell title={message(locale, 'panel.title')}><PanelPage /></AppShell>
  }
  if (path === '/office') {
    return <AppShell title={message(locale, 'panel.office.title')}><OfficePage /></AppShell>
  }
  if (path === '/project-health') {
    return <AppShell title={message(locale, 'panel.health.title')}><HealthPage /></AppShell>
  }
  if (path === '/flow') {
    return <AppShell title={message(locale, 'panel.flow.title')}><Suspense fallback={null}><FlowPage /></Suspense></AppShell>
  }
  if (path === '/avatar') {
    return <AppShell title={message(locale, 'avatar.title')}><AvatarPage /></AppShell>
  }
  if (path === '/avatar/credits') {
    return <AppShell title={message(locale, 'avatar.credits.title')}><CreditsPage /></AppShell>
  }
  if (path === '/platform') {
    return <AppShell title={message(locale, 'admin.platform.title')}><PlatformPage /></AppShell>
  }
  if (path === '/oauth/consent') {
    return <AppShell title={message(locale, 'auth.consent.approve')}><ConsentPage /></AppShell>
  }
  const caseId = path.match(/^\/cases\/(\d+)$/)?.[1]
  if (caseId) {
    return <AppShell title={message(locale, 'panel.title')}><CasePage caseId={Number(caseId)} /></AppShell>
  }
  return <AppShell title={message(locale, 'home.title')}><StartPage /></AppShell>
}
