import AdminPage from './admin/AdminPage'
import AppShell from './AppShell'
import HomePage from './home/HomePage'
import { useLocale } from './localeContext'
import { message } from './messages'

/** Two pages, reached by plain links: the server and the dev server answer every path with the app shell. */
export default function App() {
  const { locale } = useLocale()
  if (window.location.pathname === '/admin') {
    return <AppShell title={message(locale, 'admin.title')}><AdminPage /></AppShell>
  }
  return <AppShell title={message(locale, 'home.title')}><HomePage /></AppShell>
}
