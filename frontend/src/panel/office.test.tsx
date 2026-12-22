// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'
import { reloadPage } from '../services/navigation'
import { REFRESH_MS } from './PanelPage'

vi.mock('../services/navigation', () => ({ reloadPage: vi.fn() }))

const SESSION = { user: { id: 1, email: 'bia@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: [] }
const TRIAGE = { id: 40, run_id: 4, node: 'triage', title: 'Triagem da entrada', role: 'controladoria', decisions: ['existing', 'new'],
  bound_digest: 'a'.repeat(64), due_at: '2026-12-21T20:00:00+00:00', risk: 'late', status: 'open', decision: null, simulation: false,
  entry: null, project_id: 2, desk: 'recepcao', case: null, approval: false, decidable: true }
const CONFLICT = { ...TRIAGE, id: 41, run_id: 5, node: 'conflict', title: 'Verificação de conflito', risk: 'on_time', desk: 'cadastro' }
const DESKS = [
  { key: 'recepcao', title: 'Recepção', state: 'awaiting_data', tasks: 1, late: 1, stalled: 0 },
  { key: 'cadastro', title: 'Cadastro', state: 'awaiting_data', tasks: 1, late: 0, stalled: 0 },
  { key: 'arquivo', title: 'Arquivo', state: 'failure', tasks: 0, late: 0, stalled: 1 },
]
const OFFICE = { revision: 'r1', generated_at: '2026-12-21T12:00:00+00:00', items: [TRIAGE, CONFLICT],
  stalled: [{ run_id: 6, project_id: 2, status: 'suspended', node: 'file', desk: 'arquivo', simulation: false }],
  project: { id: 2, name: 'Ofícios' }, columns: 3, desks: DESKS, unplaced: 0 }
// The triage of run 4 was decided: the run now waits on the conflict check at the registry desk.
const MOVED = { ...OFFICE, revision: 'r2', items: [{ ...CONFLICT, id: 42, run_id: 4 }, CONFLICT],
  desks: [{ ...DESKS[0], state: 'free', tasks: 0, late: 0 }, { ...DESKS[1], tasks: 2 }, DESKS[2]] }

const AVATAR = { body: 'female', skin: 'bronze', hair: 'bob', hair_color: 'black', shirt: 'teal', pants: 'navy', shoes: 'brown' }
const RULES = { name: 'Triador', kind: 'rules', does: 'Cruza a entrada com os casos.' }
const TEAM = [
  { key: 'recepcao', title: 'Recepção', agent: RULES, people: [{ user_id: 1, name: 'Bia', avatar: AVATAR, you: true }] },
  { key: 'cadastro', title: 'Cadastro', agent: { ...RULES, name: 'Cadastrador' }, people: [] },
  { key: 'arquivo', title: 'Arquivo', agent: { name: 'Leitor', kind: 'ai', does: 'Lê o ofício com o modelo.' }, people: [] },
]
const LEITOR = { name: 'Leitor', kind: 'ai', does: 'Lê o ofício com o modelo.' }
const BIA = { kind: 'person', user_id: 1, name: 'Bia', avatar: AVATAR, you: true, carteira_id: null, profession: 'Advogada', seniority: 'Sênior' }
// The room's stations (OR1): Bia sits at Controladoria with two agents, and at Aprovação; Redação has nobody yet.
const STATIONS = [
  { key: 'controladoria', title: 'Controladoria', roles: ['controladoria'], separate_from: [], members: [
    { ...BIA, grant_id: 7, role: 'controladoria' },
    { kind: 'agent', key: 'arquivo', name: 'Leitor', agent: LEITOR, desk: 'arquivo', desk_title: 'Arquivo', profession: 'Paralegal', seniority: null },
    { kind: 'agent', key: 'recepcao', name: 'Triador', agent: RULES, desk: 'recepcao', desk_title: 'Recepção' },
    { kind: 'agent', key: 'cadastro', name: 'Cadastrador', agent: { ...RULES, name: 'Cadastrador' }, desk: 'cadastro', desk_title: 'Cadastro' }] },
  { key: 'redacao', title: 'Redação', roles: ['redacao'], separate_from: ['aprovacao'], members: [] },
  { key: 'aprovacao', title: 'Aprovação', roles: ['external_approver'], separate_from: ['redacao'], members: [
    { ...BIA, grant_id: 8, role: 'external_approver' }] },
]

const NO_MESSAGES = { data: [], next_cursor: null, unread: 0 }
// The data center (DC0): two systems and an assistant; no trips at the first reading.
const DATA_CENTER = { racks: [{ key: 'drive', kind: 'system', state: 'ok' }, { key: 'model', kind: 'system', state: 'missing' },
  { key: 'claude-ai', kind: 'ai_client', label: 'Claude', state: 'ok', last_call_at: null }], trips: [], cursor: 10 }
// The Controladoria's open work (EN3): the triage, with Bia; the counts are of every row the reader sees.
const AREA_WORK = { data: [{ ...TRIAGE, assignee_user_id: 1, assignee: { user_id: 1, name: 'Bia', avatar: AVATAR } }], next: null,
  counts: { open: 1, late: 1, soon: 0, unassigned: 0 } }
const ROUTED = { id: 3, at: new Date().toISOString(), verb: 'routed', object_type: 'task', object_id: null, outcome: null, simulation: false,
  actor: { kind: 'agent', key: 'recepcao', name: 'Triador', agent_kind: 'rules' }, term: null, phrase: null, task_title: 'Verificação de conflito',
  to: { role: 'conflitos', label: 'Conflitos', person: null }, desk: { key: 'recepcao', title: 'Recepção' }, case: null }

function stubServer(offices = [OFFICE], session: unknown = SESSION, stations: unknown = STATIONS, inbox: unknown = NO_MESSAGES,
  centers: unknown[] = [DATA_CENTER]) {
  let reads = 0
  let centerReads = 0
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
    if (path === '/api/v1/access-grants/7/function' && init?.method === 'PUT') return json({ data: { id: 7 } })
    if (path === '/api/v1/auth/session') return json(session)
    if (path === '/api/v1/auth/tenants') return json({ data: [] })
    if (path === '/api/v1/office') return json({ data: [{ id: 2, name: 'Ofícios', template_key: 'juridico_oficios' }] })
    // A manager reads the whole team's office (D-PU5); the test's office is the same for both scopes.
    if (path === '/api/v1/office/2' || path === '/api/v1/office/2?scope=office') return json({ data: offices[Math.min(reads++, offices.length - 1)] })
    if (path === '/api/v1/office/2/team') return json({ data: TEAM })
    if (path.startsWith('/api/v1/office/2/data-center')) return json({ data: centers[Math.min(centerReads++, centers.length - 1)] })
    if (path === '/api/v1/office/2/stations') return json({ data: stations })
    if (path.startsWith('/api/v1/office/2/network?')) return json({ data: { days: 7, since: '2026-12-14T12:00:00+00:00', desks: TEAM,
      total: 0, edges: [], case_id: null, case_code: null, people: [], tasks: [], touchpoints: [], arrivals: [], systems: [],
      agents: [{ key: 'recepcao', title: 'Recepção', agent: { name: 'Triador', kind: 'rules', does: '' }, queue: 0 }],
      actions: path.includes('days=1') ? 0 : 4 } })
    if (path === '/api/v1/tasks/queue') return json({ data: [TRIAGE, CONFLICT], next: null, revision: 'r1', total: 2 })
    if (path === '/api/v1/tasks/40') return json({ data: { ...TRIAGE, bound: {}, candidates: [] } })
    if (path === '/api/v1/alerts') return json({ data: [] })
    if (path.startsWith('/api/v1/messages?')) return json(inbox)
    if (path === '/api/v1/office/2/stations/controladoria/tasks') return json(AREA_WORK)
    if (path.startsWith('/api/v1/office/2/events?')) return json({ data: path.includes('agent=recepcao') ? [ROUTED] : [], next_cursor: null })
    if (path === '/api/v1/office/2/messages' && init?.method === 'POST') return new Response(JSON.stringify({ data: { id: 9 } }), { status: 201 })
    if (/^\/api\/v1\/messages\/\d+\/read$/.test(path) && init?.method === 'POST') return new Response(null, { status: 204 })
    return new Response('{}', { status: 404 })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function renderAt(path: string) {
  window.history.replaceState(null, '', path)
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

const desks = () => within(screen.getByRole('group', { name: 'Mesas do escritório' }))
const room = () => screen.findByRole('group', { name: /^Sala do escritório\./ })
const toggle = () => within(screen.getByRole('navigation', { name: 'Ver o trabalho como' }))
const tabs = () => within(screen.getByRole('navigation', { name: 'Áreas' }))
const noSwitch = () => expect(screen.queryByRole('navigation', { name: 'Ver o trabalho como' })).toBeNull()

beforeEach(() => { window.localStorage.clear() })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); window.history.replaceState(null, '', '/') })

describe('office', () => {
  it('hangs each step\'s sign on its agent\'s desk with its state and no counts, and a desk lists its tasks and its stalled runs', async () => {
    stubServer()
    renderAt('/office')
    const recepcao = await screen.findByRole('button', { name: /Recepção/ })
    expect(recepcao.textContent).toContain('Aguardando dados')
    expect(desks().getAllByRole('button').map(sign => sign.textContent).join(' ')).not.toMatch(/tarefa|atrasada/)
    expect(desks().getByRole('button', { name: /Arquivo/ }).textContent).toContain('Com falha')

    fireEvent.click(desks().getByRole('button', { name: /Arquivo/ }))
    expect((await screen.findByRole('status')).textContent).toContain('Execução 6 suspensa')
    expect(window.location.search).toBe('?desk=arquivo')

    fireEvent.click(desks().getByRole('button', { name: /Recepção/ }))
    fireEvent.click(await screen.findByRole('button', { name: /Triagem da entrada/ }))
    expect(await screen.findByRole('heading', { name: 'Triagem da entrada' })).toBeTruthy()
    expect(window.location.search).toBe('?desk=recepcao&task=40')
  })

  it('opens one of the person\'s tasks on its desk from the side column over the room', async () => {
    stubServer()
    renderAt('/office')
    await room()

    const mine = (await screen.findByRole('heading', { name: 'Minhas tarefas' })).closest('[data-slot="card"]') as HTMLElement
    fireEvent.click(within(mine).getByRole('link', { name: /Triagem da entrada/ }))
    expect(await screen.findByRole('heading', { name: 'Triagem da entrada' })).toBeTruthy()
    expect(desks().getByRole('button', { name: /Recepção/ }).getAttribute('aria-pressed')).toBe('true')
    expect(window.location.search).toBe('?desk=recepcao&task=40')
  })

  it('opens on the room, and a desk shows who works there and its agent', async () => {
    stubServer()
    renderAt('/office')
    expect(await screen.findByRole('img', { name: /Desenho da sala/ })).toBeTruthy()
    expect(tabs().getByRole('link', { name: 'Escritório', current: 'page' })).toBeTruthy()
    noSwitch()  // only the Painel has views to switch (D-PU2)
    expect(screen.getByRole('heading', { level: 1, name: 'Escritório: Ofícios' })).toBeTruthy()

    fireEvent.click(desks().getByRole('button', { name: /Recepção/ }))
    const open = within((await screen.findByRole('heading', { name: 'Recepção' })).closest('aside') as HTMLElement)
    expect(open.getByText('Bia')).toBeTruthy()
    expect(open.getByText('Triador')).toBeTruthy()
    expect(open.getByText('Automação')).toBeTruthy()
  })

  it('opens the actor network at its own address from its tab, the project kept (roadmap RA2, D-PU2)', async () => {
    stubServer()
    vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined)  // jsdom has no scrolling
    renderAt('/office?project=2')
    await room()
    fireEvent.click(tabs().getByRole('link', { name: 'Rede' }))
    const net = within(await screen.findByRole('group', { name: 'Rede do escritório: pessoas, agentes e sistemas' }))
    expect(await net.findByRole('button', { name: 'Triador, Recepção' })).toBeTruthy()
    expect(screen.getByText('4 ação(ões) no período, do que você pode ver')).toBeTruthy()
    expect(window.location.pathname + window.location.search).toBe('/office/network?project=2')
    expect(tabs().getByRole('link', { name: 'Rede', current: 'page' })).toBeTruthy()
    expect(screen.getByText('Quem passa o trabalho a quem: as pessoas decidem, os agentes executam e os sistemas guardam o que foi feito.')).toBeTruthy()

    // The side column floats over the network, folded at first.
    const unfold = screen.getByRole('button', { name: 'Hoje no escritório', expanded: false })
    fireEvent.click(unfold)
    fireEvent.click(await screen.findByRole('button', { name: 'Recolher', expanded: true }))
    expect(screen.getByRole('button', { name: 'Hoje no escritório', expanded: false })).toBeTruthy()
  })

  it('shows the team, people and agents together station by station, in a dialog (OR4)', async () => {
    stubServer()
    renderAt('/office')
    fireEvent.click(await screen.findByRole('button', { name: 'Equipe' }))
    const dialog = await screen.findByRole('dialog', { name: 'A equipe do escritório' })
    const controladoria = within(await within(dialog).findByRole('list', { name: 'Quem trabalha em Controladoria' }))
    expect(controladoria.getAllByRole('listitem').map(li => li.textContent?.split(/Você|Equipe|Agente|Automação/)[0])).toEqual(['Bia', 'Leitor', 'Triador', 'Cadastrador'])
    expect(controladoria.getByText('Agente de IA')).toBeTruthy()
    expect(within(dialog).getByRole('list', { name: 'Quem trabalha em Aprovação' }).textContent).toContain('Bia')
    expect(controladoria.getAllByText('Advogada')).toHaveLength(1)

    fireEvent.change(within(dialog).getByLabelText('Profissão'), { target: { value: 'Paralegal' } })  // TP5
    expect(controladoria.getAllByRole('listitem').map(li => li.textContent?.split(/Agente/)[0])).toEqual(['Leitor'])
    expect(within(dialog).getAllByText('Ninguém com este perfil nesta estação.')).toHaveLength(1)  // Aprovação; Redação is empty

    fireEvent.keyDown(dialog, { key: 'Escape' })
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('switches between the Lista and the Quadro from the header, in the same page, with the task kept', async () => {
    stubServer()
    vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined)  // jsdom has no scrolling
    renderAt('/panel/list')
    fireEvent.click(await screen.findByRole('button', { name: /Triagem da entrada/ }))
    const header = screen.getByRole('banner')
    expect(toggle().getAllByRole('link').map(link => link.textContent)).toEqual(['Quadro', 'Lista', 'Indicadores'])
    fireEvent.click(toggle().getByRole('link', { name: 'Quadro' }))

    expect(await screen.findByRole('region', { name: 'Quadro do trabalho por mesa' })).toBeTruthy()
    expect(window.location.pathname).toBe('/panel/board')
    expect(new URLSearchParams(window.location.search).get('task')).toBe('40')
    expect(screen.getByRole('heading', { name: 'Triagem da entrada' })).toBeTruthy()
    expect(header.isConnected).toBe(true)
    expect(toggle().getByRole('link', { name: 'Quadro', current: 'page' })).toBeTruthy()
  })

  it('holds the room\'s ground while the office is read, without the page\'s title and lead', async () => {
    const served = stubServer()
    vi.stubGlobal('fetch', vi.fn((path: string, init?: RequestInit) => path === '/api/v1/office/2' ? new Promise(() => undefined) : served(path, init)))
    renderAt('/office')
    await waitFor(() => expect(vi.mocked(fetch).mock.calls.some(([path]) => path === '/api/v1/office/2')).toBe(true))
    expect(document.querySelector('section[aria-busy="true"]')).not.toBeNull()
    expect(tabs().getByRole('link', { name: 'Escritório', current: 'page' })).toBeTruthy()
    expect(screen.queryByText(/Quem passa o trabalho a quem/)).toBeNull()
  })

  it('takes the selected task to the Escritório\'s tab and keeps it in the views\' links (H15)', async () => {
    stubServer()
    vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined)  // jsdom has no scrolling
    renderAt('/panel/list')
    fireEvent.click(await screen.findByRole('button', { name: /Triagem da entrada/ }))
    expect(toggle().getByRole('link', { name: 'Quadro' }).getAttribute('href')).toBe('/panel/board?task=40')
    fireEvent.click(tabs().getByRole('link', { name: 'Escritório' }))

    expect(await screen.findByRole('heading', { name: 'Triagem da entrada' })).toBeTruthy()
    expect(window.location.pathname + window.location.search).toBe('/office?task=40')
    expect(desks().getByRole('button', { name: /Recepção/ }).getAttribute('aria-pressed')).toBe('true')
    cleanup()

    renderAt('/panel?task=40')
    expect(await screen.findByRole('heading', { name: 'Triagem da entrada' })).toBeTruthy()
  })

  it('walks a hand-off: the sending desk\'s robot carries the case to the next desk and comes back to its seat (DC2)', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    stubServer([OFFICE, MOVED])
    renderAt('/office')
    await screen.findByRole('button', { name: /Cadastro/ })
    const floor = document.querySelector('[data-room]') as HTMLElement
    expect(floor.getAttribute('data-walking')).toBeNull()  // the first reading moves nobody
    vi.advanceTimersByTime(REFRESH_MS)

    await waitFor(() => expect(floor.getAttribute('data-walking')).toBe('recepcao'))
    vi.advanceTimersByTime(60_000)
    await waitFor(() => expect(floor.getAttribute('data-walking')).toBeNull())
  })

  it('walks nobody under reduced motion: the desk that received the case only lights up (DC2)', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('reduce') || query.includes('min-width'), media: query, addEventListener() {}, removeEventListener() {} }))
    stubServer([OFFICE, MOVED])
    renderAt('/office')
    await screen.findByRole('button', { name: /Cadastro/ })
    vi.advanceTimersByTime(REFRESH_MS)

    await waitFor(() => expect(desks().getByRole('button', { name: /Cadastro/ }).className).toContain('is-receiving'))
    expect(document.querySelector('[data-room]')?.getAttribute('data-walking')).toBeNull()
  })

  it('walks an agent to its system\'s rack for a step outside, and runs an assistant\'s rack on a new call (DC3)', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const trip = { id: 11, at: new Date().toISOString(), desk: 'arquivo', system: 'drive', outcome: 'unknown', simulation: false }
    const called = DATA_CENTER.racks.map(rack => rack.kind === 'ai_client' ? { ...rack, last_call_at: new Date().toISOString() } : rack)
    const fetchMock = stubServer([OFFICE], SESSION, STATIONS, NO_MESSAGES, [DATA_CENTER, { racks: called, trips: [trip], cursor: 11 }])
    renderAt('/office')
    const center = within(await screen.findByRole('list', { name: /^Data center/ }))
    await center.findByTitle('Drive: conexão ativa')
    vi.advanceTimersByTime(REFRESH_MS)

    await waitFor(() => expect(document.querySelector('[data-room]')?.getAttribute('data-walking')).toBe('arquivo'))
    expect(fetchMock.mock.calls.some(([path]) => path === '/api/v1/office/2/data-center?after=10')).toBe(true)
    expect(center.getByTitle('Drive: conexão ativa').hasAttribute('data-busy')).toBe(true)
    expect(center.getByTitle('Claude: conexão ativa').hasAttribute('data-busy')).toBe(true)
    expect(center.getByTitle('Modelo: sem conexão').hasAttribute('data-busy')).toBe(false)
  })

  it('announces a case that moved to another desk and marks the desk that received it', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    stubServer([OFFICE, MOVED])
    renderAt('/office')
    await screen.findByRole('button', { name: /Cadastro/ })
    vi.advanceTimersByTime(REFRESH_MS)

    expect(await screen.findByText('Um caso passou de Recepção para Cadastro.')).toBeTruthy()
    expect(desks().getByRole('button', { name: /Cadastro/ }).className).toContain('is-receiving')
    expect(desks().getByRole('button', { name: /Recepção/ }).className).not.toContain('is-receiving')
  })

  it('opens an agent\'s seat like a person\'s, and says why an agent is not moved (OR1, D-OR4)', async () => {
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
    stubServer()
    renderAt('/office')
    fireEvent.click(await screen.findByRole('button', { name: 'Leitor, Agente de IA, Controladoria' }))
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Ver o que está fazendo' }))
    expect(await screen.findByText('Estação Controladoria')).toBeTruthy()
    expect(screen.getByText('Lê o ofício com o modelo.')).toBeTruthy()
    expect(screen.getByText('Paralegal')).toBeTruthy()  // its profession, as a person's (TP5)
    expect(screen.getByText('Parado')).toBeTruthy()  // a run is suspended at its desk
    expect(screen.getByText(/Mudar o seu lugar é mudar o fluxo/)).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Mover para…' })).toBeNull()

    fireEvent.click(screen.getByRole('button', { name: 'Abrir a etapa Arquivo' }))
    expect((await screen.findByRole('status')).textContent).toContain('Execução 6 suspensa')
  })

  it('zooms the room in whole steps, keeps the view the person chose, and fits it back (OR0)', async () => {
    stubServer()
    renderAt('/office')
    const floor = await room()
    await screen.findByRole('button', { name: 'Bia, Controladoria' })
    expect(window.localStorage.getItem('andar42.office.room.2.view')).toBeNull()  // the fitted view is not kept

    const scale = () => JSON.parse(window.localStorage.getItem('andar42.office.room.2.view') as string).scale
    fireEvent.click(screen.getByRole('button', { name: 'Aproximar' }))  // the building fits this window under 1x
    await waitFor(() => expect(scale()).toBe(1))
    fireEvent.keyDown(floor, { key: '+' })
    await waitFor(() => expect(scale()).toBe(2))
    fireEvent.keyDown(floor, { key: '-' })
    await waitFor(() => expect(scale()).toBe(1))
    fireEvent.contextMenu(floor)  // the right button pans: the browser's menu stays closed over the floor

    fireEvent.click(screen.getByRole('button', { name: 'Ver a sala inteira' }))
    await waitFor(() => expect(window.localStorage.getItem('andar42.office.room.2.view')).toBeNull())
  })

  it('zooms in and out with the mouse wheel at the pointer, and pans with Shift and the wheel (OR0)', async () => {
    stubServer()
    renderAt('/office')
    const floor = await room()
    await screen.findByRole('button', { name: 'Bia, Controladoria' })
    const view = () => JSON.parse(window.localStorage.getItem('andar42.office.room.2.view') as string)

    fireEvent.wheel(floor, { deltaY: -100, clientX: 200, clientY: 200 })
    await waitFor(() => expect(window.localStorage.getItem('andar42.office.room.2.view')).not.toBeNull())
    const closer = view()
    fireEvent.wheel(floor, { deltaY: 300, clientX: 200, clientY: 200 })
    await waitFor(() => expect(view().scale).toBeLessThan(closer.scale))

    const before = view()
    fireEvent.wheel(floor, { deltaY: 40, shiftKey: true })
    await waitFor(() => expect(view().x).toBe(before.x - 40))
    expect(view().scale).toBe(before.scale)
  })

  it('opens on the Rede on a narrow screen, where the room cannot be read and its tab is not offered (OR0, D-PU2)', async () => {
    vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener() {}, removeEventListener() {} }))
    stubServer()
    renderAt('/office')
    expect(await screen.findByRole('group', { name: 'Rede do escritório: pessoas, agentes e sistemas' })).toBeTruthy()
    expect(window.location.pathname).toBe('/office/network')
    expect(tabs().getAllByRole('link').map(link => link.textContent)).toEqual(['Início', 'Painel', 'Rede', 'Eventos'])
    expect(tabs().getByRole('link', { name: 'Rede', current: 'page' })).toBeTruthy()
    expect(screen.queryByRole('group', { name: /^Sala do escritório\./ })).toBeNull()
  })

  it('walks the person\'s avatar with the arrows, blocked by the desks, without asking the server (OR2)', async () => {
    const fetchMock = stubServer()
    renderAt('/office')
    const floor = await room()
    await screen.findByRole('button', { name: 'Bia, Controladoria' })
    await waitFor(() => expect(window.localStorage.getItem('andar42.office.room.2.walker')).not.toBeNull())
    const start = JSON.parse(window.localStorage.getItem('andar42.office.room.2.walker') as string)
    const calls = fetchMock.mock.calls.length

    fireEvent.keyDown(floor, { key: 'ArrowUp' })
    fireEvent.keyDown(floor, { key: 'ArrowUp' })  // the desk is in the way
    expect(await screen.findByText('Na sua mesa. Enter abre a sua fila no painel.')).toBeTruthy()
    const walked = JSON.parse(window.localStorage.getItem('andar42.office.room.2.walker') as string)
    expect([walked.x, walked.y, walked.facing]).toEqual([start.x, start.y - 16, 'up'])
    expect(fetchMock.mock.calls.length).toBe(calls)
  })

  it('walks the avatar with a game controller\'s d-pad as with the arrows', async () => {
    const buttons = Array.from({ length: 17 }, () => ({ pressed: false, touched: false, value: 0 }))
    vi.stubGlobal('navigator', Object.assign(Object.create(navigator), {
      getGamepads: () => [{ connected: true, mapping: 'standard', axes: [0, 0, 0, 0], buttons }],
    }))
    stubServer()
    renderAt('/office')
    await room()
    await screen.findByRole('button', { name: 'Bia, Controladoria' })
    await waitFor(() => expect(window.localStorage.getItem('andar42.office.room.2.walker')).not.toBeNull())
    const start = JSON.parse(window.localStorage.getItem('andar42.office.room.2.walker') as string)

    buttons[12].pressed = true  // d-pad up, held: one step, then the desk is in the way
    expect(await screen.findByText('Na sua mesa. Enter abre a sua fila no painel.')).toBeTruthy()
    buttons[12].pressed = false
    const walked = JSON.parse(window.localStorage.getItem('andar42.office.room.2.walker') as string)
    expect([walked.x, walked.y, walked.facing]).toEqual([start.x, start.y - 16, 'up'])
  })

  it('opens the action balloon on walking up to a colleague, closes it with one press, and reopens it only after leaving (EN0)', async () => {
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
    stubServer()
    renderAt('/office')
    const floor = await room()
    await screen.findByRole('button', { name: 'Bia, Controladoria' })
    await waitFor(() => expect(window.localStorage.getItem('andar42.office.room.2.walker')).not.toBeNull())
    floor.focus()
    fireEvent.keyDown(floor, { key: 'ArrowUp' })  // next to her own seat: no balloon
    expect(screen.queryByRole('menu')).toBeNull()
    for (let step = 0; step < 3; step++) fireEvent.keyDown(floor, { key: 'ArrowRight' })

    const balloon = await screen.findByRole('menu', { name: 'Ações com Leitor' })
    expect(within(balloon).getAllByRole('menuitem').map(item => item.textContent)).toEqual(['Nada', 'Deixar recado', 'Ver o que está fazendo', 'Ver a etapa'])
    expect(document.activeElement?.textContent).toBe('Nada')
    fireEvent.keyDown(document.activeElement as Element, { key: 'Escape' })
    await waitFor(() => expect(screen.queryByRole('menu')).toBeNull())
    await waitFor(() => expect(document.activeElement).toBe(floor))

    fireEvent.keyDown(floor, { key: 'ArrowUp' })  // the desk is in the way: still next to Leitor, the balloon stays closed
    expect(screen.queryByRole('menu')).toBeNull()
    fireEvent.keyDown(floor, { key: 'ArrowLeft' })
    fireEvent.keyDown(floor, { key: 'ArrowRight' })
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Ver o que está fazendo' }))
    expect(await screen.findByText('Estação Controladoria')).toBeTruthy()
  })

  it('opens the step of an agent\'s desk from its balloon, as its sign does (DC1)', async () => {
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
    stubServer()
    renderAt('/office')
    fireEvent.click(await screen.findByRole('button', { name: /^Leitor,/ }))
    fireEvent.click(within(await screen.findByRole('menu', { name: 'Ações com Leitor' })).getByRole('menuitem', { name: 'Ver a etapa' }))
    expect(await screen.findByRole('heading', { name: 'Arquivo' })).toBeTruthy()
    expect(window.location.search).toBe('?desk=arquivo')
  })

  it('shows the data center\'s racks with their connection\'s state, and the day\'s numbers on the kitchen TV (DC1)', async () => {
    stubServer()
    renderAt('/office')
    const center = within(await screen.findByRole('list', { name: /^Data center/ }))
    expect(await center.findByTitle('Drive: conexão ativa')).toBeTruthy()
    expect(center.getByTitle('Modelo: sem conexão')).toBeTruthy()
    expect(center.getByTitle('Claude: conexão ativa')).toBeTruthy()
    expect(document.querySelector('[data-tv]')?.textContent).toBe('211')  // two open, one late, one stalled
  })

  it('opens the balloon over a colleague clicked, with Google Chat shown but not offered yet (EN0, EN4)', async () => {
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
    const caio = { kind: 'person', user_id: 2, name: 'Caio', avatar: AVATAR, you: false, carteira_id: null, grant_id: 9, role: 'redacao' }
    stubServer([OFFICE], SESSION, [STATIONS[0], { ...STATIONS[1], members: [caio] }, STATIONS[2]])
    renderAt('/office')
    fireEvent.click(await screen.findByRole('button', { name: 'Caio, Redação' }))
    const balloon = within(await screen.findByRole('menu', { name: 'Ações com Caio' }))
    const chat = balloon.getByRole('menuitem', { name: /Conversar no Google Chat/ })
    expect(chat.getAttribute('aria-disabled')).toBe('true')
    expect(screen.queryByText('Estação Redação')).toBeNull()  // a click on a colleague opens the balloon, not the card
  })

  it('moves through the balloon with a game controller: down, A to choose, B to close (EN0)', async () => {
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
    const buttons = Array.from({ length: 17 }, () => ({ pressed: false, touched: false, value: 0 }))
    vi.stubGlobal('navigator', Object.assign(Object.create(navigator), {
      getGamepads: () => [{ connected: true, mapping: 'standard', axes: [0, 0, 0, 0], buttons }],
    }))
    stubServer()
    renderAt('/office')
    await waitFor(() => expect(window.localStorage.getItem('andar42.office.room.2.walker')).not.toBeNull())
    fireEvent.click(await screen.findByRole('button', { name: 'Triador, Automação, Controladoria' }))
    await screen.findByRole('menu', { name: 'Ações com Triador' })
    buttons[13].pressed = true  // d-pad down
    await waitFor(() => expect(document.activeElement?.textContent).toBe('Deixar recado'))
    buttons[13].pressed = false
    buttons[1].pressed = true  // B
    await waitFor(() => expect(screen.queryByRole('menu')).toBeNull())
    buttons[1].pressed = false
  })

  it('leaves a message at an agent\'s desk from the balloon, once, for the people of its station (EN1)', async () => {
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
    const fetchMock = stubServer()
    renderAt('/office')
    fireEvent.click(await screen.findByRole('button', { name: 'Triador, Automação, Controladoria' }))
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Deixar recado' }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Deixar recado para Triador' }))
    expect(dialog.getByText(/para as pessoas de Controladoria. O agente não o lê./)).toBeTruthy()
    expect((dialog.getByRole('button', { name: 'Enviar' }) as HTMLButtonElement).disabled).toBe(true)
    fireEvent.change(dialog.getByRole('textbox', { name: 'Recado' }), { target: { value: '  O caso 12 foi para a etapa errada.  ' } })
    expect(dialog.getByText('38 de 1000')).toBeTruthy()
    fireEvent.click(dialog.getByRole('button', { name: 'Enviar' }))

    expect(await screen.findByText('Recado deixado para Triador.')).toBeTruthy()
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Deixar recado para Triador' })).toBeNull())
    const [, init] = fetchMock.mock.calls.find(([path, i]) => path === '/api/v1/office/2/messages' && i?.method === 'POST') as unknown as [string, RequestInit]
    expect(init.body).toBe(JSON.stringify({ to: { desk: 'recepcao' }, body: 'O caso 12 foi para a etapa errada.' }))
    expect(new Headers(init.headers).get('Idempotency-Key')).toBeTruthy()
  })

  it('counts the messages in the header, marks where they wait in the room, reads and answers them (EN1)', async () => {
    const caio = { user_id: 2, name: 'Caio', avatar: AVATAR }
    const inbox = { next_cursor: null, unread: 2, data: [
      { id: 5, project: { id: 2, name: 'Ofícios' }, sender: caio, to: { kind: 'person', user_id: 1, name: 'Bia', avatar: AVATAR },
        body: 'Pode revisar o ofício de hoje?', created_at: '2026-12-21T12:00:00+00:00', read_at: null },
      { id: 6, project: { id: 2, name: 'Ofícios' }, sender: caio, to: { kind: 'desk', desk: 'recepcao', agent_name: 'Triador' },
        body: 'O Triador marcou o caso errado.', created_at: '2026-12-21T11:00:00+00:00', read_at: null }] }
    const fetchMock = stubServer([OFFICE], SESSION, STATIONS, inbox)
    renderAt('/office')
    const triador = await screen.findByRole('button', { name: 'Triador, Automação, Controladoria' })
    await waitFor(() => expect(within(triador).getByTitle('Há recados esperando aqui')).toBeTruthy())
    expect(within(screen.getByRole('button', { name: 'Leitor, Agente de IA, Controladoria' })).queryByTitle('Há recados esperando aqui')).toBeNull()

    fireEvent.click(screen.getByRole('button', { name: 'Recados, 2 não lidos' }))
    const list = within(await screen.findByRole('dialog', { name: 'Recados' }))
    expect(list.getByText('Pode revisar o ofício de hoje?')).toBeTruthy()
    expect(list.getByText('Na mesa do Triador')).toBeTruthy()
    fireEvent.click(list.getAllByRole('button', { name: 'Marcar como lido' })[0])
    await waitFor(() => expect(fetchMock.mock.calls.some(([path, i]) => path === '/api/v1/messages/5/read' && i?.method === 'POST')).toBe(true))

    fireEvent.click(list.getAllByRole('button', { name: 'Responder' })[0])
    expect(await screen.findByRole('dialog', { name: 'Deixar recado para Caio' })).toBeTruthy()
  })

  it('shows what an agent is doing: its step now and its events today, with the way to all of them (EN2)', async () => {
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
    const fetchMock = stubServer()
    renderAt('/office')
    fireEvent.click(await screen.findByRole('button', { name: 'Triador, Automação, Controladoria' }))
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Ver o que está fazendo' }))
    const activity = within((await screen.findByRole('heading', { name: 'O que está fazendo' })).closest('section') as HTMLElement)
    expect(await activity.findByText('Triador encaminhou “Verificação de conflito” para Conflitos')).toBeTruthy()
    expect(activity.getByText('Etapa Recepção: 1 tarefas, 0 paradas')).toBeTruthy()
    expect(activity.getByRole('link', { name: 'Ver tudo no Eventos' }).getAttribute('href')).toBe('/events?project=2&who=agent:recepcao')
    const asked = fetchMock.mock.calls.map(([path]) => String(path)).find(path => path.startsWith('/api/v1/office/2/events?')) as string
    expect(new URLSearchParams(asked.split('?')[1]).get('since')).toBeTruthy()
  })

  it('shows what a person is doing: the tasks with them at the station, and nothing today (EN2)', async () => {
    stubServer()
    renderAt('/office')
    fireEvent.click(await screen.findByRole('button', { name: 'Bia, Controladoria' }))
    const activity = within((await screen.findByRole('heading', { name: 'O que está fazendo' })).closest('section') as HTMLElement)
    expect(await activity.findByText('Triagem da entrada')).toBeTruthy()
    expect(activity.getByText('Nada hoje até agora.')).toBeTruthy()
    expect(activity.getByRole('link', { name: 'Ver tudo no Eventos' }).getAttribute('href')).toBe('/events?project=2&who=member:1')
  })

  it('opens an area\'s open work from its name, with its counts, its table and its agents, and opens a task of the person\'s (EN3)', async () => {
    stubServer()
    renderAt('/office')
    fireEvent.click(await screen.findByRole('button', { name: /^Controladoria · 4/ }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Controladoria' }))
    const counts = within(dialog.getByRole('list', { name: 'Resumo da área' }))
    expect(counts.getAllByRole('listitem').map(item => item.textContent)).toEqual(['1em aberto', '1atrasadas', '0vencem em breve', '0na fila'])
    expect(await dialog.findByRole('button', { name: 'Triagem da entrada' })).toBeTruthy()
    expect(dialog.getByText('Leitor')).toBeTruthy()
    fireEvent.click(dialog.getByRole('button', { name: 'Triagem da entrada' }))
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Controladoria' })).toBeNull())
    expect(await screen.findByRole('heading', { name: 'Recepção' })).toBeTruthy()  // the task, on its desk
  })

  it('lets the administrator move a person to another station, after a confirmation with its warnings (OR3)', async () => {
    const fetchMock = stubServer([OFFICE], { ...SESSION, roles: ['tenant_admin'] })
    renderAt('/office')
    fireEvent.click(await screen.findByRole('button', { name: 'Bia, Controladoria' }))
    const moveTo = await screen.findByRole('button', { name: 'Mover para…' })
    fireEvent.keyDown(moveTo, { key: 'Enter' })
    expect((await screen.findAllByRole('menuitem')).map(item => item.textContent)).toEqual(['Redação'])  // she sits at Aprovação already
    fireEvent.click(screen.getByRole('menuitem', { name: 'Redação' }))

    const dialog = within(await screen.findByRole('dialog', { name: 'Mudar de estação' }))
    expect(dialog.getByText('Bia deixa a função Controladoria e passa para Redação, no projeto Ofícios.')).toBeTruthy()
    expect(dialog.getByRole('list', { name: 'Atenção' }).textContent).toContain('Bia também está em Aprovação')
    expect(dialog.getByText('Controladoria fica sem nenhuma pessoa.')).toBeTruthy()
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'PUT')).toBe(false)

    fireEvent.click(dialog.getByRole('button', { name: 'Mover' }))
    expect(await screen.findByText('Bia agora está em Redação.')).toBeTruthy()
    const [, init] = fetchMock.mock.calls.find(([, i]) => i?.method === 'PUT') as unknown as [string, RequestInit]
    expect(init.body).toBe(JSON.stringify({ to: 'redacao' }))
    expect(new Headers(init.headers).get('Idempotency-Key')).toBeTruthy()
  })

  it('shows no way to move people to anyone but the administrator (D-OR5)', async () => {
    stubServer()
    renderAt('/office')
    fireEvent.click(await screen.findByRole('button', { name: 'Bia, Controladoria' }))
    expect(await screen.findByText('Estação Controladoria')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Mover para…' })).toBeNull()
  })

  it('offers the person\'s other offices when this one has no project', async () => {
    const fetchMock = vi.fn(async (path: string) => {
      const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
      if (path === '/api/v1/auth/session') return json(SESSION)
      if (path === '/api/v1/auth/tenants') return json({ data: [{ id: 3, display_name: 'Escritório Modelo', current: true },
        { id: 4, display_name: 'Escritório de demonstração', current: false }] })
      if (path === '/api/v1/office') return json({ data: [] })
      if (path === '/api/v1/auth/tenant') return json(SESSION)
      return new Response('{}', { status: 404 })
    })
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/office')
    expect(await screen.findByText('Você ainda não tem acesso a nenhum projeto.')).toBeTruthy()
    fireEvent.click(await screen.findByRole('button', { name: 'Ir para Escritório de demonstração' }))
    await waitFor(() => expect(reloadPage).toHaveBeenCalledTimes(1))
    const [, init] = fetchMock.mock.calls.find(([path]) => path === '/api/v1/auth/tenant') as unknown as [string, RequestInit]
    expect(init.body).toBe(JSON.stringify({ tenant_id: 4 }))
  })
})
