import { describe, expect, it } from 'vitest'
import { CAP, nearby, roomLayout, stationAt, TILE, walkable } from './roomLayout'

const layout = roomLayout(['recepcao', 'cadastro'], [
  { key: 'controladoria', seats: ['person:1', 'agent:recepcao', 'agent:arquivo', 'agent:controladoria', 'person:2'] },
  { key: 'redacao', seats: ['agent:assistencia'] },
  { key: 'aprovacao', seats: [] },
])

describe('room layout', () => {
  it('seats every member of a station inside its zone, four to a row, and grows the room with them', () => {
    const [controladoria, redacao, aprovacao] = layout.stations
    expect(controladoria.seats.map(seat => seat.key)).toEqual(['person:1', 'agent:recepcao', 'agent:arquivo', 'agent:controladoria', 'person:2'])
    expect(new Set(controladoria.seats.map(seat => seat.y)).size).toBe(2)
    for (const seat of controladoria.seats) expect(stationAt(layout, seat.x, seat.y)?.key).toBe('controladoria')
    expect(stationAt(layout, redacao.seats[0].x, redacao.seats[0].y)?.key).toBe('redacao')
    expect(aprovacao.zone.y).toBeGreaterThan(controladoria.zone.y)
    expect(layout.height).toBeGreaterThan(aprovacao.zone.y + aprovacao.zone.height)
  })

  it('lets the avatar walk the floor but not through desks or the wall, and says what is next to it', () => {
    const seat = layout.stations[0].seats[0]
    expect(walkable(layout, seat.x, seat.y)).toBe(false)
    expect(walkable(layout, seat.x, seat.y + 40)).toBe(true)
    expect(walkable(layout, layout.door.x, TILE)).toBe(false)
    expect(nearby(layout, seat.x, seat.y + 40)).toEqual({ seat })
    const mat = layout.mats[1]
    expect(nearby(layout, mat.x, mat.y + mat.box.height / 2 + TILE)).toEqual({ mat })
    expect(nearby(layout, layout.door.x, layout.door.y)).toBeNull()
  })

  it('reaches every seat and counter on foot from the entrance, through the aisle and the doors, never through a wall', () => {
    const reached: [number, number][] = []
    const seen = new Set<string>()
    const queue: [number, number][] = [[layout.door.x, layout.door.y]]
    while (queue.length) {
      const [x, y] = queue.shift() as [number, number]
      if (seen.has(`${x},${y}`) || !walkable(layout, x, y)) continue
      seen.add(`${x},${y}`)
      reached.push([x, y])
      queue.push([x + TILE, y], [x - TILE, y], [x, y + TILE], [x, y - TILE])
    }
    const next = reached.map(([x, y]) => nearby(layout, x, y))
    for (const station of layout.stations) {
      for (const seat of station.seats) expect(next.some(found => found !== null && 'seat' in found && found.seat.key === seat.key)).toBe(true)
      expect(walkable(layout, station.floor.x + 40, station.zone.y + CAP + 4)).toBe(false)  // the north wall's front
    }
    for (const mat of layout.mats) expect(next.some(found => found !== null && 'mat' in found && found.mat.key === mat.key)).toBe(true)
  })
})
