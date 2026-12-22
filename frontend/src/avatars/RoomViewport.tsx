import { useCallback, useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type KeyboardEvent, type ReactNode } from 'react'
import { Maximize, Minus, Plus } from 'lucide-react'
import { Button } from '../components/ui/button'
import { useLocale } from '../localeContext'
import { message } from '../messages'

// The office room's viewport (roadmap OR0), like a map: the room is drawn once at its own size and shown through a pan
// and a zoom, so moving around never redraws it, over a ground that goes on in every direction. Zoom goes in whole
// steps (1x, 2x, 3x) to keep the pixel art sharp, plus "fit", which shows the whole building. The view is kept per
// project in this browser.

export type View = { x: number; y: number; scale: number }
/** Where a point of the room is on the screen, as a style for an element laid over it. */
export type Place = (x: number, y: number) => CSSProperties

const STEPS = [1, 2, 3]
const PAN_STEP = 48
const MIN_SCALE = 0.25
const FOLLOW_MARGIN = 120
/** How fast the wheel zooms, per pixel it scrolls: a mouse notch (about 100) is about 16%; a pinch counts more. */
const WHEEL_ZOOM = 0.0015
const WHEEL_PINCH = 0.01
/** How much of the room stays on the screen however far the person pans. */
const KEEP_VISIBLE = 160

type Box = { x: number; y: number; width: number; height: number }
type Padding = { top: number; right: number; bottom: number; left: number }
const NO_PADDING: Padding = { top: 0, right: 0, bottom: 0, left: 0 }

function stored(key: string): View | null {
  try {
    const view = JSON.parse(window.localStorage.getItem(key) ?? 'null') as View | null
    return view && [view.x, view.y, view.scale].every(Number.isFinite) && view.scale >= MIN_SCALE ? view : null
  } catch {
    return null
  }
}

/** The view that shows `fit` (a part of the room) whole in the screen `box`, beside what `padding` covers. */
function fitted(fit: Box, box: { width: number; height: number }, padding: Padding): View {
  const free = { width: Math.max(1, box.width - padding.left - padding.right), height: Math.max(1, box.height - padding.top - padding.bottom) }
  const scale = Math.max(MIN_SCALE, Math.min(free.width / fit.width, free.height / fit.height))
  return { scale, x: padding.left + (free.width - fit.width * scale) / 2 - fit.x * scale, y: padding.top + (free.height - fit.height * scale) / 2 - fit.y * scale }
}

/** The view moved back just enough to keep part of the room on the screen. */
export function clamped(view: View, width: number, height: number, box: { width: number; height: number }): View {
  const keep = (offset: number, size: number, screen: number) =>
    Math.min(screen - Math.min(KEEP_VISIBLE, screen / 2), Math.max(Math.min(KEEP_VISIBLE, screen / 2) - size, offset))
  return { ...view, x: keep(view.x, width * view.scale, box.width), y: keep(view.y, height * view.scale, box.height) }
}

/** The view zoomed to `scale`, keeping the room's point under (`px`, `py`) of the screen where it is. */
export function zoomed(view: View, scale: number, px: number, py: number): View {
  const k = scale / view.scale
  return { scale, x: px - (px - view.x) * k, y: py - (py - view.y) * k }
}

const nextStep = (scale: number, up: boolean) => up
  ? STEPS.find(step => step > scale + 0.01) ?? STEPS[STEPS.length - 1]
  : [...STEPS].reverse().find(step => step < scale - 0.01) ?? null

export default function RoomViewport({ width, height, storageKey, label, canvas, overlay, onKey, controls, follow, ground, fit: fitBox,
  fitPadding = NO_PADDING }: {
  width: number; height: number; storageKey: string; label: string
  /** The ground under and around the room: a tile repeated as far as the person pans, and its colour. */
  ground?: { image: string; size: number; colour: string }
  /** The part of the room "fit" shows (the whole room by default), and what the floating controls cover. */
  fit?: Box
  fitPadding?: Padding
  canvas: ReactNode
  overlay: (place: Place, view: View) => ReactNode
  /** Keys the room uses itself (the walk); answers true when it used the key. */
  onKey?: (event: KeyboardEvent<HTMLDivElement>) => boolean
  controls?: ReactNode
  /** A point of the room to keep on the screen (the walking avatar). */
  follow?: { x: number; y: number } | null
}) {
  const { locale } = useLocale()
  const box = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState<{ width: number; height: number } | null>(null)
  const [view, setView] = useState<View | null>(null)
  const drag = useRef<{ id: number; x: number; y: number } | null>(null)
  const pointers = useRef(new Map<number, { x: number; y: number }>())
  const pinch = useRef<number | null>(null)
  const area = fitBox ?? { x: 0, y: 0, width, height }
  const fitView = (box: { width: number; height: number }) => fitted(area, box, fitPadding)

  useLayoutEffect(() => {
    const element = box.current
    if (!element) return
    const measure = () => setSize({ width: element.clientWidth || window.innerWidth, height: element.clientHeight || window.innerHeight })
    measure()
    if (typeof ResizeObserver === 'undefined') {
      window.addEventListener('resize', measure)
      return () => window.removeEventListener('resize', measure)
    }
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  // The first view: the one kept for this project, else the whole room. Until the person moves it, the view keeps
  // fitting the room as the room (its stations arriving) or the screen changes size, and it is not kept.
  const auto = useRef(true)
  useEffect(() => {
    if (!size) return
    setView(current => {
      if (current && !auto.current) return current
      const kept = current ? null : stored(storageKey)
      if (kept) auto.current = false
      return kept ?? fitView(size)
    })
  }, [size, storageKey, width, height, area.x, area.y, area.width, area.height])
  useEffect(() => { if (view && !auto.current) window.localStorage.setItem(storageKey, JSON.stringify(view)) }, [view, storageKey])

  const bounds = useRef({ width, height, size })
  bounds.current = { width, height, size }
  const change = useCallback((next: (current: View) => View) => setView(current => {
    if (!current) return current
    const { width: w, height: h, size: screen } = bounds.current
    return screen ? clamped(next(current), w, h, screen) : next(current)
  }), [])
  /** A change the person makes: from then on the view is theirs, and kept. */
  const move = useCallback((next: (current: View) => View) => { auto.current = false; change(next) }, [change])

  // The walking avatar stays on the screen: the view moves just enough when it nears an edge.
  const followX = follow?.x
  const followY = follow?.y
  useEffect(() => {
    if (followX === undefined || followY === undefined || !size) return
    change(v => {
      const sx = v.x + followX * v.scale
      const sy = v.y + followY * v.scale
      const margin = Math.min(FOLLOW_MARGIN, size.width / 4, size.height / 4)
      const dx = sx < margin ? margin - sx : sx > size.width - margin ? size.width - margin - sx : 0
      const dy = sy < margin ? margin - sy : sy > size.height - margin ? size.height - margin - sy : 0
      return dx || dy ? { ...v, x: v.x + dx, y: v.y + dy } : v
    })
  }, [followX, followY, size, change])
  const centre = () => ({ x: (size?.width ?? 0) / 2, y: (size?.height ?? 0) / 2 })
  const zoomIn = () => move(v => zoomed(v, nextStep(v.scale, true) ?? v.scale, centre().x, centre().y))
  const zoomOut = () => move(v => { const step = nextStep(v.scale, false); return step ? zoomed(v, step, centre().x, centre().y) : v })
  const fit = () => {
    if (!size) return
    auto.current = true
    window.localStorage.removeItem(storageKey)
    setView(fitView(size))
  }

  // The wheel zooms at the pointer, as on a map, smoothly (a trackpad's pinch arrives as the wheel with Ctrl, in
  // smaller steps, so it counts more). Panning is the drag, the arrows, or Shift with the wheel.
  useEffect(() => {
    const element = box.current
    if (!element) return
    const wheel = (event: WheelEvent) => {
      event.preventDefault()
      const lines = event.deltaMode === WheelEvent.DOM_DELTA_LINE ? 16 : event.deltaMode === WheelEvent.DOM_DELTA_PAGE ? 400 : 1
      if (event.shiftKey) {
        move(v => ({ ...v, x: v.x - (event.deltaX || event.deltaY) * lines, y: v.y }))
        return
      }
      const rect = element.getBoundingClientRect()
      const factor = Math.exp(-event.deltaY * lines * (event.ctrlKey ? WHEEL_PINCH : WHEEL_ZOOM))
      move(v => zoomed(v, Math.min(STEPS[STEPS.length - 1], Math.max(MIN_SCALE, v.scale * factor)),
        event.clientX - rect.left, event.clientY - rect.top))
    }
    element.addEventListener('wheel', wheel, { passive: false })
    return () => element.removeEventListener('wheel', wheel)
  }, [move])

  function pointerDown(event: React.PointerEvent<HTMLDivElement>) {
    // Only the floor drags: the plates and seats over it keep their clicks.
    if ((event.target as HTMLElement).closest('button, a, [role="dialog"]')) return
    if (event.button !== 0 && event.button !== 2) return
    pointers.current.set(event.pointerId, { x: event.clientX, y: event.clientY })
    drag.current = { id: event.pointerId, x: event.clientX, y: event.clientY }
    event.currentTarget.setPointerCapture?.(event.pointerId)
  }

  function pointerMove(event: React.PointerEvent<HTMLDivElement>) {
    if (!pointers.current.has(event.pointerId)) return
    pointers.current.set(event.pointerId, { x: event.clientX, y: event.clientY })
    if (pointers.current.size === 2) {
      const [a, b] = [...pointers.current.values()]
      const distance = Math.hypot(a.x - b.x, a.y - b.y)
      const rect = event.currentTarget.getBoundingClientRect()
      if (pinch.current) {
        const ratio = distance / pinch.current
        move(v => zoomed(v, Math.min(STEPS[STEPS.length - 1], Math.max(MIN_SCALE, v.scale * ratio)),
          (a.x + b.x) / 2 - rect.left, (a.y + b.y) / 2 - rect.top))
      }
      pinch.current = distance
      return
    }
    const from = drag.current
    if (!from || from.id !== event.pointerId) return
    move(v => ({ ...v, x: v.x + event.clientX - from.x, y: v.y + event.clientY - from.y }))
    drag.current = { id: event.pointerId, x: event.clientX, y: event.clientY }
  }

  function pointerUp(event: React.PointerEvent<HTMLDivElement>) {
    pointers.current.delete(event.pointerId)
    if (pointers.current.size < 2) pinch.current = null
    if (drag.current?.id === event.pointerId) drag.current = null
  }

  function keyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.target !== event.currentTarget) return
    if (onKey?.(event)) return
    const pan: Record<string, [number, number]> = { ArrowLeft: [PAN_STEP, 0], ArrowRight: [-PAN_STEP, 0], ArrowUp: [0, PAN_STEP], ArrowDown: [0, -PAN_STEP] }
    if (pan[event.key]) {
      event.preventDefault()
      const [dx, dy] = pan[event.key]
      move(v => ({ ...v, x: v.x + dx, y: v.y + dy }))
    } else if (event.key === '+' || event.key === '=') zoomIn()
    else if (event.key === '-') zoomOut()
    else if (event.key === '0') fit()
  }

  const place: Place = (x, y) => view ? { left: view.x + x * view.scale, top: view.y + y * view.scale } : { display: 'none' }

  const groundStyle: CSSProperties = ground && view ? {
    backgroundColor: ground.colour, backgroundImage: ground.image ? `url(${ground.image})` : undefined, imageRendering: 'pixelated',
    backgroundSize: `${ground.size * view.scale}px`, backgroundPosition: `${view.x}px ${view.y}px`,
  } : {}
  return <div className="relative h-full w-full overflow-hidden bg-[#9ad57e]" style={groundStyle}>
    <div ref={box} tabIndex={0} role="group" aria-label={label} aria-roledescription={message(locale, 'panel.office.room.role')}
      onPointerDown={pointerDown} onPointerMove={pointerMove} onPointerUp={pointerUp} onPointerCancel={pointerUp}
      onContextMenu={event => event.preventDefault()} onKeyDown={keyDown}
      className="absolute inset-0 cursor-grab touch-none outline-none focus-visible:ring-4 focus-visible:ring-inset focus-visible:ring-focus/40 active:cursor-grabbing">
      {view && <div className="pointer-events-none absolute top-0 left-0 origin-top-left"
        style={{ width, height, transform: `translate(${view.x}px, ${view.y}px) scale(${view.scale})` }}>{canvas}</div>}
      {view && overlay(place, view)}
    </div>
    <div className="absolute bottom-4 left-4 z-10 flex gap-1 rounded-panel border border-line bg-surface/95 p-1 shadow-md">
      <Button variant="ghost" size="icon" onClick={zoomIn} aria-label={message(locale, 'panel.office.zoom.in')} title={message(locale, 'panel.office.zoom.in')}>
        <Plus size={16} aria-hidden="true" /></Button>
      <Button variant="ghost" size="icon" onClick={zoomOut} aria-label={message(locale, 'panel.office.zoom.out')} title={message(locale, 'panel.office.zoom.out')}>
        <Minus size={16} aria-hidden="true" /></Button>
      <Button variant="ghost" size="icon" onClick={fit} aria-label={message(locale, 'panel.office.zoom.fit')} title={message(locale, 'panel.office.zoom.fit')}>
        <Maximize size={16} aria-hidden="true" /></Button>
    </div>
    {controls}
  </div>
}
