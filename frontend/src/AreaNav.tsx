import type { MouseEvent } from 'react'
import { Activity, Building2, House, Inbox, LayoutGrid, Server, Share2, type LucideIcon } from 'lucide-react'
import { seesWork } from './auth/roles'
import { useLocale } from './localeContext'
import { message, type MessageKey } from './messages'
import { openPage } from './services/router'
import { PAINEL_PATHS } from './panel/ViewToggle'
import { useWide } from './panel/useWide'

/** A tab: where it goes, what it says, the paths where it is current and the address's context it takes along. */
type Area = { href: string; label: MessageKey; Icon: LucideIcon; also: RegExp; carries: string[] }

/** An area's views: the tab opens the one the person used last, kept in this browser, or `first`. */
function lastView(key: string, views: string[], path: string, first: string): string {
  if (views.includes(path)) {
    try { window.localStorage.setItem(key, path) } catch { /* Storage may be disabled; the tab opens the first view. */ }
    return path
  }
  const kept = window.localStorage.getItem(key)
  return kept && views.includes(kept) ? kept : first
}

/** The header's tabs (roadmap PU, D-PU2): the start, the Painel (the work: Quadro, Lista, Indicadores, and the case
 * pages, D-PU11), then the places, each one page: the Escritório (the room), the Rede and the Eventos. The room cannot
 * be read on a narrow screen (OR0), so there the Escritório tab is not offered and the Rede is the way in. The office's
 * settings are in the office's menu, the platform's in the account menu. */
function areas(roles: string[], path: string, wide: boolean): Area[] {
  const works = seesWork(roles)
  const all: (Area | false)[] = [
    { href: '/', label: 'home.title', Icon: House, also: /^\/$/, carries: [] },
    works && { href: lastView('andar42.painel.view', PAINEL_PATHS, path, '/panel'), label: 'panel.title', Icon: Inbox,
      also: /^\/(panel(\/(board|list))?|indicators)$|^\/cases\//, carries: ['project', 'task'] },
    works && wide && { href: '/office', label: 'panel.office.nav', Icon: Building2, also: /^\/office$/, carries: ['project', 'task'] },
    works && { href: '/office/network', label: 'panel.view.network', Icon: Share2, also: /^\/office\/network$/, carries: ['project'] },
    works && { href: '/events', label: 'panel.view.events', Icon: Activity, also: /^\/events$/, carries: ['project'] },
  ]
  return all.filter((area): area is Area => area !== false)
}

/** The platform's tabs (roadmap PH0): the offices, the operator's home, and the console, current on the template
 * builder too. */
const PLATFORM_AREAS: Area[] = [
  { href: '/offices', label: 'offices.nav', Icon: LayoutGrid, also: /^\/offices$/, carries: [] },
  { href: '/platform', label: 'admin.platform.nav', Icon: Server, also: /^\/platform(\/templates\/.+)?$/, carries: [] },
]

/** A tab's click, followed in this document with the project and the open task the page holds now: they live in the
 *  address, changed in place as the person chooses, so they are read when the tab is clicked, not when it is drawn. */
function follow(event: MouseEvent<HTMLAnchorElement>, { href, carries }: Area): void {
  if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
  const target = new URL(href, window.location.origin)
  if (target.pathname === window.location.pathname) return
  const here = new URLSearchParams(window.location.search)
  for (const name of carries) {
    const value = here.get(name)
    if (value && !target.searchParams.has(name)) target.searchParams.set(name, value)
  }
  event.preventDefault()
  openPage(`${target.pathname}${target.search}`)
}

/** The header's tabs: one per place, the current one marked for assistive technology too. */
export default function AreaNav({ roles, platform = false }: { roles: string[]; platform?: boolean }) {
  const { locale } = useLocale()
  const wide = useWide()
  const path = window.location.pathname
  return <nav aria-label={message(locale, 'shared.nav.areas')} className="-mb-px flex min-w-0 items-center gap-1 overflow-x-auto">
    {(platform ? PLATFORM_AREAS : areas(roles, path, wide)).map(area => {
      const { href, label, Icon, also } = area
      const current = also.test(path)
      return <a key={href} href={href} aria-current={current ? 'page' : undefined} onClick={event => follow(event, area)}
        className="inline-flex items-center gap-2 whitespace-nowrap border-b-[3px] border-transparent px-3 pt-2.5 pb-2 text-sm font-bold text-navy hover:text-accent focus-visible:ring-2 focus-visible:ring-focus outline-none aria-[current=page]:border-accent aria-[current=page]:text-accent">
        <Icon size={16} aria-hidden="true" />{message(locale, label)}
      </a>
    })}
  </nav>
}
