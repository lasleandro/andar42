import { Building2, House, type LucideIcon } from 'lucide-react'
import { seesWork } from './auth/roles'
import { useLocale } from './localeContext'
import { message, type MessageKey } from './messages'
import { followLink } from './services/router'

type Area = { href: string; label: MessageKey; Icon: LucideIcon; also?: RegExp }

/** The office's three views; the Escritório tab opens the one the person used last, kept in this browser. */
const VIEW_KEY = 'andar42.office.view'
const VIEWS = ['/office', '/panel', '/events']

function officeView(path: string): string {
  if (VIEWS.includes(path)) {
    try { window.localStorage.setItem(VIEW_KEY, path) } catch { /* Storage may be disabled; the tab opens the office. */ }
    return path
  }
  const kept = window.localStorage.getItem(VIEW_KEY)
  return kept && VIEWS.includes(kept) ? kept : '/office'
}

/** The header's areas: the start and the office, whose views are the room, the Painel and the events, and whose
 * cases open from them. The office's settings are in the office's menu, the platform's in the account menu. */
function areas(roles: string[], path: string): Area[] {
  const all: (Area | false)[] = [
    { href: '/', label: 'home.title', Icon: House },
    seesWork(roles) && { href: officeView(path), label: 'panel.office.nav', Icon: Building2, also: /^\/(office|panel|events)$|^\/cases\// },
  ]
  return all.filter((area): area is Area => area !== false)
}

/** The header's tabs: one per area, the current one marked for assistive technology too. */
export default function AreaNav({ roles }: { roles: string[] }) {
  const { locale } = useLocale()
  const path = window.location.pathname
  return <nav aria-label={message(locale, 'shared.nav.areas')} className="-mb-px flex min-w-0 items-center gap-1 overflow-x-auto">
    {areas(roles, path).map(({ href, label, Icon, also }) => {
      const current = path === href || Boolean(also?.test(path))
      return <a key={href} href={href} aria-current={current ? 'page' : undefined} onClick={followLink}
        className="inline-flex items-center gap-2 whitespace-nowrap border-b-[3px] border-transparent px-3 pt-2.5 pb-2 text-sm font-bold text-navy hover:text-accent focus-visible:ring-2 focus-visible:ring-focus outline-none aria-[current=page]:border-accent aria-[current=page]:text-accent">
        <Icon size={16} aria-hidden="true" />{message(locale, label)}
      </a>
    })}
  </nav>
}
