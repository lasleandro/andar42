// The office room's pixel art (roadmap OR0, OR1 and DC1), seen from above at three quarters like Gather and the LPC
// characters: floors, walls with their tops and fronts, furniture with its top and its front, and a garden around the
// building. Pure drawing on a 2D context, in the room's pixels; `PixelRoom` decides what to draw and when.
import { CAP, FACE, TILE, type Box, type Kitchen, type RackSpot, type RoomLayout, type SeatSpot } from './roomLayout'
import { drawFrame, drawRobot, drawWalkingRobot, SIT_COLUMN, type Facing, type RobotKind } from './sprites'

export const GRASS = '#9ad57e'
const GRASS_TILE = 48
/** Each station's carpet: its colour and the colour of its checks. */
const CARPETS = [['#cdeee0', '#c3e8d9'], ['#ffe3cc', '#fcd9be'], ['#d8e8ff', '#cddffb'], ['#e7defd', '#ddd3f8'],
  ['#fde0e7', '#f9d3dd'], ['#e5f3cf', '#dbedc2']]
/** Each station's accent, on its board. */
const ACCENTS = ['#2e8b77', '#d98c2b', '#2c6aa8', '#6b4fbb', '#c0566b', '#5a9e3a']
const WOOD = ['#eccb98', '#e5bf88']
const WALL = { cap: '#46557a', capLight: '#5d6d93', face: '#fff4e2', trim: '#e7d6bb', wainscot: '#8ccbb8', wainscotTop: '#6fb5a0', base: '#4b8f7d' }

type G = CanvasRenderingContext2D

const rect = (g: G, colour: string, x: number, y: number, w: number, h: number) => {
  g.fillStyle = colour
  g.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h))
}

/** A round shape in 2-pixel rows, crisp like the rest of the art. */
function blob(g: G, colour: string, cx: number, cy: number, rx: number, ry = rx) {
  for (let dy = -ry; dy < ry; dy += 2) {
    const half = Math.round(rx * Math.sqrt(Math.max(0, 1 - ((dy + 1) / ry) ** 2)))
    rect(g, colour, cx - half, cy + dy, half * 2, 2)
  }
}

const shadow = (g: G, cx: number, cy: number, rx: number, ry = 4) => blob(g, 'rgba(36, 52, 40, .16)', cx, cy, rx, ry)

/** A stable pseudo-random number in [0, 1) for a position, so the garden is the same at every drawing. */
const noise = (x: number, y: number) => {
  const s = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453
  return s - Math.floor(s)
}

function drawGrass(g: G, x0: number, y0: number, w: number, h: number) {
  rect(g, GRASS, x0, y0, w, h)
  for (let y = y0; y < y0 + h; y += 6) {
    for (let x = x0; x < x0 + w; x += 6) {
      const n = noise(x, y)
      if (n < 0.16) rect(g, '#86c66c', x, y, 2, 3)
      else if (n < 0.26) rect(g, '#b0e295', x + 2, y, 2, 2)
      else if (n > 0.995) { rect(g, '#fff3a8', x, y, 2, 2); rect(g, '#f6c84c', x + 2, y + 2, 2, 2) }
      else if (n > 0.99) rect(g, '#ffb3c7', x, y, 2, 2)
    }
  }
}

/** The garden's tile, repeated under the whole viewport so the ground goes on as the person pans (a data URL). */
export function grassTile(): string {
  const tile = document.createElement('canvas')
  tile.width = GRASS_TILE
  tile.height = GRASS_TILE
  const g = tile.getContext('2d')
  if (!g) return ''
  drawGrass(g, 0, 0, GRASS_TILE, GRASS_TILE)
  return tile.toDataURL()
}
export const GRASS_TILE_SIZE = GRASS_TILE

function drawTree(g: G, x: number, y: number, size: number) {
  shadow(g, x + 2, y + 2, 14 * size, 5)
  rect(g, '#8a5a3b', x - 3, y - 16, 6, 18)
  rect(g, '#6f4630', x + 1, y - 16, 2, 18)
  blob(g, '#3f9459', x, y - 30 * size, 18 * size, 16 * size)
  blob(g, '#4fae6a', x - 2, y - 33 * size, 15 * size, 13 * size)
  blob(g, '#74c98a', x - 6, y - 38 * size, 6 * size, 5 * size)
}

function drawBush(g: G, x: number, y: number, flowers: string) {
  shadow(g, x, y + 2, 12, 3)
  blob(g, '#3f9459', x, y - 6, 12, 8)
  blob(g, '#58b671', x - 1, y - 8, 9, 6)
  rect(g, flowers, x - 5, y - 10, 2, 2); rect(g, flowers, x + 3, y - 7, 2, 2); rect(g, flowers, x - 1, y - 4, 2, 2)
}

function drawPlant(g: G, x: number, y: number) {
  shadow(g, x, y + 1, 9, 3)
  rect(g, '#c2703d', x - 6, y - 10, 12, 11); rect(g, '#9a5a2a', x - 6, y - 10, 12, 2)
  blob(g, '#2e8b77', x, y - 18, 10, 9); blob(g, '#3fa38a', x - 2, y - 20, 7, 6); rect(g, '#7fc1ad', x - 4, y - 24, 2, 3)
}

/** The garden around the building: trees along its sides, bushes, and a path from its door. Its grass is the
 * viewport's ground (`grassTile`), under the whole canvas, so it goes on past the room's edges. */
function drawGarden(g: G, layout: RoomLayout) {
  const { building: b, width, height, entrance } = layout
  const pathX = entrance.x + entrance.width / 2
  for (let y = b.y + b.height + 6; y < height - 8; y += 10) {
    rect(g, '#e8dcc0', pathX - 22, y, 44, 8); rect(g, '#d8c8a4', pathX - 22 + ((y / 10) % 2) * 22, y, 2, 8)
  }
  const trees: [number, number][] = []
  for (let x = 40; x < width - 20; x += 104) trees.push([x + noise(x, 1) * 30, 72 + noise(x, 2) * 16])
  for (let y = b.y + 96; y < b.y + b.height; y += 120) trees.push([44 + noise(3, y) * 20, y], [width - 44 - noise(4, y) * 20, y])
  for (let x = 56; x < width - 20; x += 112) {
    if (Math.abs(x - pathX) > 70) trees.push([x + noise(x, 5) * 24, height - 22])
  }
  for (const [x, y] of trees) drawTree(g, x, y, 0.85 + noise(x, y) * 0.3)
  const flowers = ['#ffb3c7', '#fff3a8', '#c7b6ff']
  for (let x = b.x + 40; x < b.x + b.width - 20; x += 96) {
    if (Math.abs(x - pathX) > 60) drawBush(g, x, b.y + b.height + 30, flowers[Math.floor(noise(x, 6) * 3)])
  }
  drawBush(g, pathX - 44, b.y + b.height + 24, '#ffb3c7'); drawBush(g, pathX + 44, b.y + b.height + 24, '#fff3a8')
}

function drawWood(g: G, area: Box) {
  for (let y = area.y; y < area.y + area.height; y += 12) {
    const row = Math.round((y - area.y) / 12)
    rect(g, WOOD[row % 2], area.x, y, area.width, Math.min(12, area.y + area.height - y))
    for (let x = area.x + (row % 3) * 32; x < area.x + area.width; x += 96) rect(g, '#d6ac72', x, y, 2, 12)
  }
}

function drawCarpet(g: G, area: Box, index: number) {
  const [base, check] = CARPETS[index % CARPETS.length]
  rect(g, base, area.x, area.y, area.width, area.height)
  for (let y = area.y; y < area.y + area.height; y += TILE) {
    for (let x = area.x + (((y - area.y) / TILE) % 2) * TILE; x < area.x + area.width; x += TILE * 2) {
      rect(g, check, x, y, Math.min(TILE, area.x + area.width - x), Math.min(TILE, area.y + area.height - y))
    }
  }
}

/** A wall seen from the south: its top, then its front, with a wainscot and a baseboard. */
function drawWallFront(g: G, x: number, y: number, width: number) {
  rect(g, WALL.cap, x, y, width, CAP); rect(g, WALL.capLight, x, y, width, 2)
  rect(g, WALL.face, x, y + CAP, width, FACE); rect(g, WALL.trim, x, y + CAP, width, 3)
  rect(g, WALL.wainscotTop, x, y + CAP + FACE - 15, width, 2); rect(g, WALL.wainscot, x, y + CAP + FACE - 13, width, 10)
  rect(g, WALL.base, x, y + CAP + FACE - 3, width, 3)
}

const wallTop = (g: G, x: number, y: number, w: number, h: number) => { rect(g, WALL.cap, x, y, w, h); rect(g, WALL.capLight, x, y, 2, h) }

function drawWindow(g: G, x: number, y: number) {
  rect(g, '#46557a', x, y, 44, 26); rect(g, '#cfe6ff', x + 3, y + 3, 38, 20); rect(g, '#f4f9ff', x + 5, y + 5, 12, 6)
  rect(g, '#46557a', x + 21, y + 3, 2, 20); rect(g, '#e7d6bb', x - 2, y + 26, 48, 3)
}

function drawShelf(g: G, x: number, y: number) {
  rect(g, '#7a5236', x, y, 44, 34); rect(g, '#5a3b26', x, y + 15, 44, 2); rect(g, '#5a3b26', x, y + 32, 44, 2)
  ;['#2e8b77', '#6b4fbb', '#d98c2b', '#2c6aa8', '#c0566b', '#f6c84c'].forEach((c, i) => {
    rect(g, c, x + 3 + i * 6, y + 3, 5, 12); rect(g, c, x + 5 + ((i + 3) % 6) * 6, y + 19, 5, 13)
  })
}

function drawBoard(g: G, x: number, y: number, accent: string) {
  rect(g, '#9aa7c0', x, y, 52, 28); rect(g, '#ffffff', x + 2, y + 2, 48, 24)
  rect(g, accent, x + 6, y + 6, 22, 2); rect(g, '#cfd8e3', x + 6, y + 11, 34, 2); rect(g, '#cfd8e3', x + 6, y + 16, 28, 2)
  rect(g, accent, x + 36, y + 14, 8, 8)
}

function drawCooler(g: G, x: number, y: number) {
  shadow(g, x, y + 1, 9, 3)
  rect(g, '#dfe7ee', x - 7, y - 18, 14, 19); rect(g, '#9fd4f5', x - 6, y - 32, 12, 14); rect(g, '#c4e6fb', x - 4, y - 30, 4, 8)
  rect(g, '#5d6d93', x - 2, y - 12, 4, 2)
}

/** The data center's raised floor: grey tiles, some of them perforated. */
function drawRaisedFloor(g: G, area: Box) {
  rect(g, '#d5dde6', area.x, area.y, area.width, area.height)
  for (let y = area.y; y < area.y + area.height; y += TILE) {
    rect(g, '#c3ccd8', area.x, y, area.width, 1)
    for (let x = area.x; x < area.x + area.width; x += TILE) {
      rect(g, '#c3ccd8', x, y, 1, Math.min(TILE, area.y + area.height - y))
      if (noise(x, y) > 0.8) for (let d = 4; d < TILE - 2; d += 4) { rect(g, '#b5bfcd', x + d, y + 4, 1, 1); rect(g, '#b5bfcd', x + d, y + 10, 1, 1) }
    }
  }
}

/** The kitchen's floor: cream and apricot tiles. */
function drawTiles(g: G, area: Box) {
  rect(g, '#fff7ea', area.x, area.y, area.width, area.height)
  for (let y = area.y; y < area.y + area.height; y += TILE) {
    for (let x = area.x + (((y - area.y) / TILE) % 2) * TILE; x < area.x + area.width; x += TILE * 2) {
      rect(g, '#ffe7c7', x, y, Math.min(TILE, area.x + area.width - x), Math.min(TILE, area.y + area.height - y))
    }
  }
}

/** The kitchen's furniture, which never changes: the counter with its coffee machine, the water cooler, the table with
 * its chairs, a plant, and the TV's frame on the wall (its numbers are laid over it). */
function drawKitchen(g: G, { counter: c, cooler, table: t, tv, floor }: Kitchen) {
  shadow(g, c.x + c.width / 2, c.y + c.height + 2, c.width / 2 + 2, 3)
  rect(g, '#f2d3a0', c.x, c.y, c.width, 12); rect(g, '#f8e2bb', c.x, c.y, c.width, 2)
  rect(g, '#c99560', c.x, c.y + 12, c.width, c.height - 12); rect(g, '#b07d4b', c.x, c.y + c.height - 2, c.width, 2)
  rect(g, '#8a5f36', c.x + 22, c.y + 18, 2, 8); rect(g, '#8a5f36', c.x + 48, c.y + 18, 2, 8)
  rect(g, '#46557a', c.x + 6, c.y - 12, 18, 20); rect(g, '#2f3a52', c.x + 9, c.y - 2, 12, 3); rect(g, '#e85d75', c.x + 20, c.y - 9, 2, 2)
  rect(g, '#ffffff', c.x + 12, c.y + 2, 6, 6); rect(g, '#8a5a3b', c.x + 13, c.y + 3, 4, 2)
  rect(g, '#fffdf8', c.x + 34, c.y + 1, 10, 7); rect(g, '#2e8b77', c.x + 50, c.y + 1, 8, 8); rect(g, '#f2b25c', c.x + 60, c.y + 2, 6, 6)
  drawCooler(g, cooler.x + cooler.width / 2, cooler.y + cooler.height)
  const chair = (x: number, y: number) => { rect(g, '#46557a', x, y, 16, 12); rect(g, '#56658a', x, y, 16, 3) }
  chair(t.x + 16, t.y - 10); chair(t.x + t.width - 32, t.y - 10)
  shadow(g, t.x + t.width / 2, t.y + t.height + 2, t.width / 2 + 4, 4)
  rect(g, '#f6dcae', t.x, t.y, t.width, 20); rect(g, '#fbe9c8', t.x, t.y, t.width, 3)
  rect(g, '#c98f5a', t.x, t.y + 20, t.width, t.height - 20); rect(g, '#b07d4b', t.x, t.y + t.height - 2, t.width, 2)
  rect(g, '#ffffff', t.x + 14, t.y + 6, 10, 8); rect(g, '#8a5a3b', t.x + 16, t.y + 8, 6, 3)
  rect(g, '#ffffff', t.x + t.width - 26, t.y + 6, 10, 8); rect(g, '#e85d75', t.x + t.width / 2 - 6, t.y + 5, 12, 9)
  chair(t.x + 16, t.y + t.height - 4); chair(t.x + t.width - 32, t.y + t.height - 4)
  drawPlant(g, floor.x + 14, floor.y + floor.height - 4)
  rect(g, '#2f3a52', tv.x - 3, tv.y - 3, tv.width + 6, tv.height + 6); rect(g, '#1d3a4f', tv.x, tv.y, tv.width, tv.height)
  rect(g, '#46557a', tv.x + tv.width / 2 - 2, tv.y + tv.height + 3, 4, 3)
}

/** A wall seen from above between the landing and a room of the top row, open at its door. */
function sideWall(g: G, top: Box, door: Box) {
  wallTop(g, door.x, top.y - FACE - CAP, CAP, door.y - top.y + FACE + CAP)
}

/** The building and its garden, without anyone in it nor its racks: drawn once per layout. */
export function drawRoom(g: G, layout: RoomLayout) {
  const { building: b, top, landing, aisle, entrance, dataCenter, kitchen } = layout
  drawGarden(g, layout)
  rect(g, 'rgba(36, 52, 40, .22)', b.x + 8, b.y + 10, b.width, b.height)
  drawRaisedFloor(g, { ...dataCenter.floor, y: top.y - FACE - CAP, height: top.height + FACE + CAP })
  drawTiles(g, { ...kitchen.floor, y: top.y - FACE - CAP, height: top.height + FACE + CAP })
  drawWood(g, { ...landing, y: landing.y - FACE - CAP, height: landing.height + FACE + CAP })
  drawWood(g, { ...aisle, height: aisle.height + CAP })
  drawWood(g, dataCenter.door); drawWood(g, kitchen.door)
  layout.stations.forEach((station, index) => {
    drawCarpet(g, station.floor, index)
    drawWood(g, station.door)
  })
  // The north wall: no window over the data center, windows over the landing and the kitchen, and the office's clock.
  drawWallFront(g, b.x, b.y, b.width)
  for (let x = landing.x + 18; x < b.x + b.width - 80; x += 150) {
    if (x + 44 < kitchen.tv.x - 8 || x > kitchen.tv.x + kitchen.tv.width + 8) drawWindow(g, x, b.y + CAP + 5)
  }
  rect(g, '#46557a', b.x + b.width - 52, b.y + CAP + 6, 20, 20); rect(g, '#ffffff', b.x + b.width - 50, b.y + CAP + 8, 16, 16)
  rect(g, '#46557a', b.x + b.width - 43, b.y + CAP + 10, 2, 7); rect(g, '#46557a', b.x + b.width - 43, b.y + CAP + 16, 5, 2)
  drawPlant(g, dataCenter.floor.x + 14, dataCenter.floor.y + dataCenter.floor.height - 4)
  drawKitchen(g, kitchen)
  // Each station's room: its north wall with a shelf and a board, and a plant in a corner.
  layout.stations.forEach((station, index) => {
    const { zone, floor } = station
    drawWallFront(g, zone.x - CAP, zone.y, zone.width + CAP * 2)
    drawShelf(g, zone.x + zone.width - 56, zone.y + CAP + 2)
    drawBoard(g, zone.x + zone.width - 120, zone.y + CAP + 6, ACCENTS[index % ACCENTS.length])
    drawPlant(g, floor.x + 12, floor.y + floor.height - 4)
  })
  // The walls seen from above: the building's sides, the top row's rooms beside the landing, and the stations' rooms
  // along the aisle, each open at its door.
  wallTop(g, b.x, b.y, CAP, b.height); wallTop(g, b.x + b.width - CAP, b.y, CAP, b.height)
  sideWall(g, top, dataCenter.door); sideWall(g, top, kitchen.door)
  for (const { zone, floor, door } of layout.stations) {
    const x = door.x < floor.x ? floor.x - CAP : floor.x + floor.width
    wallTop(g, x, zone.y, CAP, door.y - zone.y)
    wallTop(g, x, door.y + door.height, CAP, zone.y + zone.height - door.y - door.height)
  }
  const south = b.y + b.height - CAP
  rect(g, WALL.cap, b.x, south, entrance.x - b.x, CAP); rect(g, WALL.cap, entrance.x + entrance.width, south, b.x + b.width - entrance.x - entrance.width, CAP)
  rect(g, '#33405e', b.x, b.y + b.height, entrance.x - b.x, 5); rect(g, '#33405e', entrance.x + entrance.width, b.y + b.height, b.x + b.width - entrance.x - entrance.width, 5)
  rect(g, '#c76b4a', entrance.x + 4, south - 10, entrance.width - 8, 14); rect(g, '#e08a66', entrance.x + 8, south - 8, entrance.width - 16, 2)
}

/** A rack's lights by its connection's state: what the Rede calls the same states. */
const RACK_LIGHTS: Record<string, string> = { ok: '#58d68d', read_only: '#58d68d', paused: '#f6c84c', unchecked: '#f6c84c',
  failing: '#e85d75', missing: '#9aa7c0' }

/** A server rack with its front facing the viewer: a column of lights in its state's colour. While `running` (0 to 1)
 * the lights run down the column, in `flash`'s colour when given (a trip that went wrong), else white. */
export function drawRack(g: G, { box: r }: RackSpot, state: string, running: number | null, flash?: string) {
  shadow(g, r.x + r.width / 2, r.y + r.height + 2, r.width / 2 + 3, 3)
  rect(g, '#5b6478', r.x, r.y, r.width, 6); rect(g, '#2f3646', r.x, r.y + 6, r.width, r.height - 6)
  rect(g, '#3b4356', r.x + 3, r.y + 9, r.width - 6, r.height - 14); rect(g, '#1f2533', r.x, r.y + r.height - 3, r.width, 3)
  for (let y = r.y + 12; y < r.y + r.height - 6; y += 4) rect(g, '#2a3040', r.x + 14, y, r.width - 18, 2)
  const colour = RACK_LIGHTS[state] ?? RACK_LIGHTS.missing
  const lit = running === null ? -1 : Math.floor(running * 16) % 8
  for (let i = 0; i < 8; i += 1) {
    const on = lit === i || lit === i + 1
    rect(g, on ? (flash ?? '#ffffff') : colour, r.x + 6, r.y + 11 + i * 4, 4, 2)
  }
}

export type SeatArt = { seat: SeatSpot; sheet?: HTMLCanvasElement; robot: RobotKind | null; problem: boolean; away: boolean; bob: number }

/** A seat: the chair, whoever sits there (a person, or an agent's robot at the same size), the desk in front of
 * them with its monitor seen from behind, and a red bubble over an agent with a problem. */
export function drawSeat(g: G, { seat, sheet, robot, problem, away, bob }: SeatArt) {
  const { x, y, index } = seat
  shadow(g, x, y + 32, 42, 4)
  rect(g, '#3d4a66', x - 13, y - 44, 26, 24); rect(g, '#56658a', x - 13, y - 44, 26, 3); rect(g, '#2f3a52', x - 15, y - 20, 30, 8)
  if (sheet && !away) drawFrame(g, sheet, 'down', SIT_COLUMN, x - 32, y - 56)
  if (robot) drawRobot(g, robot, x - 18, y - 50 + bob, 3)
  rect(g, '#f2d3a0', x - 38, y - 8, 76, 22); rect(g, '#f8e2bb', x - 38, y - 8, 76, 3)
  rect(g, '#c99560', x - 38, y + 14, 76, 16); rect(g, '#b07d4b', x - 38, y + 28, 76, 2); rect(g, '#8a5f36', x + 14, y + 20, 10, 2)
  const dim = robot === 'off' || problem
  rect(g, '#8d9aa3', x + 26, y - 4, 4, 6); rect(g, '#46557a', x + 17, y - 19, 22, 16); rect(g, '#55627a', x + 19, y - 17, 18, 12)
  rect(g, dim ? '#6b7690' : '#9fe3cf', x + 17, y - 19, 22, 2)
  rect(g, '#e9eef2', x - 14, y + 1, 22, 6); rect(g, '#c7d0d8', x - 12, y + 3, 18, 1)
  if (index % 2) { rect(g, '#e85d75', x - 31, y - 2, 6, 7); rect(g, '#ffffff', x - 30, y - 1, 4, 1) }
  else { rect(g, '#fffdf8', x - 34, y - 3, 14, 10); rect(g, '#cfd8e3', x - 32, y, 10, 1); rect(g, '#cfd8e3', x - 32, y + 3, 8, 1) }
  if (problem) drawTrouble(g, x + 18, y - 64)
}

/** The red bubble with a "!" over a robot whose work went wrong. */
function drawTrouble(g: G, x: number, y: number) {
  blob(g, '#c0392b', x, y, 8, 8); rect(g, '#ffffff', x - 1, y - 5, 2, 6); rect(g, '#ffffff', x - 1, y + 3, 2, 2)
}

/** The person's own character, standing where they walked. */
export function drawWalker(g: G, sheet: HTMLCanvasElement, x: number, y: number, facing: Facing, column: number) {
  shadow(g, x, y, 12, 4)
  drawFrame(g, sheet, facing, column, x - 32, y - 60)
}

export type WalkerArt = { kind: RobotKind; facing: Facing; frame: number; folder: boolean; trouble: boolean; tag: string | null }

/** An agent's robot on its way (DC2, DC3), standing on (`x`, `y`): the folder it carries to the next desk over its
 * head, the trouble mark when its step went wrong, and a tag over a simulated run's robot. */
export function drawWalkingAgent(g: G, x: number, y: number, { kind, facing, frame, folder, trouble, tag }: WalkerArt) {
  shadow(g, x, y, 12, 4)
  drawWalkingRobot(g, kind, facing, frame, x - 18, y - 48, 3)
  if (folder) {
    rect(g, '#1d3a4f', x - 9, y - 61, 18, 13); rect(g, '#f2b25c', x - 8, y - 60, 16, 11); rect(g, '#ffd36b', x - 8, y - 60, 7, 2)
    rect(g, '#ffffff', x - 5, y - 55, 10, 1)
  }
  if (trouble) drawTrouble(g, x + 16, y - 58)
  if (tag) {
    g.font = 'bold 9px sans-serif'
    const width = Math.ceil(g.measureText(tag).width) + 8
    rect(g, 'rgba(29, 58, 79, .85)', x - width / 2, y - 74, width, 12)
    g.fillStyle = '#ffffff'
    g.fillText(tag, Math.round(x - width / 2 + 4), Math.round(y - 65))
  }
}
