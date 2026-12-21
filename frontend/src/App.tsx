import AppShell from './AppShell'
import HomePage from './home/HomePage'
import { useLocale } from './localeContext'
import { message } from './messages'

export default function App() {
  const { locale } = useLocale()
  return <AppShell title={message(locale, 'home.title')}><HomePage /></AppShell>
}
