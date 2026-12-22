import { useLayoutEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Activity, BarChart3, List, Map as MapIcon, Share2, SquareKanban, type LucideIcon } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { followLink } from '../services/router'
import { useWide } from './useWide'

/** The header's place for the switch: the same on both views, so it does not move when the person switches. */
export const VIEW_SWITCH_SLOT = 'view-switch-slot'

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

/** The views of the top bar's two areas (roadmap PU2, D-PU2): the Painel, the work, and the Escritório, the place.
 *  Each view is in one area only. */
export type View = 'board' | 'list' | 'indicators' | 'office' | 'network' | 'events'
export const PAINEL_PATHS = ['/panel/board', '/panel/list', '/indicators']
export const OFFICE_PATHS = ['/office', '/office/network', '/events']
const PAINEL_VIEWS: View[] = ['board', 'list', 'indicators']

/** The current area's views, in the header's slot, the selected task and project carried across. Without the header
 *  (a page drawn alone), it shows where the page puts it. The Sala is not offered on a narrow screen (OR0). */
export default function ViewToggle({ current, taskId, projectId }: { current: View; taskId: number | null; projectId?: number | null }) {
  const { locale } = useLocale()
  const wide = useWide()
  // Looked up before the first paint: `undefined` until then, `null` without the header.
  const [slot, setSlot] = useState<HTMLElement | null | undefined>(undefined)
  useLayoutEffect(() => setSlot(document.getElementById(VIEW_SWITCH_SLOT)), [])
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
    { key: 'office', href: `/office${query(project, task)}`, Icon: MapIcon, label: message(locale, 'panel.view.room') },
    { key: 'network', href: `/office/network${query(project)}`, Icon: Share2, label: message(locale, 'panel.view.network') },
    { key: 'events', href: `/events${query(project)}`, Icon: Activity, label: message(locale, 'panel.view.events') },
  ]
  const inPainel = PAINEL_VIEWS.includes(current)
  const shown = views.filter(({ key }) => PAINEL_VIEWS.includes(key) === inPainel && (wide || key !== 'office'))
  if (slot === undefined) return null
  const toggle = <nav aria-label={message(locale, 'panel.view.label')} className="view-toggle">
    {shown.map(({ key, href, Icon, label }) => <a key={key} href={href} aria-current={key === current ? 'page' : undefined}
      onClick={followLink}><Icon size={16} aria-hidden="true" />{label}</a>)}
  </nav>
  return slot ? createPortal(toggle, slot) : toggle
}
