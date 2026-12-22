import { describe, expect, it } from 'vitest'
import { CAP, nearby, roomLayout, route, stationAt, TILE, walkable, type Point, type RoomLayout } from './roomLayout'

const STATIONS = [
  { key: 'controladoria', seats: ['person:1', 'agent:recepcao', 'agent:arquivo', 'agent:controladoria', 'person:2'] },
  { key: 'redacao', seats: ['agent:assistencia'] },
  { key: 'aprovacao', seats: [] },
]
const layout = roomLayout(['gmail', 'drive', 'sheets', 'model', 'claude-ai'], STATIONS)

/** Every spot the avatar can reach on foot from the entrance, a tile at a time. */
function reachable(room: RoomLayout): [number, number][] {
  const reached: [number, number][] = []
  const seen = new Set<string>()
  const queue: [number, number][] = [[room.door.x, room.door.y]]
  while (queue.length) {
    const [x, y] = queue.shift() as [number, number]
    if (seen.has(`${x},${y}`) || !walkable(room, x, y)) continue
    seen.add(`${x},${y}`)
    reached.push([x, y])
    queue.push([x + TILE, y], [x - TILE, y], [x, y + TILE], [x, y - TILE])
  }
  return reached
}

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
    expect(nearby(layout, layout.door.x, layout.door.y)).toBeNull()
    const rack = layout.racks[0]
    expect(walkable(layout, rack.x, rack.box.y + rack.box.height / 2)).toBe(false)
    const table = layout.kitchen.table
    expect(walkable(layout, table.x + table.width / 2, table.y + table.height / 2)).toBe(false)
  })

  it('reaches every seat, every rack and the kitchen table on foot from the entrance, never through a wall', () => {
    const reached = reachable(layout)
    const next = reached.map(([x, y]) => nearby(layout, x, y))
    for (const station of layout.stations) {
      for (const seat of station.seats) expect(next.some(found => found !== null && found.seat.key === seat.key)).toBe(true)
      expect(walkable(layout, station.floor.x + 40, station.zone.y + CAP + 4)).toBe(false)  // the north wall's front
    }
    for (const rack of layout.racks) {
      expect(reached.some(([x, y]) => Math.abs(x - rack.front.x) <= TILE * 1.5 && Math.abs(y - rack.front.y) <= TILE)).toBe(true)
    }
    const table = layout.kitchen.table
    expect(reached.some(([x, y]) => x >= table.x && x <= table.x + table.width && y > table.y + table.height && y <= table.y + table.height + TILE * 2)).toBe(true)
  })

  it('puts eight racks in a row, the ninth on a second row that can still be reached, and the kitchen beside the landing', () => {
    const keys = Array.from({ length: 9 }, (_, i) => `system-${i}`)
    const eight = roomLayout(keys.slice(0, 8), STATIONS)
    expect(new Set(eight.racks.map(rack => rack.y)).size).toBe(1)
    const nine = roomLayout(keys, STATIONS)
    expect(new Set(nine.racks.map(rack => rack.y)).size).toBe(2)
    expect(nine.top.height).toBeGreaterThan(eight.top.height)
    const reached = reachable(nine)
    for (const rack of nine.racks) {
      expect(reached.some(([x, y]) => Math.abs(x - rack.front.x) <= TILE * 1.5 && Math.abs(y - rack.front.y) <= TILE)).toBe(true)
    }
    expect(nine.dataCenter.floor.x + nine.dataCenter.floor.width).toBeLessThan(nine.landing.x)
    expect(nine.kitchen.floor.x).toBeGreaterThan(nine.landing.x + nine.landing.width)
  })

  it('keeps a kitchen beside the landing when the office has a single station', () => {
    const single = roomLayout(['gmail'], [{ key: 'controladoria', seats: ['person:1'] }])
    expect(single.kitchen.floor.width).toBeGreaterThan(200)
    const reached = reachable(single)
    const table = single.kitchen.table
    expect(reached.some(([x, y]) => x >= table.x && x <= table.x + table.width && y > table.y + table.height)).toBe(true)
  })

  it('routes a robot from any seat to any seat or rack on walkable floor, and within its own room without leaving it', () => {
    const nine = roomLayout(Array.from({ length: 9 }, (_, i) => `system-${i}`), STATIONS)
    const onFloor = (path: Point[]) => path.slice(1).every((b, i) => {
      const a = path[i]
      const steps = Math.max(1, Math.ceil((Math.abs(b.x - a.x) + Math.abs(b.y - a.y)) / 4))
      return Array.from({ length: steps + 1 }, (_, k) => k / steps).every(k => walkable(nine, a.x + (b.x - a.x) * k, a.y + (b.y - a.y) * k))
    })
    const seats = nine.stations.flatMap(station => station.seats)
    for (const from of seats) {
      for (const to of seats) if (to !== from) expect(onFloor(route(nine, from, to))).toBe(true)
      for (const rack of nine.racks) expect(onFloor(route(nine, from, rack))).toBe(true)
    }
    const [a, b] = nine.stations[0].seats
    const within = route(nine, a, b)
    expect(within.every(point => stationAt(nine, point.x, point.y)?.key === 'controladoria')).toBe(true)
    expect(route(nine, a, nine.stations[1].seats[0]).some(point => stationAt(nine, point.x, point.y) === null)).toBe(true)
  })
})
