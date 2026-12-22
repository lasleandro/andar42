import { describe, expect, it } from 'vitest'
import { HANDOFF_PAUSE_MS, MAX_AWAY, startWalks, walkAt, walkDuration, WALK_SPEED, type WalkPlan } from './walks'

const PATH = [{ x: 0, y: 0 }, { x: 64, y: 0 }, { x: 64, y: 64 }]
const plan = (desk: string): WalkPlan => ({ id: desk, desk, path: PATH, pause: HANDOFF_PAUSE_MS, folder: true })

describe('walks', () => {
  it('goes out along its path facing its way, stands there, comes back, and ends at its seat', () => {
    const [walk] = startWalks([], [plan('recepcao')], 1000)
    const way = 128 / WALK_SPEED
    expect(walkAt(walk, 1000 + 500)).toMatchObject({ x: 32, y: 0, facing: 'right', phase: 'out' })
    expect(walkAt(walk, 1000 + 1500)).toMatchObject({ x: 64, y: 32, facing: 'down', phase: 'out' })
    expect(walkAt(walk, 1000 + way + HANDOFF_PAUSE_MS / 2)).toMatchObject({ x: 64, y: 64, phase: 'there', there: 0.5 })
    expect(walkAt(walk, 1000 + way + HANDOFF_PAUSE_MS + 500)).toMatchObject({ x: 64, y: 32, facing: 'up', phase: 'back' })
    expect(walkDuration(walk)).toBe(2 * way + HANDOFF_PAUSE_MS)
    expect(walkAt(walk, 1000 + walkDuration(walk))).toBeNull()
    expect(walkAt(walk, 999)).toBeNull()
  })

  it('starts one walk per robot, at most four away at once, and frees a robot once it is back', () => {
    const first = startWalks([], [plan('a'), plan('a'), plan('b'), plan('c'), plan('d'), plan('e')], 0)
    expect(first.map(walk => walk.desk)).toEqual(['a', 'b', 'c', 'd'])
    expect(first).toHaveLength(MAX_AWAY)
    const later = startWalks(first, [plan('e')], walkDuration(first[0]) + 1)
    expect(later.map(walk => walk.desk)).toEqual(['e'])
  })
})
