import { useEffect, useState } from 'react'
import { Activity, Bot } from 'lucide-react'
import { Button } from '../components/ui/button'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getStationWork, type Office, type OfficeItem, type Station, type StationAgent, type StationWork } from '../services/panel'
import PlatformDialog from '../ui/PlatformDialog'
import TaskList from './TaskList'
import { filterWork, NO_FILTER, type WorkFilter } from './workFilter'
import WorkFilters from './WorkFilters'

const COUNTS = ['open', 'late', 'soon', 'unassigned'] as const

/** An area's open work (roadmap EN3), opened from its name in the room: the counts, its functions' open tasks as the
 * Painel's table, and a line per agent of the area. Only what the reader can see, counts included (D-EN8). */
export default function StationWorkDialog({ station, office, userId, onOpen, onAgent, onClose }: {
  station: Station; office: Office; userId: number
  onOpen: (item: OfficeItem) => void
  onAgent: (agent: StationAgent) => void
  onClose: () => void
}) {
  const { locale } = useLocale()
  const [work, setWork] = useState<StationWork | 'failed' | null>(null)
  const [filter, setFilter] = useState<WorkFilter>(NO_FILTER)
  useEffect(() => {
    let active = true
    getStationWork(office.project.id, station.key).then(next => { if (active) setWork(next) }, () => { if (active) setWork('failed') })
    return () => { active = false }
  }, [office.project.id, station.key])
  const agents = station.members.filter((m): m is StationAgent => m.kind === 'agent')
  const loaded = work && work !== 'failed' ? work : null

  return <PlatformDialog open title={station.title} description={message(locale, 'panel.office.area.lead', { station: station.title })}
    confirmLabel={message(locale, 'panel.inbox.close')} showCancel={false} maxWidth={1100} onCancel={onClose} onConfirm={onClose}>
    {work === null && <p className="text-ink-muted">{message(locale, 'panel.office.activity.loading')}</p>}
    {work === 'failed' && <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>}
    {loaded && <div className="flex flex-col gap-4">
      <ul aria-label={message(locale, 'panel.office.area.counts')} className="flex flex-wrap gap-2">
        {COUNTS.map(key => <li key={key} className="flex items-baseline gap-1.5 rounded-panel border border-line bg-surface-raised px-3 py-1.5">
          <span className="text-lg font-extrabold text-navy">{loaded.counts[key]}</span>
          <span className="text-sm text-ink-muted">{message(locale, `panel.office.area.count.${key}`)}</span></li>)}
      </ul>
      {loaded.data.length === 0
        ? <p className="text-ink-muted">{message(locale, 'panel.office.area.empty', { station: station.title })}</p>
        : <>
          <WorkFilters items={loaded.data} filter={filter} userId={userId} onChange={setFilter} />
          <TaskList items={filterWork(loaded.data, filter, userId)} total={loaded.data.length} filter={filter} onFilter={setFilter}
            selected={null} onSelect={id => { const item = loaded.data.find(i => i.id === id); if (item) onOpen(item) }} />
        </>}
      {loaded.next !== null && <p className="text-sm text-ink-muted">{message(locale, 'panel.office.area.more', { count: loaded.data.length })}</p>}
    </div>}
    {agents.length > 0 && <section aria-labelledby="area-agents" className="mt-4 flex flex-col gap-2 border-t border-line pt-4">
      <h3 id="area-agents" className="text-sm font-extrabold text-navy">{message(locale, 'panel.office.area.agents')}</h3>
      <ul className="flex flex-col gap-1.5">{agents.map(agent => {
        const desk = office.desks.find(d => d.key === agent.desk)
        return <li key={agent.key} className="flex flex-wrap items-center gap-2 text-sm">
          <Bot size={14} aria-hidden="true" className="text-mint" /><span className="font-bold text-ink">{agent.name}</span>
          {desk && <span className="text-ink-muted">{message(locale, 'panel.office.activity.desk', { desk: desk.title, tasks: desk.tasks, stalled: desk.stalled })}</span>}
          <Button variant="link" size="sm" className="h-auto px-0" onClick={() => onAgent(agent)}>
            <Activity size={14} aria-hidden="true" />{message(locale, 'panel.office.encounter.activity')}</Button>
        </li> })}</ul>
    </section>}
  </PlatformDialog>
}
