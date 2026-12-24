// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { LocaleProvider } from '../locale'
import ActorNetwork from './ActorNetwork'

const AVATAR = { body: 'female', skin: 'bronze', hair: 'bob', hair_color: 'black', shirt: 'teal', pants: 'navy', shoes: 'brown' }
const STEP = (node: string, verb: string, done: number, failed = 0, phrase: string | null = null) =>
  ({ node, verb, phrase, title: node, done, failed })
/** Two desks: Rita receives the e-mails and records the case; the Leitor reads the case folder, and Bia decides its conflicts. */
const NETWORK = {
  days: 7, since: '2026-12-15T12:00:00+00:00', desks: [], total: 3, actions: 11, case_id: null, case_code: null,
  agents: [{ key: 'recepcao', title: 'Recepção', agent: { name: 'Rita', kind: 'rules', does: 'Recebe os ofícios' }, queue: 0 },
    { key: 'controladoria', title: 'Controladoria', agent: { name: 'Leitor', kind: 'ai', does: 'Lê os documentos' }, queue: 2 }],
  people: [{ user_id: 4, name: 'Bia Souza', avatar: AVATAR, you: false, removed: false, functions: ['Advogada'], desks: ['controladoria'], decided: 2, open: 1 }],
  tasks: [{ user_id: 4, desk: 'controladoria', titles: ['Verificação de conflito'], decided: 2, open: 1,
    outcomes: [{ node: 'conflict', outcome: 'cleared', phrase: null, label: 'Sem conflito', count: 2 }] }],
  touchpoints: [
    { desk: 'recepcao', system: 'andar42', access: 'write', place: null, protected: false, done: 2, failed: 0, steps: [STEP('register', 'created', 2)] },
    { desk: 'controladoria', system: 'drive', access: 'read', place: 'pasta do caso', protected: false, done: 3, failed: 1,
      steps: [STEP('extract', 'extracted', 3, 1, 'Leu o ofício')] }],
  arrivals: [{ desk: 'recepcao', system: 'gmail', source: 'mailbox', count: 5 }],
  systems: [{ key: 'drive', state: 'failing' }, { key: 'gmail', state: 'ok' }, { key: 'andar42', state: 'ok' }],
  edges: [{ from: 'recepcao', to: 'controladoria', count: 3, approval: false }],
}
const FAILURE = { id: 9, at: new Date().toISOString(), verb: 'failed', object_type: 'run', object_id: '13', outcome: 'error', simulation: false,
  actor: { kind: 'system' }, term: null, phrase: null, task_title: null, to: null, desk: { key: 'controladoria', title: 'Controladoria' },
  case: { id: 7, code: 'OF-2025-0001' } }

function stubServer() {
  const fetchMock = vi.fn(async (path: string) => {
    const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
    if (path.startsWith('/api/v1/office/2/network?')) {
      if (path.includes('days=1')) return json({ data: { ...NETWORK, actions: 0, people: [], tasks: [], touchpoints: [], arrivals: [], edges: [] } })
      if (path.includes('case_id=7')) return json({ data: { ...NETWORK, case_id: 7, case_code: 'OF-2025-0001' } })
      return json({ data: NETWORK })
    }
    if (path.startsWith('/api/v1/office/2/events?')) return json({ data: [FAILURE], next_cursor: null })
    if (path.startsWith('/api/v1/cases?search=')) return json({ data: [{ id: 7, code: 'OF-2025-0001', reference: null, title: 'Cível',
      status: 'open', simulated: false, folder_id: null, opened_at: null }] })
    return new Response('{}', { status: 404 })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

const show = (props: { caseId?: number; showHealth?: boolean } = {}) =>
  render(<LocaleProvider><ActorNetwork projectId={2} {...props} /></LocaleProvider>)
/** The drawing, once its cards are shown (its box is there a moment before them). */
const drawing = async () => {
  await screen.findByTestId('network-view')
  return within(screen.getByRole('group', { name: 'Rede do escritório: pessoas, agentes e sistemas' }))
}
const panel = () => within(screen.getByRole('complementary', { name: /^Ator escolhido/ }))

describe('the office actor network (roadmap RA2 to RA4)', () => {
  beforeEach(() => { window.history.replaceState(null, '', '/office/network') })
  afterEach(() => { cleanup(); vi.unstubAllGlobals() })

  it('draws people with their faces and names, agents and the systems they touch, with each line\'s words', async () => {
    stubServer()
    show()
    const net = await drawing()
    const bia = net.getByRole('button', { name: 'Bia Souza, Advogada' })
    expect(within(bia).getByText('Bia Souza')).toBeTruthy()
    expect(net.getByRole('button', { name: 'Leitor, Controladoria' }).textContent).toContain('Fila · 2')
    expect(net.getByRole('button', { name: 'Drive · pasta do caso' }).textContent).toContain('conexão com falha')
    expect(net.getByRole('button', { name: 'Gmail' })).toBeTruthy()
    expect(net.getByText('Verificação de conflito')).toBeTruthy()
    expect(net.getByText('2 decidida(s) · 1 aberta(s)')).toBeTruthy()
    expect(net.getByText('recebeu · 5')).toBeTruthy()
    expect(net.getByText(/· 1 falha\(s\)/)).toBeTruthy()
    expect(screen.getByText('11 ação(ões) no período, do que você pode ver')).toBeTruthy()
    expect(screen.getByText('O agente lê do sistema')).toBeTruthy()
  })

  it('gives the same network in words, agent by agent', async () => {
    stubServer()
    show()
    const words = within((await screen.findByRole('heading', { name: 'A rede em texto' })).closest('section') as HTMLElement)
    expect(words.getAllByRole('listitem').map(li => li.textContent)).toEqual([
      'Recebe de Gmail: 5 entrada(s)', 'Escreve em Andar 42: 2 vez(es)', 'Passou 3 caso(s) para Controladoria',
      'Bia Souza: Verificação de conflito, 2 decidida(s) · 1 aberta(s)', 'Na fila, sem pessoa: 2 tarefa(s)',
      'Lê de Drive · pasta do caso: 3 vez(es), 1 falha(s)'])
  })

  it('hides people or systems with the layer toggles, and says when the period has no action', async () => {
    stubServer()
    show()
    const net = await drawing()
    fireEvent.click(screen.getByRole('button', { name: 'Pessoas', pressed: true }))
    expect(net.queryByRole('button', { name: 'Bia Souza, Advogada' })).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Sistemas', pressed: true }))
    expect(net.queryByRole('button', { name: 'Gmail' })).toBeNull()
    expect(net.getByRole('button', { name: 'Rita, Recepção' })).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Hoje' }))
    expect(await screen.findByText('Nenhuma ação neste período.')).toBeTruthy()
  })

  it('opens a person\'s panel with their decisions and a link to their events, kept in the address, and closes it with Escape', async () => {
    stubServer()
    show()
    const bia = (await drawing()).getByRole('button', { name: 'Bia Souza, Advogada' })
    fireEvent.click(bia)
    expect(bia.getAttribute('aria-pressed')).toBe('true')
    expect(panel().getByRole('heading', { name: 'Bia Souza' })).toBeTruthy()
    expect(panel().getByText('Sem conflito: 2')).toBeTruthy()
    expect(panel().getByText('1 tarefa(s) aberta(s)')).toBeTruthy()
    expect(panel().getByRole('link', { name: 'Ver os eventos' }).getAttribute('href')).toBe('/events?project=2&who=member%3A4')
    expect(new URLSearchParams(window.location.search).get('actor')).toBe('member:4')

    fireEvent.keyDown(bia, { key: 'Escape' })
    expect(screen.queryByRole('complementary', { name: /^Ator escolhido/ })).toBeNull()
    expect(new URLSearchParams(window.location.search).get('actor')).toBeNull()
  })

  it('shows an agent\'s actions, its last failure and its links, with the project health for whoever sees it', async () => {
    stubServer()
    show({ showHealth: true })
    fireEvent.click((await drawing()).getByRole('button', { name: 'Leitor, Controladoria' }))
    expect(panel().getByText('Leu o ofício')).toBeTruthy()
    expect(panel().getByText('2 tarefa(s) na fila, sem pessoa')).toBeTruthy()
    expect(await panel().findByText(/O fluxo falhou · OF-2025-0001/)).toBeTruthy()
    expect(panel().getByRole('link', { name: 'Ver os eventos' }).getAttribute('href')).toBe('/events?project=2&who=agent%3Acontroladoria')
    expect(panel().getByRole('link', { name: 'Ver na saúde do projeto' }).getAttribute('href')).toBe('/project-health?project=2')
    fireEvent.click(panel().getByRole('button', { name: 'Fechar' }))
    expect(screen.queryByRole('complementary', { name: /^Ator escolhido/ })).toBeNull()
  })

  it('opens the system named in the address with the agents that use it', async () => {
    stubServer()
    window.history.replaceState(null, '', '/office/network?actor=system:drive')
    show()
    await drawing()
    expect(panel().getByRole('heading', { name: 'Drive' })).toBeTruthy()
    expect(panel().getByText('conexão com falha')).toBeTruthy()
    expect(panel().getByText('Leitor lê · Drive · pasta do caso')).toBeTruthy()
  })

  it('zooms with the wheel and the buttons, drags with the right button only, and fits the whole network again', async () => {
    stubServer()
    // jsdom has no PointerEvent: without one the events would lose their button and coordinates.
    vi.stubGlobal('PointerEvent', class extends MouseEvent {
      pointerId: number
      constructor(type: string, init: PointerEventInit = {}) { super(type, init); this.pointerId = init.pointerId ?? 0 }
    })
    // jsdom lays nothing out: the drawing's box gets a size, so the view fits the network at its own size.
    const sizes = { clientWidth: 1200, clientHeight: 700 }
    for (const [name, value] of Object.entries(sizes)) Object.defineProperty(HTMLElement.prototype, name, { configurable: true, get: () => value })
    try {
      show()
      await drawing()
      const view = screen.getByTestId('network-view')
      const box = screen.getByRole('group', { name: 'Rede do escritório: pessoas, agentes e sistemas' })
      const fitted = view.style.transform
      expect(fitted).toContain('scale(1)')

      fireEvent.wheel(box, { deltaY: -100, clientX: 0, clientY: 0 })
      expect(view.style.transform).toMatch(/scale\(1\.16/)
      fireEvent.click(screen.getByRole('button', { name: 'Afastar' }))
      expect(view.style.transform).toMatch(/scale\(0\.92/)

      const before = view.style.transform.match(/translate\((-?[\d.]+)px, (-?[\d.]+)px\)/)!.slice(1).map(Number)
      // The left button does not drag.
      fireEvent.pointerDown(box, { button: 0, clientX: 100, clientY: 100, pointerId: 1 })
      fireEvent.pointerMove(box, { clientX: 150, clientY: 130, pointerId: 1 })
      fireEvent.pointerUp(box, { pointerId: 1 })
      expect(box.className).toContain('cursor-grab')
      fireEvent.pointerDown(box, { button: 2, clientX: 100, clientY: 100, pointerId: 1 })
      expect(box.className).toContain('cursor-grabbing')
      fireEvent.pointerMove(box, { clientX: 150, clientY: 130, pointerId: 1 })
      fireEvent.pointerUp(box, { pointerId: 1 })
      expect(box.className).not.toContain('cursor-grabbing')
      const after = view.style.transform.match(/translate\((-?[\d.]+)px, (-?[\d.]+)px\)/)!.slice(1).map(Number)
      expect([after[0] - before[0], after[1] - before[1]]).toEqual([50, 30])

      fireEvent.click(screen.getByRole('button', { name: 'Ver a rede inteira' }))
      expect(view.style.transform).toBe(fitted)
    } finally {
      for (const name of Object.keys(sizes)) delete (HTMLElement.prototype as unknown as Record<string, unknown>)[name]
    }
  })

  it('follows one case and stops following it', async () => {
    const calls = stubServer()
    show()
    await drawing()
    fireEvent.change(screen.getByRole('searchbox', { name: /Seguir um caso/ }), { target: { value: 'OF-2025' } })
    fireEvent.click(await screen.findByRole('button', { name: /OF-2025-0001/ }))
    expect(await screen.findByText('Seguindo o caso OF-2025-0001')).toBeTruthy()
    expect(calls.mock.calls.some(([path]) => String(path).includes('case_id=7'))).toBe(true)
    expect(new URLSearchParams(window.location.search).get('follow')).toBe('7')

    fireEvent.click(screen.getByRole('button', { name: 'Parar de seguir' }))
    expect(await screen.findByRole('searchbox', { name: /Seguir um caso/ })).toBeTruthy()
    expect(new URLSearchParams(window.location.search).get('follow')).toBeNull()
  })

  it('on the case page follows that case without the search, and says when the network cannot be read', async () => {
    const calls = stubServer()
    show({ caseId: 7 })
    await drawing()
    expect(screen.queryByRole('searchbox', { name: /Seguir um caso/ })).toBeNull()
    expect(calls.mock.calls.every(([path]) => !String(path).includes('/network?') || String(path).includes('case_id=7'))).toBe(true)
    cleanup()

    vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 500 })))
    show()
    expect(await screen.findByRole('alert')).toBeTruthy()
  })
})
