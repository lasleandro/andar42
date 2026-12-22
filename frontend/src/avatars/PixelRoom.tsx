import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'
import { Bot, Brain, FileText, Folder, Mail, Sheet, type LucideIcon } from 'lucide-react'
import { cn } from '../lib/utils'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { memberKey, type Desk, type Office, type Rack, type Station, type StationMember, type SystemKey, type Trip } from '../services/panel'
import { STATES } from '../panel/deskStates'
import { officeNumbers } from '../panel/DayNumbers'
import { labelOr } from '../panel/labels'
import { systemLabel } from '../panel/networkWords'
import RoomViewport, { type View } from './RoomViewport'
import EncounterMenu, { type EncounterChoice } from './EncounterMenu'
import { useGamepad } from './gamepad'
import { drawRack, drawRoom, drawSeat, drawWalker, drawWalkingAgent, GRASS, GRASS_TILE_SIZE, grassTile } from './roomArt'
import { nearby, roomLayout, route, stationAt, TILE, walkable, type SeatSpot } from './roomLayout'
import { HANDOFF_PAUSE_MS, RACK_PAUSE_MS, startWalks, walkAt, walkDuration, type Walk, type WalkPlan } from './walks'
import { sheet, type Avatar, type Facing, type RobotKind } from './sprites'

// The office room (roadmap OR0 to OR3, DC1), seen from above at three quarters. The canvas is decoration: the steps'
// signs, the stations' seats, the racks and the room itself are elements laid over it, so everything works with the
// keyboard and a screen reader. People and agents sit alike, one desk each, in their team's room; each flow step's sign
// hangs on its agent's desk. The top row holds the data center, a rack per outside system and AI assistant, and the
// kitchen, whose TV shows the day's numbers.
/** Below this zoom the names over the heads would overlap: they show on hover and focus only. */
const NAMES_FROM_SCALE = 0.6
const DRAG_START = 6
/** What the room's floating controls cover, so "fit" shows the building beside them. */
const FIT_PADDING = { top: 72, right: 384, bottom: 24, left: 24 }

type Move = { from: string; to: string }
type Walker = { x: number; y: number; facing: Facing; step: number }
/** Who sits where: each member of each station on its seat. */
type Seated = { seat: SeatSpot; member: StationMember; station: Station }
/** What a rack's plate shows: a system by the Rede's word for it, an assistant by its name. */
const RACK_ICONS: Record<string, LucideIcon> = { gmail: Mail, sheets: Sheet, drive: Folder, docs: FileText, model: Brain }
/** A trip that did not end well: its rack flashes amber and its robot comes back with the trouble mark (DC3). */
const TROUBLE = new Set(['unknown', 'denied'])
/** Trips older than this when they arrive (a tab woken after a while) are not walked. */
const STALE_TRIP_MS = 60_000
/** A rack whose lights run without a robot: a trip over the limit, a call of an AI assistant, or under reduced motion. */
type RackRun = { started: number; trouble: boolean }
export type AgentState = RobotKind | 'problem'

function reducedMotion(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

/** An agent's state, from its desk: stopped when a run is suspended there, with a problem when the desk failed. */
export function agentState(office: Office, member: StationMember): AgentState | null {
  if (member.kind !== 'agent') return null
  if (office.stalled.some(run => run.desk === member.desk && run.status === 'suspended')) return 'off'
  return office.desks.find(desk => desk.key === member.desk)?.state === 'failure' ? 'problem' : member.agent.kind
}

function keptWalker(key: string): Walker | null {
  try {
    const kept = JSON.parse(window.localStorage.getItem(key) ?? 'null') as Walker | null
    return kept && Number.isFinite(kept.x) && Number.isFinite(kept.y) ? { ...kept, step: 0 } : null
  } catch {
    return null
  }
}

const WALK: Record<string, Facing> = { ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right' }
const STEP: Record<Facing, [number, number]> = { up: [0, -TILE], down: [0, TILE], left: [-TILE, 0], right: [TILE, 0] }

export default function PixelRoom({ office, stations, racks, trips, selected, handoffs, storageKey, controls, onSelectDesk, onSeat, onOwnSeat,
  onMessage, mail, onStation, canMove, onMove }: {
  office: Office; stations: Station[]; selected: string | null; handoffs: Move[]; storageKey: string; controls?: ReactNode
  /** The data center's racks (DC0), in the order they stand. */
  racks: Rack[]
  /** The agents' steps outside since the last reading (DC3): each a walk to its rack. */
  trips: Trip[]
  onSelectDesk: (key: string) => void
  /** Opens a seat's card: one's own seat by click, a colleague's through "Ver o que está fazendo" (EN0, EN2). */
  onSeat: (member: StationMember, station: Station) => void
  onOwnSeat: () => void
  /** "Deixar recado" in a colleague's action balloon (EN1). */
  onMessage: (member: StationMember, station: Station) => void
  /** Where unread messages wait for the person: at their own seat, at the desks of agents whose messages they read. */
  mail: { own: boolean; desks: Set<string> }
  /** A click on an area's name: its open work (EN3). */
  onStation: (station: Station) => void
  /** Whether the person may move people between stations (the office's administrator, OR3). */
  canMove: boolean
  onMove: (member: StationMember, from: Station, to: Station) => void
}) {
  const { locale } = useLocale()
  const canvas = useRef<HTMLCanvasElement>(null)
  const background = useRef<HTMLCanvasElement | null>(null)
  const [sheets, setSheets] = useState<Map<string, HTMLCanvasElement>>(new Map())
  const [walkSheet, setWalkSheet] = useState<HTMLCanvasElement | null>(null)
  const [announce, setAnnounce] = useState('')
  const [dragging, setDragging] = useState<{ seated: Seated; x: number; y: number; over: string | null } | null>(null)
  const press = useRef<{ seated: Seated; x: number; y: number; id: number } | null>(null)
  const viewRef = useRef<View | null>(null)
  // A drop ends with a click on the seat it started from: that click is not an opening.
  const dropped = useRef(false)
  // The action balloon over a colleague's seat (EN0), and the seat it stays closed for until the walker leaves it.
  const [encounter, setEncounter] = useState<{ seated: Seated; returnFocus: HTMLElement | null } | null>(null)
  const [dismissed, setDismissed] = useState<string | null>(null)
  const balloon = useRef<HTMLDivElement>(null)

  const rackKeys = racks.map(rack => rack.key).join('|')
  const layout = useMemo(() => roomLayout(rackKeys ? rackKeys.split('|') : [],
    stations.map(station => ({ key: station.key, seats: station.members.map(memberKey) }))), [rackKeys, stations])
  const seatedAll = useMemo<Seated[]>(() => layout.stations.flatMap(spot => {
    const station = stations.find(s => s.key === spot.key)
    return station ? spot.seats.map((seat, index) => ({ seat, member: station.members[index], station })) : []
  }), [layout, stations])
  const mySeats = useMemo(() => seatedAll.filter(s => s.member.kind === 'person' && s.member.you), [seatedAll])
  /** Each step's sign, on its agent's desk (D-DC6: a step without a seated agent has none in the room). */
  const signs = useMemo(() => new Map(seatedAll.flatMap(s => s.member.kind === 'agent' ? [[s.member.desk, s.seat] as const] : [])), [seatedAll])
  const me = mySeats[0]?.member.kind === 'person' ? mySeats[0].member : undefined

  // The walk is this browser's only (D-OR2): where the avatar stood is kept per project, and nobody else sees it.
  const walkKey = `${storageKey}.walker`
  const [walker, setWalker] = useState<Walker | null>(() => keptWalker(walkKey))
  // Without a kept place (or one no longer free), the avatar starts in front of the person's seat, else at the door.
  const placed = useRef(false)
  useEffect(() => {
    if (placed.current || seatedAll.length === 0) return
    placed.current = true
    if (walker && walkable(layout, walker.x, walker.y)) return
    const seat = mySeats[0]?.seat
    setWalker({ ...(seat ? { x: seat.x, y: seat.y + 48 } : layout.door), facing: 'up', step: 0 })
  }, [seatedAll, mySeats, layout, walker])
  useEffect(() => { if (walker && placed.current) window.localStorage.setItem(walkKey, JSON.stringify(walker)) }, [walker, walkKey])

  const avatarKeys = useMemo(() => [...new Set(seatedAll.flatMap(s => s.member.kind === 'person' ? [JSON.stringify(s.member.avatar)] : []))], [seatedAll])
  useEffect(() => {
    let active = true
    Promise.all(avatarKeys.map(key => sheet(JSON.parse(key) as Avatar, 'sit').then(c => [key, c] as const, () => null)))
      .then(found => { if (active) setSheets(new Map(found.filter((f): f is readonly [string, HTMLCanvasElement] => f !== null))) })
    return () => { active = false }
  }, [avatarKeys])
  useEffect(() => {
    let active = true
    if (me) sheet(me.avatar, 'walk').then(c => { if (active) setWalkSheet(c) }, () => undefined)
    return () => { active = false }
  }, [me])

  // The room without anyone in it, drawn once per layout.
  useEffect(() => {
    const off = document.createElement('canvas')
    off.width = layout.width
    off.height = layout.height
    const g = off.getContext('2d')
    if (g) drawRoom(g, layout)
    background.current = g ? off : null
  }, [layout])

  // The agents' walks (DC2, DC3): kept in a ref the animation reads at every frame; `walkTick` re-renders the room
  // when one starts or ends. A rack's lights run on their own (`rackRuns`) when no robot walks to it.
  const walks = useRef<Walk[]>([])
  const [walkTick, setWalkTick] = useState(0)
  const [rackRuns, setRackRuns] = useState<Map<string, RackRun>>(new Map())
  const lastCalls = useRef<Map<string, string | null> | null>(null)

  function runRacks(keys: string[], trouble: boolean, now: number) {
    if (keys.length) setRackRuns(runs => new Map([...runs, ...keys.map(key => [key, { started: now, trouble }] as const)]))
  }

  // A new reading's hand-offs and trips: a walk for each that may start, the rack's lights alone for a trip that cannot.
  useEffect(() => {
    if (handoffs.length === 0 && trips.length === 0) return
    const now = performance.now()
    const moving = !reducedMotion() && document.visibilityState !== 'hidden'
    const fresh = trips.filter(trip => Date.now() - Date.parse(trip.at) < STALE_TRIP_MS)
    const plans: WalkPlan[] = !moving ? [] : [
      ...handoffs.flatMap(m => { const from = signs.get(m.from); const to = signs.get(m.to)
        return from && to ? [{ id: `handoff:${m.from}:${now}`, desk: m.from, path: route(layout, from, to), pause: HANDOFF_PAUSE_MS, folder: true }] : [] }),
      ...fresh.flatMap(trip => { const from = signs.get(trip.desk); const rack = layout.racks.find(r => r.key === trip.system)
        return from && rack ? [{ id: `trip:${trip.id}`, desk: trip.desk, path: route(layout, from, rack), pause: RACK_PAUSE_MS,
          rack: trip.system, trouble: TROUBLE.has(trip.outcome ?? ''), simulation: trip.simulation }] : [] }),
    ]
    walks.current = startWalks(walks.current, plans, now)
    setWalkTick(tick => tick + 1)
    const walked = new Set(walks.current.map(walk => walk.id))
    const alone = fresh.filter(trip => !walked.has(`trip:${trip.id}`))
    runRacks(alone.filter(trip => !TROUBLE.has(trip.outcome ?? '')).map(trip => trip.system), false, now)
    runRacks(alone.filter(trip => TROUBLE.has(trip.outcome ?? '')).map(trip => trip.system), true, now)
  }, [handoffs, trips]) // eslint-disable-line react-hooks/exhaustive-deps -- a reading's moves, planned once

  // An AI assistant's rack runs its lights once when its latest call changed since the last reading.
  useEffect(() => {
    const calls = new Map(racks.flatMap(rack => rack.kind === 'ai_client' ? [[rack.key, rack.last_call_at] as const] : []))
    const before = lastCalls.current
    lastCalls.current = calls
    if (before) runRacks([...calls].filter(([key, at]) => at && before.has(key) && before.get(key) !== at).map(([key]) => key), false, performance.now())
  }, [racks])

  // Walks and lights that ended leave the room; the next end is waited for.
  useEffect(() => {
    const now = performance.now()
    const ends = [...walks.current.map(walk => walk.started + walkDuration(walk)), ...[...rackRuns.values()].map(run => run.started + RACK_PAUSE_MS)]
    if (ends.length === 0) return
    const timer = window.setTimeout(() => {
      const at = performance.now()
      walks.current = walks.current.filter(walk => walkAt(walk, at) !== null)
      setWalkTick(tick => tick + 1)
      setRackRuns(runs => new Map([...runs].filter(([, run]) => at - run.started < RACK_PAUSE_MS)))
    }, Math.max(16, Math.min(...ends) - now + 1))
    return () => window.clearTimeout(timer)
  }, [walkTick, rackRuns])

  useEffect(() => {
    const g = canvas.current?.getContext('2d')
    if (!g) return
    const still = reducedMotion()
    const states = new Map(racks.map(rack => [rack.key, rack.state]))
    const kinds = new Map(seatedAll.flatMap(s => { const state = agentState(office, s.member)
      return s.member.kind === 'agent' && state ? [[s.member.desk, state === 'problem' ? 'off' : state] as const] : [] }))
    const simulation = message(locale, 'panel.office.room.simulation')
    let frame = 0
    const draw = (now: number) => {
      g.clearRect(0, 0, layout.width, layout.height)
      if (background.current) g.drawImage(background.current, 0, 0)
      const walking = walks.current.flatMap(walk => { const at = walkAt(walk, now); return at ? [{ walk, at }] : [] })
      const away = new Set(walking.map(({ walk }) => walk.desk))
      const lights = (key: string): [number | null, string | undefined] => {
        const visit = walking.find(({ walk, at }) => walk.rack === key && at.phase === 'there')
        if (visit) return [visit.at.there, visit.walk.trouble ? '#f6c84c' : undefined]
        const run = rackRuns.get(key)
        const k = run ? (now - run.started) / RACK_PAUSE_MS : 1
        return run && (still || k < 1) ? [still ? 0.1 : k, run.trouble ? '#f6c84c' : undefined] : [null, undefined]
      }
      // Front to back by where each thing stands, so the walker passes behind a desk and in front of the next.
      const things: [number, () => void][] = layout.racks.map(rack => [rack.box.y + rack.box.height,
        () => drawRack(g, rack, states.get(rack.key) ?? 'missing', ...lights(rack.key))])
      for (const s of seatedAll) {
        const state = agentState(office, s.member)
        const gone = s.member.kind === 'agent' && away.has(s.member.desk)
        const bob = still || state === 'off' || state === 'problem' ? 0 : Math.round(Math.sin(now / 300 + s.seat.x) * 1.5)
        things.push([s.seat.y + 30, () => drawSeat(g, {
          seat: s.seat, sheet: s.member.kind === 'person' ? sheets.get(JSON.stringify(s.member.avatar)) : undefined,
          robot: state === null || gone ? null : state === 'problem' ? 'off' : state, problem: state === 'problem' && !gone,
          away: s.member.kind === 'person' && s.member.you, bob })])
      }
      for (const { walk, at } of walking) {
        things.push([at.y, () => drawWalkingAgent(g, at.x, at.y, { kind: kinds.get(walk.desk) ?? 'rules', facing: at.facing, frame: at.frame,
          folder: Boolean(walk.folder) && at.phase === 'out', trouble: Boolean(walk.trouble) && at.phase === 'back', tag: walk.simulation ? simulation : null })])
      }
      if (walkSheet && walker) things.push([walker.y, () => drawWalker(g, walkSheet, walker.x, walker.y, walker.facing, still ? 0 : walker.step % 8 + 1)])
      for (const [, paint] of things.sort((a, b) => a[0] - b[0])) paint()
      if (!still) frame = requestAnimationFrame(draw)
    }
    draw(performance.now())
    return () => cancelAnimationFrame(frame)
  }, [layout, seatedAll, racks, rackRuns, walkTick, sheets, walkSheet, walker, office, locale])

  function describe(found: ReturnType<typeof nearby>): string {
    if (!found) return ''
    const s = seatedAll.find(item => item.seat === found.seat)
    if (!s) return ''
    return s.member.kind === 'person' && s.member.you ? message(locale, 'panel.office.room.nearOwn')
      : message(locale, 'panel.office.room.nearSeat', { name: s.member.name })
  }

  const isOwn = (s: Seated) => s.member.kind === 'person' && s.member.you
  const seatedBy = (found: ReturnType<typeof nearby>) => found ? seatedAll.find(item => item.seat === found.seat) : undefined

  function openEncounter(s: Seated) {
    setEncounter({ seated: s, returnFocus: document.activeElement instanceof HTMLElement ? document.activeElement : null })
  }

  function closeEncounter() {
    if (encounter) setDismissed(encounter.seated.seat.key)
    setEncounter(null)
  }

  function chooseEncounter(choice: EncounterChoice) {
    if (!encounter) return
    const { member, station } = encounter.seated
    if (choice === 'message') onMessage(member, station)
    else if (choice === 'desk' && member.kind === 'agent') onSelectDesk(member.desk)
    else onSeat(member, station)
  }

  /** Opens what the avatar stands by (a seat); false when it stands by nothing. */
  function act(): boolean {
    if (!me || !walker) return false
    const found = nearby(layout, walker.x, walker.y)
    if (!found) return false
    const s = seatedBy(found)
    if (s && isOwn(s)) onOwnSeat()
    else if (s) openEncounter(s)
    return true
  }

  function stepTowards(facing: Facing) {
    if (!walker) return
    const [dx, dy] = STEP[facing]
    const next = { x: walker.x + dx, y: walker.y + dy }
    const at = walkable(layout, next.x, next.y) ? next : walker
    setWalker({ ...walker, x: at.x, y: at.y, facing, step: walker.step + 1 })
    const found = nearby(layout, at.x, at.y)
    setAnnounce(describe(found))
    // Arriving next to a colleague opens the balloon, unless it was just closed there (D-EN1).
    const s = seatedBy(found)
    if (s?.seat.key !== dismissed) setDismissed(null)
    if (s && !isOwn(s) && s.seat.key !== dismissed) openEncounter(s)
  }

  /** With the balloon open, the controller moves through its choices instead of walking. */
  function chooseWithPad(towards: Facing) {
    const items = [...(balloon.current?.querySelectorAll<HTMLElement>('[role="menuitem"]:not([data-disabled])') ?? [])]
    if (items.length === 0 || (towards !== 'up' && towards !== 'down')) return
    const at = items.indexOf(document.activeElement as HTMLElement)
    items[(at + (towards === 'up' ? -1 : 1) + items.length) % items.length].focus()
  }

  useGamepad(Boolean(me && walker),
    towards => { if (encounter) chooseWithPad(towards); else stepTowards(towards) },
    () => {
      const item = document.activeElement
      if (!encounter) act()
      else if (item instanceof HTMLElement && balloon.current?.contains(item)) item.click()
    },
    () => { if (encounter) closeEncounter() })

  function walk(event: KeyboardEvent<HTMLDivElement>): boolean {
    if (!me || !walker) return false
    if (event.key === 'Enter') {
      if (!act()) return false
      event.preventDefault()
      return true
    }
    const facing = WALK[event.key]
    if (!facing || event.shiftKey) return false
    event.preventDefault()
    stepTowards(facing)
    return true
  }

  // Moving a person (OR3): press on a seat, drag past a few pixels, drop on another station.
  function seatPointerDown(event: React.PointerEvent<HTMLButtonElement>, s: Seated) {
    dropped.current = false
    if (!canMove || s.member.kind !== 'person' || event.button !== 0) return
    press.current = { seated: s, x: event.clientX, y: event.clientY, id: event.pointerId }
  }
  function seatPointerMove(event: React.PointerEvent<HTMLButtonElement>) {
    const start = press.current
    if (!start || start.id !== event.pointerId) return
    if (!dragging && Math.hypot(event.clientX - start.x, event.clientY - start.y) < DRAG_START) return
    event.currentTarget.setPointerCapture?.(event.pointerId)
    const host = event.currentTarget.closest('[data-room]')?.getBoundingClientRect()
    const view = viewRef.current
    const over = host && view ? stationAt(layout, (event.clientX - host.left - view.x) / view.scale, (event.clientY - host.top - view.y) / view.scale)?.key ?? null : null
    setDragging({ seated: start.seated, x: event.clientX - (host?.left ?? 0), y: event.clientY - (host?.top ?? 0), over })
  }
  function seatPointerUp() {
    const was = dragging
    press.current = null
    if (!was) return
    setDragging(null)
    dropped.current = true
    const target = stations.find(station => station.key === was.over)
    if (target && target.key !== was.seated.station.key) onMove(was.seated.member, was.seated.station, target)
  }
  function seatClick(s: Seated) {
    if (dropped.current) { dropped.current = false; return }
    if (isOwn(s)) onSeat(s.member, s.station)
    else openEncounter(s)
  }

  const seatLabel = (s: Seated) => s.member.kind === 'person'
    ? message(locale, 'panel.office.seat.person', { name: s.member.name, station: s.station.title })
    : message(locale, 'panel.office.seat.agent', { name: s.member.name, kind: message(locale, `panel.office.agent.${s.member.agent.kind}`), station: s.station.title })
  const deskOf = (key: string): Desk | undefined => office.desks.find(d => d.key === key)
  const tv = officeNumbers(office)
  const ground = useMemo(() => ({ image: grassTile(), size: GRASS_TILE_SIZE, colour: GRASS }), [])
  const fit = { x: layout.building.x - 16, y: layout.building.y - 16, width: layout.building.width + 32, height: layout.building.height + 40 }
  const nameTag = 'pointer-events-none absolute -translate-x-1/2 -translate-y-full truncate rounded-md bg-navy/80 px-1.5 py-0.5 text-[0.68rem] leading-none font-bold whitespace-nowrap text-surface'

  // Which robots are away and which racks are busy, said on the elements (the canvas itself says nothing).
  const away = walkTick >= 0 ? walks.current.map(walk => walk.desk).join(' ') : ''
  return <div data-room data-walking={away || undefined} className="relative h-full w-full">
    <RoomViewport width={layout.width} height={layout.height} storageKey={`${storageKey}.view`} onKey={walk} controls={controls}
      follow={me ? walker : null} ground={ground} fit={fit} fitPadding={FIT_PADDING}
      label={message(locale, me ? 'panel.office.room.labelWalk' : 'panel.office.room.label')}
      canvas={<canvas ref={canvas} width={layout.width} height={layout.height} className="pixelated block" role="img"
        aria-label={message(locale, 'panel.office.room.picture')} />}
      overlay={(place, view) => { viewRef.current = view; return <>
        <div role="group" aria-label={message(locale, 'panel.office.desks')}>
          {[...signs].map(([key, seat]) => { const desk = deskOf(key); if (!desk) return null; const isSelected = desk.key === selected
            const StateIcon = STATES[desk.state].Icon
            return <button key={key} type="button" aria-pressed={isSelected} onClick={() => onSelectDesk(desk.key)} style={place(seat.x, seat.y + 22)}
              title={message(locale, `panel.office.state.${desk.state}`)}
              className={cn('room-plate absolute z-[1] flex max-w-[6.5rem] -translate-x-1/2 -translate-y-1/2 items-center gap-1 rounded-full border bg-surface/95 px-2 py-0.5 text-[0.66rem] leading-tight shadow-md outline-none transition hover:border-accent focus-visible:ring-2 focus-visible:ring-focus motion-reduce:transition-none',
                isSelected ? 'border-warning ring-2 ring-warning' : 'border-line', handoffs.some(m => m.to === desk.key) && 'is-receiving')}>
              <StateIcon size={12} aria-hidden="true" className={cn('flex-none', STATES[desk.state].text)} />
              <span className="truncate font-extrabold text-navy">{desk.title}</span>
              <span className="sr-only">{message(locale, `panel.office.state.${desk.state}`)}</span>
            </button> })}
        </div>
        <ul aria-label={message(locale, 'panel.office.dataCenter.label')}>
          {layout.racks.map(spot => { const rack = racks.find(r => r.key === spot.key); if (!rack) return null
            const name = rack.kind === 'ai_client' ? rack.label : systemLabel(locale, rack.key as SystemKey)
            const Icon = rack.kind === 'ai_client' ? Bot : RACK_ICONS[rack.key] ?? Bot
            const state = labelOr(locale, `panel.network.state.${rack.state}`, rack.state)
            const busy = rackRuns.has(spot.key) || walks.current.some(walk => walk.rack === spot.key)
            return <li key={spot.key} title={`${name}: ${state}`} data-busy={busy || undefined} style={{ ...place(spot.x, spot.y - 4), maxWidth: Math.max(28, 56 * view.scale) }}
              className="room-plate absolute flex -translate-x-1/2 -translate-y-full items-center gap-0.5 rounded-md border border-line bg-surface/95 px-1 py-0.5 text-[0.6rem] leading-none font-bold text-navy shadow-sm">
              <Icon size={11} aria-hidden="true" className="flex-none text-accent" />
              <span className={cn('truncate', view.scale < NAMES_FROM_SCALE && 'sr-only')}>{name}</span>
              <span className="sr-only">: {state}</span>
            </li> })}
        </ul>
        <span aria-hidden="true" style={{ ...place(layout.kitchen.tv.x, layout.kitchen.tv.y), width: layout.kitchen.tv.width * view.scale,
          height: layout.kitchen.tv.height * view.scale, fontSize: Math.max(6, 11 * view.scale) }}
          className="pointer-events-none absolute flex items-center justify-around font-mono leading-none font-extrabold" data-tv>
          <span className="text-mint">{tv.open}</span><span className={tv.late > 0 ? 'text-[#ff8fa3]' : 'text-mint'}>{tv.late}</span>
          <span className={tv.stalled > 0 ? 'text-[#ffd36b]' : 'text-mint'}>{tv.stalled}</span>
        </span>
        {layout.stations.map(spot => { const station = stations.find(s => s.key === spot.key); if (!station) return null
          return <section key={spot.key} aria-label={station.title}>
            {dragging?.over === spot.key && dragging.seated.station.key !== spot.key && <span aria-hidden="true"
              style={{ ...place(spot.zone.x, spot.zone.y), width: spot.zone.width * view.scale, height: spot.zone.height * view.scale }}
              className="pointer-events-none absolute rounded-control border-4 border-dashed border-accent bg-accent/10" />}
            <h3 style={place(spot.zone.x + 12, spot.zone.y + 16)} className="absolute">
              <button type="button" onClick={() => onStation(station)} title={message(locale, 'panel.office.area.open', { station: station.title })}
                className="rounded-full border border-line bg-surface/95 px-3 py-0.5 text-sm font-extrabold whitespace-nowrap text-navy shadow-sm outline-none transition hover:border-accent hover:text-accent focus-visible:ring-2 focus-visible:ring-focus motion-reduce:transition-none">
                {station.title} <span className="text-xs font-bold text-ink-muted">· {station.members.length}</span>
                <span className="sr-only">{message(locale, 'panel.office.area.openHint')}</span></button></h3>
            {spot.seats.map((seat, index) => { const s: Seated = { seat, member: station.members[index], station }
              const style = place(seat.x - 44, seat.y - 58)
              return <button key={seat.key} type="button" aria-label={seatLabel(s)} title={seatLabel(s)}
                onPointerDown={event => seatPointerDown(event, s)} onPointerMove={seatPointerMove}
                onPointerUp={seatPointerUp} onPointerCancel={() => { press.current = null; setDragging(null) }} onClick={() => seatClick(s)}
                style={{ ...style, width: 88 * view.scale, height: 90 * view.scale }}
                className={cn('group absolute rounded-control outline-none hover:bg-white/20 focus-visible:ring-2 focus-visible:ring-focus',
                  canMove && s.member.kind === 'person' && 'cursor-grab', dragging?.seated.seat.key === seat.key && 'bg-navy/15')}>
                {((isOwn(s) && mail.own) || (s.member.kind === 'agent' && mail.desks.has(s.member.desk))) && <span aria-hidden="true"
                  title={message(locale, 'panel.office.room.mail')} style={{ right: -6 * view.scale, top: 0 }}
                  className="absolute flex size-6 -translate-y-1/2 items-center justify-center rounded-full border-2 border-surface bg-accent text-surface shadow-md">
                  <Mail size={13} /></span>}
                {!(s.member.kind === 'person' && s.member.you) && <span style={{ left: '50%', top: (s.member.kind === 'agent' ? 4 : 12) * view.scale, maxWidth: Math.max(48, 86 * view.scale) }}
                  className={cn(nameTag, view.scale >= NAMES_FROM_SCALE ? 'block' : 'hidden group-hover:block group-focus-visible:block')}>
                  {s.member.kind === 'agent' && <Bot size={10} aria-hidden="true" className="mr-0.5 inline align-[-1px] text-mint" />}{s.member.name}</span>}
              </button> })}
          </section> })}
        {encounter && <EncounterMenu member={encounter.seated.member} state={agentState(office, encounter.seated.member)}
          anchor={place(encounter.seated.seat.x, encounter.seated.seat.y - 58)} menuRef={balloon} returnFocus={encounter.returnFocus}
          onChoose={chooseEncounter} onClose={closeEncounter} />}
        {me && walker && view.scale >= NAMES_FROM_SCALE && <span aria-hidden="true" style={place(walker.x, walker.y - 48)} className={nameTag}>{me.name}</span>}
        {dragging && <span aria-hidden="true" style={{ left: dragging.x, top: dragging.y }}
          className="pointer-events-none absolute z-20 -translate-x-1/2 -translate-y-full rounded-full bg-navy px-3 py-1 text-xs font-bold text-surface shadow-lg">
          {dragging.seated.member.name}</span>}
      </> }} />
    <p aria-live="polite" className="sr-only">{announce}</p>
  </div>
}
