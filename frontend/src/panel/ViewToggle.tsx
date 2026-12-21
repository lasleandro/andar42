import { Building2, Inbox } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'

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

/** The Painel / Escritório switch: both views of the same work, the selected task carried across. */
export default function ViewToggle({ current, taskId, projectId }: { current: 'panel' | 'office'; taskId: number | null; projectId?: number | null }) {
  const { locale } = useLocale()
  const task = taskId === null ? '' : `task=${taskId}`
  const office = [projectId ? `project=${projectId}` : '', task].filter(Boolean).join('&')
  const views = [
    { key: 'panel', href: `/panel${task ? `?${task}` : ''}`, Icon: Inbox, label: message(locale, 'panel.view.panel') },
    { key: 'office', href: `/office${office ? `?${office}` : ''}`, Icon: Building2, label: message(locale, 'panel.view.office') },
  ] as const
  return <nav aria-label={message(locale, 'panel.view.label')} className="view-toggle">
    {views.map(({ key, href, Icon, label }) =>
      <a key={key} href={href} aria-current={key === current ? 'page' : undefined}><Icon size={16} aria-hidden="true" />{label}</a>)}
  </nav>
}
