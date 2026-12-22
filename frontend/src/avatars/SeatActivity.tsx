import { useEffect, useState } from 'react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { EventList } from '../panel/EventFeed'
import { RiskChip } from '../panel/labels'
import { getProjectEvents, getStationWork, type Office, type OfficeEvent, type OfficeItem, type Station, type StationMember } from '../services/panel'

const TODAY_SHOWN = 20

type Loaded = { now: OfficeItem[] | null; today: OfficeEvent[] } | 'failed' | null

/** "Ver o que está fazendo" (roadmap EN2): a colleague's open work now and what they did today, only on the cases the
 * reader sees. For a person, the tasks with them at this station; for an agent, its step's work as the office counts it. */
export default function SeatActivity({ member, station, office }: { member: StationMember; station: Station; office: Office }) {
  const { locale } = useLocale()
  const [loaded, setLoaded] = useState<Loaded>(null)
  const projectId = office.project.id
  const who = member.kind === 'person' ? `member:${member.user_id}` : `agent:${member.desk}`

  useEffect(() => {
    let active = true
    const midnight = new Date()
    midnight.setHours(0, 0, 0, 0)
    const [kind, value] = who.split(':')
    const filter = kind === 'member' ? { member: value } : { agent: value }
    const today = getProjectEvents(projectId, { ...filter, since: midnight.toISOString(), locale })
    // A person's open work is the station's, with them; an agent's is its step's, which the office already counts.
    const now = kind === 'member' ? getStationWork(projectId, station.key) : Promise.resolve(null)
    Promise.all([now, today]).then(([work, events]) => {
      if (!active) return
      setLoaded({ now: work ? work.data.filter(item => String(item.assignee_user_id) === value) : null, today: events.data.slice(0, TODAY_SHOWN) })
    }, () => { if (active) setLoaded('failed') })
    return () => { active = false }
  }, [projectId, station.key, who, locale])

  const desk = member.kind === 'agent' ? office.desks.find(d => d.key === member.desk) : undefined
  return <section aria-labelledby="seat-activity" className="flex flex-col gap-3 border-t border-line pt-4">
    <h3 id="seat-activity" className="text-sm font-extrabold text-navy">{message(locale, 'panel.office.activity.title')}</h3>
    {loaded === null && <p className="text-sm text-ink-muted">{message(locale, 'panel.office.activity.loading')}</p>}
    {loaded === 'failed' && <p role="alert" className="text-sm text-ink-muted">{message(locale, 'panel.office.activity.failed')}</p>}
    {loaded && loaded !== 'failed' && <>
      <h4 className="text-xs font-extrabold tracking-widest text-ink-muted uppercase">{message(locale, 'panel.office.activity.now')}</h4>
      {loaded.now && (loaded.now.length === 0
        ? <p className="text-sm text-ink-muted">{message(locale, 'panel.office.activity.noTasks', { name: member.name })}</p>
        : <ul className="flex flex-col gap-1.5">{loaded.now.map(item => <li key={item.id} className="flex flex-wrap items-center gap-2 text-sm">
          <span className="font-semibold text-ink">{item.title}</span>
          {item.case && <a href={`/cases/${item.case.id}`} className="font-mono text-xs font-bold text-accent hover:underline">{item.case.code}</a>}
          <RiskChip risk={item.risk} locale={locale} /></li>)}</ul>)}
      {desk && <p className="text-sm text-ink">{message(locale, 'panel.office.activity.desk', { desk: desk.title, tasks: desk.tasks, stalled: desk.stalled })}</p>}
      {loaded.today.length === 0
        ? <><h4 className="text-xs font-extrabold tracking-widest text-ink-muted uppercase">{message(locale, 'panel.events.today')}</h4>
          <p className="text-sm text-ink-muted">{message(locale, 'panel.office.activity.nothingToday')}</p></>
        : <EventList events={loaded.today} headingLevel="h4" />}
      <a href={`/events?project=${projectId}&who=${who}`} className="w-fit text-sm font-bold text-accent hover:underline">
        {message(locale, 'panel.office.activity.all')}</a>
    </>}
  </section>
}
