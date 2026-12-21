import { Building2, HeartPulse, House, Inbox, Server, Settings, type LucideIcon } from 'lucide-react'
import { configures, seesHealth, seesWork } from './auth/roles'
import { useLocale } from './localeContext'
import { message, type MessageKey } from './messages'

type Area = { href: string; label: MessageKey; Icon: LucideIcon; also?: RegExp }

/** The areas a person's roles open, in the header's order; the platform console for Kognita's operators. */
function areas(roles: string[], operator: boolean): Area[] {
  const work = seesWork(roles)
  const all: (Area | false)[] = [
    { href: '/', label: 'home.title', Icon: House },
    work && { href: '/office', label: 'panel.office.nav', Icon: Building2 },
    work && { href: '/panel', label: 'panel.nav', Icon: Inbox, also: /^\/cases\// },
    seesHealth(roles) && { href: '/project-health', label: 'panel.health.nav', Icon: HeartPulse },
    configures(roles) && { href: '/settings', label: 'admin.nav', Icon: Settings, also: /^\/settings\// },
    operator && { href: '/platform', label: 'admin.platform.nav', Icon: Server },
  ]
  return all.filter((area): area is Area => area !== false)
}

/** The header's tabs: one per area, the current one marked for assistive technology too. */
export default function AreaNav({ roles, operator = false }: { roles: string[]; operator?: boolean }) {
  const { locale } = useLocale()
  const path = window.location.pathname
  return <nav aria-label={message(locale, 'shared.nav.areas')} className="-mb-px flex min-w-0 items-center gap-1 overflow-x-auto">
    {areas(roles, operator).map(({ href, label, Icon, also }) => {
      const current = path === href || Boolean(also?.test(path))
      return <a key={href} href={href} aria-current={current ? 'page' : undefined}
        className="inline-flex items-center gap-2 whitespace-nowrap border-b-[3px] border-transparent px-3 pt-2.5 pb-2 text-sm font-bold text-navy hover:text-accent focus-visible:ring-2 focus-visible:ring-focus outline-none aria-[current=page]:border-accent aria-[current=page]:text-accent">
        <Icon size={16} aria-hidden="true" />{message(locale, label)}
      </a>
    })}
  </nav>
}
