import type { Arrival, Handoff, NetworkAgent, NetworkPerson, NetworkTask, OfficeNetwork, Touchpoint } from '../services/panel'

/** Where every card and line of the office's actor network goes (roadmap RA2 step 1), apart from drawing it.
 *
 * - Agents, one row each, in the office's order; a hand-off between consecutive rows is a vertical arrow.
 * - Systems right of their agent: the two most used touchpoints of each row; the rest are counted in `hidden`.
 * - People left of the agents. A person with tasks at one desk sits beside it, stacked with that desk's others; a
 *   person linked to several desks is one tall card in a column further out, placed so that no line crosses a card.
 *   When that cannot be done, they get a seat at each desk instead. More than three people at one desk become one
 *   card with their faces (D-RA4). */

export const SIZES = {
  top: 48, rowH: 112, rowGap: 56, pad: 24, agentW: 208, personW: 168, personH: 112, stackGap: 8, subGap: 40,
  labelZone: 224, touchZone: 216, touchW: 256, touchOne: 56, touchTwo: 44, touchGap: 16,
  maxStack: 3, maxColumns: 3, maxTouch: 2,
}

export type Box = { x: number; y: number; w: number; h: number }
export type PersonCard = Box & { id: string; kind: 'person'; person: NetworkPerson; idle: boolean; repeat: boolean }
export type GroupCard = Box & { id: string; kind: 'group'; desk: string; people: NetworkPerson[] }
export type AgentCard = Box & { id: string; kind: 'agent'; agent: NetworkAgent }
export type TouchCard = Box & { id: string; kind: 'touch'; desk: string; touch: Touchpoint | null; arrival: Arrival | null }
export type LayoutCard = PersonCard | GroupCard | AgentCard | TouchCard

export type EdgeKind = 'task' | 'write' | 'read' | 'failed' | 'handoff'
export type LayoutEdge = {
  id: string; kind: EdgeKind; from: string; to: string; x1: number; y1: number; x2: number; y2: number
  label: Box; tasks?: NetworkTask[]; touch?: Touchpoint; arrival?: Arrival; handoff?: Handoff
}
export type Layout = {
  width: number; height: number; cards: LayoutCard[]; edges: LayoutEdge[]
  /** The touchpoints of each desk not drawn, for the actor panel and the words. */
  hidden: Record<string, number>
  columns: { people: Box | null; agents: Box; systems: Box | null }
}
export type Layers = { people: boolean; systems: boolean }

type Seat = { person: NetworkPerson; idle: boolean; repeat: boolean }
type Tall = { person: NetworkPerson; rows: number[]; column: number }

const activity = (item: { touch: Touchpoint | null; arrival: Arrival | null }) =>
  item.arrival ? item.arrival.count : (item.touch?.done ?? 0) + (item.touch?.failed ?? 0)

/** The rows each person links to: the desks where they decided or hold a task; an idle person at their first seat. */
function personRows(net: OfficeNetwork, rowOf: Map<string, number>) {
  const rows = new Map<number, Set<number>>()
  for (const task of net.tasks) {
    const row = rowOf.get(task.desk)
    if (row === undefined || (task.decided === 0 && task.open === 0)) continue
    rows.set(task.user_id, (rows.get(task.user_id) ?? new Set()).add(row))
  }
  return net.people.flatMap(person => {
    const linked = rows.get(person.user_id)
    if (linked) return [{ person, rows: [...linked].sort((a, b) => a - b), idle: false }]
    const seat = person.desks.map(d => rowOf.get(d)).find(r => r !== undefined)
    return seat === undefined ? [] : [{ person, rows: [seat], idle: true }]
  })
}

/** Stacks beside each desk, and tall cards in columns further out whose lines cross no card. */
function packPeople(people: { person: NetworkPerson; rows: number[]; idle: boolean }[]) {
  const singles = people.filter(p => p.rows.length === 1)
  const multis = people.filter(p => p.rows.length > 1)
    .sort((a, b) => (a.rows.at(-1)! - a.rows[0]) - (b.rows.at(-1)! - b.rows[0]) || a.rows[0] - b.rows[0])
  const seated = new Set<number>()
  for (;;) {
    const stacks = new Map<number, Seat[]>()
    const seat = (row: number, item: Seat) => stacks.set(row, [...(stacks.get(row) ?? []), item])
    singles.forEach(p => seat(p.rows[0], { person: p.person, idle: p.idle, repeat: false }))
    multis.filter(p => seated.has(p.person.user_id))
      .forEach(p => p.rows.forEach((row, i) => seat(row, { person: p.person, idle: false, repeat: i > 0 })))
    const taken = new Set<string>([...stacks.keys()].map(row => `0:${row}`))
    const talls: Tall[] = []
    let failed: number | null = null
    for (const p of multis.filter(m => !seated.has(m.person.user_id))) {
      const span = Array.from({ length: p.rows.at(-1)! - p.rows[0] + 1 }, (_, i) => p.rows[0] + i)
      const column = Array.from({ length: SIZES.maxColumns }, (_, k) => k).find(k =>
        span.every(row => !taken.has(`${k}:${row}`))
        && p.rows.every(row => Array.from({ length: k }, (_, j) => j).every(j => !taken.has(`${j}:${row}`))))
      if (column === undefined) { failed = p.person.user_id; break }
      span.forEach(row => taken.add(`${column}:${row}`))
      talls.push({ person: p.person, rows: p.rows, column })
    }
    if (failed === null) return { stacks, talls }
    seated.add(failed)
  }
}

export function actorLayout(net: OfficeNetwork, layers: Layers): Layout {
  const rowOf = new Map(net.agents.map((a, i) => [a.key, i]))
  const { stacks, talls } = layers.people ? packPeople(personRows(net, rowOf)) : { stacks: new Map<number, Seat[]>(), talls: [] }
  const groups = new Set([...stacks].filter(([, seats]) => seats.length > SIZES.maxStack).map(([row]) => row))

  const rowH = net.agents.map((_, row) => {
    const n = groups.has(row) ? 1 : stacks.get(row)?.length ?? 0
    return Math.max(SIZES.rowH, n * SIZES.personH + Math.max(0, n - 1) * SIZES.stackGap)
  })
  const rowY: number[] = []
  rowH.forEach((_, row) => rowY.push(row === 0 ? SIZES.top : rowY[row - 1] + rowH[row - 1] + SIZES.rowGap))
  const mid = (row: number) => rowY[row] + rowH[row] / 2

  const columns = Math.max(stacks.size > 0 ? 1 : 0, ...talls.map(t => t.column + 1))
  const peopleW = columns * SIZES.personW + Math.max(0, columns - 1) * SIZES.subGap
  const agentX = SIZES.pad + (columns > 0 ? peopleW + SIZES.labelZone : 0)
  const touchX = agentX + SIZES.agentW + SIZES.touchZone
  const columnX = (k: number) => SIZES.pad + (columns - 1 - k) * (SIZES.personW + SIZES.subGap)

  const cards: LayoutCard[] = []
  const edges: LayoutEdge[] = []
  const hidden: Record<string, number> = {}
  const tasksAt = (userIds: number[], desk: string) => net.tasks.filter(t => userIds.includes(t.user_id) && t.desk === desk
    && (t.decided > 0 || t.open > 0))
  const taskEdge = (from: LayoutCard, y: number, desk: string, tasks: NetworkTask[]) => {
    if (tasks.length === 0) return
    edges.push({ id: `task:${from.id}:${desk}`, kind: 'task', from: from.id, to: `agent:${desk}`,
      x1: from.x + from.w, y1: y, x2: agentX, y2: y, tasks,
      label: { x: agentX - SIZES.labelZone + 8, y: y - 42, w: SIZES.labelZone - 16, h: 34 } })
  }

  net.agents.forEach((agent, row) => {
    cards.push({ id: `agent:${agent.key}`, kind: 'agent', agent, x: agentX, y: rowY[row], w: SIZES.agentW, h: rowH[row] })
    const next = net.agents[row + 1]
    const handoff = next && net.edges.find(e => e.from === agent.key && e.to === next.key)
    if (handoff) {
      const x = agentX + SIZES.agentW / 2
      const y1 = rowY[row] + rowH[row]
      edges.push({ id: `handoff:${agent.key}`, kind: 'handoff', from: `agent:${agent.key}`, to: `agent:${next.key}`,
        x1: x, y1, x2: x, y2: rowY[row + 1], handoff, label: { x: x + 12, y: y1 + SIZES.rowGap / 2 - 8, w: 88, h: 16 } })
    }
  })

  for (const [row, seats] of stacks) {
    const desk = net.agents[row].key
    if (groups.has(row)) {
      const card: GroupCard = { id: `group:${desk}`, kind: 'group', desk, people: seats.map(s => s.person),
        x: columnX(0), y: mid(row) - SIZES.personH / 2, w: SIZES.personW, h: SIZES.personH }
      cards.push(card)
      taskEdge(card, mid(row), desk, tasksAt(seats.map(s => s.person.user_id), desk))
      continue
    }
    const total = seats.length * SIZES.personH + (seats.length - 1) * SIZES.stackGap
    seats.forEach((seat, i) => {
      const card: PersonCard = { id: `person:${seat.person.user_id}${seat.repeat ? `@${desk}` : ''}`, kind: 'person',
        person: seat.person, idle: seat.idle, repeat: seat.repeat, x: columnX(0),
        y: mid(row) - total / 2 + i * (SIZES.personH + SIZES.stackGap), w: SIZES.personW, h: SIZES.personH }
      cards.push(card)
      taskEdge(card, card.y + card.h / 2, desk, tasksAt([seat.person.user_id], desk))
    })
  }
  for (const tall of talls) {
    const first = tall.rows[0]
    const last = tall.rows.at(-1)!
    const card: PersonCard = { id: `person:${tall.person.user_id}`, kind: 'person', person: tall.person, idle: false,
      repeat: false, x: columnX(tall.column), y: rowY[first], w: SIZES.personW, h: rowY[last] + rowH[last] - rowY[first] }
    cards.push(card)
    tall.rows.forEach(row => taskEdge(card, mid(row), net.agents[row].key, tasksAt([tall.person.user_id], net.agents[row].key)))
  }

  if (layers.systems) {
    net.agents.forEach((agent, row) => {
      const items = [
        ...net.arrivals.filter(a => a.desk === agent.key).map(arrival => ({ touch: null, arrival })),
        ...net.touchpoints.filter(t => t.desk === agent.key).map(touch => ({ touch, arrival: null })),
      ].map((item, order) => ({ ...item, order })).sort((a, b) => activity(b) - activity(a) || a.order - b.order)
      const shown = items.slice(0, SIZES.maxTouch)
      if (items.length > shown.length) hidden[agent.key] = items.length - shown.length
      const h = shown.length === 1 ? SIZES.touchOne : SIZES.touchTwo
      shown.forEach((item, i) => {
        const y = shown.length === 1 ? mid(row) : mid(row) + (i === 0 ? -1 : 1) * (SIZES.touchGap / 2 + h / 2)
        const key = item.arrival ? `arrival:${agent.key}:${item.arrival.system}`
          : `touch:${agent.key}:${item.touch!.system}:${item.touch!.access}:${item.touch!.place ?? ''}`
        const card: TouchCard = { id: key, kind: 'touch', desk: agent.key, touch: item.touch, arrival: item.arrival,
          x: touchX, y: y - h / 2, w: SIZES.touchW, h }
        cards.push(card)
        const reads = item.arrival !== null || item.touch!.access === 'read'
        const kind: EdgeKind = (item.touch?.failed ?? 0) > 0 ? 'failed' : reads ? 'read' : 'write'
        edges.push({ id: `edge:${key}`, kind, from: `agent:${agent.key}`, to: key,
          x1: agentX + SIZES.agentW, y1: y, x2: touchX, y2: y, touch: item.touch ?? undefined, arrival: item.arrival ?? undefined,
          label: { x: agentX + SIZES.agentW + 8, y: y - 24, w: SIZES.touchZone - 16, h: 16 } })
      })
    })
  }

  const last = net.agents.length - 1
  const height = (last >= 0 ? rowY[last] + rowH[last] : SIZES.top) + SIZES.pad
  const width = (layers.systems ? touchX + SIZES.touchW : agentX + SIZES.agentW) + SIZES.pad
  return {
    width, height, cards, edges, hidden,
    columns: {
      people: columns > 0 ? { x: SIZES.pad, y: 0, w: peopleW, h: height } : null,
      agents: { x: agentX, y: 0, w: SIZES.agentW, h: height },
      systems: layers.systems ? { x: touchX, y: 0, w: SIZES.touchW, h: height } : null,
    },
  }
}
