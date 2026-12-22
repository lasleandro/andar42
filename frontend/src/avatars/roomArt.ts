// The office room's pixel art (roadmap OR0 and OR1), seen from above at three quarters like Gather and the LPC
// characters: floors, walls with their tops and fronts, furniture with its top and its front, and a garden around the
// building. Pure drawing on a 2D context, in the room's pixels; `PixelRoom` decides what to draw and when.
import { CAP, FACE, TILE, type Box, type MatSpot, type RoomLayout, type SeatSpot } from './roomLayout'
import { drawFrame, drawRobot, SIT_COLUMN, type Facing, type RobotKind } from './sprites'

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

/** The building and its garden, without anyone in it nor its furniture: drawn once per layout. */
export function drawRoom(g: G, layout: RoomLayout) {
  const { building: b, hall, aisle, entrance } = layout
  drawGarden(g, layout)
  rect(g, 'rgba(36, 52, 40, .22)', b.x + 8, b.y + 10, b.width, b.height)
  drawWood(g, { ...hall, y: hall.y - FACE - CAP, height: hall.height + FACE + CAP })
  drawWood(g, { ...aisle, height: aisle.height + CAP })
  layout.stations.forEach((station, index) => {
    drawCarpet(g, station.floor, index)
    drawWood(g, station.door)
  })
  // The north wall, with windows over the hall and the office's clock.
  drawWallFront(g, b.x, b.y, b.width)
  for (let x = b.x + 56; x < b.x + b.width - 80; x += 150) drawWindow(g, x, b.y + CAP + 5)
  rect(g, '#46557a', b.x + b.width - 52, b.y + CAP + 6, 20, 20); rect(g, '#ffffff', b.x + b.width - 50, b.y + CAP + 8, 16, 16)
  rect(g, '#46557a', b.x + b.width - 43, b.y + CAP + 10, 2, 7); rect(g, '#46557a', b.x + b.width - 43, b.y + CAP + 16, 5, 2)
  drawPlant(g, hall.x + 16, hall.y + 22); drawPlant(g, hall.x + hall.width - 16, hall.y + 22)
  drawCooler(g, hall.x + 16, hall.y + hall.height - 8)
  // Each station's room: its north wall with a shelf and a board, and a plant in a corner.
  layout.stations.forEach((station, index) => {
    const { zone, floor } = station
    drawWallFront(g, zone.x - CAP, zone.y, zone.width + CAP * 2)
    drawShelf(g, zone.x + zone.width - 56, zone.y + CAP + 2)
    drawBoard(g, zone.x + zone.width - 120, zone.y + CAP + 6, ACCENTS[index % ACCENTS.length])
    drawPlant(g, floor.x + 12, floor.y + floor.height - 4)
  })
  // The walls seen from above: the building's sides, and the rooms' sides along the aisle, open at their doors.
  wallTop(g, b.x, b.y, CAP, b.height); wallTop(g, b.x + b.width - CAP, b.y, CAP, b.height)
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

/** A step's counter in the hall, with its front facing the viewer. */
export function drawCounter(g: G, { box: b }: MatSpot, receiving: boolean) {
  shadow(g, b.x + b.width / 2, b.y + b.height + 2, b.width / 2 + 4, 4)
  rect(g, '#f6dcae', b.x, b.y, b.width, 22); rect(g, '#fbe9c8', b.x, b.y, b.width, 3)
  rect(g, '#c98f5a', b.x, b.y + 22, b.width, b.height - 22); rect(g, '#b07d4b', b.x, b.y + b.height - 2, b.width, 2)
  rect(g, receiving ? '#f6c84c' : '#2e8b77', b.x + 8, b.y + 27, b.width - 16, 4)
  rect(g, '#55627a', b.x + 14, b.y + 4, 22, 12); rect(g, '#9fe3cf', b.x + 16, b.y + 6, 18, 8)
  rect(g, '#fffdf8', b.x + b.width - 34, b.y + 6, 14, 10); rect(g, '#cfd8e3', b.x + b.width - 32, b.y + 9, 10, 1)
  rect(g, '#f2b25c', b.x + b.width - 18, b.y + 7, 10, 8)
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
  if (problem) {
    blob(g, '#c0392b', x + 18, y - 64, 8, 8); rect(g, '#ffffff', x + 17, y - 69, 2, 6); rect(g, '#ffffff', x + 17, y - 61, 2, 2)
  }
}

/** The person's own character, standing where they walked. */
export function drawWalker(g: G, sheet: HTMLCanvasElement, x: number, y: number, facing: Facing, column: number) {
  shadow(g, x, y, 12, 4)
  drawFrame(g, sheet, facing, column, x - 32, y - 60)
}

/** A case's folder flying from one counter to the next. */
export function drawFolder(g: G, a: { x: number; y: number }, b: { x: number; y: number }, k: number) {
  const e = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2
  const x = a.x + (b.x - a.x) * e
  const y = a.y + (b.y - a.y) * e - 10 - Math.sin(Math.PI * k) * 34
  rect(g, '#1d3a4f', x - 1, y - 1, 16, 12); rect(g, '#f2b25c', x, y, 14, 10); rect(g, '#ffd36b', x, y, 6, 2); rect(g, '#fff', x + 3, y + 4, 8, 1)
}
