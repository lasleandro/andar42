import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowUp, X } from 'lucide-react'
import { useSession } from '../auth/SessionContext'
import { OtherOffices } from '../auth/TenantSwitcher'
import { Button } from '../components/ui/button'
import { Card } from '../components/ui/card'
import { NativeSelect } from '../components/ui/native-select'
import { Switch } from '../components/ui/switch'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { EventsRefused, getOfficeProjects, getProjectEvents, getStations, getTeam, type EventFilters, type OfficeEvent,
  type OfficeProject, type Station, type TeamDesk } from '../services/panel'
import { SIGN_IN_URL } from '../services/session'
import { EventList } from './EventFeed'
import { labelOr } from './labels'
import ViewToggle, { numberParam, setParams } from './ViewToggle'

/** How often the view asks for what is new while the page is visible (roadmap EV4). */
export const EVENTS_REFRESH_MS = 30_000

const PERIODS = { day: 1, week: 7, month: 30 } as const
type Period = keyof typeof PERIODS | 'all'
/** The filters the address keeps: `who` is `member:<id>` or `agent:<desk>`. */
type Chosen = { desk: string; role: string; who: string; period: Period; mine: boolean; case_id: string }
const NONE: Chosen = { desk: '', role: '', who: '', period: 'all', mine: false, case_id: '' }

function chosenFromAddress(): Chosen {
  const params = new URLSearchParams(window.location.search)
  const period = params.get('period')
  return {
    desk: params.get('desk') ?? '', role: params.get('role') ?? '', who: params.get('who') ?? '',
    period: period && (period in PERIODS) ? period as Period : 'all', mine: params.get('mine') === 'true', case_id: params.get('case') ?? '',
  }
}

/** The chosen filters as the API takes them; the period becomes `since`, counted from now. */
function apiFilters(chosen: Chosen): EventFilters {
  const [kind, value] = chosen.who.split(':')
  return {
    desk: chosen.desk || undefined, role: chosen.role || undefined, case_id: chosen.case_id || undefined,
    member: kind === 'member' ? value : undefined, agent: kind === 'agent' ? value : undefined,
    since: chosen.period === 'all' ? undefined : new Date(Date.now() - PERIODS[chosen.period] * 86_400_000).toISOString(),
    mine: chosen.mine ? 'true' : undefined,
  }
}

type Feed = { events: OfficeEvent[]; next: number | null } | 'refused' | 'failed' | null

function Filters({ chosen, team, stations, onChange }:
  { chosen: Chosen; team: TeamDesk[]; stations: Station[]; onChange: (next: Chosen) => void }) {
  const { locale } = useLocale()
  const people = new Map<number, string>()
  for (const station of stations) for (const member of station.members) if (member.kind === 'person') people.set(member.user_id, member.name)
  const agents = team.filter(desk => desk.agent)
  const roles = stations.flatMap(station => station.roles.map(role => ({ role, label: station.roles.length > 1
    ? `${station.title} · ${labelOr(locale, `panel.function.${role}`, role)}` : station.title })))
  const any = <option value="">{message(locale, 'panel.events.filter.any')}</option>
  const field = 'flex min-w-40 flex-1 flex-col gap-1 text-xs font-bold text-navy'
  const filtered = Object.entries(chosen).some(([name, value]) => value !== NONE[name as keyof Chosen])
  return <form role="search" aria-label={message(locale, 'panel.events.filters')} onSubmit={event => event.preventDefault()}
    className="flex flex-wrap items-end gap-3">
    <label className={field}>{message(locale, 'panel.events.filter.desk')}
      <NativeSelect value={chosen.desk} onChange={event => onChange({ ...chosen, desk: event.target.value })}>
        {any}{team.map(desk => <option key={desk.key} value={desk.key}>{desk.title}</option>)}</NativeSelect></label>
    <label className={field}>{message(locale, 'panel.events.filter.role')}
      <NativeSelect value={chosen.role} onChange={event => onChange({ ...chosen, role: event.target.value })}>
        {any}{roles.map(({ role, label }) => <option key={role} value={role}>{label}</option>)}</NativeSelect></label>
    <label className={field}>{message(locale, 'panel.events.filter.who')}
      <NativeSelect value={chosen.who} onChange={event => onChange({ ...chosen, who: event.target.value })}>
        {any}
        <optgroup label={message(locale, 'panel.events.filter.people')}>
          {[...people].map(([id, name]) => <option key={id} value={`member:${id}`}>{name}</option>)}</optgroup>
        <optgroup label={message(locale, 'panel.events.filter.agents')}>
          {agents.map(desk => <option key={desk.key} value={`agent:${desk.key}`}>{desk.agent!.name}</option>)}</optgroup>
      </NativeSelect></label>
    <label className={field}>{message(locale, 'panel.events.filter.period')}
      <NativeSelect value={chosen.period} onChange={event => onChange({ ...chosen, period: event.target.value as Period })}>
        {(['all', 'day', 'week', 'month'] as const).map(period =>
          <option key={period} value={period}>{message(locale, `panel.events.period.${period}`)}</option>)}</NativeSelect></label>
    <label className="flex h-9 items-center gap-2 text-sm font-bold text-navy">
      <Switch checked={chosen.mine} onCheckedChange={mine => onChange({ ...chosen, mine })} />
      {message(locale, 'panel.events.filter.mine')}</label>
    {filtered && <Button type="button" variant="ghost" onClick={() => onChange(NONE)}>
      <X size={16} aria-hidden="true" />{message(locale, 'panel.events.filter.clear')}</Button>}
  </form>
}

/** The office's events (roadmap EV4): what happened in the work, newest first, grouped by day, with filters kept in
 * the address. New events wait behind a button, so the list does not move while the person reads. */
export default function EventsPage() {
  const { locale } = useLocale()
  const { session } = useSession()
  const [projects, setProjects] = useState<OfficeProject[] | 'failed' | null>(null)
  const [projectId, setProjectId] = useState<number | null>(() => numberParam('project'))
  const [chosen, setChosen] = useState<Chosen>(chosenFromAddress)
  const [feed, setFeed] = useState<Feed>(null)
  const [waiting, setWaiting] = useState<OfficeEvent[]>([])
  const [team, setTeam] = useState<TeamDesk[]>([])
  const [stations, setStations] = useState<Station[]>([])
  const newest = useRef(0)
  const signedIn = Boolean(session)

  useEffect(() => {
    if (signedIn) getOfficeProjects().then(setProjects, () => setProjects('failed'))
  }, [signedIn])
  const project = projects === 'failed' || projects === null ? null : projects.find(p => p.id === projectId) ?? projects[0] ?? null

  useEffect(() => {
    if (!project) return
    getTeam(project.id).then(setTeam, () => setTeam([]))
    getStations(project.id).then(setStations, () => setStations([]))
  }, [project])

  const failed = (error: unknown) => setFeed(error instanceof EventsRefused && [400, 422].includes(error.status) ? 'refused' : 'failed')
  useEffect(() => {
    if (!project) return
    let active = true
    setFeed(null)
    setWaiting([])
    getProjectEvents(project.id, { ...apiFilters(chosen), locale }).then(page => {
      if (!active) return
      newest.current = page.data[0]?.id ?? 0
      setFeed({ events: page.data, next: page.next_cursor })
    }, error => { if (active) failed(error) })
    return () => { active = false }
  }, [project, chosen, locale])

  const poll = useCallback(() => {
    if (!project || document.visibilityState !== 'visible') return
    getProjectEvents(project.id, { ...apiFilters(chosen), after: newest.current, locale }).then(page => {
      if (page.data.length === 0) return
      newest.current = page.data[0].id
      setWaiting(current => [...page.data, ...current])
    }, () => undefined)
  }, [project, chosen, locale])
  useEffect(() => {
    if (!project) return
    const timer = window.setInterval(poll, EVENTS_REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [project, poll])

  if (session === undefined) return null
  if (session === null) return <Button asChild className="w-fit"><a href={SIGN_IN_URL}>{message(locale, 'auth.signIn')}</a></Button>

  function choose(next: Chosen) {
    setChosen(next)
    setParams({ desk: next.desk || null, role: next.role || null, who: next.who || null, case: next.case_id || null,
      period: next.period === 'all' ? null : next.period, mine: next.mine ? 'true' : null })
  }

  function chooseProject(id: number) {
    setProjectId(id)
    setTeam([])
    setStations([])
    setParams({ project: id, desk: null, role: null, who: null, case: null })
    setChosen(current => ({ ...current, desk: '', role: '', who: '', case_id: '' }))
  }

  function showWaiting() {
    if (feed && typeof feed === 'object') setFeed({ ...feed, events: [...waiting, ...feed.events] })
    setWaiting([])
  }

  function loadEarlier() {
    if (!project || !feed || typeof feed !== 'object' || feed.next === null) return
    getProjectEvents(project.id, { ...apiFilters(chosen), before: feed.next, locale }).then(
      page => setFeed({ events: [...feed.events, ...page.data], next: page.next_cursor }), failed)
  }

  const newCount = waiting.length === 1 ? message(locale, 'panel.events.newOne') : message(locale, 'panel.events.new', { count: waiting.length })
  return <section className="flex flex-col gap-6">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="text-sm font-bold text-accent">{project?.name ?? session.tenant.display_name}</p>
        <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy">{message(locale, 'panel.events.title')}</h1>
        <p className="mt-2 text-ink-muted">{message(locale, 'panel.events.lead')}</p>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        {projects !== 'failed' && projects !== null && projects.length > 1 && <label className="flex items-center gap-2 text-sm font-bold text-navy">
          {message(locale, 'panel.office.project')}
          <NativeSelect value={project?.id ?? ''} onChange={event => chooseProject(Number(event.target.value))} className="bg-surface font-normal">
            {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
          </NativeSelect>
        </label>}
        <ViewToggle current="events" taskId={null} projectId={project?.id ?? null} />
      </div>
    </div>
    {projects === 'failed' && <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>}
    {projects !== null && projects !== 'failed' && projects.length === 0 && <Card className="text-ink-muted">
      <p>{message(locale, 'panel.office.noProject')}</p><OtherOffices /></Card>}
    {project && <Card className="gap-5 p-5">
      <Filters chosen={chosen} team={team} stations={stations} onChange={choose} />
      <p aria-live="polite" className="sr-only">{waiting.length > 0 ? newCount : ''}</p>
      {waiting.length > 0 && <Button variant="outline" className="w-fit self-center rounded-full" onClick={showWaiting}>
        <ArrowUp size={16} aria-hidden="true" />{newCount}</Button>}
      {feed === null && <div aria-busy="true" className="min-h-48" />}
      {feed === 'failed' && <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>}
      {feed === 'refused' && <p role="alert" className="text-ink-muted">{message(locale, 'panel.events.refused')}</p>}
      {feed && typeof feed === 'object' && feed.events.length === 0 && <p className="py-8 text-center text-ink-muted">{message(locale, 'panel.events.empty')}</p>}
      {feed && typeof feed === 'object' && feed.events.length > 0 && <div aria-label={message(locale, 'panel.events.list')} role="region">
        <EventList events={feed.events} />
      </div>}
      {feed && typeof feed === 'object' && feed.next !== null && <Button variant="ghost" className="w-fit self-center" onClick={loadEarlier}>
        {message(locale, 'panel.events.more')}</Button>}
    </Card>}
  </section>
}
