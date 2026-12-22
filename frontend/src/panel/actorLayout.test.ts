import { describe, expect, it } from 'vitest'
import type { NetworkPerson, NetworkTask, OfficeNetwork, Touchpoint } from '../services/panel'
import { actorLayout, type LayoutCard, type LayoutEdge } from './actorLayout'

const DESKS = ['recepcao', 'cadastro', 'arquivo', 'controladoria', 'assistencia', 'secretaria']
const person = (user_id: number, name: string, desks: string[]): NetworkPerson => ({
  user_id, name, avatar: null, you: false, removed: false, functions: [], desks, decided: 1, open: 0 })
const task = (user_id: number, desk: string, decided = 1): NetworkTask => ({ user_id, desk, titles: ['T'], decided, open: 0, outcomes: [] })
const touch = (desk: string, system: Touchpoint['system'], done: number, access: Touchpoint['access'] = 'write'): Touchpoint => ({
  desk, system, access, place: system, protected: false, done, failed: 0, steps: [] })

/** The team of the agreed mock: Ana Lima at three desks, one person at each of three others. */
function network(extra: Partial<OfficeNetwork> = {}): OfficeNetwork {
  return {
    days: 7, since: '', desks: [], total: 0, actions: 0, case_id: null, case_code: null, systems: [], arrivals: [],
    agents: DESKS.map(key => ({ key, title: key, agent: { name: key, kind: 'rules', does: '' }, queue: 0 })),
    edges: [{ from: 'recepcao', to: 'cadastro', count: 7, approval: true }, { from: 'arquivo', to: 'cadastro', count: 4, approval: false }],
    people: [person(1, 'Ana Lima', ['recepcao', 'arquivo', 'controladoria', 'secretaria']), person(2, 'Rafael', ['cadastro']),
      person(3, 'Beatriz', ['assistencia']), person(4, 'Marina', ['secretaria'])],
    tasks: [task(1, 'recepcao'), task(1, 'arquivo'), task(1, 'controladoria'), task(1, 'secretaria', 0),
      task(2, 'cadastro'), task(3, 'assistencia'), task(4, 'secretaria')],
    touchpoints: [], ...extra,
  }
}

const card = (cards: LayoutCard[], id: string) => cards.find(c => c.id === id)!
/** Whether a horizontal line passes over a card other than the two it joins. */
const crosses = (edge: LayoutEdge, cards: LayoutCard[]) => cards.some(c => c.id !== edge.from && c.id !== edge.to
  && c.y < edge.y1 && edge.y1 < c.y + c.h && c.x < Math.max(edge.x1, edge.x2) && Math.min(edge.x1, edge.x2) < c.x + c.w)

describe('actorLayout (roadmap RA2 step 1)', () => {
  it('seats Rafael beside his desk and Ana one column further, tall across her desks, with no line over a card', () => {
    const { cards, edges } = actorLayout(network(), { people: true, systems: true })
    const ana = card(cards, 'person:1')
    const rafael = card(cards, 'person:2')
    expect(ana.x).toBeLessThan(rafael.x)
    expect(ana.y).toBe(card(cards, 'agent:recepcao').y)
    expect(ana.y + ana.h).toBe(card(cards, 'agent:controladoria').y + card(cards, 'agent:controladoria').h)
    expect(edges.filter(e => e.from === 'person:1').map(e => e.to)).toEqual(['agent:recepcao', 'agent:arquivo', 'agent:controladoria'])
    expect(edges.filter(e => e.kind === 'task').some(e => crosses(e, cards))).toBe(false)
  })

  it('gives a person a seat at each desk when a line would cross a colleague', () => {
    const tasks = network().tasks.map(t => t.user_id === 1 && t.desk === 'secretaria' ? { ...t, decided: 2 } : t)
    const { cards, edges } = actorLayout(network({ tasks }), { people: true, systems: true })
    expect(cards.filter(c => c.kind === 'person' && c.person.user_id === 1)).toHaveLength(4)
    expect(card(cards, 'person:1@secretaria').y).not.toBe(card(cards, 'person:4').y)  // stacked with Marina
    expect(edges.filter(e => e.kind === 'task').some(e => crosses(e, cards))).toBe(false)
  })

  it('groups more than three people of one desk into one card with their faces (D-RA4)', () => {
    const many = [5, 6, 7, 8].map(id => person(id, `P${id}`, ['cadastro']))
    const { cards, edges } = actorLayout(network({ people: many, tasks: many.map(p => task(p.user_id, 'cadastro')) }),
      { people: true, systems: true })
    const group = card(cards, 'group:cadastro')
    expect(group.kind === 'group' && group.people.map(p => p.name)).toEqual(['P5', 'P6', 'P7', 'P8'])
    expect(edges.find(e => e.from === 'group:cadastro')?.tasks).toHaveLength(4)
  })

  it('draws the two most used touchpoints of a row and counts the rest', () => {
    const touchpoints = [touch('arquivo', 'andar42', 0), touch('arquivo', 'drive', 6), touch('arquivo', 'sheets', 5)]
    const { cards, hidden, edges } = actorLayout(network({ touchpoints, arrivals: [{ desk: 'recepcao', system: 'gmail', source: 'gmail', count: 9 }] }),
      { people: true, systems: true })
    expect(cards.filter(c => c.kind === 'touch' && c.desk === 'arquivo').map(c => c.kind === 'touch' && c.touch?.system)).toEqual(['drive', 'sheets'])
    expect(hidden).toEqual({ arquivo: 1 })
    expect(edges.find(e => e.to === 'arrival:recepcao:gmail')?.kind).toBe('read')
  })

  it('hides a layer, and draws only the hand-offs between consecutive desks', () => {
    const { cards, edges, columns } = actorLayout(network({ touchpoints: [touch('arquivo', 'drive', 1)] }), { people: false, systems: false })
    expect(cards.every(c => c.kind === 'agent')).toBe(true)
    expect(columns.people).toBeNull()
    expect(edges.map(e => e.id)).toEqual(['handoff:recepcao'])
  })
})
