import AreaNav from './AreaNav'
import TenantSwitcher from './auth/TenantSwitcher'
import { useSession } from './auth/SessionContext'
import { seesWork } from './auth/roles'
import SessionMenu from './auth/SessionMenu'
import ArchLogo from './components/ArchLogo'
import { useLocale } from './localeContext'
import { message } from './messages'
import CaseSearch from './panel/CaseSearch'

/** The global header: the product and the office, the search over the office's cases, the areas the person's roles
 * open, and the menu with the person, the language and the session. */
export default function AppHeader({ title }: { title: string }) {
  const { locale } = useLocale()
  const { session } = useSession()

  return <header className="sticky top-0 z-40 border-b border-line bg-surface/95 backdrop-blur">
    <div className="mx-auto flex min-h-14 max-w-[1320px] flex-wrap items-center gap-x-5 gap-y-2 px-[5vw] py-2 2xl:px-0">
      <a href="/" className="flex flex-none items-center gap-2 text-lg font-extrabold text-accent">
        <ArchLogo />{message(locale, 'shared.product.name')}
      </a>
      {session ? <span className="flex-none text-sm text-ink-muted"><TenantSwitcher currentName={session.tenant.display_name} /></span>
        : <span className="text-sm font-semibold text-ink-muted">{title}</span>}
      {session && seesWork(session.roles) && <div className="flex flex-1 justify-center"><CaseSearch /></div>}
      <div className="ml-auto"><SessionMenu /></div>
    </div>
    {session && <div className="border-t border-line">
      <div className="mx-auto max-w-[1320px] px-[5vw] 2xl:px-0"><AreaNav roles={session.roles} operator={Boolean(session.user.platform_operator)} /></div>
    </div>}
  </header>
}
