import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent, type MouseEvent, type PointerEvent, type ReactNode } from 'react'
import { Database, FileText, Folder, Lock, Mail, Maximize, Minus, Plus, Sheet, Sparkles, UserRound, type LucideIcon } from 'lucide-react'
import { AvatarHead, RobotFace } from '../avatars/AvatarHead'
import { clamped, zoomed, type View } from '../avatars/RoomViewport'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { cn } from '../lib/utils'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getNetwork, type NetworkPerson, type OfficeNetwork, type SystemKey } from '../services/panel'
import ActorPanel from './ActorPanel'
import { actorLayout, type LayoutCard, type LayoutEdge, type Layers } from './actorLayout'
import FollowCase from './FollowCase'
import { personName, placeLabel, systemLabel, taskCounts, taskTitle, touchVerb } from './networkWords'
import { setParams } from './ViewToggle'

const PERIODS = [1, 7, 30] as const
/** The drawing's zoom: its range, a button's step, the wheel's speed (a pinch counts more), and the fit's margin. */
const ZOOM = { min: 0.25, max: 2.5, step: 1.25, wheel: 0.0015, pinch: 0.01, pad: 16 }
export const SYSTEM_ICONS: Record<SystemKey, LucideIcon> = {
  andar42: Database, gmail: Mail, drive: Folder, sheets: Sheet, docs: FileText, model: Sparkles }
const STROKE: Record<LayoutEdge['kind'], { color: string; dash?: string }> = {
  task: { color: '#9a5a06', dash: '6 6' }, write: { color: '#196758' }, read: { color: '#2c6aa8', dash: '2 6' },
  failed: { color: '#c0392b', dash: '2 6' }, handoff: { color: '#7d8d99' },
}

/** The actor a card stands for in the panel and the address: `member:3`, `agent:recepcao`, `system:drive`. */
export function actorOf(card: LayoutCard): string | null {
  if (card.kind === 'person') return `member:${card.person.user_id}`
  if (card.kind === 'agent') return `agent:${card.agent.key}`
  if (card.kind === 'touch') return `system:${card.touch?.system ?? card.arrival?.system}`
  return null
}

/** The person's pixel face; a removed member, who has none, a neutral silhouette. */
export function PersonFace({ person, size }: { person: NetworkPerson; size: number }) {
  return person.avatar ? <AvatarHead avatar={person.avatar} size={size} />
    : <span aria-hidden="true" className="flex flex-none items-center justify-center rounded-full bg-mint-soft text-ink-muted" style={{ width: size, height: size }}>
      <UserRound size={size / 2} /></span>
}

function CardBody({ card, network }: { card: LayoutCard; network: OfficeNetwork }) {
  const { locale } = useLocale()
  if (card.kind === 'person') return <>
    <PersonFace person={card.person} size={48} />
    <span className="font-bold text-navy">{personName(locale, card.person)}</span>
    <span className="text-xs text-ink-muted">{card.idle ? message(locale, 'panel.network.idle') : card.person.functions.join(' · ')}</span>
  </>
  if (card.kind === 'group') return <>
    <span className="flex -space-x-2">{card.people.slice(0, 4).map(p => <PersonFace key={p.user_id} person={p} size={32} />)}</span>
    <span className="font-bold text-navy">{message(locale, 'panel.network.group', { count: card.people.length })}</span>
  </>
  if (card.kind === 'agent') {
    const agent = card.agent.agent
    return <span className="flex items-center gap-3 text-left">
      {agent && <RobotFace kind={agent.kind} size={40} />}
      <span className="flex flex-col">
        <span className="font-bold text-navy">{agent?.name ?? card.agent.title}</span>
        <span className="text-xs text-ink-muted">{card.agent.title}{agent ? ` · ${message(locale, `panel.network.kind.${agent.kind}`)}` : ''}</span>
        {card.agent.queue > 0 && <Badge variant="team" className="mt-1 w-fit">{message(locale, 'panel.network.queue', { count: card.agent.queue })}</Badge>}
      </span>
    </span>
  }
  const system = (card.touch?.system ?? card.arrival?.system)!
  const Icon = SYSTEM_ICONS[system]
  const state = network.systems.find(s => s.key === system)?.state ?? 'ok'
  return <span className="flex w-full items-center gap-2 text-left">
    <span aria-hidden="true" className="flex size-7 flex-none items-center justify-center rounded-lg bg-sky text-accent-secondary"><Icon size={16} /></span>
    <span className="flex min-w-0 flex-col text-sm">
      <span className="truncate text-ink">{placeLabel(locale, system, card.touch?.place ?? null)}</span>
      {state !== 'ok' && <span className="text-xs text-danger">{message(locale, `panel.network.state.${state}`)}</span>}
    </span>
  </span>
}

function cardName(locale: ReturnType<typeof useLocale>['locale'], card: LayoutCard): string {
  if (card.kind === 'person') return [personName(locale, card.person), ...card.person.functions].join(', ')
  if (card.kind === 'group') return message(locale, 'panel.network.group', { count: card.people.length })
  if (card.kind === 'agent') return [card.agent.agent?.name, card.agent.title].filter(Boolean).join(', ')
  return placeLabel(locale, (card.touch?.system ?? card.arrival?.system)!, card.touch?.place ?? null)
}

function EdgeLabel({ edge }: { edge: LayoutEdge }) {
  const { locale } = useLocale()
  const box = { left: edge.label.x, top: edge.label.y, width: edge.label.w }
  if (edge.kind === 'task') return <span className="absolute text-center text-xs leading-4" style={box}>
    <b className="block truncate text-ink">{taskTitle(locale, edge.tasks!)}</b>
    <span className="text-warning">{taskCounts(locale, edge.tasks!)}</span></span>
  if (edge.kind === 'handoff') return <span className="absolute text-xs text-ink-muted" style={box}>
    {message(locale, 'panel.network.handoffCount', { count: edge.handoff!.count })}</span>
  const count = edge.arrival ? edge.arrival.count : edge.touch!.done
  return <span className="absolute text-center text-xs font-semibold leading-4" style={{ ...box, color: STROKE[edge.kind === 'failed' ? (edge.touch?.access === 'read' ? 'read' : 'write') : edge.kind].color }}>
    {edge.touch?.protected && <Lock size={11} aria-hidden="true" className="mr-1 inline align-[-1px]" />}
    {message(locale, 'panel.network.touch.count', { verb: touchVerb(locale, edge.touch, edge.arrival), count })}
    {(edge.touch?.failed ?? 0) > 0 && <span className="text-danger"> · {message(locale, 'panel.network.touch.failed', { count: edge.touch!.failed })}</span>}
  </span>
}

function Lines({ edges, faded, markerId }: { edges: LayoutEdge[]; faded: (edge: LayoutEdge) => boolean; markerId: string }) {
  return <svg aria-hidden="true" className="pointer-events-none absolute inset-0 size-full overflow-visible">
    <defs>{Object.entries(STROKE).map(([kind, { color }]) => <marker key={kind} id={`${markerId}-${kind}`} orient="auto-start-reverse"
      markerWidth="8" markerHeight="8" refX="7" refY="4" viewBox="0 0 8 8"><path d="M0 0 L8 4 L0 8 Z" fill={color} /></marker>)}</defs>
    {edges.map(edge => {
      const { color, dash } = STROKE[edge.kind]
      // A read points at the agent: the line is drawn from the system's side.
      const toAgent = edge.arrival !== undefined || edge.touch?.access === 'read'
      const [x1, x2] = toAgent ? [edge.x2, edge.x1] : [edge.x1, edge.x2]
      return <line key={edge.id} x1={x1} y1={edge.y1} x2={x2} y2={edge.y2} stroke={color} strokeWidth={2} strokeDasharray={dash}
        strokeLinecap="round" opacity={faded(edge) ? 0.15 : 1} markerEnd={`url(#${markerId}-${edge.kind})`}
        markerStart={edge.kind === 'task' ? `url(#${markerId}-${edge.kind})` : undefined} />
    })}
  </svg>
}

/** Pans and zooms the drawing like a map (as the room's viewport does): the wheel zooms at the pointer, the right
 * button drags (the left one only clicks the cards), and the buttons zoom or fit. Until the person moves it, the view
 * keeps fitting the drawing, never past its own size. */
function usePanZoom(width: number, height: number) {
  const box = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState<{ width: number; height: number } | null>(null)
  const [view, setView] = useState<View | null>(null)
  const auto = useRef(true)
  const drag = useRef<{ id: number; x: number; y: number } | null>(null)
  const [dragging, setDragging] = useState(false)

  useLayoutEffect(() => {
    const element = box.current
    if (!element) return
    const measure = () => setSize({ width: element.clientWidth, height: element.clientHeight })
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  const fitView = useCallback((screen: { width: number; height: number }): View => {
    const scale = Math.max(ZOOM.min, Math.min(1, (screen.width - 2 * ZOOM.pad) / width, (screen.height - 2 * ZOOM.pad) / height))
    return { scale, x: Math.max(ZOOM.pad, (screen.width - width * scale) / 2), y: ZOOM.pad }
  }, [width, height])
  // Before paint, so the drawing never shows a frame without its view.
  useLayoutEffect(() => { if (size && (auto.current || !view)) setView(fitView(size)) }, [size, fitView])  // eslint-disable-line react-hooks/exhaustive-deps

  const move = useCallback((next: (current: View) => View) => {
    auto.current = false
    setView(current => current && (size ? clamped(next(current), width, height, size) : next(current)))
  }, [size, width, height])
  const zoomAt = useCallback((factor: number, px: number, py: number) =>
    move(v => zoomed(v, Math.min(ZOOM.max, Math.max(ZOOM.min, v.scale * factor)), px, py)), [move])

  useEffect(() => {
    const element = box.current
    if (!element) return
    const wheel = (event: WheelEvent) => {
      event.preventDefault()
      const lines = event.deltaMode === WheelEvent.DOM_DELTA_LINE ? 16 : event.deltaMode === WheelEvent.DOM_DELTA_PAGE ? 400 : 1
      const rect = element.getBoundingClientRect()
      zoomAt(Math.exp(-event.deltaY * lines * (event.ctrlKey ? ZOOM.pinch : ZOOM.wheel)), event.clientX - rect.left, event.clientY - rect.top)
    }
    element.addEventListener('wheel', wheel, { passive: false })
    return () => element.removeEventListener('wheel', wheel)
  }, [zoomAt])

  const handlers = {
    onPointerDown(event: PointerEvent<HTMLDivElement>) {
      if (event.button !== 2) return
      drag.current = { id: event.pointerId, x: event.clientX, y: event.clientY }
      setDragging(true)
      event.currentTarget.setPointerCapture?.(event.pointerId)
    },
    onPointerMove(event: PointerEvent<HTMLDivElement>) {
      const from = drag.current
      if (!from || from.id !== event.pointerId) return
      move(v => ({ ...v, x: v.x + event.clientX - from.x, y: v.y + event.clientY - from.y }))
      drag.current = { id: event.pointerId, x: event.clientX, y: event.clientY }
    },
    onPointerUp(event: PointerEvent<HTMLDivElement>) {
      if (drag.current?.id !== event.pointerId) return
      drag.current = null
      setDragging(false)
    },
    onPointerCancel(event: PointerEvent<HTMLDivElement>) { handlers.onPointerUp(event) },
    onContextMenu(event: MouseEvent<HTMLDivElement>) { event.preventDefault() },
  }
  const centre = (factor: number) => zoomAt(factor, (size?.width ?? 0) / 2, (size?.height ?? 0) / 2)
  return {
    box, view, handlers, dragging,
    zoomIn: () => centre(ZOOM.step), zoomOut: () => centre(1 / ZOOM.step),
    fit: () => { auto.current = true; if (size) setView(fitView(size)) },
  }
}

function Drawing({ network, layers, actor, onChoose, side }: {
  network: OfficeNetwork; layers: Layers; actor: string | null; onChoose: (actor: string | null) => void; side: ReactNode
}) {
  const { locale } = useLocale()
  const markerId = useId().replace(/:/g, '')
  const layout = useMemo(() => actorLayout(network, layers), [network, layers])
  const { box, view, handlers, dragging, zoomIn, zoomOut, fit } = usePanZoom(layout.width, layout.height)
  const chosen = actor ? layout.cards.filter(c => actorOf(c) === actor).map(c => c.id) : []
  const related = new Set(chosen)
  if (actor) layout.edges.forEach(e => { if (related.has(e.from) || related.has(e.to)) { related.add(e.from); related.add(e.to) } })
  const linked = (edge: LayoutEdge) => chosen.includes(edge.from) || chosen.includes(edge.to)
  const header = (column: { x: number; w: number } | null, title: string, note: string) => column &&
    <span className="absolute text-xs text-ink-muted" style={{ left: column.x, top: 12, width: column.w }}>
      <b className="tracking-wider text-navy uppercase">{title}</b> · {note}</span>
  const hiddenNote = Object.entries(layout.hidden).map(([desk, count]) => {
    const last = layout.cards.filter(c => c.kind === 'touch' && c.desk === desk).at(-1)
    return last && <span key={desk} aria-hidden="true" className="absolute text-[11px] text-ink-muted" style={{ left: last.x, top: last.y + last.h + 2 }}>
      {message(locale, 'panel.network.hidden', { count })}</span>
  })
  const zoomButton = (label: string, onClick: () => void, icon: ReactNode) =>
    <Button variant="ghost" size="icon" onClick={onClick} aria-label={label} title={label}>{icon}</Button>
  return <div className="relative h-[calc(100vh-15rem)] min-h-[32rem] overflow-hidden rounded-panel border border-line bg-surface-raised">
    <div ref={box} {...handlers} role="group" aria-label={message(locale, 'panel.network.label')}
      className={cn('absolute inset-0 touch-none select-none', dragging ? 'cursor-grabbing [&_button]:cursor-grabbing' : 'cursor-grab')}>
    {view && <div data-testid="network-view" className="absolute top-0 left-0 origin-top-left"
      style={{ width: layout.width, height: layout.height, transform: `translate(${view.x}px, ${view.y}px) scale(${view.scale})` }}>
      {header(layout.columns.people, message(locale, 'panel.network.column.people'), message(locale, 'panel.network.column.peopleNote'))}
      {header(layout.columns.agents, message(locale, 'panel.network.column.agents'), message(locale, 'panel.network.column.agentsNote'))}
      {header(layout.columns.systems, message(locale, 'panel.network.column.systems'), message(locale, 'panel.network.column.systemsNote'))}
      <Lines edges={layout.edges} faded={edge => actor !== null && !linked(edge)} markerId={markerId} />
      <div aria-hidden="true">{layout.edges.map(edge => <span key={edge.id} style={{ opacity: actor && !linked(edge) ? 0.2 : 1 }}><EdgeLabel edge={edge} /></span>)}</div>
      {hiddenNote}
      {layout.cards.map(card => {
        const id = actorOf(card)
        return <button key={card.id} type="button" aria-pressed={id !== null && id === actor} aria-label={cardName(locale, card)}
          onClick={() => onChoose(id === actor ? null : id)} disabled={id === null}
          className={cn('absolute flex cursor-pointer flex-col disabled:cursor-grab items-center justify-center gap-1 rounded-2xl border px-3 py-2 text-center text-sm shadow-sm outline-none transition-opacity focus-visible:ring-2 focus-visible:ring-focus',
            card.kind === 'person' || card.kind === 'group' ? 'border-peach bg-surface' : card.kind === 'agent'
              ? (card.agent.agent?.kind === 'ai' ? 'border-ai/40 bg-ai-soft' : 'border-line bg-surface') : 'border-line bg-surface py-1',
            card.kind === 'person' && card.idle && 'opacity-70',
            id !== null && id === actor && 'ring-4 ring-focus/40',
            actor !== null && !related.has(card.id) && 'opacity-35')}
          style={{ left: card.x, top: card.y, width: card.w, height: card.h }}>
          <CardBody card={card} network={network} />
        </button>
      })}
    </div>}
    </div>
    <div className="absolute bottom-4 left-4 z-10 flex gap-1 rounded-panel border border-line bg-surface/95 p-1 shadow-md">
      {zoomButton(message(locale, 'panel.office.zoom.in'), zoomIn, <Plus size={16} aria-hidden="true" />)}
      {zoomButton(message(locale, 'panel.office.zoom.out'), zoomOut, <Minus size={16} aria-hidden="true" />)}
      {zoomButton(message(locale, 'panel.network.zoom.fit'), fit, <Maximize size={16} aria-hidden="true" />)}
    </div>
    {side && <div className="pointer-events-none absolute top-3 right-3 bottom-3 z-10 flex w-[22rem] max-w-[calc(100%-1.5rem)] flex-col gap-4 overflow-y-auto [scrollbar-width:none] [&>*]:pointer-events-auto">
      {side}</div>}
  </div>
}

function Legend() {
  const { locale } = useLocale()
  const item = (kind: LayoutEdge['kind'], key: 'task' | 'write' | 'read' | 'failed' | 'handoff') =>
    <span key={key} className="flex items-center gap-1.5">
      <svg aria-hidden="true" width="28" height="8"><line x1="1" y1="4" x2="27" y2="4" stroke={STROKE[kind].color} strokeWidth="2" strokeDasharray={STROKE[kind].dash} strokeLinecap="round" /></svg>
      {message(locale, `panel.network.legend.${key}`)}</span>
  return <p className="flex flex-wrap gap-x-5 gap-y-2 text-xs text-ink-muted">
    {item('task', 'task')}{item('write', 'write')}{item('read', 'read')}{item('failed', 'failed')}{item('handoff', 'handoff')}
    <span className="flex items-center gap-1.5"><Lock size={12} aria-hidden="true" className="text-accent" />{message(locale, 'panel.network.legend.protected')}</span>
  </p>
}

/** The same network in words (roadmap RA2 step 4): per agent, its people's tasks, its systems and its hand-offs. */
function Words({ network }: { network: OfficeNetwork }) {
  const { locale } = useLocale()
  const titleOf = (key: string) => network.agents.find(a => a.key === key)?.title ?? key
  return <section aria-labelledby="network-words" className="flex flex-col gap-3">
    <h2 id="network-words" className="font-bold text-navy">{message(locale, 'panel.network.words')}</h2>
    {network.actions === 0 && <p className="text-sm text-ink-muted">{message(locale, 'panel.network.empty')}</p>}
    <div className="grid gap-4 sm:grid-cols-2">
      {network.agents.map(agent => {
        const items: string[] = []
        for (const task of network.tasks.filter(t => t.desk === agent.key && (t.decided || t.open))) {
          const person = network.people.find(p => p.user_id === task.user_id)
          items.push(message(locale, 'panel.network.words.task', { person: person ? personName(locale, person) : `#${task.user_id}`,
            title: taskTitle(locale, [task]), summary: taskCounts(locale, [task]) }))
        }
        if (agent.queue) items.push(message(locale, 'panel.network.words.queue', { count: agent.queue }))
        for (const arrival of network.arrivals.filter(a => a.desk === agent.key)) {
          items.push(message(locale, 'panel.network.words.arrival', { place: systemLabel(locale, arrival.system), count: arrival.count }))
        }
        for (const touch of network.touchpoints.filter(t => t.desk === agent.key && t.done + t.failed > 0)) {
          const text = message(locale, touch.access === 'read' ? 'panel.network.words.read' : 'panel.network.words.write',
            { place: placeLabel(locale, touch.system, touch.place), count: touch.done })
          items.push(touch.failed ? message(locale, 'panel.network.words.failed', { text, count: touch.failed }) : text)
        }
        for (const edge of network.edges.filter(e => e.from === agent.key)) {
          items.push(message(locale, edge.approval ? 'panel.network.words.handoffApproval' : 'panel.network.words.handoff',
            { count: edge.count, to: titleOf(edge.to) }))
        }
        return <div key={agent.key} className="flex flex-col gap-1 text-sm">
          <h3 className="font-semibold text-ink">{agent.agent ? `${agent.agent.name} · ${agent.title}` : agent.title}</h3>
          {items.length === 0 ? <p className="text-ink-muted">{message(locale, 'panel.network.words.nothing')}</p>
            : <ul className="flex list-disc flex-col gap-0.5 pl-5">{items.map((text, i) => <li key={i}>{text}</li>)}</ul>}
        </div>
      })}
    </div>
  </section>
}

function Toggle({ pressed, onClick, children, className }: { pressed: boolean; onClick: () => void; children: ReactNode; className?: string }) {
  return <button type="button" aria-pressed={pressed} onClick={onClick}
    className={cn('rounded-full px-3 py-1 text-sm font-bold text-ink-muted outline-none focus-visible:ring-2 focus-visible:ring-focus aria-pressed:bg-navy aria-pressed:text-surface', className)}>
    {children}</button>
}

/** The office's actor network (roadmap RA2 to RA4): who decides, who executes and where each action happens, over a
 * period, with the chosen actor's panel and, on the office's page, one case followed. On the case page `caseId` is
 * fixed. The choice of actor and of case is kept in the address. */
export default function ActorNetwork({ projectId, caseId = null, showHealth = false, aside = null }: {
  projectId: number; caseId?: number | null; showHealth?: boolean
  /** What the page floats over the drawing's right side, above the chosen actor's panel (the office's side column). */
  aside?: ReactNode
}) {
  const { locale } = useLocale()
  const params = new URLSearchParams(window.location.search)
  const [days, setDays] = useState<typeof PERIODS[number]>(7)
  const [layers, setLayers] = useState<Layers>({ people: true, systems: true })
  const [actor, setActor] = useState<string | null>(params.get('actor'))
  const [followed, setFollowed] = useState<number | null>(caseId ?? (Number(params.get('follow')) || null))
  const [network, setNetwork] = useState<OfficeNetwork | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let live = true
    getNetwork(projectId, days, locale, followed).then(data => { if (live) { setNetwork(data); setFailed(false) } },
      () => { if (live) setFailed(true) })
    return () => { live = false }
  }, [projectId, days, locale, followed])

  const choose = (next: string | null) => { setActor(next); setParams({ actor: next }) }
  const follow = (next: number | null) => { setFollowed(next); if (caseId === null) setParams({ follow: next }) }
  const onKeyDown = (event: KeyboardEvent) => { if (event.key === 'Escape' && actor) choose(null) }

  return <div className="flex flex-col gap-4" onKeyDown={onKeyDown}>
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <div role="group" aria-label={message(locale, 'panel.network.period')} className="inline-flex gap-1 rounded-full border border-line bg-surface p-1">
          {PERIODS.map(period => <Toggle key={period} pressed={days === period} onClick={() => setDays(period)}>
            {message(locale, `panel.network.days.${period}`)}</Toggle>)}
        </div>
        <div role="group" aria-label={message(locale, 'panel.network.layers')} className="inline-flex gap-1 rounded-full border border-line bg-surface p-1">
          <Toggle pressed={layers.people} onClick={() => setLayers(l => ({ ...l, people: !l.people }))}>{message(locale, 'panel.network.layer.people')}</Toggle>
          <Toggle pressed={layers.systems} onClick={() => setLayers(l => ({ ...l, systems: !l.systems }))}>{message(locale, 'panel.network.layer.systems')}</Toggle>
        </div>
        {caseId === null && <FollowCase followed={followed} code={network?.case_code ?? null} onFollow={follow} />}
      </div>
      {network && <span className="text-sm text-ink-muted">{message(locale, 'panel.network.actions', { count: network.actions })}</span>}
    </div>
    {failed && <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>}
    {network && <Drawing network={network} layers={layers} actor={actor} onChoose={choose} side={(aside || actor) && <>
      {aside}
      {actor && <ActorPanel network={network} actor={actor} projectId={projectId} showHealth={showHealth} onClose={() => choose(null)} />}
    </>} />}
    {network && <Legend />}
    {network && <Words network={network} />}
  </div>
}
