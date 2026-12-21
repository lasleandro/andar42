import { useCallback, useEffect, useRef, useState, type CSSProperties } from 'react'
import { ArrowLeft, CircleCheck, HeartPulse, Hourglass, LayoutGrid, ListTodo, Map as MapIcon, Share2, Stamp, TriangleAlert, type LucideIcon } from 'lucide-react'
import { AvatarHead, RobotFace } from '../avatars/AvatarHead'
import PixelRoom from '../avatars/PixelRoom'
import TeamDialog from '../avatars/TeamDialog'
import { useSession } from '../auth/SessionContext'
import { seesHealth } from '../auth/roles'
import { OtherOffices } from '../auth/TenantSwitcher'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { Card, CardHeader, CardTitle } from '../components/ui/card'
import { cn } from '../lib/utils'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getOffice, getOfficeProjects, getTeam, type Desk, type DeskState, type Office, type OfficeItem, type OfficeProject, type TeamDesk } from '../services/panel'
import { SIGN_IN_URL } from '../services/session'
import { formatDateTime } from './labels'
import { QueueItem, REFRESH_MS } from './PanelPage'
import { OfficeNetwork } from './NetworkView'
import TaskReview from './TaskReview'
import ViewToggle, { numberParam, setParams } from './ViewToggle'
import { NativeSelect } from '../components/ui/native-select'

type Handoff = { from: string; to: string }
type Look = 'room' | 'cards' | 'network'

const LOOK_KEY = 'andar42.office.look'

const NEXT_SHOWN = 3
const MINE_SHOWN = 5

// A desk's state: the colour of its edge, its badge and its icon.
const STATES: Record<DeskState, { edge: string; badge: string; Icon: LucideIcon }> = {
  failure: { edge: 'border-l-danger', badge: 'border border-danger bg-surface text-danger', Icon: TriangleAlert },
  awaiting_approval: { edge: 'border-l-accent-secondary', badge: 'bg-sky text-accent-secondary', Icon: Stamp },
  awaiting_data: { edge: 'border-l-warning', badge: 'bg-peach text-warning', Icon: Hourglass },
  free: { edge: 'border-l-mint', badge: 'bg-surface-raised text-success', Icon: CircleCheck },
}

/** Where each run was last seen. A run with no open task (its automatic steps running) keeps its last desk. */
function runDesks(office: Office): Map<number, string> {
  const desks = new Map<number, string>()
  for (const item of office.items) if (item.desk) desks.set(item.run_id, item.desk)
  for (const run of office.stalled) if (run.desk) desks.set(run.run_id, run.desk)
  return desks
}

/** The runs that moved to another desk since the last reading. */
function handoffsBetween(seen: Map<number, string>, current: Map<number, string>): Handoff[] {
  const moves: Handoff[] = []
  for (const [run, desk] of current) {
    const before = seen.get(run)
    if (before && before !== desk) moves.push({ from: before, to: desk })
  }
  return moves
}

const byDue = (a: OfficeItem, b: OfficeItem) => a.due_at.localeCompare(b.due_at)

function TaskLine({ item }: { item: OfficeItem }) {
  const { locale } = useLocale()
  return <>
    <span className={cn('line-clamp-2 font-bold', item.risk === 'late' ? 'text-danger' : 'text-ink')}>{item.title}</span>
    <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-muted">
      {item.case && <Badge variant="outline" className="font-mono">{item.case.code}</Badge>}
      {message(locale, 'panel.queue.due', { date: formatDateTime(locale, item.due_at) })}
    </span>
  </>
}

/** A desk as a card: its state, its counts and its next tasks. The whole card opens the desk. */
function DeskCard({ desk, items, selected, receiving, onSelect }:
  { desk: Desk; items: OfficeItem[]; selected: boolean; receiving: boolean; onSelect: () => void }) {
  const { locale } = useLocale()
  const { edge, badge, Icon } = STATES[desk.state]
  const next = [...items].sort(byDue).slice(0, NEXT_SHOWN)
  return <Card className={cn('desk-card relative gap-3 border-l-[6px] p-5 transition hover:-translate-y-0.5 hover:shadow-md motion-reduce:transition-none motion-reduce:hover:translate-y-0',
    edge, selected && 'border-accent bg-mint-soft')}>
    <button type="button" aria-pressed={selected} onClick={onSelect}
      className={cn('flex flex-col gap-2 text-left outline-none after:absolute after:inset-0 after:rounded-panel after:content-[""] focus-visible:after:ring-2 focus-visible:after:ring-focus',
        receiving && 'is-receiving')}>
      <span className="text-lg font-bold text-navy">{desk.title}</span>
      <span className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-ink-muted">
        <Badge className={badge}><Icon aria-hidden="true" />{message(locale, `panel.office.state.${desk.state}`)}</Badge>
        <span>{message(locale, 'panel.office.tasks', { count: desk.tasks })}</span>
        {desk.late > 0 && <span className="font-bold text-danger">{message(locale, 'panel.office.late', { count: desk.late })}</span>}
        {desk.stalled > 0 && <span className="font-bold text-danger">{message(locale, 'panel.office.stalled', { count: desk.stalled })}</span>}
      </span>
    </button>
    {next.length > 0 && <ul className="flex flex-col gap-2 border-t border-line pt-3">
      {next.map(item => <li key={item.id} className="flex min-w-0 flex-col gap-1">
        <TaskLine item={item} />
      </li>)}
      {items.length > NEXT_SHOWN && <li className="text-xs font-bold text-accent">
        {message(locale, 'panel.office.more', { count: items.length - NEXT_SHOWN })}</li>}
    </ul>}
  </Card>
}

function Stat({ label, value, alarm }: { label: string; value: number; alarm?: boolean }) {
  return <div className="flex flex-col rounded-control bg-surface-raised px-3 py-2">
    <span className={cn('text-2xl font-extrabold', alarm && value > 0 ? 'text-danger' : 'text-navy')}>{value}</span>
    <span className="text-xs text-ink-muted">{label}</span>
  </div>
}

/** Beside the desks: the day in numbers, and the person's next tasks wherever they are. */
function SideColumn({ office, showHealth, onOpen }: { office: Office; showHealth: boolean; onOpen: (item: OfficeItem) => void }) {
  const { locale } = useLocale()
  const late = office.desks.reduce((sum, desk) => sum + desk.late, 0)
  const mine = [...office.items].sort(byDue).slice(0, MINE_SHOWN)
  return <aside className="flex flex-col gap-6">
    <Card className="gap-3 p-5">
      <CardHeader><CardTitle className="text-base">{message(locale, 'panel.office.today')}</CardTitle></CardHeader>
      <div className="grid grid-cols-3 gap-2">
        <Stat label={message(locale, 'panel.office.stat.open')} value={office.items.length} />
        <Stat label={message(locale, 'panel.office.stat.late')} value={late} alarm />
        <Stat label={message(locale, 'panel.office.stat.stalled')} value={office.stalled.length} alarm />
      </div>
      {showHealth && <Button asChild variant="link" className="w-fit px-0">
        <a href="/project-health"><HeartPulse size={16} aria-hidden="true" />{message(locale, 'panel.office.health')}</a></Button>}
    </Card>
    <Card className="gap-3 p-5">
      <CardHeader><CardTitle className="flex items-center gap-2 text-base">
        <ListTodo size={18} aria-hidden="true" className="text-accent" />{message(locale, 'panel.office.mine')}</CardTitle></CardHeader>
      {mine.length === 0 && <p className="text-sm text-ink-muted">{message(locale, 'panel.queue.empty')}</p>}
      <ul className="flex flex-col gap-1">
        {mine.map(item => <li key={item.id}>
          <a href={`/office?desk=${item.desk}&task=${item.id}`} onClick={event => { event.preventDefault(); onOpen(item) }}
            className="flex min-w-0 flex-col gap-1 rounded-control px-2 py-1.5 hover:bg-mint-soft focus-visible:ring-2 focus-visible:ring-focus outline-none">
            <TaskLine item={item} />
          </a>
        </li>)}
      </ul>
      <Button asChild variant="link" className="w-fit px-0"><a href="/panel">{message(locale, 'panel.office.allInPanel')}</a></Button>
    </Card>
  </aside>
}

/** The open desk, beside the room or the cards: who works there, its agent, its stalled runs and its tasks. */
function DeskPanel({ desk, team, items, office, task, onTask, onClose }: {
  desk: Desk; team: TeamDesk | undefined; items: OfficeItem[]; office: Office; task: number | null
  onTask: (id: number) => void; onClose: () => void
}) {
  const { locale } = useLocale()
  const { badge, Icon } = STATES[desk.state]
  const stalled = office.stalled.filter(run => run.desk === desk.key)
  const agent = desk.agent ?? team?.agent ?? null
  const agentKind = stalled.some(run => run.status === 'suspended') ? 'off' : agent?.kind ?? 'rules'
  return <aside className="flex flex-col gap-4">
    <Card className="gap-4 p-5">
      <Button variant="ghost" size="sm" className="w-fit px-1" onClick={onClose}>
        <ArrowLeft size={16} aria-hidden="true" />{message(locale, 'panel.office.desk.back')}</Button>
      <div className="flex flex-col gap-2">
        <h2 className="text-xl font-bold text-navy">{desk.title}</h2>
        <Badge className={badge}><Icon aria-hidden="true" />{message(locale, `panel.office.state.${desk.state}`)}</Badge>
      </div>
      {team && team.people.length > 0 && <div className="flex flex-col gap-2">
        <h3 className="text-xs font-extrabold tracking-widest text-ink-muted uppercase">{message(locale, 'panel.office.desk.people')}</h3>
        <ul className="flex flex-col gap-2">
          {team.people.map(person => <li key={person.user_id} className="flex items-center gap-2">
            <AvatarHead avatar={person.avatar} size={32} />
            <span className="font-bold text-ink">{person.name}</span>
            {person.you && <Badge variant="team">{message(locale, 'panel.office.team.you')}</Badge>}
          </li>)}
        </ul>
      </div>}
      {agent && <div className="flex items-start gap-3 rounded-control bg-surface-raised p-3">
        <RobotFace kind={agentKind} size={32} />
        <span className="flex flex-col gap-1">
          <span className="flex flex-wrap items-center gap-2 font-bold text-ink">{agent.name}
            <Badge variant={agentKind === 'off' ? 'outline' : agentKind}>{message(locale, `panel.office.agent.${agentKind}`)}</Badge></span>
          <span className="text-sm text-ink-muted">{agent.does}</span>
        </span>
      </div>}
    </Card>
    <Card className="gap-3 p-5">
      <CardHeader><CardTitle className="text-base">{message(locale, 'panel.office.tasks', { count: items.length })}</CardTitle></CardHeader>
      {stalled.map(run => <p key={run.run_id} role="status" className="rounded-control border border-danger px-3 py-2 text-sm font-bold text-danger">
        {message(locale, `panel.office.run.${run.status}`, { run: run.run_id })}</p>)}
      {items.length === 0 && <p className="text-sm text-ink-muted">{message(locale, 'panel.office.deskEmpty')}</p>}
      {[...items].sort(byDue).map(item => <QueueItem key={item.id} task={item} selected={item.id === task} onSelect={() => onTask(item.id)} />)}
    </Card>
  </aside>
}

/** Room, cards or network: the same desks, drawn as a pixel room, as cards, or as who passes cases to whom. The
 * choice is kept in this browser. */
function LookSwitch({ look, onChange }: { look: Look; onChange: (look: Look) => void }) {
  const { locale } = useLocale()
  const looks = [{ key: 'room', Icon: MapIcon }, { key: 'cards', Icon: LayoutGrid }, { key: 'network', Icon: Share2 }] as const
  return <div role="group" aria-label={message(locale, 'panel.office.look.label')} className="inline-flex gap-1 rounded-full border border-line bg-surface p-1">
    {looks.map(({ key, Icon }) => <button key={key} type="button" aria-pressed={look === key} onClick={() => onChange(key)}
      className="flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-bold text-ink-muted outline-none focus-visible:ring-2 focus-visible:ring-focus aria-pressed:bg-navy aria-pressed:text-surface">
      <Icon size={14} aria-hidden="true" />{message(locale, `panel.office.look.${key}`)}</button>)}
  </div>
}

/** The project's office: a desk per step of the work, from the same projection as the panel's queue. */
export default function OfficePage() {
  const { locale } = useLocale()
  const { session } = useSession()
  const [projects, setProjects] = useState<OfficeProject[] | 'failed'>([])
  const [projectId, setProjectId] = useState<number | null>(() => numberParam('project'))
  const [office, setOffice] = useState<Office | 'failed' | null>(null)
  const [desk, setDesk] = useState<string | null>(() => new URLSearchParams(window.location.search).get('desk'))
  const [task, setTask] = useState<number | null>(() => numberParam('task'))
  const [handoffs, setHandoffs] = useState<Handoff[]>([])
  const [team, setTeam] = useState<TeamDesk[]>([])
  const [look, setLook] = useState<Look>(() => { const kept = window.localStorage.getItem(LOOK_KEY); return kept === 'cards' || kept === 'network' ? kept : 'room' })
  const seen = useRef(new Map<number, string>())
  const signedIn = Boolean(session)

  useEffect(() => {
    if (signedIn) getOfficeProjects().then(setProjects, () => setProjects('failed'))
  }, [signedIn])

  const project = projects === 'failed' ? null : projects.find(p => p.id === projectId) ?? projects[0] ?? null
  const refresh = useCallback(() => {
    if (!project) return
    getOffice(project.id).then(next => {
      const current = runDesks(next)
      setHandoffs(handoffsBetween(seen.current, current))
      seen.current = new Map([...seen.current, ...current])
      setOffice(next)
    }, () => setOffice('failed'))
  }, [project])
  useEffect(() => { refresh() }, [refresh])
  useEffect(() => {
    if (project) getTeam(project.id).then(setTeam, () => setTeam([]))
  }, [project])
  useEffect(() => {
    if (!project) return
    const timer = window.setInterval(() => { if (document.visibilityState === 'visible') refresh() }, REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [project, refresh])

  // A task carried over from the panel opens on its own desk.
  const taskDesk = office && office !== 'failed' && task !== null ? office.items.find(item => item.id === task)?.desk ?? null : null
  const shownDesk = desk ?? taskDesk

  if (session === undefined) return null
  if (session === null) return <Button asChild className="w-fit"><a href={SIGN_IN_URL}>{message(locale, 'auth.signIn')}</a></Button>

  function chooseProject(id: number) {
    setProjectId(id)
    setOffice(null)
    seen.current = new Map()
    chooseDesk(null)
    setParams({ project: id })
  }

  function chooseDesk(key: string | null) {
    setDesk(key)
    chooseTask(null)
    setParams({ desk: key })
  }

  function chooseTask(id: number | null) {
    setTask(id)
    setParams({ task: id })
  }

  function openTask(item: OfficeItem) {
    chooseDesk(item.desk)
    chooseTask(item.id)
  }

  function chooseLook(next: Look) {
    setLook(next)
    window.localStorage.setItem(LOOK_KEY, next)
  }

  function decided() {
    chooseTask(null)
    refresh()
  }

  const loaded = office && office !== 'failed' ? office : null
  const titleOf = (key: string) => loaded?.desks.find(d => d.key === key)?.title ?? key
  const itemsAt = (key: string) => loaded ? loaded.items.filter(item => item.desk === key) : []
  const openDesk = loaded && shownDesk ? loaded.desks.find(d => d.key === shownDesk) ?? null : null

  return <section className="flex flex-col gap-6">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="text-sm font-bold text-accent">{loaded?.project.name ?? session.tenant.display_name}</p>
        <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy">{message(locale, 'panel.office.title')}</h1>
        <p className="mt-2 text-ink-muted">{message(locale, 'panel.office.lead')}</p>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        {projects !== 'failed' && projects.length > 1 && <label className="flex items-center gap-2 text-sm font-bold text-navy">
          {message(locale, 'panel.office.project')}
          <NativeSelect value={project?.id ?? ''} onChange={event => chooseProject(Number(event.target.value))} className="font-normal">
            {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
          </NativeSelect>
        </label>}
        {loaded && <LookSwitch look={look} onChange={chooseLook} />}
        {loaded && <TeamDialog team={team} />}
        <ViewToggle current="office" taskId={task} projectId={project?.id ?? null} />
      </div>
    </div>
    {(projects === 'failed' || office === 'failed') && <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>}
    {projects !== 'failed' && projects.length === 0 && <Card className="text-ink-muted">
      <p>{message(locale, 'panel.office.noProject')}</p><OtherOffices /></Card>}
    <p aria-live="polite" className="sr-only">
      {handoffs.map(move => message(locale, 'panel.office.handoff', { from: titleOf(move.from), to: titleOf(move.to) })).join(' ')}
    </p>
    {loaded && <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_21rem]">
      <div className="min-w-0">
        {look === 'network' && <OfficeNetwork projectId={loaded.project.id} columns={loaded.columns} />}
        {look === 'room' && <PixelRoom office={loaded} team={team} selected={shownDesk} handoffs={handoffs} onSelect={chooseDesk} />}
        {look === 'cards' && <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-[repeat(var(--office-columns),minmax(0,1fr))]"
            style={{ '--office-columns': loaded.columns } as CSSProperties} role="group" aria-label={message(locale, 'panel.office.desks')}>
            {loaded.desks.map(d => <DeskCard key={d.key} desk={d} items={itemsAt(d.key)} selected={d.key === shownDesk}
              receiving={handoffs.some(move => move.to === d.key)} onSelect={() => chooseDesk(d.key)} />)}
          </div>}
      </div>
      {openDesk
        ? <DeskPanel desk={openDesk} team={team.find(t => t.key === openDesk.key)} items={itemsAt(openDesk.key)} office={loaded}
          task={task} onTask={chooseTask} onClose={() => chooseDesk(null)} />
        : <SideColumn office={loaded} showHealth={seesHealth(session.roles)} onOpen={openTask} />}
    </div>}
    {loaded && task !== null && <Card className="min-w-0">
      <TaskReview taskId={task} onDecided={decided} />
    </Card>}
  </section>
}
