import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { CaseHandoff, PathDesk } from '../services/panel'
import { formatDateTime } from './labels'
import { Timeline, TimelineItem } from '../components/ui/timeline'

/** A case's handoffs in order: who passed it on at each desk, and when. The drawing above it is the actor network
 * following the case (roadmap RA4). */
export function CaseHandoffs({ handoffs, path }: { handoffs: CaseHandoff[]; path: PathDesk[] }) {
  const { locale } = useLocale()
  const agentOf = (key: string) => path.find(d => d.key === key)?.agent ?? null
  if (handoffs.length === 0) return <p className="text-ink-muted">{message(locale, 'panel.network.caseEmpty')}</p>
  return <Timeline aria-label={message(locale, 'panel.network.caseText')}>
    {handoffs.map((h, index) => <TimelineItem key={index}>
      <span className="font-semibold text-ink">{message(locale, 'panel.network.handoff', { from: h.from_title, to: h.to_title })}</span>
      <span className="text-xs text-ink-muted">{formatDateTime(locale, h.at)} · {h.by
        ? message(locale, 'panel.network.byPerson', { name: h.by.name })
        : message(locale, 'panel.network.byAgent', { name: agentOf(h.from)?.name ?? 'Andar 42' })}</span>
    </TimelineItem>)}
  </Timeline>
}
