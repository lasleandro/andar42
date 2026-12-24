import { Server } from 'lucide-react'
import type { Scope } from './AppShell'
import AreaNav from './AreaNav'
import OfficeMenu from './auth/TenantSwitcher'
import { useSession } from './auth/SessionContext'
import { seesWork } from './auth/roles'
import SessionMenu from './auth/SessionMenu'
import ArchLogo from './components/ArchLogo'
import InboxButton from './inbox/InboxButton'
import { useLocale } from './localeContext'
import { message } from './messages'
import CaseSearch from './panel/CaseSearch'

/** The global header. In a tenant's pages: the product and the office's menu (other offices, its settings), the search
 * over the office's cases, the messages left for the person (roadmap EN1), the day's work areas, and the account menu
 * with the person, the platform's settings, the language and the session. In the platform's pages (roadmap PH0): the
 * product, leading to the offices, a "Plataforma" label in place of the office, the platform's tabs and the account
 * menu; nothing of a tenant. The logo and the account menu stay at the same place in both. */
export default function AppHeader({ title, scope = 'tenant' }: { title: string; scope?: Scope }) {
  const { locale } = useLocale()
  const { session } = useSession()
  const platform = scope === 'platform' && Boolean(session)
  const works = !platform && Boolean(session && seesWork(session.roles))

  return <header className="sticky top-0 z-40 border-b border-line bg-surface/95 backdrop-blur">
    <div className="mx-auto flex min-h-14 max-w-[1320px] flex-wrap items-center gap-x-5 gap-y-2 px-[5vw] py-2 2xl:px-0">
      <a href={platform ? '/offices' : '/'} className="flex flex-none items-center gap-2 text-lg font-extrabold text-accent">
        <ArchLogo />{message(locale, 'shared.product.name')}
      </a>
      {platform ? <span className="inline-flex flex-none items-center gap-1.5 rounded-full border border-accent-secondary bg-sky px-2.5 py-1 text-xs font-bold text-ink">
        <Server size={15} aria-hidden="true" className="text-accent-secondary" />{message(locale, 'offices.platformLabel')}</span>
        : session ? <span className="flex-none text-sm text-ink-muted"><OfficeMenu currentName={session.tenant.display_name} roles={session.roles}
          operator={Boolean(session.user.platform_operator)} /></span>
          : <span className="text-sm font-semibold text-ink-muted">{title}</span>}
      {works && <div className="flex flex-1 justify-center"><CaseSearch /></div>}
      <div className="ml-auto flex items-center gap-1">{works && <InboxButton />}<SessionMenu /></div>
    </div>
    {session && <div className="border-t border-line">
      <div className="mx-auto flex max-w-[1320px] items-center gap-4 px-[5vw] 2xl:px-0">
        <AreaNav roles={session.roles} platform={platform} />
      </div>
    </div>}
  </header>
}
