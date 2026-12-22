import { Building2, House, Inbox, type LucideIcon } from 'lucide-react'
import { seesWork } from './auth/roles'
import { useLocale } from './localeContext'
import { message, type MessageKey } from './messages'
import { followLink } from './services/router'
import { OFFICE_PATHS, PAINEL_PATHS } from './panel/ViewToggle'

type Area = { href: string; label: MessageKey; Icon: LucideIcon; also: RegExp }

/** An area's views: the tab opens the one the person used last, kept in this browser, or `first`. */
function lastView(key: string, views: string[], path: string, first: string): string {
  if (views.includes(path)) {
    try { window.localStorage.setItem(key, path) } catch { /* Storage may be disabled; the tab opens the first view. */ }
    return path
  }
  const kept = window.localStorage.getItem(key)
  return kept && views.includes(kept) ? kept : first
}

/** The header's areas (roadmap PU2, D-PU2): the start, the Painel (the work: Quadro, Lista, Indicadores, and the case
 * pages, D-PU11) and the Escritório (the place: Sala, Rede, Eventos). Each view is in one area only. The office's
 * settings are in the office's menu, the platform's in the account menu. */
function areas(roles: string[], path: string): Area[] {
  const all: (Area | false)[] = [
    { href: '/', label: 'home.title', Icon: House, also: /^\/$/ },
    seesWork(roles) && { href: lastView('andar42.painel.view', PAINEL_PATHS, path, '/panel'), label: 'panel.title', Icon: Inbox,
      also: /^\/(panel(\/(board|list))?|indicators)$|^\/cases\// },
    seesWork(roles) && { href: lastView('andar42.office.view', OFFICE_PATHS, path, '/office'), label: 'panel.office.nav', Icon: Building2,
      also: /^\/(office(\/network)?|events)$/ },
  ]
  return all.filter((area): area is Area => area !== false)
}

/** The header's tabs: one per area, the current one marked for assistive technology too. */
export default function AreaNav({ roles }: { roles: string[] }) {
  const { locale } = useLocale()
  const path = window.location.pathname
  return <nav aria-label={message(locale, 'shared.nav.areas')} className="-mb-px flex min-w-0 items-center gap-1 overflow-x-auto">
    {areas(roles, path).map(({ href, label, Icon, also }) => {
      const current = also.test(path)
      return <a key={href} href={href} aria-current={current ? 'page' : undefined} onClick={followLink}
        className="inline-flex items-center gap-2 whitespace-nowrap border-b-[3px] border-transparent px-3 pt-2.5 pb-2 text-sm font-bold text-navy hover:text-accent focus-visible:ring-2 focus-visible:ring-focus outline-none aria-[current=page]:border-accent aria-[current=page]:text-accent">
        <Icon size={16} aria-hidden="true" />{message(locale, label)}
      </a>
    })}
  </nav>
}
