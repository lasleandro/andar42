import { BarChart3, List, SquareKanban, type LucideIcon } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { followLink } from '../services/router'

/** A whole-number parameter of the page's address, or null. */
export function numberParam(name: string): number | null {
  const value = Number(new URLSearchParams(window.location.search).get(name))
  return Number.isInteger(value) && value > 0 ? value : null
}

/** Keeps the page's context (`?task=`, `?desk=`, `?project=`) in its address, so a reload or the other view opens it. */
export function setParams(values: Record<string, string | number | null>) {
  const params = new URLSearchParams(window.location.search)
  for (const [name, value] of Object.entries(values)) {
    if (value === null) params.delete(name)
    else params.set(name, String(value))
  }
  const query = params.toString()
  window.history.replaceState(null, '', `${window.location.pathname}${query ? `?${query}` : ''}`)
}

/** The Painel's views (roadmap PU, D-PU2): three drawings of the same work. The Escritório, the Rede and the Eventos
 *  are tabs of the top bar, each one page, so only the Painel has a switch. */
export type View = 'board' | 'list' | 'indicators'
export const PAINEL_PATHS = ['/panel/board', '/panel/list', '/indicators']

/** The Painel's views, the selected task and project carried across. Each of the three pages puts it right under its
 *  header, centred, so it stays in the same place when the person switches. */
export default function ViewToggle({ current, taskId, projectId }: { current: View; taskId: number | null; projectId?: number | null }) {
  const { locale } = useLocale()
  const query = (...parts: string[]) => {
    const joined = parts.filter(Boolean).join('&')
    return joined ? `?${joined}` : ''
  }
  const project = projectId ? `project=${projectId}` : ''
  const task = taskId === null ? '' : `task=${taskId}`
  const views: { key: View; href: string; Icon: LucideIcon; label: string }[] = [
    { key: 'board', href: `/panel/board${query(project, task)}`, Icon: SquareKanban, label: message(locale, 'panel.view.board') },
    { key: 'list', href: `/panel/list${query(project, task)}`, Icon: List, label: message(locale, 'panel.view.list') },
    { key: 'indicators', href: `/indicators${query(project)}`, Icon: BarChart3, label: message(locale, 'panel.view.indicators') },
  ]
  return <nav aria-label={message(locale, 'panel.view.label')} className="view-toggle self-center">
    {views.map(({ key, href, Icon, label }) => <a key={key} href={href} aria-current={key === current ? 'page' : undefined}
      onClick={followLink}><Icon size={16} aria-hidden="true" />{label}</a>)}
  </nav>
}
