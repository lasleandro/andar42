import { AvatarHead } from '../avatars/AvatarHead'
import { Badge } from '../components/ui/badge'
import { cn } from '../lib/utils'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { OfficeItem } from '../services/panel'
import { formatDateTime, RiskChip, SimulationChip, SourceIcon } from './labels'

/** A task as a card: in the Quadro's columns and in an office desk's list. */
export default function QueueItem({ task, selected, onSelect }: { task: OfficeItem; selected: boolean; onSelect: () => void }) {
  const { locale } = useLocale()
  return <button type="button" aria-pressed={selected} onClick={onSelect}
    className={cn('flex w-full flex-col gap-1.5 rounded-control border border-line bg-surface px-4 py-3.5 text-left transition-[transform,box-shadow] duration-150 hover:-translate-y-px hover:shadow-[0_6px_18px_color-mix(in_srgb,var(--color-ink)_10%,transparent)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus motion-reduce:transition-none motion-reduce:hover:translate-y-0',
      selected && 'border-accent bg-mint-soft')}>
    <span className="flex flex-wrap items-center gap-2">
      {task.approval ? <Badge className="bg-sky text-accent-secondary">{message(locale, 'panel.list.approval')}</Badge>
        : <RiskChip risk={task.risk} locale={locale} />}
      {task.simulation && <SimulationChip locale={locale} />}
      {task.case && <Badge variant="outline" className="font-mono">{task.case.code}</Badge>}
    </span>
    <span className="font-bold text-ink">{task.title}</span>
    {task.entry && <span className="flex items-center gap-1 text-sm text-ink-muted">
      <SourceIcon source={task.entry.source} />{task.entry.subject}
    </span>}
    <span className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted">
      {message(locale, 'panel.queue.due', { date: formatDateTime(locale, task.due_at) })}
      {task.assignee ? <span className="flex items-center gap-1 font-bold text-ink"><AvatarHead avatar={task.assignee.avatar} size={20} />{task.assignee.name}</span>
        : <span>{message(locale, 'panel.list.inQueue')}</span>}
    </span>
  </button>
}
