import { useCallback, useEffect, useLayoutEffect, useRef, useState, type CSSProperties } from 'react'
import { ArrowLeft, HeartPulse, LayoutGrid, ListTodo, Map as MapIcon, PanelRightClose, PanelRightOpen, Share2 } from 'lucide-react'
import { AvatarHead, RobotFace } from '../avatars/AvatarHead'
import MemberLine from '../avatars/MemberLine'
import MoveDialog, { type SeatMove } from '../avatars/MoveDialog'
import PixelRoom, { agentState } from '../avatars/PixelRoom'
import { GRASS } from '../avatars/roomArt'
import SeatCard from '../avatars/SeatCard'
import TeamDialog from '../avatars/TeamDialog'
import { useSession } from '../auth/SessionContext'
import { seesHealth } from '../auth/roles'
import { OtherOffices } from '../auth/TenantSwitcher'
import { useInbox } from '../inbox/InboxContext'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { Card, CardHeader, CardTitle } from '../components/ui/card'
import { cn } from '../lib/utils'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getOffice, getOfficeProjects, getStations, getTeam, memberKey, type Desk, type Office, type OfficeItem, type OfficeProject,
  type Station, type StationMember, type TeamDesk } from '../services/panel'
import { openPage } from '../services/router'
import { SIGN_IN_URL } from '../services/session'
import { STATES } from './deskStates'
import { formatDateTime } from './labels'
import { QueueItem, REFRESH_MS } from './PanelPage'
import ActorNetwork from './ActorNetwork'
import StationWorkDialog from './StationWorkDialog'
import ScopeSwitch, { useWorkScope } from './ScopeSwitch'
import TaskAssignCard from './TaskAssignCard'
import TaskReview from './TaskReview'
import ViewToggle, { numberParam, setParams } from './ViewToggle'
import { NativeSelect } from '../components/ui/native-select'

type Handoff = { from: string; to: string }
type Look = 'room' | 'cards' | 'network'

const LOOK_KEY = 'andar42.office.look'

const NEXT_SHOWN = 3
const MINE_SHOWN = 5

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

/** Beside the desks: the day in numbers, and the person's next tasks wherever they are. In a manager's whole-team
 *  scope (roadmap MR0) the numbers are the team's, said so under them; the next tasks stay the ones they decide. */
function SideColumn({ office, showHealth, onOpen }: { office: Office; showHealth: boolean; onOpen: (item: OfficeItem) => void }) {
  const { locale } = useLocale()
  const late = office.desks.reduce((sum, desk) => sum + desk.late, 0)
  const mine = office.items.filter(item => item.decidable).sort(byDue).slice(0, MINE_SHOWN)
  return <aside className="flex flex-col gap-6">
    <Card className="gap-3 p-5">
      <CardHeader><CardTitle className="text-base">{message(locale, 'panel.office.today')}</CardTitle></CardHeader>
      <div className="grid grid-cols-3 gap-2">
        <Stat label={message(locale, 'panel.office.stat.open')} value={office.items.length} />
        <Stat label={message(locale, 'panel.office.stat.late')} value={late} alarm />
        <Stat label={message(locale, 'panel.office.stat.stalled')} value={office.stalled.length} alarm />
      </div>
      <p className="text-xs text-ink-muted">{message(locale, office.scope === 'office' ? 'panel.scope.countingOffice' : 'panel.scope.countingMine')}</p>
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
 * choice is kept in this browser. Without `room` (a narrow screen), the room is not offered. */
function LookSwitch({ look, room, onChange }: { look: Look; room: boolean; onChange: (look: Look) => void }) {
  const { locale } = useLocale()
  const looks = ([{ key: 'room', Icon: MapIcon }, { key: 'cards', Icon: LayoutGrid }, { key: 'network', Icon: Share2 }] as const)
    .filter(({ key }) => room || key !== 'room')
  return <div role="group" aria-label={message(locale, 'panel.office.look.label')} className="inline-flex gap-1 rounded-full border border-line bg-surface p-1">
    {looks.map(({ key, Icon }) => <button key={key} type="button" aria-pressed={look === key} onClick={() => onChange(key)}
      className="flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-bold text-ink-muted outline-none focus-visible:ring-2 focus-visible:ring-focus aria-pressed:bg-navy aria-pressed:text-surface">
      <Icon size={14} aria-hidden="true" />{message(locale, `panel.office.look.${key}`)}</button>)}
  </div>
}

const WIDE = '(min-width: 768px)'

/** Whether the screen is wide enough for the room (OR0); narrower, the office opens on the cards. */
function useWide(): boolean {
  const [wide, setWide] = useState(() => typeof window.matchMedia !== 'function' || window.matchMedia(WIDE).matches)
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return
    const query = window.matchMedia(WIDE)
    const changed = () => setWide(query.matches)
    query.addEventListener('change', changed)
    return () => query.removeEventListener('change', changed)
  }, [])
  return wide
}

/** Where the global header ends, so the room fills the screen below it. */
function useHeaderBottom(active: boolean): number {
  const [bottom, setBottom] = useState(0)
  useLayoutEffect(() => {
    const header = active ? document.querySelector('header') : null
    if (!header) return
    const measure = () => setBottom(header.getBoundingClientRect().bottom)
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(header)
    return () => observer.disconnect()
  }, [active])
  return bottom
}

/** The stations as cards, people and agents together (OR4), below the steps' cards. */
function StationCards({ stations }: { stations: Station[] }) {
  const { locale } = useLocale()
  return <section aria-labelledby="office-stations" className="flex flex-col gap-3">
    <h2 id="office-stations" className="text-lg font-bold text-navy">{message(locale, 'panel.office.stations')}</h2>
    <div className="grid gap-4 sm:grid-cols-2">
      {stations.map(station => <Card key={station.key} className="gap-3 p-5">
        <CardHeader><CardTitle className="text-base">{station.title}</CardTitle></CardHeader>
        <ul aria-label={message(locale, 'panel.office.team.at', { desk: station.title })} className="flex flex-col gap-2">
          {station.members.map(member => <li key={memberKey(member)}><MemberLine member={member} size={32} /></li>)}
        </ul>
      </Card>)}
    </div>
  </section>
}

/** The project's office: the room where the team sits by station and the cases pass over the flow's steps, or the
 * same as cards, or as a network. */
export default function OfficePage() {
  const { locale } = useLocale()
  const { session } = useSession()
  const [projects, setProjects] = useState<OfficeProject[] | 'failed' | null>(null)
  const [projectId, setProjectId] = useState<number | null>(() => numberParam('project'))
  const [office, setOffice] = useState<Office | 'failed' | null>(null)
  const [desk, setDesk] = useState<string | null>(() => new URLSearchParams(window.location.search).get('desk'))
  const [task, setTask] = useState<number | null>(() => numberParam('task'))
  const [handoffs, setHandoffs] = useState<Handoff[]>([])
  const [team, setTeam] = useState<TeamDesk[]>([])
  const [stations, setStations] = useState<Station[]>([])
  const [seat, setSeat] = useState<{ member: StationMember; station: Station } | null>(null)
  const [area, setArea] = useState<Station | null>(null)
  const [move, setMove] = useState<SeatMove | null>(null)
  const [moved, setMoved] = useState('')
  const [scope, setScope] = useWorkScope(session?.roles ?? [])
  const [sideOpen, setSideOpen] = useState(true)
  // Over the network the side column starts folded, leaving the drawing whole.
  const [networkSideOpen, setNetworkSideOpen] = useState(false)
  const [look, setLook] = useState<Look>(() => { const kept = window.localStorage.getItem(LOOK_KEY); return kept === 'cards' || kept === 'network' ? kept : 'room' })
  const seen = useRef(new Map<number, string>())
  const wide = useWide()
  const { messages: inbox, compose } = useInbox()
  const signedIn = Boolean(session)

  useEffect(() => {
    if (signedIn) getOfficeProjects().then(setProjects, () => setProjects('failed'))
  }, [signedIn])

  const project = projects === 'failed' || projects === null ? null : projects.find(p => p.id === projectId) ?? projects[0] ?? null
  const refresh = useCallback(() => {
    if (!project) return
    getOffice(project.id, scope).then(next => {
      const current = runDesks(next)
      setHandoffs(handoffsBetween(seen.current, current))
      seen.current = new Map([...seen.current, ...current])
      setOffice(next)
    }, () => setOffice('failed'))
  }, [project, scope])
  const loadTeam = useCallback(() => {
    if (!project) return
    getTeam(project.id).then(setTeam, () => setTeam([]))
    getStations(project.id).then(setStations, () => setStations([]))
  }, [project])
  useEffect(() => { refresh() }, [refresh])
  useEffect(() => { loadTeam() }, [loadTeam])
  useEffect(() => {
    if (!project) return
    const timer = window.setInterval(() => { if (document.visibilityState === 'visible') refresh() }, REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [project, refresh])

  const loaded = office && office !== 'failed' ? office : null
  const shownLook: Look = look === 'room' && !wide ? 'cards' : look
  const inRoom = loaded !== null && shownLook === 'room'
  // Still reading the office that has a project: the room's ground holds the screen, so the page does not blink.
  const roomLoading = shownLook === 'room' && office === null && projects !== 'failed' && (projects === null || projects.length > 0)
  const headerBottom = useHeaderBottom(inRoom || roomLoading)

  // A task carried over from the panel opens on its own desk.
  const taskDesk = loaded && task !== null ? loaded.items.find(item => item.id === task)?.desk ?? null : null
  const shownDesk = desk ?? taskDesk

  if (session === undefined) return null
  if (session === null) return <Button asChild className="w-fit"><a href={SIGN_IN_URL}>{message(locale, 'auth.signIn')}</a></Button>
  const canMove = session.roles.includes('tenant_admin')

  function chooseProject(id: number) {
    setProjectId(id)
    setOffice(null)
    setStations([])
    seen.current = new Map()
    chooseDesk(null)
    setParams({ project: id })
  }

  function chooseDesk(key: string | null) {
    setDesk(key)
    setSeat(null)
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

  function chooseSeat(member: StationMember, station: Station) {
    chooseDesk(null)
    setSeat({ member, station })
  }

  function leaveMessage(member: StationMember, station: Station) {
    if (!loaded) return
    compose({ projectId: loaded.project.id, to: member.kind === 'person' ? { user_id: member.user_id } : { desk: member.desk },
      name: member.name, station: station.title })
  }

  /** A task chosen in an area's table: in the person's queue it opens to decide; otherwise its case, or its desk. */
  function openFromArea(item: OfficeItem) {
    setArea(null)
    if (loaded?.items.some(mine => mine.id === item.id)) openTask(item)
    else if (item.case) openPage(`/cases/${item.case.id}`)
    else chooseDesk(item.desk)
  }

  function askMove(member: StationMember, from: Station, to: Station) {
    if (member.kind === 'person') setMove({ person: member, from, to })
  }

  function didMove(done: SeatMove) {
    setMove(null)
    setSeat(null)
    setMoved(message(locale, 'panel.office.move.done', { name: done.person.name, to: done.to.title }))
    loadTeam()
    refresh()
  }

  function chooseLook(next: Look) {
    setLook(next)
    window.localStorage.setItem(LOOK_KEY, next)
  }

  function decided() {
    chooseTask(null)
    refresh()
  }

  // Where unread messages wait in this project's room (EN1): at the person's own seat, at an agent's desk.
  const waiting = inbox.filter(item => !item.read_at && item.project.id === loaded?.project.id)
  const mail = { own: waiting.some(item => item.to.kind === 'person'),
    desks: new Set(waiting.flatMap(item => item.to.kind === 'desk' ? [item.to.desk] : [])) }
  const titleOf = (key: string) => loaded?.desks.find(d => d.key === key)?.title ?? key
  const itemsAt = (key: string) => loaded ? loaded.items.filter(item => item.desk === key) : []
  const openDesk = loaded && shownDesk ? loaded.desks.find(d => d.key === shownDesk) ?? null : null

  // The office's toolbar: the same row in every look, so Sala, Cartões and Rede do not move when the person switches.
  const heading = <h1 className="sr-only">{message(locale, 'panel.office.title')}{project ? `: ${project.name}` : ''}</h1>
  const toolbar = <div className="flex flex-wrap items-center gap-2 [&>*]:pointer-events-auto">
    {project && <span aria-hidden="true" className="rounded-full border border-line bg-surface/95 px-3 py-1.5 text-sm font-extrabold text-navy shadow-sm">
      {project.name} <span className="font-bold text-accent">· {message(locale, 'panel.office.title')}</span></span>}
    {projects !== 'failed' && projects !== null && projects.length > 1 && <label className="flex items-center gap-2 text-sm font-bold text-navy">
      {message(locale, 'panel.office.project')}
      <NativeSelect value={project?.id ?? ''} onChange={event => chooseProject(Number(event.target.value))} className="bg-surface font-normal">
        {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
      </NativeSelect>
    </label>}
    {project && <LookSwitch look={shownLook} room={wide} onChange={chooseLook} />}
    {loaded && <TeamDialog stations={stations} />}
    <ScopeSwitch roles={session.roles} scope={scope} onChange={setScope} />
    <ViewToggle current="office" taskId={task} projectId={project?.id ?? null} />
  </div>
  // Over the room, the toolbar sits where the page's column starts (`.shell-main`), clear of the side column.
  const roomToolbar = <div className="pointer-events-none absolute inset-x-0 top-0 z-10 px-[5vw] pt-7">
    <div className="mx-auto max-w-[1320px]"><div className="max-w-[calc(100%-23rem)]">{toolbar}</div></div>
  </div>
  const announcements = <>
    <p aria-live="polite" className="sr-only">
      {handoffs.map(m => message(locale, 'panel.office.handoff', { from: titleOf(m.from), to: titleOf(m.to) })).join(' ')}
    </p>
    <p aria-live="polite" className="sr-only">{moved}</p>
    {move && loaded && <MoveDialog move={move} stations={stations} project={loaded.project.name} onClose={() => setMove(null)} onMoved={didMove} />}
    {area && loaded && <StationWorkDialog station={area} office={loaded} userId={session.user.id} onOpen={openFromArea}
      onAgent={agent => { setArea(null); chooseSeat(agent, area) }} onClose={() => setArea(null)} />}
  </>
  const deskPanel = openDesk && loaded && <DeskPanel desk={openDesk} team={team.find(t => t.key === openDesk.key)} items={itemsAt(openDesk.key)}
    office={loaded} task={task} onTask={chooseTask} onClose={() => chooseDesk(null)} />
  const taskItem = loaded && task !== null ? loaded.items.find(item => item.id === task) : undefined
  const review = loaded && task !== null && <Card className="min-w-0">{taskItem && !taskItem.decidable
    ? <div className="p-6"><TaskAssignCard item={taskItem} onAssigned={refresh} onClose={() => chooseTask(null)} /></div>
    : <TaskReview taskId={task} onDecided={decided} />}</Card>
  /** The side column over the room or the network, folded into one button with "Recolher". */
  const foldableSide = (open: boolean, setOpen: (open: boolean) => void) => loaded && (open
    ? <div className="flex flex-col gap-2">
      <Button variant="outline" size="sm" className="w-fit self-end bg-surface" onClick={() => setOpen(false)} aria-expanded>
        <PanelRightClose size={16} aria-hidden="true" />{message(locale, 'panel.office.side.fold')}</Button>
      <SideColumn office={loaded} showHealth={seesHealth(session.roles)} onOpen={openTask} />
    </div>
    : <Button variant="outline" className="w-fit self-end bg-surface shadow-md" onClick={() => setOpen(true)} aria-expanded={false}>
      <PanelRightOpen size={16} aria-hidden="true" />{message(locale, 'panel.office.today')}</Button>)

  // The room (OR0): it fills the screen below the header, with the controls and the open desk or seat over it.
  if (inRoom && loaded) {
    const seatCard = seat && <SeatCard member={seat.member} station={seat.station} stations={stations} office={loaded} state={agentState(loaded, seat.member)}
      canMove={canMove} onMove={to => askMove(seat.member, seat.station, to)} onDesk={chooseDesk} onClose={() => setSeat(null)} />
    const side = seatCard || deskPanel || foldableSide(sideOpen, setSideOpen)
    // `maxWidth`: the page's column width (`.shell-main > *`) does not apply to the room, which spans the screen.
    return <section className="office-room fixed inset-x-0 bottom-0 z-30" style={{ top: headerBottom, maxWidth: 'none' }}>
      {heading}
      <PixelRoom office={loaded} stations={stations} selected={shownDesk} handoffs={handoffs} storageKey={`andar42.office.room.${loaded.project.id}`}
        onSelectDesk={chooseDesk} onSeat={chooseSeat} onOwnSeat={() => openPage('/panel')} onMessage={leaveMessage} mail={mail} onStation={setArea} canMove={canMove} onMove={askMove}
        controls={<>
          {roomToolbar}
          <div className={cn('pointer-events-none absolute top-3 right-3 bottom-4 z-10 flex max-w-[calc(100%-1.5rem)] flex-col gap-4 overflow-y-auto [scrollbar-width:none] [&>*]:pointer-events-auto',
            task !== null ? 'w-[32rem]' : 'w-[22rem]')}>
            {side}
            {review}
          </div>
        </>} />
      {announcements}
    </section>
  }

  if (roomLoading) {
    return <section aria-busy="true" className="office-room fixed inset-x-0 bottom-0 z-30" style={{ top: headerBottom, maxWidth: 'none', backgroundColor: GRASS }}>
      {heading}
      {roomToolbar}
    </section>
  }

  // The network spans the page's width, as the room does, with the side column over it.
  const network = shownLook === 'network'
  return <section className="flex flex-col gap-6" style={network ? { maxWidth: 'none' } : undefined}>
    {heading}
    {toolbar}
    <p className="-mt-2 text-ink-muted">{message(locale, 'panel.office.lead')}</p>
    {(projects === 'failed' || office === 'failed') && <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>}
    {projects !== null && projects !== 'failed' && projects.length === 0 && <Card className="text-ink-muted">
      <p>{message(locale, 'panel.office.noProject')}</p><OtherOffices /></Card>}
    {announcements}
    {loaded && network && <ActorNetwork projectId={loaded.project.id} showHealth={seesHealth(session.roles)}
      aside={deskPanel || foldableSide(networkSideOpen, setNetworkSideOpen)} />}
    {loaded && !network && <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_21rem]">
      <div className="flex min-w-0 flex-col gap-6">
        {shownLook === 'cards' && <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-[repeat(var(--office-columns),minmax(0,1fr))]"
            style={{ '--office-columns': loaded.columns } as CSSProperties} role="group" aria-label={message(locale, 'panel.office.desks')}>
            {loaded.desks.map(d => <DeskCard key={d.key} desk={d} items={itemsAt(d.key)} selected={d.key === shownDesk}
              receiving={handoffs.some(m => m.to === d.key)} onSelect={() => chooseDesk(d.key)} />)}
          </div>
          {stations.length > 0 && <StationCards stations={stations} />}
        </>}
      </div>
      {deskPanel || <SideColumn office={loaded} showHealth={seesHealth(session.roles)} onOpen={openTask} />}
    </div>}
    {review}
  </section>
}
