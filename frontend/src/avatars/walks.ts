// The agents' walks in the office room (roadmap DC2 and DC3): where a robot is on its way at a given moment, and
// which walks may start. Pure, in the room's pixels and milliseconds; `PixelRoom` draws them.
import type { Point } from './roomLayout'
import type { Facing } from './sprites'

/** About 64 px a second: a calm walk across the building in a few seconds. */
export const WALK_SPEED = 64 / 1000
/** How long a robot stays at a colleague's desk with a folder, and at a rack while its lights run. */
export const HANDOFF_PAUSE_MS = 600
export const RACK_PAUSE_MS = 1000
/** At most this many robots away from their seats at once (D-DC7). */
export const MAX_AWAY = 4
/** How long one walking frame lasts. */
const FRAME_MS = 140

/** One walk: the desk whose robot walks, the way there (it comes back the same way), and what it carries out. */
export type Walk = {
  id: string; desk: string; path: Point[]; pause: number; started: number
  /** A hand-off: the folder it carries to the next desk. */
  folder?: boolean
  /** A trip: the rack it walks to, and whether the step went wrong (amber lights, the trouble mark on the way back). */
  rack?: string; trouble?: boolean; simulation?: boolean
}
export type WalkPlan = Omit<Walk, 'started'>
export type Phase = 'out' | 'there' | 'back'
export type WalkPosition = Point & { facing: Facing; frame: number; phase: Phase; there: number }

function length(path: Point[]): number {
  let total = 0
  for (let i = 1; i < path.length; i += 1) total += Math.abs(path[i].x - path[i - 1].x) + Math.abs(path[i].y - path[i - 1].y)
  return total
}

/** How long a walk takes, there and back, with its pause. */
export const walkDuration = (walk: Pick<Walk, 'path' | 'pause'>) => (2 * length(walk.path)) / WALK_SPEED + walk.pause

function facingOf(a: Point, b: Point): Facing {
  if (b.x !== a.x) return b.x > a.x ? 'right' : 'left'
  return b.y < a.y ? 'up' : 'down'
}

/** The point `distance` pixels along `path`, and which way it faces there. */
function along(path: Point[], distance: number): Point & { facing: Facing } {
  let left = distance
  for (let i = 1; i < path.length; i += 1) {
    const a = path[i - 1]
    const b = path[i]
    const span = Math.abs(b.x - a.x) + Math.abs(b.y - a.y)
    if (left <= span && span > 0) {
      const k = left / span
      return { x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k, facing: facingOf(a, b) }
    }
    left -= span
  }
  const end = path[path.length - 1]
  return { ...end, facing: path.length > 1 ? facingOf(path[path.length - 2], end) : 'down' }
}

/** Where a walk is at `now`: on its way out, standing there (`there`, 0 to 1 of its pause), or on its way back;
 * null before it starts and once it is back at its seat. */
export function walkAt(walk: Walk, now: number): WalkPosition | null {
  const elapsed = now - walk.started
  const way = length(walk.path) / WALK_SPEED
  if (elapsed < 0 || elapsed >= 2 * way + walk.pause) return null
  const frame = Math.floor(elapsed / FRAME_MS)
  if (elapsed < way) return { ...along(walk.path, elapsed * WALK_SPEED), frame, phase: 'out', there: 0 }
  if (elapsed < way + walk.pause) {
    const end = along(walk.path, length(walk.path))
    return { ...end, facing: 'up', frame: 0, phase: 'there', there: (elapsed - way) / walk.pause }
  }
  const back = [...walk.path].reverse()
  return { ...along(back, (elapsed - way - walk.pause) * WALK_SPEED), frame, phase: 'back', there: 1 }
}

/** The walks after starting `wanted` at `now`: a robot already away does not start another, and no more than
 * `MAX_AWAY` are away at once. The ones that cannot start are left out; their sign or rack only lights up. */
export function startWalks(active: Walk[], wanted: WalkPlan[], now: number): Walk[] {
  const walks = active.filter(walk => walkAt(walk, now) !== null)
  for (const plan of wanted) {
    if (walks.length >= MAX_AWAY || walks.some(walk => walk.desk === plan.desk)) continue
    walks.push({ ...plan, started: now })
  }
  return walks
}
