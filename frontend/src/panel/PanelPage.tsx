import { useCallback, useEffect, useState } from 'react'
import { AvatarHead } from '../avatars/AvatarHead'
import { useSession } from '../auth/SessionContext'
import { Button } from '../components/ui/button'
import { Card } from '../components/ui/card'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getAlerts, getQueue, type AlertItem, type OfficeItem, type QueueTask } from '../services/panel'
import { SIGN_IN_URL } from '../services/session'
import Alerts from './Alerts'
import { formatDateTime, RiskChip, SimulationChip, SourceIcon } from './labels'
import ScopeSwitch, { useWorkScope } from './ScopeSwitch'
import TaskAssignCard from './TaskAssignCard'
import TaskList from './TaskList'
import TaskReview from './TaskReview'
import ViewToggle, { numberParam, setParams } from './ViewToggle'
import { cn } from '../lib/utils'

/** How often the queue is read again while the page is visible: the panel's live updates. */
export const REFRESH_MS = 15_000

export function QueueItem({ task, selected, onSelect }: { task: QueueTask; selected: boolean; onSelect: () => void }) {
  const { locale } = useLocale()
  return <button type="button" aria-pressed={selected} onClick={onSelect}
    className={cn('flex w-full flex-col gap-1.5 rounded-control border border-line bg-surface px-4 py-3.5 text-left transition-[transform,box-shadow] duration-150 hover:-translate-y-px hover:shadow-[0_6px_18px_color-mix(in_srgb,var(--color-ink)_10%,transparent)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus motion-reduce:transition-none motion-reduce:hover:translate-y-0',
      selected && 'border-accent bg-mint-soft')}>
    <span className="flex flex-wrap items-center gap-2">
      <RiskChip risk={task.risk} locale={locale} />
      {task.simulation && <SimulationChip locale={locale} />}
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

/** The person's open tasks as a list view (FC6b step 2), the task they picked decided beside it. */
export default function PanelPage() {
  const { locale } = useLocale()
  const { session } = useSession()
  const [queue, setQueue] = useState<OfficeItem[] | 'failed' | null>(null)
  const [selected, setSelected] = useState<number | null>(() => numberParam('task'))
  const [alerts, setAlerts] = useState<AlertItem[]>([])
  const [scope, setScope] = useWorkScope(session?.roles ?? [])
  const signedIn = Boolean(session)

  const refresh = useCallback(() => {
    getQueue(scope).then(setQueue, () => setQueue('failed'))
    getAlerts().then(setAlerts, () => setAlerts([]))
  }, [scope])
  useEffect(() => { if (signedIn) refresh() }, [signedIn, refresh])
  useEffect(() => {
    if (!signedIn) return
    const timer = window.setInterval(() => { if (document.visibilityState === 'visible') refresh() }, REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [signedIn, refresh])
  const select = useCallback((taskId: number | null) => {
    setSelected(taskId)
    setParams({ task: taskId })
  }, [])

  if (session === undefined) return null
  if (session === null) return <Button asChild className="w-fit"><a href={SIGN_IN_URL}>{message(locale, 'auth.signIn')}</a></Button>

  function decided() {
    select(null)
    refresh()
  }

  function changeScope(next: typeof scope) {
    setScope(next)
    select(null)
  }

  const selectedItem = Array.isArray(queue) ? queue.find(item => item.id === selected) : undefined

  return <section className="flex flex-col gap-6">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="text-sm font-bold text-accent">{session.tenant.display_name}</p>
        <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy">{message(locale, 'panel.title')}</h1>
        <p className="mt-2 text-ink-muted">{message(locale, 'panel.lead')}</p>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <ScopeSwitch roles={session.roles} scope={scope} onChange={changeScope} />
        <ViewToggle current="panel" taskId={selected} />
      </div>
    </div>
    <Alerts alerts={alerts} onAcknowledged={refresh} />
    <div className={selected === null ? 'flex flex-col gap-6' : 'grid gap-6 2xl:grid-cols-[minmax(0,1fr)_32rem]'}>
      <Card className="min-w-0 gap-4 p-5">
        {queue === 'failed' && <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>}
        {/* Until the first reading, the card keeps its place without saying the list is empty. */}
        {queue === null && <div aria-busy="true" className="min-h-48" />}
        {Array.isArray(queue) && <TaskList items={queue} selected={selected} onSelect={select} userId={session.user.id} />}
        {selected === null && <p className="text-sm text-ink-muted">{message(locale, 'panel.select')}</p>}
      </Card>
      {selected !== null && <Card className="min-w-0 p-6 2xl:sticky 2xl:top-4 2xl:self-start">
        {selectedItem && !selectedItem.decidable
          ? <TaskAssignCard item={selectedItem} onAssigned={refresh} onClose={() => select(null)} />
          : <TaskReview taskId={selected} onDecided={decided} />}
      </Card>}
    </div>
  </section>
}
