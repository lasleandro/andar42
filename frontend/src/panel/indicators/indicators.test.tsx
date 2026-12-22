// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../../App'
import { LocaleProvider } from '../../locale'
import { ToastProvider } from '../../ui/ToastContext'

// The Indicadores view (roadmap MR2): tiles that open their lists, the charts' tables, the team and a member's own.

const MANAGER = { user: { id: 1, email: 'gestora@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: ['project_admin'] }
const OPERATOR = { ...MANAGER, user: { id: 4, email: 'ana@escritorio.test' }, roles: ['operator'] }

const info = (key: string, title: string, unit: string, extra: Record<string, unknown> = {}) => ({
  key, title, definition: `${title}: definição.`, unit, groupings: ['project', 'week', 'member'], now: false,
  members: null, bound: true, ...extra })
const CATALOGUE = [
  info('cases_opened', 'Casos abertos', 'count'), info('cases_completed', 'Casos concluídos', 'count'),
  info('deadline_met_rate', 'Prazos cumpridos', 'rate'), info('deadlines_at_risk', 'Prazos em risco', 'count'),
  info('deadlines_missed_open', 'Prazos vencidos', 'count'), info('open_load_by_age', 'Carga em aberto por idade', 'bands', { members: 'people' }),
  info('wait_by_function', 'Onde os casos esperam', 'split'),
  info('tasks_decided', 'Tarefas decididas', 'count', { members: 'people' }), info('tasks_on_time_rate', 'Tarefas no prazo', 'rate', { members: 'people' }),
  info('time_to_decide', 'Tempo para decidir', 'hours', { members: 'people' }),
  info('tasks_reassigned_away', 'Tarefas repassadas', 'count', { members: 'people' }),
  info('agent_steps', 'Etapas dos agentes', 'count', { members: 'agents' }), info('agent_failures', 'Falhas dos agentes', 'count', { members: 'agents' }),
]
const BANDS = { under_1d: 2, '1_3d': 1, '3_7d': 0, over_7d: 0 }
const VALUES: Record<string, Record<string, unknown>> = {
  cases_opened: { count: 3 }, cases_completed: { count: 2 }, deadline_met_rate: { count: 4, met: 3, rate: 0.75 },
  deadlines_at_risk: { count: 1 }, deadlines_missed_open: { count: 0 }, open_load_by_age: { count: 3, bands: BANDS },
  wait_by_function: { count: 4, split: { queue: 3, person: 1.5, machine: 2 } },
  tasks_decided: { count: 5 }, tasks_on_time_rate: { count: 5, met: 4, rate: 0.8 }, time_to_decide: { count: 5, median: 2.5, average: 3 },
  tasks_reassigned_away: { count: 1 }, agent_steps: { count: 9 }, agent_failures: { count: 1 },
}
const WEEKS = [{ key: '2026-12-07', label: '2026-12-07', kind: null }, { key: '2026-12-14', label: '2026-12-14', kind: null }]
const MEMBERS = [{ key: 'user:7', label: 'Bruno Lima', kind: 'user' }, { key: 'agent:arquivo', label: 'Arquivista', kind: 'agent' },
  { key: 'user:4', label: 'Ana Souza', kind: 'user' }]

function answer(key: string, params: URLSearchParams) {
  const group = params.get('group_by')
  const value = VALUES[key]
  const people = MEMBERS.filter(m => (m.kind === 'agent') === key.startsWith('agent_'))
  const series = group === 'week' ? WEEKS.map(w => ({ ...w, value }))
    : group === 'member' ? people.map(m => ({ ...m, value, reasons: key === 'tasks_decided' && m.kind === 'user' ? { taken: 2 } : undefined }))
      : group === 'function' ? [{ key: 'conflitos', label: 'conflitos', kind: null, value }, { key: null, label: null, kind: null, value }] : null
  return { indicator: CATALOGUE.find(i => i.key === key), period: { name: params.get('period'), from: '2026-11-23', to: '2026-12-22', timezone: 'America/Sao_Paulo', now: false },
    computed_at: '2026-12-22T17:32:00Z', revision: 'r'.repeat(64), member: params.get('member'), group_by: group, value, series,
    coverage: key === 'deadline_met_rate' ? [{ code: 'deadline_not_yet_due', count: 2 }] : [] }
}

const ITEM = { id: 'case:9', kind: 'case', case_id: 9, case_code: 'OF-2026-0009', project: 'Ofícios', carteira: 'Bancos', function: null,
  desk: null, member: null, member_name: null, at: '2026-12-20T12:00:00Z', value: null, reason: null }

function stubServer(session = MANAGER) {
  const paths: string[] = []
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
  vi.stubGlobal('fetch', vi.fn(async (path: string, init: RequestInit = {}) => {
    paths.push(init.method === 'PUT' ? `PUT ${path} ${init.body}` : path)
    const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
    const [route, search] = path.split('?')
    const params = new URLSearchParams(search)
    if (route === '/api/v1/auth/session') return json(session)
    if (route === '/api/v1/auth/tenants' || route === '/api/v1/alerts') return json({ data: [] })
    if (route === '/api/v1/office') return json({ data: [{ id: 2, name: 'Ofícios', template_key: 'oficios' }] })
    const team = session.roles.includes('project_admin')
    if (route === '/api/v1/indicators/email-summary') return json({ data: { frequency: init.method === 'PUT' ? JSON.parse(init.body as string).frequency : null } })
    if (route === '/api/v1/indicators') return json({ data: team ? CATALOGUE : CATALOGUE.filter(i => i.members === 'people'), team })
    const items = route.match(/^\/api\/v1\/indicators\/([a-z_]+)\/items$/)
    if (items) return json({ data: [ITEM, { ...ITEM, id: 'case:8', case_id: 8, case_code: 'OF-2026-0008' }, { ...ITEM, id: 'case:7', case_id: 7, case_code: 'OF-2026-0007' }],
      total: 3, truncated: false, next_cursor: null, revision: 'r'.repeat(64) })
    const one = route.match(/^\/api\/v1\/indicators\/([a-z_]+)$/)
    if (one) return json({ data: answer(one[1], params) })
    return json({}, 404)
  }))
  return paths
}

function renderAt(path: string) {
  window.history.replaceState(null, '', path)
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

beforeEach(() => { window.localStorage.clear() })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.history.replaceState(null, '', '/') })

describe('indicators page', () => {
  it('shows the tiles, and each tile opens the list whose total is its number', async () => {
    stubServer()
    renderAt('/indicators')
    const tile = await screen.findByRole('button', { name: 'Ver a lista de Casos abertos' })
    expect(tile.textContent).toContain('3')
    expect(screen.getByRole('button', { name: 'Ver a lista de Prazos cumpridos' }).textContent).toContain('75%')
    expect(screen.getByText('2 prazos ainda não vencidos não entram na taxa.')).toBeTruthy()
    expect(screen.getByText(/Atualizado às/)).toBeTruthy()

    fireEvent.click(tile)
    const dialog = await screen.findByRole('dialog')
    expect(await within(dialog).findByText('3 de 3')).toBeTruthy()
    const links = within(dialog).getAllByRole('link')
    expect(links.filter(link => link.getAttribute('href')?.startsWith('/cases/')).map(link => link.textContent))
      .toEqual(['OF-2026-0009', 'OF-2026-0008', 'OF-2026-0007'])
    expect(within(dialog).getByRole('link', { name: 'Baixar CSV' }).getAttribute('href'))
      .toBe('/api/v1/indicators/cases_opened/items/export?period=30d&format=csv')
  })

  it('gives every chart a table a screen reader reads, shown on request', async () => {
    stubServer()
    renderAt('/indicators')
    const flow = await screen.findByRole('table', { name: 'Casos que chegaram e que terminaram, por semana' })
    expect(within(flow).getAllByRole('row')).toHaveLength(3)
    const wait = await screen.findByRole('table', { name: 'Onde os casos esperam, por função (horas médias)' })
    expect(within(wait).getByRole('rowheader', { name: 'Etapas automáticas' })).toBeTruthy()
    fireEvent.click(screen.getAllByRole('button', { name: 'Ver como tabela' })[0])
    expect(screen.getAllByRole('button', { name: 'Ver como gráfico' })).toHaveLength(1)
  })

  it('lists the team by name, an agent with the agent numbers only, and opens a member tasks', async () => {
    const paths = stubServer()
    renderAt('/indicators?tab=team')
    const table = await screen.findByRole('table', { name: 'Números da equipe' })
    await within(table).findByRole('button', { name: 'Ver as tarefas de Ana Souza' })
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows.map(row => row.querySelector('button')?.textContent)).toEqual(['Ana Souza', 'ArquivistaAgente', 'Bruno Lima'])
    const agent = within(rows[1]).getAllByRole('cell').map(cell => cell.textContent)
    expect(agent.slice(1, 6)).toEqual(['', '', '', '', ''])
    expect(agent.slice(6, 8)).toEqual(['9', '1'])
    expect(rows[0].textContent).toContain('assumida (2)')

    fireEvent.click(within(table).getByRole('button', { name: 'Ver as tarefas de Bruno Lima' }))
    await screen.findByRole('dialog')
    await waitFor(() => expect(paths.some(p => p.startsWith('/api/v1/indicators/tasks_decided/items?') && p.includes('member=user%3A7'))).toBe(true))
  })

  it('gives a member only their own numbers, without asking for anyone', async () => {
    const paths = stubServer(OPERATOR)
    renderAt('/indicators')
    expect(await screen.findByRole('button', { name: 'Ver a lista de Tarefas decididas' })).toBeTruthy()
    expect(screen.queryByRole('tablist')).toBeNull()
    expect(screen.getByText(/mesmas definições que a coordenação/)).toBeTruthy()
    const asked = paths.filter(p => p.startsWith('/api/v1/indicators/'))
    expect(asked.length).toBeGreaterThan(0)
    expect(asked.every(p => !p.includes('member='))).toBe(true)
  })

  it('asks again for the period chosen and keeps it in the address', async () => {
    const paths = stubServer()
    renderAt('/indicators')
    await screen.findByRole('button', { name: 'Ver a lista de Casos abertos' })
    fireEvent.change(screen.getByRole('combobox', { name: 'Período' }), { target: { value: '7d' } })
    await waitFor(() => expect(paths.some(p => p.startsWith('/api/v1/indicators/cases_opened?period=7d'))).toBe(true))
    expect(window.location.search).toContain('period=7d')
  })

  it('lets a manager choose the summary by e-mail, and a member does not see the choice', async () => {
    document.cookie = 'csrf_token=abc123'
    const paths = stubServer()
    renderAt('/indicators')
    const choice = await screen.findByRole('combobox', { name: 'Resumo por e-mail' })
    await waitFor(() => expect((choice as HTMLSelectElement).disabled).toBe(false))
    fireEvent.change(choice, { target: { value: 'weekly' } })
    await waitFor(() => expect(paths).toContain('PUT /api/v1/indicators/email-summary {"frequency":"weekly"}'))
    expect(await screen.findByText('Resumo por e-mail atualizado.')).toBeTruthy()

    cleanup()
    stubServer(OPERATOR)
    renderAt('/indicators')
    await screen.findByRole('button', { name: 'Ver a lista de Tarefas decididas' })
    expect(screen.queryByRole('combobox', { name: 'Resumo por e-mail' })).toBeNull()
  })
})
