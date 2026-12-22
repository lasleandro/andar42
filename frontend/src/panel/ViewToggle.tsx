import { useLayoutEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Activity, BarChart3, Building2, Inbox } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { followLink } from '../services/router'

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

/** The Painel / Escritório / Eventos / Indicadores switch: views of the same work, the selected task and project
 * carried across. It shows in the header's slot; without the header (a page drawn alone), where the page puts it. */
export default function ViewToggle({ current, taskId, projectId }: { current: 'panel' | 'office' | 'events' | 'indicators'; taskId: number | null; projectId?: number | null }) {
  const { locale } = useLocale()
  // Looked up before the first paint: `undefined` until then, `null` without the header.
  const [slot, setSlot] = useState<HTMLElement | null | undefined>(undefined)
  useLayoutEffect(() => setSlot(document.getElementById(VIEW_SWITCH_SLOT)), [])
  const task = taskId === null ? '' : `task=${taskId}`
  const office = [projectId ? `project=${projectId}` : '', task].filter(Boolean).join('&')
  const views = [
    { key: 'panel', href: `/panel${task ? `?${task}` : ''}`, Icon: Inbox, label: message(locale, 'panel.view.panel') },
    { key: 'office', href: `/office${office ? `?${office}` : ''}`, Icon: Building2, label: message(locale, 'panel.view.office') },
    { key: 'events', href: `/events${projectId ? `?project=${projectId}` : ''}`, Icon: Activity, label: message(locale, 'panel.view.events') },
    { key: 'indicators', href: `/indicators${projectId ? `?project=${projectId}` : ''}`, Icon: BarChart3, label: message(locale, 'panel.view.indicators') },
  ] as const
  if (slot === undefined) return null
  const toggle = <nav aria-label={message(locale, 'panel.view.label')} className="view-toggle">
    {views.map(({ key, href, Icon, label }) => <a key={key} href={href} aria-current={key === current ? 'page' : undefined}
      onClick={followLink}><Icon size={16} aria-hidden="true" />{label}</a>)}
  </nav>
  return slot ? createPortal(toggle, slot) : toggle
}
