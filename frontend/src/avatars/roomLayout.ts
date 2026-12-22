// Where everything is in the office room (roadmap OR0 to OR2, DC1), in the room's own pixels. Pure: drawn by
// `PixelRoom`, laid over by its buttons, and walked by the person's avatar.
//
// The room is seen from above at three quarters, as in Gather and the LPC art: a wall shows its top (`CAP`) and, when
// it runs east to west, its front (`FACE`). The building stands in a garden: a top row with the data center (a rack
// per outside system and AI assistant) and the kitchen on either side of a landing, an aisle down the middle from
// that landing, and a room per station on each side of it, with a door onto the aisle.

export const TILE = 16
export const CAP = 8
export const FACE = 40
export const GARDEN = 112
const TOP_ROW = 136
/** A rack: its cabinet seen from the front, and the room each takes along the back wall. */
const RACK = { width: 36, height: 48, step: 58, row: 96, top: 6, perRow: 8 }
/** The space kept free beside a row of racks, so the row behind can be reached on foot. */
const RACK_PASSAGE = 32
const KITCHEN_WIDTH = 256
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
/** A rack in the data center: (`x`, `y`) is the middle of its top edge, `front` where one stands to work at it. */
export type RackSpot = { key: string; x: number; y: number; box: Box; front: { x: number; y: number } }
/** A room of the top row: `floor` inside its walls, `door` the gap in its wall onto the landing. */
export type SideRoom = { floor: Box; door: Box }
/** The kitchen's furniture, and the TV on its north wall's front. */
export type Kitchen = SideRoom & { table: Box; counter: Box; cooler: Box; tv: Box }
export type RoomLayout = {
  width: number; height: number; building: Box
  /** The top row, wall to wall, and the landing where the aisle meets it, between the data center and the kitchen. */
  top: Box; landing: Box; aisle: Box; entrance: Box
  dataCenter: SideRoom; racks: RackSpot[]; kitchen: Kitchen
  stations: StationSpot[]; door: { x: number; y: number }
  /** Where the feet can stand, and what stands in the way on it. */
  floors: Box[]; blocks: Box[]
}

const box = (x: number, y: number, width: number, height: number): Box => ({ x, y, width, height })

/** How many racks stand in one row of a data center this wide: never more than `RACK.perRow`, and never so many that
 * the passage beside the row closes. */
const racksPerRow = (width: number) => Math.max(1, Math.min(RACK.perRow, Math.floor((width - RACK_PASSAGE * 2) / RACK.step)))

/** What the data center needs across: its widest row of racks and the passages beside it. */
const dataCenterNeeds = (racks: number) => Math.min(Math.max(1, racks), RACK.perRow) * RACK.step + RACK_PASSAGE * 2

/** The room for these racks (`racks`, their keys in order) and stations (`seats` keys per station, in order). */
export function roomLayout(racks: string[], stations: { key: string; seats: string[] }[]): RoomLayout {
  const columns = Math.min(2, Math.max(1, stations.length))
  const seatColumns = Math.max(1, Math.min(SEATS_PER_ROW, Math.max(0, ...stations.map(s => s.seats.length))))
  // With two columns the kitchen takes the right one's top; with one, the building widens to hold it past the aisle.
  const columnWidth = Math.max(seatColumns * SEAT.width + ROOM_PAD.x * 2, dataCenterNeeds(racks.length),
    columns === 2 ? KITCHEN_WIDTH : 0)
  const kitchenExtra = columns === 1 ? KITCHEN_WIDTH + CAP : 0
  const building = box(GARDEN, GARDEN, CAP * (columns + 2) + AISLE + columns * columnWidth + kitchenExtra, 0)
  const aisleX = building.x + CAP + columnWidth + CAP

  const perRow = racksPerRow(columnWidth)
  const rackRows = Math.max(1, Math.ceil(racks.length / perRow))
  const topHeight = Math.max(TOP_ROW, RACK.top + rackRows * RACK.row)
  const top = box(building.x + CAP, building.y + CAP + FACE, building.width - CAP * 2, topHeight)
  const landing = box(aisleX, top.y, AISLE, top.height)
  const sideDoor = (x: number) => box(x, top.y + top.height - DOOR, CAP, DOOR)
  const dataCenter = { floor: box(top.x, top.y, columnWidth, top.height), door: sideDoor(aisleX - CAP) }
  const kitchenFloor = box(aisleX + AISLE + CAP, top.y, top.x + top.width - aisleX - AISLE - CAP, top.height)
  const rackSpots = racks.map((key, index) => {
    const row = Math.floor(index / perRow)
    const inRow = Math.min(perRow, racks.length - row * perRow)
    const left = dataCenter.floor.x + (dataCenter.floor.width - inRow * RACK.step) / 2 + RACK.step / 2
    const x = left + (index % perRow) * RACK.step
    const y = top.y + RACK.top + row * RACK.row
    return { key, x, y, box: box(x - RACK.width / 2, y, RACK.width, RACK.height), front: { x, y: y + RACK.height + TILE } }
  })
  const kx = kitchenFloor.x + kitchenFloor.width / 2
  const kitchen: Kitchen = {
    floor: kitchenFloor, door: sideDoor(aisleX + AISLE),
    counter: box(kitchenFloor.x + 12, top.y + 4, 72, 30),
    cooler: box(kitchenFloor.x + kitchenFloor.width - 26, top.y + 6, 16, 22),
    table: box(kx - 48, top.y + 60, 96, 36),
    tv: box(kx - 32, building.y + CAP + 4, 64, 32),
  }

  // The columns of rooms, with the aisle after the first.
  const roomX = [building.x + CAP, aisleX + AISLE + CAP].slice(0, columns)
  const rows = Math.ceil(stations.length / columns)
  const rowHeight = (row: number) => Math.max(...stations.slice(row * columns, row * columns + columns).map(station =>
    ROOM_PAD.y * 2 + Math.max(1, Math.ceil(station.seats.length / SEATS_PER_ROW)) * SEAT.height))
  let y = top.y + top.height
  const spots: StationSpot[] = []
  for (let row = 0; row < rows; row += 1) {
    const height = rowHeight(row)
    stations.slice(row * columns, row * columns + columns).forEach((station, column) => {
      const floor = box(roomX[column], y + CAP + FACE, columnWidth, height)
      const door = column === 0 ? box(floor.x + floor.width, floor.y + floor.height - DOOR, CAP, DOOR)
        : box(floor.x - CAP, floor.y + floor.height - DOOR, CAP, DOOR)
      const across = Math.min(SEATS_PER_ROW, station.seats.length)
      const left = floor.x + (floor.width - across * SEAT.width) / 2
      const seats = station.seats.map((key, index) => {
        const x = left + (index % SEATS_PER_ROW) * SEAT.width + SEAT.width / 2
        const sy = floor.y + ROOM_PAD.y + Math.floor(index / SEATS_PER_ROW) * SEAT.height + 60
        return { key, station: station.key, index, x, y: sy, desk: box(x - 40, sy - 46, 80, 76) }
      })
      spots.push({ key: station.key, zone: box(floor.x, y, columnWidth, CAP + FACE + height), floor, door, seats })
    })
    y += CAP + FACE + height
  }
  building.height = y - building.y + CAP
  const aisle = box(aisleX, top.y + top.height, columns === 1 ? building.x + building.width - CAP - aisleX : AISLE,
    building.y + building.height - CAP - top.y - top.height)
  const entrance = box(aisle.x + aisle.width / 2 - DOOR / 2, building.y + building.height - CAP, DOOR, CAP)
  if (columns === 1) entrance.x = aisleX + AISLE / 2 - DOOR / 2
  return {
    width: building.width + GARDEN * 2, height: building.height + GARDEN * 2, building, top, landing, aisle, entrance,
    dataCenter, racks: rackSpots, kitchen, stations: spots, door: { x: entrance.x + DOOR / 2, y: building.y + building.height - CAP - TILE },
    floors: [landing, aisle, entrance, dataCenter.floor, dataCenter.door, kitchen.floor, kitchen.door, ...spots.flatMap(spot => [spot.floor, spot.door])],
    blocks: [...rackSpots.map(rack => rack.box), kitchen.counter, kitchen.cooler, kitchen.table,
      ...spots.flatMap(spot => spot.seats.map(seat => seat.desk))],
  }
}

export const inside = (b: Box, x: number, y: number) => x >= b.x && x <= b.x + b.width && y >= b.y && y <= b.y + b.height

/** Whether the avatar's feet can stand at (`x`, `y`): on a floor of the building, off every desk and counter. */
export function walkable(layout: RoomLayout, x: number, y: number): boolean {
  return layout.floors.some(floor => inside(floor, x, y)) && !layout.blocks.some(block => inside(block, x, y))
}

/** The station whose room holds a point. */
export const stationAt = (layout: RoomLayout, x: number, y: number) => layout.stations.find(station => inside(station.zone, x, y)) ?? null

/** What is next to the avatar standing at (`x`, `y`): a seat (its desk's front, or the chair). */
export function nearby(layout: RoomLayout, x: number, y: number): { seat: SeatSpot } | null {
  const reach = TILE * 2
  const seat = layout.stations.flatMap(station => station.seats)
    .find(s => Math.abs(s.x - x) <= SEAT.width / 2 && y >= s.desk.y - reach && y <= s.desk.y + s.desk.height + reach)
  return seat ? { seat } : null
}

export type Point = { x: number; y: number }

/** Where a robot stands to leave its seat: in front of its desk, in the passage between two rows of desks. */
export const seatFront = (seat: SeatSpot): Point => ({ x: seat.x, y: seat.desk.y + seat.desk.height + TILE })

/** From a seat's front to the aisle: along the passage in front of the desks to the room's side by its door, down
 * that side, and out of the door to the middle of the aisle. */
function seatToAisle(layout: RoomLayout, seat: SeatSpot): Point[] {
  const station = layout.stations.find(s => s.key === seat.station)
  if (!station) return [seatFront(seat)]
  const { floor, door } = station
  const side = door.x > floor.x ? floor.x + floor.width - TILE : floor.x + TILE
  const doorY = door.y + door.height / 2
  const front = seatFront(seat)
  return [front, { x: side, y: front.y }, { x: side, y: doorY }, { x: layout.landing.x + layout.landing.width / 2, y: doorY }]
}

/** From the aisle to a rack's front: up the landing to the data center's door, through it to the passage beside the
 * racks, up that passage to the rack's row, and along the row to the rack. */
function aisleToRack(layout: RoomLayout, rack: RackSpot): Point[] {
  const { floor, door } = layout.dataCenter
  const doorY = door.y + door.height / 2
  const passage = floor.x + floor.width - TILE
  return [{ x: layout.landing.x + layout.landing.width / 2, y: doorY }, { x: passage, y: doorY }, { x: passage, y: rack.front.y }, rack.front]
}

/** The way a robot walks from its seat to another seat (a hand-off) or to a rack (a trip), as the points where it
 * turns (DC2). Within one room it never leaves the room; otherwise it goes through the doors and the aisle. */
export function route(layout: RoomLayout, from: SeatSpot, to: SeatSpot | RackSpot): Point[] {
  const out = seatToAisle(layout, from)
  if ('box' in to) return [...out, ...aisleToRack(layout, to)]
  if (to.station === from.station) {
    const [start, side] = out
    const end = seatFront(to)
    return [start, side, { x: side.x, y: end.y }, end]
  }
  return [...out, ...seatToAisle(layout, to).reverse()]
}
