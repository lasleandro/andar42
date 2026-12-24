import { lazy, Suspense, useEffect } from 'react'
import SettingsPage from './admin/SettingsPage'
import AppShell from './AppShell'
import StartPage from './home/StartPage'
import OfficesPage from './home/OfficesPage'
import { SessionProvider } from './auth/SessionContext'
import { InboxProvider } from './inbox/InboxContext'
import { WordsProvider } from './words/WordsContext'
import { replacePage } from './services/navigation'
import { usePath } from './services/router'
import { useLocale } from './localeContext'
import { message } from './messages'
import ConsentPage from './auth/ConsentPage'
import AvatarPage from './avatars/AvatarPage'
import CreditsPage from './avatars/CreditsPage'
import CasePage from './panel/CasePage'
import PlatformPage from './platform/PlatformPage'
import OfficePlatformPage from './platform/OfficePlatformPage'
import HealthPage from './panel/HealthPage'
import EventsPage from './panel/EventsPage'
import OfficePage from './panel/OfficePage'
import PanelPage from './panel/PanelPage'

// The flow view brings React Flow: loaded only when it is opened.
const FlowPage = lazy(() => import('./panel/FlowPage'))
const IndicatorsPage = lazy(() => import('./panel/indicators/IndicatorsPage'))
// The template builder brings React Flow; only the Andar 42 team opens it (roadmap WB2).
const TemplateEditorPage = lazy(() => import('./platform/builder/TemplateEditorPage'))

/** The pages: the server and the dev server answer every path with the app shell, and the header's links open them in
 * the same document (`openPage`), so the header stays in place between them. */
export default function App() {
  return <SessionProvider><WordsProvider><InboxProvider><Page /></InboxProvider></WordsProvider></SessionProvider>
}

/** An old address that moved: the page at its new one. */
function Redirect({ to }: { to: string }) {
  useEffect(() => replacePage(to), [to])
  return null
}

function Page() {
  const { locale } = useLocale()
  const path = usePath()
  if (path === '/admin') return <Redirect to="/settings" />
  const section = path.match(/^\/settings(?:\/([a-z-]+))?$/)
  if (section) {
    return <AppShell title={message(locale, 'admin.title')}><SettingsPage section={section[1] ?? null} /></AppShell>
  }
  // The Painel's layouts and the office's Sala and Rede are one page each, drawn at the same place for all their
  // addresses, so switching between them keeps what the page read (roadmap PU0 step 4).
  if (path === '/panel' || path === '/panel/board' || path === '/panel/list') {
    return <AppShell title={message(locale, 'panel.title')}><PanelPage path={path} /></AppShell>
  }
  if (path === '/office' || path === '/office/network') {
    return <AppShell title={message(locale, 'panel.office.title')}><OfficePage path={path} /></AppShell>
  }
  if (path === '/events') {
    return <AppShell title={message(locale, 'panel.events.title')}><EventsPage /></AppShell>
  }
  if (path === '/indicators') {
    return <AppShell title={message(locale, 'reports.title')}><Suspense fallback={null}><IndicatorsPage /></Suspense></AppShell>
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
  if (path === '/offices') {
    return <AppShell title={message(locale, 'offices.title')} scope="platform"><OfficesPage /></AppShell>
  }
  if (path === '/platform/office') {
    return <AppShell title={message(locale, 'admin.platform.office.title')}><OfficePlatformPage /></AppShell>
  }
  if (path === '/platform') {
    return <AppShell title={message(locale, 'admin.platform.title')} scope="platform"><PlatformPage /></AppShell>
  }
  const draft = path.match(/^\/platform\/templates\/([a-z][a-z0-9_]*)\/(\d+)$/)
  if (draft) {
    return <AppShell title={message(locale, 'admin.builder.title')} scope="platform"><Suspense fallback={null}>
      <TemplateEditorPage key={path} templateKey={draft[1]} version={draft[2]} /></Suspense></AppShell>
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
