import { Building2 } from 'lucide-react'
import SessionMenu from './auth/SessionMenu'
import LanguageSwitcher from './LanguageSwitcher'
import { useLocale } from './localeContext'
import { message } from './messages'

export default function AppHeader({ title }: { title: string }) {
  const { locale } = useLocale()

  return (
    <header className="topbar">
      <div className="brand-lockup">
        <span className="brand-mark" aria-hidden="true"><Building2 size={18} /></span>
        <strong>{message(locale, 'shared.product.name')}</strong>
      </div>
      <div className="topbar-context">
        <div className="topbar-context-primary">
          <span className="topbar-context-divider" aria-hidden="true" />
          <span className="topbar-title">{title}</span>
        </div>
        <div className="topbar-actions">
          <LanguageSwitcher />
          <SessionMenu />
        </div>
      </div>
    </header>
  )
}
