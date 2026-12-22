// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import type { Office, OfficeItem } from '../services/panel'
import { ToastProvider } from '../ui/ToastContext'
import Board, { boardColumns } from './Board'

const SESSION = { user: { id: 1, email: 'bia@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: [] as string[] }
const task = (id: number, fields: Partial<OfficeItem>): OfficeItem => ({ id, run_id: id, node: 'triage', title: `Tarefa ${id}`,
  role: 'controladoria', decisions: ['ok'], bound_digest: 'a'.repeat(64), due_at: '2026-12-21T20:00:00+00:00', risk: 'on_time',
  status: 'open', decision: null, simulation: false, entry: null, assignee_user_id: null, assignment_reason: null, assignee: null,
  project_id: 2, desk: 'recepcao', desk_title: 'Recepção', case: null, approval: false, decidable: true, ...fields } as OfficeItem)
const TRIAGE = task(40, { title: 'Triagem da entrada', risk: 'late', due_at: '2026-12-22T10:00:00+00:00' })
const EARLY = task(44, { title: 'Triagem antiga', due_at: '2026-12-20T10:00:00+00:00' })
const CONFLICT = task(41, { title: 'Verificação de conflito', desk: 'cadastro', desk_title: 'Cadastro' })
const LOST = task(45, { title: 'Tarefa sem mesa', desk: 'old_node_desk', desk_title: null })
const RULES = { name: 'Triador', kind: 'rules' as const, does: '' }
const OFFICE: Office = { revision: 'r1', generated_at: '2026-12-21T12:00:00+00:00', scope: 'mine', items: [EARLY, TRIAGE, CONFLICT],
  stalled: [{ run_id: 6, project_id: 2, status: 'failed', node: 'file', desk: 'arquivo', simulation: false }],
  project: { id: 2, name: 'Ofícios' }, columns: 3, unplaced: 0, desks: [
    { key: 'recepcao', title: 'Recepção', agent: RULES, state: 'awaiting_data', tasks: 2, late: 1, stalled: 0 },
    { key: 'cadastro', title: 'Cadastro', agent: { ...RULES, name: 'Cadastrador' }, state: 'awaiting_data', tasks: 1, late: 0, stalled: 0 },
    { key: 'arquivo', title: 'Arquivo', agent: null, state: 'failure', tasks: 0, late: 0, stalled: 1 },
    { key: 'secretaria', title: 'Secretaria', agent: null, state: 'free', tasks: 0, late: 0, stalled: 0 }] }

const column = (name: string) => within(screen.getByRole('region', { name: 'Quadro do trabalho por mesa' })).getByRole('region', { name })
const cards = (name: string) => within(column(name)).queryAllByRole('button').map(button => button.textContent)

function drawBoard(office: Office, items = office.items, showHealth = false) {
  const onSelect = vi.fn()
  render(<LocaleProvider><Board office={office} items={items} selected={null} onSelect={onSelect} showHealth={showHealth} /></LocaleProvider>)
  return onSelect
}

afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.history.replaceState(null, '', '/') })
beforeEach(() => { window.localStorage.clear() })

describe('the Quadro\'s columns (PU1)', () => {
  it('keeps the desks in the flow\'s order and adds "Sem mesa" only for work outside every desk', () => {
    expect(boardColumns(OFFICE, OFFICE.items).map(c => c.title)).toEqual(['Recepção', 'Cadastro', 'Arquivo', 'Secretaria'])
    const lost = { ...OFFICE, items: [...OFFICE.items, LOST], unplaced: 1 }
    const columns = boardColumns(lost, lost.items)
    expect(columns.map(c => c.key)).toEqual(['recepcao', 'cadastro', 'arquivo', 'secretaria', ''])
    expect(columns[4].shown.map(item => item.id)).toEqual([45])
  })

  it('draws each desk with its state, agent and counts, the late first, the stalled run on top, an empty desk free', () => {
    drawBoard(OFFICE)
    const recepcao = within(column('Recepção'))
    expect(recepcao.getByText('Aguardando dados')).toBeTruthy()
    expect(recepcao.getByText('Triador')).toBeTruthy()
    expect(recepcao.getByText('1 atrasada(s)')).toBeTruthy()
    expect(cards('Recepção')).toEqual([expect.stringContaining('Triagem da entrada'), expect.stringContaining('Triagem antiga')])
    expect(column('Arquivo').textContent).toContain('Execução 6 falhou nesta mesa')
    expect(within(column('Arquivo')).queryByRole('link')).toBeNull()  // health links only for who sees health
    expect(column('Secretaria').textContent).toContain('Livre')
    expect(screen.getByRole('region', { name: 'Quadro do trabalho por mesa' }).querySelector('[draggable="true"]')).toBeNull()
  })

  it('says how many cards a filter leaves in a column, and links a stalled run to its flow for who sees health', () => {
    drawBoard(OFFICE, [TRIAGE], true)
    expect(column('Recepção').textContent).toContain('1 de 2 com o filtro')
    expect(cards('Cadastro')).toEqual([])
    expect(within(column('Arquivo')).getByRole('link', { name: 'Ver o caminho no fluxo' }).getAttribute('href')).toBe('/flow?run=6')
  })

  it('opens the card chosen', () => {
    const onSelect = drawBoard(OFFICE)
    fireEvent.click(within(column('Cadastro')).getByRole('button', { name: /Verificação de conflito/ }))
    expect(onSelect).toHaveBeenCalledWith(41)
  })
})

type Stub = { roles?: string[]; queue?: Record<string, unknown> }

function stubServer({ roles = [], queue = {} }: Stub = {}) {
  const paths: string[] = []
  vi.stubGlobal('fetch', vi.fn(async (path: string) => {
    paths.push(path)
    const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
    if (path === '/api/v1/auth/session') return json({ ...SESSION, roles })
    if (path === '/api/v1/office') return json({ data: [{ id: 2, name: 'Ofícios', template_key: 'juridico_oficios' }] })
    if (path === '/api/v1/office/2' || path === '/api/v1/office/2?scope=office') return json({ data: OFFICE })
    if (path in queue) return json(queue[path])
    if (path === '/api/v1/tasks/queue') return json({ data: OFFICE.items, next: null, stalled: 1 })
    if (path === '/api/v1/tasks/41') return json({ data: { ...CONFLICT, bound: {}, candidates: [] } })
    return json({ data: [] })
  }))
  return paths
}

function renderAt(path: string) {
  window.history.replaceState(null, '', path)
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

const toggle = () => within(screen.getByRole('navigation', { name: 'Ver o trabalho como' }))
const count = (paths: string[], path: string) => paths.filter(p => p === path).length

describe('the Painel\'s layouts (PU0, PU2)', () => {
  it('opens a manager on the Quadro and anyone else on the Lista the first time, then the layout last chosen (D-PU4)', async () => {
    stubServer({ roles: ['project_admin'] })
    renderAt('/panel')
    expect(await screen.findByRole('region', { name: 'Quadro do trabalho por mesa' })).toBeTruthy()
    expect(window.location.pathname).toBe('/panel/board')
    cleanup()

    stubServer()
    renderAt('/panel')
    expect(await screen.findByRole('table', { name: 'Fila de tarefas' })).toBeTruthy()
    expect(window.location.pathname).toBe('/panel/list')
    cleanup()

    stubServer({ roles: ['project_admin'] })
    renderAt('/panel/list')
    await screen.findByRole('table', { name: 'Fila de tarefas' })
    cleanup()
    renderAt('/panel')
    expect(await screen.findByRole('table', { name: 'Fila de tarefas' })).toBeTruthy()
  })

  it('opens the Lista on a narrow screen, whatever the role (D-PU4)', async () => {
    vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener() {}, removeEventListener() {} }))
    stubServer({ roles: ['project_admin'] })
    renderAt('/panel')
    expect(await screen.findByRole('table', { name: 'Fila de tarefas' })).toBeTruthy()
  })

  it('keeps the reading, the filter and the counts when switching layouts, without reading again (PU0 step 4)', async () => {
    const paths = stubServer()
    vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined)  // jsdom has no scrolling
    renderAt('/panel/list?project=2')
    const table = await screen.findByRole('table', { name: 'Fila de tarefas' })
    await within(table).findByRole('button', { name: /Triagem da entrada/ })
    expect(screen.getByText('Paradas').previousSibling?.textContent).toBe('1')
    fireEvent.click(within(screen.getByRole('group', { name: 'Filtros rápidos' })).getByRole('button', { name: /Atrasadas/ }))
    expect(screen.getByText('1 de 3 tarefas')).toBeTruthy()

    fireEvent.click(toggle().getByRole('link', { name: 'Quadro' }))
    await screen.findByRole('region', { name: 'Quadro do trabalho por mesa' })
    expect(cards('Recepção')).toEqual([expect.stringContaining('Triagem da entrada')])
    expect(column('Recepção').textContent).toContain('1 de 2 com o filtro')
    expect(count(paths, '/api/v1/office/2')).toBe(1)
    expect(paths).not.toContain('/api/v1/tasks/queue')
  })

  it('reads every page of the queue, so more than 50 tasks are all listed (PU0 step 1)', async () => {
    const many = Array.from({ length: 60 }, (_, i) => task(100 + i, { title: `Tarefa ${100 + i}` }))
    stubServer({ queue: {
      '/api/v1/tasks/queue': { data: many.slice(0, 50), next: 50, stalled: 0 },
      '/api/v1/tasks/queue?offset=50': { data: many.slice(50), next: null, stalled: 0 },
    } })
    renderAt('/panel/list')
    expect(await screen.findByText('60 de 60 tarefas')).toBeTruthy()
  })

  it('offers "Todos os projetos" in the Lista only, and the Quadro opens on a project', async () => {
    vi.stubGlobal('fetch', vi.fn(async (path: string) => {
      const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
      if (path === '/api/v1/auth/session') return json(SESSION)
      if (path === '/api/v1/office') return json({ data: [{ id: 2, name: 'Ofícios', template_key: 'x' }, { id: 5, name: 'Contratos', template_key: 'x' }] })
      if (path === '/api/v1/office/2') return json({ data: OFFICE })
      if (path === '/api/v1/tasks/queue') return json({ data: OFFICE.items, next: null })
      return json({ data: [] })
    }))
    vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined)
    renderAt('/panel/list')
    const select = await screen.findByRole('combobox', { name: /Projeto/ }) as HTMLSelectElement
    expect([...select.options].map(o => o.textContent)).toEqual(['Todos os projetos', 'Ofícios', 'Contratos'])
    fireEvent.click(toggle().getByRole('link', { name: 'Quadro' }))
    await screen.findByRole('region', { name: 'Quadro do trabalho por mesa' })
    const board = screen.getByRole('combobox', { name: /Projeto/ }) as HTMLSelectElement
    expect([...board.options].map(o => o.textContent)).toEqual(['Ofícios', 'Contratos'])
    expect(board.value).toBe('2')
  })

  it('opens a card beside the board to decide it, kept in the address (PU1 step 4)', async () => {
    stubServer()
    renderAt('/panel/board')
    await screen.findByRole('region', { name: 'Quadro do trabalho por mesa' })
    fireEvent.click(within(column('Cadastro')).getByRole('button', { name: /Verificação de conflito/ }))
    expect(await screen.findByRole('heading', { name: 'Verificação de conflito' })).toBeTruthy()
    expect(new URLSearchParams(window.location.search).get('task')).toBe('41')
    fireEvent.click(screen.getByRole('button', { name: 'Fechar' }))
    await waitFor(() => expect(new URLSearchParams(window.location.search).get('task')).toBeNull())
  })
})
