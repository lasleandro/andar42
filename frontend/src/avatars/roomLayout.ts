// Where everything is in the office room (roadmap OR0 to OR2), in the room's own pixels. Pure: drawn by `PixelRoom`,
// laid over by its buttons, and walked by the person's avatar.
//
// The room is seen from above at three quarters, as in Gather and the LPC art: a wall shows its top (`CAP`) and, when
// it runs east to west, its front (`FACE`). The building stands in a garden: a hall along the top where the flow's
// steps are counters, an aisle down the middle, and a room per station on each side of it, with a door onto the aisle.

export const TILE = 16
export const CAP = 8
export const FACE = 40
export const GARDEN = 112
const HALL = 136
const COUNTER = { width: 96, step: 128, top: 44, depth: 40 }
const AISLE = 80
const SEAT = { width: 88, height: 104 }
const SEATS_PER_ROW = 4
const ROOM_PAD = { x: 24, y: 8 }
const DOOR = 48

export type Box = { x: number; y: number; width: number; height: number }
/** A seat: (`x`, `y`) is the front of its desk's top, where the character sits behind. `desk` is what the walk cannot
 * cross: the desk, the chair and whoever sits there. */
export type SeatSpot = { key: string; station: string; index: number; x: number; y: number; desk: Box }
/** A station's room: `zone` with its north wall, `floor` inside the walls, `door` the gap onto the aisle. */
export type StationSpot = { key: string; zone: Box; floor: Box; door: Box; seats: SeatSpot[] }
/** A step's counter in the hall: (`x`, `y`) is the middle of its top edge. */
export type MatSpot = { key: string; x: number; y: number; box: Box }
export type RoomLayout = {
  width: number; height: number; building: Box; hall: Box; aisle: Box; entrance: Box
  mats: MatSpot[]; stations: StationSpot[]; door: { x: number; y: number }
  /** Where the feet can stand, and what stands in the way on it. */
  floors: Box[]; blocks: Box[]
}

const box = (x: number, y: number, width: number, height: number): Box => ({ x, y, width, height })

/** The room for these flow steps (`steps`, in order) and stations (`seats` keys per station, in order). */
export function roomLayout(steps: string[], stations: { key: string; seats: string[] }[]): RoomLayout {
  const columns = Math.min(2, Math.max(1, stations.length))
  const seatColumns = Math.max(1, Math.min(SEATS_PER_ROW, Math.max(0, ...stations.map(s => s.seats.length))))
  const fixed = CAP * (columns + 2) + AISLE
  const hallNeeds = steps.length * COUNTER.step + 2 * TILE * 2
  const columnWidth = Math.max(seatColumns * SEAT.width + ROOM_PAD.x * 2, Math.ceil((hallNeeds - fixed) / columns))
  const building = box(GARDEN, GARDEN, fixed + columns * columnWidth, 0)

  const hall = box(building.x + CAP, building.y + CAP + FACE, building.width - CAP * 2, HALL)
  const counterLeft = hall.x + (hall.width - steps.length * COUNTER.step) / 2 + COUNTER.step / 2
  const mats = steps.map((key, index) => {
    const x = counterLeft + index * COUNTER.step
    const y = hall.y + COUNTER.top
    return { key, x, y, box: box(x - COUNTER.width / 2, y, COUNTER.width, COUNTER.depth) }
  })

  // The columns of rooms, with the aisle after the first.
  const roomX = [building.x + CAP, building.x + CAP + columnWidth + CAP + AISLE + CAP].slice(0, columns)
  const aisleX = building.x + CAP + columnWidth + CAP
  const rows = Math.ceil(stations.length / columns)
  const rowHeight = (row: number) => Math.max(...stations.slice(row * columns, row * columns + columns).map(station =>
    ROOM_PAD.y * 2 + Math.max(1, Math.ceil(station.seats.length / SEATS_PER_ROW)) * SEAT.height))
  let top = hall.y + hall.height
  const spots: StationSpot[] = []
  for (let row = 0; row < rows; row += 1) {
    const height = rowHeight(row)
    stations.slice(row * columns, row * columns + columns).forEach((station, column) => {
      const floor = box(roomX[column], top + CAP + FACE, columnWidth, height)
      const door = column === 0 ? box(floor.x + floor.width, floor.y + floor.height - DOOR, CAP, DOOR)
        : box(floor.x - CAP, floor.y + floor.height - DOOR, CAP, DOOR)
      const across = Math.min(SEATS_PER_ROW, station.seats.length)
      const left = floor.x + (floor.width - across * SEAT.width) / 2
      const seats = station.seats.map((key, index) => {
        const x = left + (index % SEATS_PER_ROW) * SEAT.width + SEAT.width / 2
        const y = floor.y + ROOM_PAD.y + Math.floor(index / SEATS_PER_ROW) * SEAT.height + 60
        return { key, station: station.key, index, x, y, desk: box(x - 40, y - 46, 80, 76) }
      })
      spots.push({ key: station.key, zone: box(floor.x, top, columnWidth, CAP + FACE + height), floor, door, seats })
    })
    top += CAP + FACE + height
  }
  building.height = top - building.y + CAP
  const aisle = box(aisleX, hall.y + hall.height, columns === 1 ? building.x + building.width - CAP - aisleX : AISLE,
    building.y + building.height - CAP - hall.y - hall.height)
  const entrance = box(aisle.x + aisle.width / 2 - DOOR / 2, building.y + building.height - CAP, DOOR, CAP)
  return {
    width: building.width + GARDEN * 2, height: building.height + GARDEN * 2, building, hall, aisle, entrance, mats,
    stations: spots, door: { x: aisle.x + aisle.width / 2, y: building.y + building.height - CAP - TILE },
    floors: [hall, aisle, entrance, ...spots.flatMap(spot => [spot.floor, spot.door])],
    blocks: [...mats.map(mat => mat.box), ...spots.flatMap(spot => spot.seats.map(seat => seat.desk))],
  }
}

export const inside = (b: Box, x: number, y: number) => x >= b.x && x <= b.x + b.width && y >= b.y && y <= b.y + b.height

/** Whether the avatar's feet can stand at (`x`, `y`): on a floor of the building, off every desk and counter. */
export function walkable(layout: RoomLayout, x: number, y: number): boolean {
  return layout.floors.some(floor => inside(floor, x, y)) && !layout.blocks.some(block => inside(block, x, y))
}

/** The station whose room holds a point. */
export const stationAt = (layout: RoomLayout, x: number, y: number) => layout.stations.find(station => inside(station.zone, x, y)) ?? null

/** What is next to the avatar standing at (`x`, `y`): a step's counter, or a seat (its desk's front, or the chair). */
export function nearby(layout: RoomLayout, x: number, y: number): { mat: MatSpot } | { seat: SeatSpot } | null {
  const reach = TILE * 2
  const mat = layout.mats.find(m => Math.abs(m.x - x) <= m.box.width / 2 + TILE && y >= m.box.y - reach && y <= m.box.y + m.box.height + reach)
  if (mat) return { mat }
  const seat = layout.stations.flatMap(station => station.seats)
    .find(s => Math.abs(s.x - x) <= SEAT.width / 2 && y >= s.desk.y - reach && y <= s.desk.y + s.desk.height + reach)
  return seat ? { seat } : null
}
