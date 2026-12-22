// Pixel avatars (roadmap FC6b step 8). A person is seven choices; the curated LPC layers in `public/lpc` are recoloured
// from their base ramps to the chosen palette and stacked on a canvas. Composed sheets are cached per set of choices.
// The robots are drawn for Andar 42 (not LPC art), in the colour of what each agent is.
import body from './palettes/body.json'
import cloth from './palettes/cloth.json'
import hair from './palettes/hair.json'

export type Avatar = { body: string; skin: string; hair: string; hair_color: string; shirt: string; pants: string; shoes: string }
export type AvatarPart = keyof Avatar
export type RobotKind = 'rules' | 'ai' | 'off'
export type Pose = 'walk' | 'sit'
export type Facing = 'up' | 'left' | 'down' | 'right'

type Palettes = Record<string, string[]>
const PALETTES = { body: body as Palettes, cloth: cloth as Palettes, hair: hair as Palettes }
const BASE = { body: PALETTES.body.light, hair: PALETTES.hair.orange, cloth: PALETTES.cloth.white }
const EYES: [string, string][] = [['#57cee4', '#6b4a3a'], ['#5686ae', '#4a3226'], ['#2a3c49', '#2a1d18']]
const ROW: Record<Facing, number> = { up: 0, left: 1, down: 2, right: 3 }
export const FRAME = 64
export const SIT_COLUMN = 2
export const WALK_FRAMES = 8
/** The face, cropped from the standing frame that looks at the viewer. */
const HEAD = { x: 16, y: 6, size: 32 }

/** The colour that stands for a choice in the editor's swatches. */
export function swatch(part: AvatarPart, id: string): string | null {
  if (part === 'skin') return PALETTES.body[id]?.[4] ?? null
  if (part === 'hair_color') return PALETTES.hair[id]?.[3] ?? null
  if (part === 'shirt' || part === 'pants' || part === 'shoes') return PALETTES.cloth[id]?.[3] ?? null
  return null
}

const images = new Map<string, Promise<HTMLImageElement>>()
function image(path: string): Promise<HTMLImageElement> {
  let found = images.get(path)
  if (!found) {
    found = new Promise((resolve, reject) => {
      const img = new Image()
      img.onload = () => resolve(img)
      img.onerror = () => reject(new Error(`sprite ${path}`))
      img.src = `/lpc/spritesheets/${path}`
    })
    images.set(path, found)
  }
  return found
}

const rgb = (hex: string) => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16))

function recolour(img: HTMLImageElement, from: string[], to: string[], extra: [string, string][] = []): HTMLCanvasElement {
  const canvas = document.createElement('canvas')
  canvas.width = img.width
  canvas.height = img.height
  const g = canvas.getContext('2d', { willReadFrequently: true })
  if (!g) return canvas
  g.drawImage(img, 0, 0)
  const data = g.getImageData(0, 0, canvas.width, canvas.height)
  const px = data.data
  const pairs = from.map((f, i) => [rgb(f), rgb(to[i])]).concat(extra.map(([f, t]) => [rgb(f), rgb(t)]))
  for (let i = 0; i < px.length; i += 4) {
    if (!px[i + 3]) continue
    const hit = pairs.find(([f]) => Math.abs(px[i] - f[0]) <= 2 && Math.abs(px[i + 1] - f[1]) <= 2 && Math.abs(px[i + 2] - f[2]) <= 2)
    if (hit) [px[i], px[i + 1], px[i + 2]] = hit[1]
  }
  g.putImageData(data, 0, 0)
  return canvas
}

function layers(a: Avatar, pose: Pose): [string, string[], string[], [string, string][]?][] {
  const legs = a.body === 'female' ? 'thin' : 'male'
  const skin = PALETTES.body[a.skin] ?? BASE.body
  return [
    [`body/bodies/${a.body}/${pose}.png`, BASE.body, skin],
    [`feet/shoes/basic/${legs}/${pose}.png`, BASE.cloth, PALETTES.cloth[a.shoes] ?? BASE.cloth],
    [`legs/pants/${legs}/${pose}.png`, BASE.cloth, PALETTES.cloth[a.pants] ?? BASE.cloth],
    [`torso/clothes/longsleeve/longsleeve/${a.body}/${pose}.png`, BASE.cloth, PALETTES.cloth[a.shirt] ?? BASE.cloth],
    [`head/heads/human/${a.body}/${pose}.png`, BASE.body, skin, EYES],
    [`hair/${a.hair}/adult/${pose}.png`, BASE.hair, PALETTES.hair[a.hair_color] ?? BASE.hair],
  ]
}

const sheets = new Map<string, Promise<HTMLCanvasElement>>()
/** The person's whole sheet for a pose (four facings by its frames), composed once per set of choices. */
export function sheet(a: Avatar, pose: Pose): Promise<HTMLCanvasElement> {
  const key = `${JSON.stringify(a)}|${pose}`
  let found = sheets.get(key)
  if (!found) {
    found = Promise.all(layers(a, pose).map(([path, from, to, extra]) => image(path).then(img => recolour(img, from, to, extra))))
      .then(parts => {
        const canvas = document.createElement('canvas')
        canvas.width = parts[0].width
        canvas.height = parts[0].height
        const g = canvas.getContext('2d')
        parts.forEach(part => g?.drawImage(part, 0, 0))
        return canvas
      })
    found.catch(() => sheets.delete(key))
    sheets.set(key, found)
  }
  return found
}

/** One frame of a composed sheet. */
export function drawFrame(g: CanvasRenderingContext2D, composed: HTMLCanvasElement, facing: Facing, column: number, x: number, y: number) {
  g.drawImage(composed, column * FRAME, ROW[facing] * FRAME, FRAME, FRAME, Math.round(x), Math.round(y), FRAME, FRAME)
}

/** The face crop, drawn into a 32 by 32 canvas. */
export function drawHead(g: CanvasRenderingContext2D, composed: HTMLCanvasElement) {
  g.clearRect(0, 0, HEAD.size, HEAD.size)
  g.drawImage(composed, HEAD.x, ROW.down * FRAME + HEAD.y, HEAD.size, HEAD.size, 0, 0, HEAD.size, HEAD.size)
}
export const HEAD_SIZE = HEAD.size

const ROBOT = [
  '.....a......',
  '.....o......',
  '..oooooooo..',
  '.obbbbbbbbo.',
  '.bssssssssb.',
  '.bsesssesb..',
  '.bssssssssb.',
  '.bssmmmmssb.',
  '.obbbbbbbbo.',
  '..oooooooo..',
  '....obbo....',
  '.oobllllboo.',
  'obbbllllbbbo',
  '.obbbbbbbbo.',
  '..obbbbbbo..',
  '...oo..oo...',
]
const ROBOT_COLOURS: Record<RobotKind, Record<string, string>> = {
  rules: { o: '#1d3a4f', b: '#2e8b77', l: '#7fc1ad', s: '#16303f', e: '#bff5e4', m: '#bff5e4', a: '#ffd36b' },
  ai: { o: '#1d3a4f', b: '#6b4fbb', l: '#b9a8ea', s: '#1f1838', e: '#efe8ff', m: '#efe8ff', a: '#ffd36b' },
  off: { o: '#1d3a4f', b: '#8d9aa3', l: '#c5ced4', s: '#30393f', e: '#5d6870', m: '#5d6870', a: '#c0392b' },
}
export const ROBOT_SIZE = { width: 12, height: 16 }

/** A desk's robot, in the colour of what its agent is: green rules, lavender AI, grey when its work is stopped. */
export function drawRobot(g: CanvasRenderingContext2D, kind: RobotKind, x: number, y: number, scale = 1) {
  const colours = ROBOT_COLOURS[kind]
  ROBOT.forEach((line, row) => [...line].forEach((ch, col) => {
    if (ch === '.') return
    g.fillStyle = colours[ch]
    g.fillRect(x + col * scale, y + row * scale, scale, scale)
  }))
}

/** The robot's head as it faces (DC2): its face to the viewer, its back, or its face turned to one side. Rows 4 to 7
 * of `ROBOT`; the rest of the robot is the same from every side. */
const ROBOT_HEADS: Record<Facing, string[]> = {
  down: ROBOT.slice(4, 8),
  up: ['.bbbbbbbbbb.', '.bbbbbbbbbb.', '.bbbbbbbbbb.', '.bbbbbbbbbb.'],
  left: ['.bssssssssb.', '.besssssssb.', '.bssssssssb.', '.bmmssssssb.'],
  right: ['.bssssssssb.', '.bssssssseb.', '.bssssssssb.', '.bssssssmmb.'],
}
/** Its feet through a step: standing, the left foot forward, standing, the right foot forward. */
const ROBOT_FEET = ['...oo..oo...', '...oo.......', '...oo..oo...', '.......oo...']
export const ROBOT_WALK_FRAMES = ROBOT_FEET.length

/** A robot walking (DC2), facing where it goes, at frame `frame` of its step; it rises a pixel between steps. */
export function drawWalkingRobot(g: CanvasRenderingContext2D, kind: RobotKind, facing: Facing, frame: number, x: number, y: number, scale = 1) {
  const step = frame % ROBOT_WALK_FRAMES
  const grid = [...ROBOT.slice(0, 4), ...ROBOT_HEADS[facing], ...ROBOT.slice(8, 15), ROBOT_FEET[step]]
  const colours = ROBOT_COLOURS[kind]
  const rise = step % 2 ? scale : 0
  grid.forEach((line, row) => [...line].forEach((ch, col) => {
    if (ch === '.') return
    g.fillStyle = colours[ch]
    g.fillRect(x + col * scale, y + row * scale - rise, scale, scale)
  }))
}
