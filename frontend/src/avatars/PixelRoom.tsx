import { useEffect, useMemo, useRef, useState } from 'react'
import { cn } from '../lib/utils'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { Desk, Office, TeamDesk, TeamPerson } from '../services/panel'
import { drawFrame, drawRobot, sheet, SIT_COLUMN, type Avatar, type RobotKind } from './sprites'

// The office as a pixel room (FC6b step 8): each desk with the person who holds it and the desk's robot. The canvas
// is decoration; the plates over it are the desks' buttons, so the room works with a keyboard and a screen reader.
const STEP_X = 176
const STEP_Y = 150
const FIRST = { x: 96, y: 128 }
const HANDOFF_MS = 1800

type Station = { desk: Desk; person: TeamPerson | null; robot: RobotKind; x: number; y: number }
type Move = { from: string; to: string }

const rect = (g: CanvasRenderingContext2D, colour: string, x: number, y: number, w: number, h: number) => {
  g.fillStyle = colour
  g.fillRect(x, y, w, h)
}

function reducedMotion(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

function drawPlant(g: CanvasRenderingContext2D, x: number, y: number) {
  rect(g, '#2e8b77', x + 2, y - 14, 6, 8); rect(g, '#3fa38a', x - 2, y - 10, 6, 6); rect(g, '#3fa38a', x + 8, y - 12, 6, 6)
  rect(g, '#7fc1ad', x + 4, y - 18, 4, 6); rect(g, '#c2703d', x, y - 6, 12, 10); rect(g, '#9a5a06', x, y - 6, 12, 2)
}

function drawRoom(g: CanvasRenderingContext2D, width: number, height: number, rows: number) {
  for (let y = 56; y < height; y += 8) {
    rect(g, (y / 8) % 2 ? '#f6ead2' : '#f2e3c6', 0, y, width, 8)
    for (let x = ((y / 8) % 3) * 22; x < width; x += 66) rect(g, '#e3cfa8', x, y, 1, 8)
  }
  rect(g, '#cfe3dc', 0, 0, width, 48); rect(g, '#b6d8cc', 0, 40, width, 8); rect(g, '#196758', 0, 48, width, 6)
  rect(g, '#124f43', 0, 54, width, 2)
  for (const x of [40, 150, width - 200, width - 144]) {
    rect(g, '#1d3a4f', x, 8, 44, 28); rect(g, '#dbe9fc', x + 2, 10, 40, 24); rect(g, '#f4f9ff', x + 4, 12, 12, 8)
    rect(g, '#1d3a4f', x + 21, 10, 2, 24)
  }
  rect(g, '#7a5236', width - 58, 4, 46, 50)
  for (const y of [10, 26, 42]) rect(g, '#5a3b26', width - 56, y, 42, 2)
  ;['#2e8b77', '#6b4fbb', '#d98c2b', '#2c6aa8', '#c0566b', '#ffd36b'].forEach((c, i) => {
    rect(g, c, width - 54 + i * 6, 12, 5, 13); rect(g, c, width - 52 + ((i + 3) % 6) * 6, 28, 5, 13)
  })
  rect(g, '#1d3a4f', 114, 10, 18, 18); rect(g, '#fff', 116, 12, 14, 14); rect(g, '#1d3a4f', 122, 14, 2, 6)
  rect(g, '#1d3a4f', 122, 19, 5, 2)
  rect(g, '#cfe7f3', 10, 26, 16, 18); rect(g, '#9bc6dc', 10, 44, 16, 4); rect(g, '#dbe5e2', 12, 48, 12, 22)
  for (let row = 0; row < rows - 1; row++) {
    const y = FIRST.y + row * STEP_Y + 74
    rect(g, '#b6d8cc', 30, y, width - 60, 24); rect(g, '#9ccbbb', 30, y, width - 60, 2); rect(g, '#9ccbbb', 30, y + 22, width - 60, 2)
  }
  drawPlant(g, 8, height - 14); drawPlant(g, width - 20, height - 14); drawPlant(g, width - 20, FIRST.y + 42)
}

function drawStation(g: CanvasRenderingContext2D, st: Station, seated: HTMLCanvasElement | undefined, bob: number) {
  const { x, y } = st
  rect(g, '#2e8b77', x - 13, y - 38, 26, 30); rect(g, '#246f5f', x - 13, y - 38, 26, 3)
  if (seated) drawFrame(g, seated, 'down', SIT_COLUMN, x - 32, y - 52)
  rect(g, '#d7b07c', x - 40, y - 6, 80, 8); rect(g, '#ecc996', x - 40, y - 6, 80, 2)
  rect(g, '#fffdf8', x - 40, y + 2, 80, 20); rect(g, '#cfe3dc', x - 40, y + 2, 80, 3); rect(g, '#b6d8cc', x - 40, y + 20, 80, 2)
  rect(g, '#1d3a4f', x - 36, y - 22, 20, 15); rect(g, st.robot === 'off' ? '#5d6870' : '#9fe3cf', x - 34, y - 20, 16, 10)
  rect(g, '#8d9aa3', x - 28, y - 7, 4, 2)
  const pile = Math.min(st.desk.tasks, 4)
  for (let sheetIndex = 0; sheetIndex < pile; sheetIndex++) rect(g, sheetIndex % 2 ? '#f2e3c6' : '#fff', x + 18, y - 10 - sheetIndex * 3, 14, 3)
  rect(g, 'rgba(29,58,79,.18)', x + 47, y + 16, 18, 3)
  drawRobot(g, st.robot, x + 44, y - 16 + bob, 2)
  if (st.desk.state === 'failure') {
    rect(g, '#c0392b', x + 62, y - 30, 8, 10); rect(g, '#fff', x + 65, y - 28, 2, 4); rect(g, '#fff', x + 65, y - 23, 2, 2)
  }
}

function drawFolder(g: CanvasRenderingContext2D, a: Station, b: Station, k: number) {
  const e = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2
  const x = a.x + (b.x - a.x) * e + 24
  const y = a.y + (b.y - a.y) * e - 14 - Math.sin(Math.PI * k) * 26
  rect(g, '#1d3a4f', x - 1, y - 1, 14, 11); rect(g, '#f2b25c', x, y, 12, 9); rect(g, '#ffd36b', x, y, 5, 2); rect(g, '#fff', x + 3, y + 3, 7, 1)
}

/** Who sits at a desk: the person who works fewest desks (the desk's own specialist rather than someone who covers
 * them all), and the viewer among equals. */
function seatedPerson(desk: TeamDesk | undefined, desksOf: Map<number, number>): TeamPerson | null {
  if (!desk || desk.people.length === 0) return null
  const rank = (person: TeamPerson) => (desksOf.get(person.user_id) ?? 0) * 2 - (person.you ? 1 : 0)
  return [...desk.people].sort((a, b) => rank(a) - rank(b))[0]
}

/** The desks of the office as a pixel room, with their plates as buttons. */
export default function PixelRoom({ office, team, selected, handoffs, onSelect }: {
  office: Office; team: TeamDesk[]; selected: string | null; handoffs: Move[]; onSelect: (key: string) => void
}) {
  const { locale } = useLocale()
  const canvas = useRef<HTMLCanvasElement>(null)
  const [sheets, setSheets] = useState<Map<string, HTMLCanvasElement>>(new Map())
  const columns = Math.max(1, office.columns)
  const rows = Math.max(1, Math.ceil(office.desks.length / columns))
  const width = STEP_X * columns + 16
  const height = FIRST.y + (rows - 1) * STEP_Y + 84

  const stations = useMemo<Station[]>(() => {
    const desksOf = new Map<number, number>()
    for (const person of team.flatMap(t => t.people)) desksOf.set(person.user_id, (desksOf.get(person.user_id) ?? 0) + 1)
    return office.desks.map((desk, i) => {
      const seats = team.find(t => t.key === desk.key)
      const suspended = office.stalled.some(run => run.desk === desk.key && run.status === 'suspended')
      const kind = desk.agent?.kind ?? seats?.agent?.kind ?? 'rules'
      return { desk, person: seatedPerson(seats, desksOf), robot: suspended ? 'off' : kind,
        x: FIRST.x + (i % columns) * STEP_X, y: FIRST.y + Math.floor(i / columns) * STEP_Y }
    })
  }, [office, team, columns])

  const avatarKeys = useMemo(() => [...new Set(stations.flatMap(st => st.person ? [JSON.stringify(st.person.avatar)] : []))],
    [stations])
  useEffect(() => {
    let active = true
    Promise.all(avatarKeys.map(key => sheet(JSON.parse(key) as Avatar, 'sit').then(c => [key, c] as const, () => null)))
      .then(found => { if (active) setSheets(new Map(found.filter((f): f is readonly [string, HTMLCanvasElement] => f !== null))) })
    return () => { active = false }
  }, [avatarKeys])

  const move = handoffs[0] ?? null
  useEffect(() => {
    const g = canvas.current?.getContext('2d')
    if (!g) return
    const still = reducedMotion()
    const started = performance.now()
    const from = move && stations.find(st => st.desk.key === move.from)
    const to = move && stations.find(st => st.desk.key === move.to)
    let frame = 0
    const draw = (now: number) => {
      g.clearRect(0, 0, width, height)
      drawRoom(g, width, height, rows)
      for (const st of stations) {
        const bob = still || st.robot === 'off' ? 0 : Math.round(Math.sin(now / 300 + st.x) * 1.5)
        drawStation(g, st, st.person ? sheets.get(JSON.stringify(st.person.avatar)) : undefined, bob)
      }
      const k = (now - started) / HANDOFF_MS
      if (!still && from && to && k < 1) drawFolder(g, from, to, k)
      if (!still) frame = requestAnimationFrame(draw)
    }
    draw(started)
    return () => cancelAnimationFrame(frame)
  }, [stations, sheets, move, width, height, rows])

  const at = (x: number, y: number) => ({ left: `${(x / width) * 100}%`, top: `${(y / height) * 100}%` })
  return <div className="relative overflow-hidden rounded-panel border border-line bg-[#f2e3c6] shadow-sm">
    <canvas ref={canvas} width={width} height={height} className="pixelated block h-auto w-full" role="img"
      aria-label={message(locale, 'panel.office.room.label')} />
    <div role="group" aria-label={message(locale, 'panel.office.desks')}>
      {stations.map(st => {
        const isSelected = st.desk.key === selected
        return <button key={st.desk.key} type="button" aria-pressed={isSelected} onClick={() => onSelect(st.desk.key)}
          style={at(st.x, st.y + 24)}
          className={cn('room-plate absolute flex max-w-[30%] -translate-x-1/2 flex-col items-center rounded-control border bg-surface/95 px-2 py-1 text-center leading-tight shadow-sm outline-none transition hover:border-accent focus-visible:ring-2 focus-visible:ring-focus motion-reduce:transition-none',
            isSelected ? 'border-warning ring-2 ring-warning' : 'border-line',
            handoffs.some(m => m.to === st.desk.key) && 'is-receiving')}>
          <span className="text-xs font-extrabold text-navy sm:text-sm">{st.desk.title}</span>
          <span className={cn('text-[0.7rem] font-bold', st.desk.state === 'failure' ? 'text-danger' : st.desk.state === 'free' ? 'text-success' : 'text-warning')}>
            {message(locale, `panel.office.state.${st.desk.state}`)}</span>
          <span className="text-[0.7rem] text-ink-muted">
            {message(locale, 'panel.office.tasks', { count: st.desk.tasks })}
            {st.desk.late > 0 && <> · <span className="text-danger">{message(locale, 'panel.office.late', { count: st.desk.late })}</span></>}
            {st.desk.stalled > 0 && <> · <span className="text-danger">{message(locale, 'panel.office.stalled', { count: st.desk.stalled })}</span></>}
          </span>
        </button>
      })}
    </div>
  </div>
}
